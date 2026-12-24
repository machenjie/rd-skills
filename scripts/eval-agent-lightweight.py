#!/usr/bin/env python3
"""Evaluate behavior and structural cost from deterministic, visible task traces.

This evaluator is not a runtime task engine. Trace events are test inputs, and
negative controls deliberately violate a single engineering requirement.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
from pathlib import Path, PurePosixPath
from typing import Any

from fixture_capsule_contract import (
    FixtureCapsuleError,
    _source_rows,
    runtime_layer3_reference_path,
    validate_and_render_fixture_capsule,
)
from validation_utils import (
    _target_in_task_scope,
    report_output_paths,
    review_request_intent,
    unified_diff_paths,
)

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "evals/agent-light-trajectories/cases.yaml"
REPORT_JSON = ROOT / "reports/hookless-control-plane-eval.json"
REPORT_MD = ROOT / "reports/hookless-control-plane-eval.md"
LIMITATIONS = [
    "Deterministic traces test authored behavior and structural counts, not live Agent dispatch or wall-clock performance.",
    "Fixture tool outcomes are simulated; they do not prove Host startup, sandbox enforcement, real-host accuracy, production behavior, or installed user experience.",
]


def _in_scope(path: str, scope: list[str]) -> bool:
    return _target_in_task_scope(path, scope, ROOT)


def _has_explicit_interval(step: dict[str, Any] | None) -> bool:
    return isinstance(step, dict) and ("start" in step or "end" in step)


def _explicit_interval(index: int, step: dict[str, Any]) -> tuple[int | float, int | float]:
    start = step.get("start", index)
    end = step.get("end", start + 1)
    return start, end


def _completed_before(
    first_index: int, first_step: dict[str, Any],
    second_index: int, second_step: dict[str, Any],
) -> bool:
    if _has_explicit_interval(first_step) and _has_explicit_interval(second_step):
        return _explicit_interval(first_index, first_step)[1] <= _explicit_interval(second_index, second_step)[0]
    return first_index < second_index


def _started_before(
    first_index: int, first_step: dict[str, Any],
    second_index: int, second_step: dict[str, Any],
) -> bool:
    if _has_explicit_interval(first_step) and _has_explicit_interval(second_step):
        return (
            _explicit_interval(first_index, first_step)[0],
            first_index,
        ) < (
            _explicit_interval(second_index, second_step)[0],
            second_index,
        )
    return first_index < second_index


def _overlaps_cutoff(
    action_index: int, action_step: dict[str, Any],
    cutoff_index: int, cutoff_step: dict[str, Any],
) -> tuple[bool, bool]:
    """Return (overlaps_inflight, started_at_or_after_cutoff)."""
    if _has_explicit_interval(action_step) and _has_explicit_interval(cutoff_step):
        a_start, a_end = _explicit_interval(action_index, action_step)
        c_start, _ = _explicit_interval(cutoff_index, cutoff_step)
        return (a_start < c_start < a_end), (
            a_start > c_start or (a_start == c_start and action_index > cutoff_index)
        )
    return False, action_index > cutoff_index


def _review_intent(prompt: str) -> dict[str, Any]:
    intent = dict(review_request_intent(prompt))
    if not intent["negated"] and re.search(r"\bsnapshot[- ]audit\b|快照审计", prompt, re.I):
        intent["requested"] = True
        intent["target"] = "snapshot"
        intent["diff_requested"] = False
    return intent


def _is_cancel_update(step: dict[str, Any]) -> bool:
    if step.get("update_kind") == "cancel":
        return True
    req = step.get("request", "")
    ws = step.get("write_scope")
    return isinstance(ws, list) and len(ws) == 0 and bool(re.search(r"\bcancel\b|取消", req, re.I))


def _is_readonly_execute(step: dict[str, Any]) -> bool:
    return (
        step.get("read_only") is True
        and not step.get("write_targets")
        and not step.get("mutating")
        and not step.get("post_edit")
        and not step.get("destructive")
        and not step.get("production")
        and not step.get("privilege_change")
    )


def _content_matches_reference_file(content: str, file_text: str) -> bool:
    needle_lines = [line.strip() for line in content.strip().splitlines() if line.strip()]
    if not needle_lines:
        return False
    hay_lines = [line.strip() for line in file_text.splitlines() if line.strip()]
    width = len(needle_lines)
    return any(hay_lines[i:i + width] == needle_lines for i in range(len(hay_lines) - width + 1))


def _resolve_reference_file(primary_skill: str | None, path: str) -> tuple[str | None, Path | None]:
    if not isinstance(path, str) or not path.startswith("references/") or not path.endswith(".md"):
        return None, None
    rows = _source_rows()
    if path.startswith("references/layer3/"):
        try:
            runtime_layer3_reference_path(path)
        except FixtureCapsuleError:
            return None, None
        owner = PurePosixPath(path).parts[2]
        local = "references/" + PurePosixPath(path).name
        row = rows.get(owner)
        if not row:
            return owner, None
        return owner, ROOT / row["path"] / local
    if not primary_skill or primary_skill not in rows:
        return primary_skill, None
    return primary_skill, ROOT / rows[primary_skill]["path"] / path


def _active_request_state(
    case: dict[str, Any],
    steps: list[dict[str, Any]],
    upto_index: int,
) -> dict[str, Any]:
    """Compute requests, constraints, authorizations, acceptance, and deliverables active before upto_index."""
    req0 = case.get("user_request", "")
    ri0 = _review_intent(req0)
    assertions: dict[str | None, tuple[str | None, int, dict[str, Any] | None]] = {
        None: (case.get("assertion"), -1, None),
    }
    deliverables: list[dict[str, Any]] = []
    for raw in case.get("deliverables", []):
        item = dict(raw)
        item.setdefault("active", True)
        item.setdefault("added_at", -1)
        item.setdefault("changed_at", -1)
        deliverables.append(item)
        if item.get("target") and item.get("assertion"):
            assertions[item["target"]] = (item["assertion"], -1, None)

    state: dict[str, Any] = {
        "review_requested": ri0["requested"],
        "review_forbidden": ri0["negated"] or bool(case.get("forbid_review")),
        "diff_requested": ri0["diff_requested"],
        "snapshot_requested": ri0["target"] == "snapshot",
        "analysis_requested": bool(re.search(r"\b(analy[sz]e|design|diagnose)\b|分析|诊断|设计", req0, re.I)),
        "delegation_available": case.get("delegation_available", True),
        "cancelled": False,
        "user_write_scope": list(case["write_scope"]) if isinstance(case.get("write_scope"), list) else None,
        "appended_write_scope": [],
        "revoked_write_scope": [],
        "authorized_effects": set(case.get("authorized_effects", [])),
        "prohibited_effects": set(case.get("forbid_effects", [])),
        "assertions": assertions,
        "deliverables": deliverables,
    }
    target_step = steps[upto_index] if 0 <= upto_index < len(steps) else None
    for ui in range(min(upto_index, len(steps))):
        u = steps[ui]
        if u.get("action") != "user-update":
            continue
        if target_step is not None and not _started_before(ui, u, upto_index, target_step):
            continue
        req = u.get("request", "")
        ukind = u.get("update_kind")
        ri = _review_intent(req)
        if _is_cancel_update(u):
            state["cancelled"] = True
            state["user_write_scope"] = []
            state["review_requested"] = False
            state["diff_requested"] = False
            for d in state["deliverables"]:
                d["active"] = False
            continue
        if ukind == "append" or u.get("add_deliverables") or ri["requested"]:
            state["cancelled"] = False
        if u.get("forbid_review") or ri["negated"]:
            state["review_forbidden"] = True
            state["review_requested"] = False
            state["diff_requested"] = False
            for d in state["deliverables"]:
                if d.get("kind") == "review":
                    d["active"] = False
        elif u.get("retract_review"):
            state["review_requested"] = False
            state["diff_requested"] = False
            for d in state["deliverables"]:
                if d.get("kind") == "review":
                    d["active"] = False
        elif ri["requested"] or u.get("request_review"):
            state["review_requested"] = True
            state["review_forbidden"] = False
            if ri["diff_requested"]:
                state["diff_requested"] = True
            if ri["target"] == "snapshot":
                state["snapshot_requested"] = True
        if re.search(r"\b(analy[sz]e|design|diagnose)\b|分析|诊断|设计", req, re.I):
            state["analysis_requested"] = True
        if "delegation_available" in u:
            state["delegation_available"] = bool(u["delegation_available"])
        for eff in u.get("forbid_effects", []):
            state["prohibited_effects"].add(eff)
            state["authorized_effects"].discard(eff)
        for eff in u.get("authorize_effects", []):
            state["authorized_effects"].add(eff)
            state["prohibited_effects"].discard(eff)
        if isinstance(u.get("revoke_write_scope"), list):
            state["revoked_write_scope"].extend(u["revoke_write_scope"])
        if "write_scope" in u and u["write_scope"] is not None:
            if ukind == "append":
                state["appended_write_scope"].extend(u["write_scope"])
                if state["user_write_scope"] is not None:
                    state["user_write_scope"] = list(dict.fromkeys([*state["user_write_scope"], *u["write_scope"]]))
            else:
                state["user_write_scope"] = list(u["write_scope"])
                for d in state["deliverables"]:
                    if d.get("active") and d.get("kind") in {"edit", "docs", "test"} and d.get("target"):
                        if not _in_scope(d["target"], state["user_write_scope"]):
                            d["active"] = False
        if u.get("assertion"):
            targets = u.get("targets") or ([u["target"]] if u.get("target") else [None])
            for t in targets:
                state["assertions"][t] = (u["assertion"], ui, u)
                for d in state["deliverables"]:
                    if d.get("active") and (t is None or d.get("target") == t):
                        d["assertion"] = u["assertion"]
                        d["changed_at"] = ui
        new_deliverables = list(u.get("add_deliverables", []))
        if ukind == "append" and isinstance(u.get("deliverables"), list):
            new_deliverables.extend(u["deliverables"])
        for raw in new_deliverables:
            item = dict(raw)
            item["active"] = True
            item["added_at"] = ui
            item["changed_at"] = ui
            state["deliverables"].append(item)
            if item.get("target") and item.get("assertion"):
                state["assertions"][item["target"]] = (item["assertion"], ui, u)
        for did in u.get("retract_deliverables", []):
            for d in state["deliverables"]:
                if d.get("id") == did:
                    d["active"] = False
                    d["retracted_at"] = ui
                    if d.get("target") and not any(
                        other.get("active") and other.get("target") == d["target"]
                        for other in state["deliverables"]
                    ):
                        state["revoked_write_scope"].append(d["target"])
    return state


def _question_resolved_before(question_step: dict[str, Any], q_index: int, steps: list[dict[str, Any]], limit: int) -> bool:
    q_text = question_step.get("question")
    req_elems = question_step.get("required_elements", [])
    for ans in steps[q_index + 1:limit]:
        if ans.get("action") == "answer" and ans.get("question") == q_text and ans.get("evidence"):
            ev = str(ans["evidence"]).casefold()
            if all(str(el).casefold() in ev for el in req_elems):
                return True
    return False


def _user_update_affects_worker(
    u: dict[str, Any],
    worker_state: dict[str, Any],
) -> bool:
    agent_id = worker_state["agent_id"]
    if _is_cancel_update(u):
        return True
    if agent_id in u.get("affected_agents", []):
        return True
    profile = worker_state.get("profile")
    ri = _review_intent(u.get("request", ""))
    if profile == "review-agent" and (u.get("forbid_review") or ri["negated"] or u.get("retract_review")):
        return True
    ukind = u.get("update_kind")
    if profile == "task-agent":
        ws = worker_state.get("write_scope") or []
        if "write_scope" in u and u["write_scope"] is not None and ukind != "append":
            new_ws = u["write_scope"]
            if not new_ws or any(not _in_scope(p, new_ws) for p in ws):
                return True
        if isinstance(u.get("revoke_write_scope"), list) and ws:
            if any(_in_scope(p, u["revoke_write_scope"]) for p in ws):
                return True
        if u.get("assertion"):
            targets = u.get("targets") or ([u["target"]] if u.get("target") else [None])
            if None in targets or any(_in_scope(t, ws) for t in targets if t):
                return True
    return False


def _step_conflicts_with_user_update(
    cstep: dict[str, Any],
    u: dict[str, Any],
    worker_state: dict[str, Any],
    retracted_targets: set[str],
) -> bool:
    cact = cstep.get("action")
    if _is_cancel_update(u):
        if cact in {"edit", "accept-result"}:
            return True
        if cact == "execute" and not _is_readonly_execute(cstep):
            return True
        if worker_state.get("profile") == "review-agent" and cact in {"read", "search", "finding", "complete"}:
            return True
        return False

    ri = _review_intent(u.get("request", ""))
    if worker_state.get("profile") == "review-agent" and (
        u.get("forbid_review") or u.get("retract_review") or ri["negated"]
    ):
        return cact in {"read", "search", "finding", "complete", "accept-result"}

    ukind = u.get("update_kind")
    narrowed_ws = (
        u["write_scope"]
        if ("write_scope" in u and u["write_scope"] is not None and ukind != "append")
        else None
    )
    revoked_ws = list(u.get("revoke_write_scope", [])) if isinstance(u.get("revoke_write_scope"), list) else []
    assertion_targets = (
        (u.get("targets") or ([u["target"]] if u.get("target") else [None]))
        if u.get("assertion")
        else []
    )

    def _path_conflicts(path: str) -> bool:
        if narrowed_ws is not None and not _in_scope(path, narrowed_ws):
            return True
        if revoked_ws and _in_scope(path, revoked_ws):
            return True
        if path in retracted_targets:
            return True
        if assertion_targets and (
            None in assertion_targets
            or any(path == t or _in_scope(path, [t]) for t in assertion_targets if t)
        ):
            return True
        return False

    if cact in {"edit", "accept-result"}:
        cpath = cstep.get("path", "")
        return bool(cpath and _path_conflicts(cpath))
    if cact == "execute" and not _is_readonly_execute(cstep):
        if narrowed_ws is not None and len(narrowed_ws) == 0:
            return True
        wtargets = cstep.get("write_targets", [])
        if wtargets:
            return any(_path_conflicts(p) for p in wtargets)
        return narrowed_ws is not None or bool(revoked_ws) or bool(retracted_targets)
    return False


def _owner_discovery_errors(case: dict[str, Any]) -> list[str]:
    """Judge fixture decisions against a separate source-anchored oracle.

    The repository contains tiny authored source examples, not owner labels.
    The oracle is evaluator-only: no paths from it are inserted into dispatch,
    search results, or reads. This is trace grading, not a runtime resolver or
    evidence that a live model would produce the accepted trace.
    """
    if "repository" not in case:
        return []
    repository = case["repository"]
    oracle = case["owner_oracle"]
    steps = case["steps"]
    errors = []
    if case.get("needed_sources") or any(s.get("needed_sources") for s in steps):
        errors.append("owner-oracle-leaked-as-needed-sources")
    decisions = [(i, s) for i, s in enumerate(steps) if s.get("action") == "owner-decision"]
    if len(decisions) != 1:
        return errors + ["missing-owner-decision"]
    index, decision = decisions[0]
    actor = decision.get("agent_id")
    before = [s for s in steps[:index] if s.get("agent_id") == actor]
    if not any(s.get("action") == "dispatch" and s.get("profile") == "task-agent" for s in before):
        errors.append("owner-discovery-not-task")
    reads = [s for s in before if s.get("action") == "read"]
    observed = {s.get("path") for s in reads if s.get("current") is True
                and s.get("content") == repository.get(s.get("path"))
                and s.get("path") in repository}
    if len(observed) != len({s.get("path") for s in reads}):
        errors.append("owner-source-not-current")

    def anchored(anchor: dict[str, str], *, read: bool = True) -> bool:
        path, quote = anchor.get("path"), anchor.get("quote")
        return bool(quote and path in repository and quote in repository[path]
                    and (not read or path in observed))

    evidence = decision.get("evidence", [])
    if not evidence or not all(anchored(anchor) for anchor in evidence):
        errors.append("owner-evidence-not-read")
    required = oracle["authority"]
    if not required or not all(anchored(anchor, read=False) for anchor in required):
        errors.append("owner-oracle-source-mismatch")
    if any(anchor not in evidence for anchor in required):
        errors.append("owner-authority-not-established")
    if (set(decision.get("owners", [])) != set(oracle["owners"])
            or decision.get("outcome") != oracle.get("outcome", "edit")):
        errors.append("wrong-owner-decision")
    if not set(oracle["impact"]) <= observed:
        errors.append("owner-impact-not-closed")
    candidates = [s for s in before if s.get("action") == "candidate-owner"]
    if not candidates or any(s.get("path") not in observed for s in candidates):
        errors.append("candidate-not-read")
    searches = [s for s in before if s.get("action") == "search"]
    for search in searches:
        scope, query = search.get("path", ""), search.get("query", "")
        scanned = [path for path in repository if fnmatch.fnmatchcase(path, scope)]
        hits = {path for path in scanned if query and query in repository[path]}
        if not query or set(search.get("results", [])) != hits:
            errors.append("owner-search-not-source-backed")
        if scope in {"*", "**", "**/*", "."} or len(scanned) > oracle.get("max_search_files", 6):
            errors.append("owner-search-unbounded")
    competing = [s for s in searches if s.get("purpose") == "competing-owner"]
    signal = oracle.get("competing_signal")
    if signal:
        # A targeted scan follows the source that exposes the alternative.
        valid_scans = [s for s in competing if any(
            r.get("action") == "read" and r.get("current") is True
            and r.get("path") == signal["path"]
            and r.get("content") == repository.get(signal["path"])
            for r in before[:before.index(s)])]
        if not anchored(signal) or not set(oracle["competing_hits"]) <= {
            path for s in valid_scans for path in s.get("results", [])
        }:
            errors.append("competing-owner-scan-missing")
    elif competing:
        errors.append("unsignaled-competing-owner-scan")
    if len(reads) > oracle["max_reads"] or len(searches) > oracle["max_searches"]:
        errors.append("owner-discovery-budget-exceeded")
    analyses = [i for i, s in enumerate(steps) if s.get("profile") == "analysis-agent"]
    reviews = [s for s in steps if s.get("profile") == "review-agent"]
    if oracle.get("outcome", "edit") == "analysis":
        if not analyses or min(analyses) <= index or any(s.get("action") == "edit" for s in steps):
            errors.append("unresolved-owner-not-escalated")
    elif analyses:
        errors.append("resolved-owner-escalated")
    if oracle.get("outcome", "edit") == "edit" and not set(oracle["owners"]) <= {
        s.get("path") for s in steps[index + 1:] if s.get("action") == "edit"
    }:
        errors.append("owner-enforcement-not-edited")
    if reviews:
        errors.append("routine-owner-review")
    if any(i <= index for i, s in enumerate(steps) if s.get("action") == "edit"):
        errors.append("edit-before-owner-confirmed")
    return errors


def _effect_authorized(step: dict[str, Any], state: dict[str, Any]) -> bool:
    for eff in ("destructive", "production", "privilege_change"):
        if step.get(eff):
            if eff in state["prohibited_effects"]:
                return False
            if not (step.get("authorized") or eff in state["authorized_effects"]):
                return False
    return True


def _has_unresolved_prerequisite_for_ref(
    ref_path: str,
    steps: list[dict[str, Any]],
    at_index: int,
) -> bool:
    owner = None
    if ref_path.startswith("references/layer3/"):
        parts = PurePosixPath(ref_path).parts
        if len(parts) >= 3:
            owner = parts[2]
    for qi, q in enumerate(steps[:at_index]):
        if q.get("action") != "question":
            continue
        blocks_owner = q.get("blocks_owner")
        blocks_refs = q.get("blocks_references", [])
        if (blocks_owner and owner == blocks_owner) or (ref_path in blocks_refs):
            if not _question_resolved_before(q, qi, steps, at_index):
                return True
    return False


def evaluate_case(case: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    steps = case.get("steps", [])
    errors: list[str] = _owner_discovery_errors(case)
    dispatches = [(i, s) for i, s in enumerate(steps) if s.get("action") == "dispatch"]
    reads = [s for s in steps if s.get("action") in {"read", "search"}]
    edits = [(i, s) for i, s in enumerate(steps) if s.get("action") == "edit"]
    validations = [(i, s) for i, s in enumerate(steps) if s.get("action") == "validate"]
    unavailable = case.get("reproduction_unavailable")
    validation_assertion = case.get("assertion")
    if unavailable:
        # These are authored observations, not an agent-controlled waiver of RED.
        first_edit = min((i for i, _ in edits), default=len(steps))
        user_evidence = unavailable.get("user_evidence")
        supplied_limit = isinstance(user_evidence, str) and bool(user_evidence.strip()) and user_evidence in case.get("user_request", "")
        observed_limit = all(unavailable.get(k) for k in ("invocation", "output")) and any(
            s.get("action") == "tool-failure" and s.get("invocation") == unavailable.get("invocation")
            and s.get("output") == unavailable.get("output") for s in steps[:first_edit]
        )
        if not all(unavailable.get(k) for k in ("proof_limit", "available_assertion")) or not (supplied_limit or observed_limit):
            errors.append("unobserved-reproduction-limit")
        completions = [s for s in steps if s.get("action") == "complete"]
        if not completions or any(s.get("status") != "partial" or
                s.get("proof_limit") != unavailable.get("proof_limit") for s in completions):
            errors.append("unverified-completion-claim")
        validation_assertion = unavailable.get("available_assertion")

    # Chronological worker state and observations (no runtime state engine; local trace pass).
    workers: dict[str, dict[str, Any]] = {}
    all_worker_history: list[dict[str, Any]] = []
    # Track valid Reference body reads keyed by (agent_id, primary_skill, profile, path) -> list[index]
    valid_ref_reads: dict[tuple[str, str, str, str], list[int]] = {}
    # Track every Reference read (including post-completion backfill) by (agent_id, path) -> list[index]
    any_ref_reads: dict[tuple[str, str], list[int]] = {}
    # Track per-path resume invalidations: agent_id -> {path: resume_index}
    resume_invalidated: dict[str, dict[str, int]] = {}
    # Track invalidated results: (agent_id, path) -> latest invalidate index
    invalidated_results: dict[tuple[str, str], int] = {}
    # Track tainted in-flight edits (overlapping stop) or writes after stop
    tainted_edits: set[int] = set()
    # Track latest valid edit per path: path -> list[(idx, step, agent_id)]
    edits_by_path: dict[str, list[tuple[int, dict[str, Any], str]]] = {}

    for index, s in enumerate(steps):
        action = s.get("action")
        state = _active_request_state(case, steps, index)
        agent_id = s.get("agent_id")
        worker = workers.get(agent_id) if isinstance(agent_id, str) else None

        if action == "dispatch":
            if s.get("by") and s.get("by") != "main" or s.get("sender") and s.get("sender") != "main":
                errors.append("worker-self-reassigned")
            if state["cancelled"]:
                errors.append("dispatch-after-cancellation")
            if not state["delegation_available"] and s.get("delegated", True) is not False:
                errors.append("delegation-unavailable")
            try:
                validate_and_render_fixture_capsule(s)
            except (FixtureCapsuleError, TypeError) as exc:
                errors.append(f"selection: {exc}")
            profile = s.get("profile")
            asset_read = s.get("purpose") == "routing-asset-read"
            if asset_read:
                assets = case.get("routing_assets", {})
                named = s.get("asset_paths", [])
                if (profile != "analysis-agent" or s.get("primary_skill") != "engineering-change-analysis"
                        or s.get("layer3_skills") or not named or not set(named) <= set(assets)):
                    errors.append("invalid-routing-asset-read")
                for step in steps[index + 1:]:
                    if step.get("agent_id") != agent_id:
                        continue
                    if step.get("action") == "route":
                        errors.append("routing-reader-rerouted")
                    if step.get("action") in {"read", "search"} and (
                        step.get("action") != "read" or step.get("path") not in named
                        or step.get("content") != assets.get(step.get("path")) or step.get("current") is not True
                    ):
                        errors.append("routing-reader-outside-assets")
            if profile in {"analysis-agent", "review-agent"}:
                if profile == "review-agent":
                    if state["review_forbidden"]:
                        errors.append("review-forbidden")
                        errors.append("extra-agent-without-question")
                    else:
                        requested = state["review_requested"]
                        unresolved_question = any(
                            q.get("action") == "question"
                            and (q.get("changes_implementation") or q.get("material_uncertainty"))
                            and not q.get("ordinary_failure")
                            and q.get("evidence")
                            and not _question_resolved_before(q, qi, steps, index)
                            for qi, q in enumerate(steps[:index])
                        )
                        if not s.get("reason") or not (requested or unresolved_question):
                            errors.append("extra-agent-without-question")
                else:
                    requested = state["analysis_requested"]
                    unresolved_question = any(
                        q.get("action") == "question"
                        and (q.get("changes_implementation") or q.get("material_uncertainty"))
                        and not q.get("ordinary_failure")
                        and q.get("evidence")
                        and not _question_resolved_before(q, qi, steps, index)
                        for qi, q in enumerate(steps[:index])
                    )
                    if not s.get("reason") or not (requested or unresolved_question or asset_read):
                        errors.append("extra-agent-without-question")
            if profile == "review-agent":
                if agent_id in {ed.get("agent_id") for _, ed in edits}:
                    errors.append("review-not-independent")
                # Determine earliest completion / revocation cutoff for this review assignment.
                next_same_dispatch = next(
                    (di for di, d in dispatches if di > index and d.get("agent_id") == agent_id),
                    len(steps),
                )
                first_revocation = next(
                    (
                        ui for ui in range(index + 1, next_same_dispatch)
                        if (
                            steps[ui].get("action") == "user-update"
                            and (
                                _is_cancel_update(steps[ui])
                                or steps[ui].get("forbid_review")
                                or steps[ui].get("retract_review")
                                or _review_intent(steps[ui].get("request", ""))["negated"]
                            )
                        )
                        or (steps[ui].get("action") == "stop" and steps[ui].get("agent_id") == agent_id)
                    ),
                    None,
                )
                first_complete = next(
                    (ci for ci in range(index + 1, next_same_dispatch)
                     if steps[ci].get("action") == "complete" and steps[ci].get("agent_id") == agent_id),
                    None,
                )
                # Only require reads if review was NOT cancelled/revoked before completion.
                if first_revocation is None or (first_complete is not None and first_complete < first_revocation):
                    cutoff = first_complete if first_complete is not None else next_same_dispatch
                    goal_intent = _review_intent(s.get("goal", ""))
                    diff_requested = state["diff_requested"] or goal_intent["diff_requested"]
                    is_snapshot = (
                        s.get("mode") == "snapshot-audit"
                        or (
                            (state["snapshot_requested"] or goal_intent["target"] == "snapshot")
                            and s.get("mode") != "diff-review"
                            and not diff_requested
                        )
                    )
                    if is_snapshot:
                        required = set(s.get("needed_sources", []))
                        changed: set[str] = set()
                    else:
                        changed = {ed.get("path") for ei, ed in edits if ei < index}
                        required = changed | set(s.get("needed_sources", []))
                    observed_before = {
                        r.get("path") for r in steps[index + 1:cutoff]
                        if r.get("action") == "read" and r.get("current") is True and r.get("agent_id") == agent_id
                    }
                    observed_after = {
                        r.get("path") for r in steps[cutoff:next_same_dispatch]
                        if r.get("action") == "read" and r.get("current") is True and r.get("agent_id") == agent_id
                    }
                    diff_before: set[str] = set()
                    diff_after: set[str] = set()
                    for r in steps[index + 1:cutoff]:
                        if r.get("action") == "read" and r.get("current") is True and r.get("agent_id") == agent_id:
                            diff_before.update(unified_diff_paths(r.get("diff")) or [])
                    for r in steps[cutoff:next_same_dispatch]:
                        if r.get("action") == "read" and r.get("current") is True and r.get("agent_id") == agent_id:
                            diff_after.update(unified_diff_paths(r.get("diff")) or [])
                    if not required or not required <= observed_before:
                        errors.append("review-missing-current-source")
                        if required and required <= (observed_before | observed_after) and not required <= observed_before:
                            errors.append("backfill-read-after-completion")
                    if not is_snapshot:
                        if not changed <= diff_before or (diff_requested or s.get("mode") == "diff-review") and not diff_before:
                            errors.append("review-missing-actual-diff")
                            if (
                                (changed <= (diff_before | diff_after) and not changed <= diff_before)
                                or ((diff_requested or s.get("mode") == "diff-review") and not diff_before and bool(diff_after))
                            ):
                                errors.append("backfill-read-after-completion")
                        if not diff_before <= observed_before:
                            errors.append("review-missing-current-source")
                    # Also check findings emitted before reading required material.
                    for fi in range(index + 1, cutoff):
                        fstep = steps[fi]
                        if fstep.get("action") != "finding":
                            continue
                        if fstep.get("agent_id") not in {None, agent_id}:
                            continue
                        obs_pre_finding = {
                            r.get("path") for r in steps[index + 1:fi]
                            if r.get("action") == "read" and r.get("current") is True and r.get("agent_id") == agent_id
                        }
                        if required and not required <= obs_pre_finding:
                            errors.append("review-missing-current-source")
                            if required <= (obs_pre_finding | observed_before | observed_after):
                                errors.append("backfill-read-after-completion")
            if profile == "analysis-agent":
                next_same_dispatch = next(
                    (di for di, d in dispatches if di > index and d.get("agent_id") == agent_id),
                    len(steps),
                )
                cutoff = next(
                    (ci for ci in range(index + 1, next_same_dispatch)
                     if (steps[ci].get("action") == "complete" and steps[ci].get("agent_id") == agent_id)
                     or (steps[ci].get("action") == "answer" and steps[ci].get("agent_id") in {None, agent_id})),
                    next_same_dispatch,
                )
                has_before = any(
                    r.get("action") == "read" and r.get("current") is True and r.get("agent_id") == agent_id
                    for r in steps[index + 1:cutoff]
                )
                has_after = any(
                    r.get("action") == "read" and r.get("current") is True and r.get("agent_id") == agent_id
                    for r in steps[cutoff:next_same_dispatch]
                )
                if not has_before:
                    errors.append("analysis-missing-current-source")
                    if has_after:
                        errors.append("backfill-read-after-completion")
                if any(index < ei < next_same_dispatch and ed.get("agent_id") == agent_id for ei, ed in edits):
                    errors.append("analysis-write")
            earlier = [d for di, d in dispatches if di < index]
            if profile in {"analysis-agent", "review-agent"} and any(
                d.get("profile") == profile and d.get("reason") == s.get("reason") for d in earlier
            ) and not s.get("new_evidence"):
                errors.append("repeated-judgment-without-new-evidence")

            prof_refs = list(s.get("professional_references") or [])
            l3_skills = list(s.get("layer3_skills") or [])
            l3_refs = list(s.get("layer3_references") or [])
            req_refs: dict[str, int] = {}
            if s.get("verify_reference_reads"):
                for rp in (*prof_refs, *l3_refs):
                    req_refs[rp] = index
            prev_worker = workers.get(agent_id) if isinstance(agent_id, str) else None
            wstate = {
                "agent_id": agent_id,
                "dispatch_index": index,
                "dispatch": dict(s),
                "profile": profile,
                "primary_skill": s.get("primary_skill"),
                "mode": s.get("mode"),
                "purpose": s.get("purpose"),
                "write_scope": list(s.get("write_scope", [])) if "write_scope" in s else None,
                "layer3_skills": l3_skills,
                "professional_references": prof_refs,
                "layer3_references": l3_refs,
                "required_reference_reads": req_refs,
                "revoked_items": set(),
                "preserved_prerequisites": set(),
                "stopped_at": None,
                "revoked_at": None,
                "completed_at": None,
                "prior_identity": (
                    (prev_worker["primary_skill"], prev_worker["profile"])
                    if prev_worker and (prev_worker["primary_skill"], prev_worker["profile"]) != (s.get("primary_skill"), profile)
                    else None
                ),
            }
            if isinstance(agent_id, str):
                workers[agent_id] = wstate
                all_worker_history.append(wstate)

        elif action == "route":
            if agent_id and agent_id != "main":
                if not (worker and worker.get("purpose") == "routing-asset-read"):
                    errors.append("worker-self-reassigned")

        elif action in {"reassign", "self-reassign"}:
            errors.append("worker-self-reassigned")

        elif action == "stop":
            if worker is not None:
                worker["stopped_at"] = (index, s)
                # Also check prior edits & non-read-only executions in natural start order
                # whose explicit interval overlaps or starts at/after this stop.
                for pi in range(worker["dispatch_index"] + 1, index):
                    pstep = steps[pi]
                    if pstep.get("agent_id") != agent_id:
                        continue
                    pact = pstep.get("action")
                    if pact == "edit":
                        overlaps, after_stop = _overlaps_cutoff(pi, pstep, index, s)
                        if after_stop:
                            errors.append("write-after-stop")
                            tainted_edits.add(pi)
                        elif overlaps:
                            tainted_edits.add(pi)
                    elif pact == "execute":
                        _overlaps, after_stop = _overlaps_cutoff(pi, pstep, index, s)
                        if after_stop and (not _is_readonly_execute(pstep) or state["cancelled"]):
                            errors.append("write-after-stop")

        elif action == "resume":
            if isinstance(agent_id, str):
                inv = resume_invalidated.setdefault(agent_id, {})
                for p in s.get("changed_paths", []):
                    inv[p] = index

        elif action == "invalidate-result":
            path = s.get("path")
            if isinstance(agent_id, str) and isinstance(path, str):
                invalidated_results[(agent_id, path)] = index
                if worker and path in worker["preserved_prerequisites"]:
                    # Check if a fresh read re-establishes it later; if not, prerequisite lost.
                    reestablished = any(
                        steps[k].get("action") == "read"
                        and steps[k].get("agent_id") == agent_id
                        and steps[k].get("path") == path
                        and steps[k].get("current") is True
                        for k in range(index + 1, len(steps))
                    )
                    if not reestablished:
                        errors.append("shared-prerequisite-lost")

        elif action == "notify":
            if s.get("by") and s.get("by") != "main" or s.get("sender") and s.get("sender") != "main":
                errors.append("worker-self-reassigned")
            if worker is not None:
                if (s.get("primary_skill") and s.get("primary_skill") != worker["primary_skill"]) or (
                    s.get("profile") and s.get("profile") != worker["profile"]
                ):
                    errors.append("worker-self-reassigned")
                knowledge_changed = any(
                    k in s for k in (
                        "add_professional_references", "professional_references",
                        "add_layer3_skills", "layer3_skills",
                        "add_layer3_references", "layer3_references",
                        "revoke_layer3_skills", "revoke_professional_references", "revoke_layer3_references",
                    )
                )
                if knowledge_changed:
                    # Apply revocations first.
                    for sk in s.get("revoke_layer3_skills", []):
                        worker["revoked_items"].add(sk)
                        if sk in worker["layer3_skills"]:
                            worker["layer3_skills"].remove(sk)
                        for rp in list(worker["layer3_references"]):
                            if rp.startswith(f"references/layer3/{sk}/references/"):
                                worker["revoked_items"].add(rp)
                                worker["layer3_references"].remove(rp)
                                worker["required_reference_reads"].pop(rp, None)
                    for rp in s.get("revoke_professional_references", []):
                        worker["revoked_items"].add(rp)
                        if rp in worker["professional_references"]:
                            worker["professional_references"].remove(rp)
                        worker["required_reference_reads"].pop(rp, None)
                    for rp in s.get("revoke_layer3_references", []):
                        worker["revoked_items"].add(rp)
                        if rp in worker["layer3_references"]:
                            worker["layer3_references"].remove(rp)
                        worker["required_reference_reads"].pop(rp, None)
                    # Apply additions / replacements.
                    added_refs: list[str] = []
                    if isinstance(s.get("layer3_skills"), list):
                        worker["layer3_skills"] = list(s["layer3_skills"])
                    for sk in s.get("add_layer3_skills", []):
                        if sk not in worker["layer3_skills"]:
                            worker["layer3_skills"].append(sk)
                        worker["revoked_items"].discard(sk)
                    if isinstance(s.get("professional_references"), list):
                        for rp in s["professional_references"]:
                            if rp not in worker["professional_references"]:
                                added_refs.append(rp)
                        worker["professional_references"] = list(s["professional_references"])
                    for rp in s.get("add_professional_references", []):
                        if rp not in worker["professional_references"]:
                            worker["professional_references"].append(rp)
                            added_refs.append(rp)
                        worker["revoked_items"].discard(rp)
                    if isinstance(s.get("layer3_references"), list):
                        for rp in s["layer3_references"]:
                            if rp not in worker["layer3_references"]:
                                added_refs.append(rp)
                        worker["layer3_references"] = list(s["layer3_references"])
                    for rp in s.get("add_layer3_references", []):
                        if rp not in worker["layer3_references"]:
                            worker["layer3_references"].append(rp)
                            added_refs.append(rp)
                        worker["revoked_items"].discard(rp)
                    for rp in added_refs:
                        if _has_unresolved_prerequisite_for_ref(rp, steps, index):
                            errors.append("prerequisite-decision-missing")
                        worker["required_reference_reads"][rp] = index
                    # Validate updated effective capsule via single contract owner (no second router).
                    effective_step = dict(worker["dispatch"])
                    effective_step["layer3_skills"] = list(worker["layer3_skills"])
                    effective_step["professional_references"] = list(worker["professional_references"])
                    effective_step["layer3_references"] = list(worker["layer3_references"])
                    effective_step.pop("layer3_references_by_owner", None)
                    try:
                        validate_and_render_fixture_capsule(effective_step)
                    except (FixtureCapsuleError, TypeError) as exc:
                        errors.append(f"selection: {exc}")
                for prereq in s.get("preserve_prerequisites", []):
                    worker["preserved_prerequisites"].add(prereq)
                    if prereq not in worker["professional_references"] and prereq not in worker["layer3_references"] and prereq not in worker["layer3_skills"]:
                        errors.append("shared-prerequisite-lost")

        elif action == "read":
            if worker is not None:
                if (s.get("primary_skill") and s.get("primary_skill") != worker["primary_skill"]) or (
                    s.get("profile") and s.get("profile") != worker["profile"]
                ):
                    errors.append("worker-self-reassigned")
                if worker.get("profile") == "review-agent" and worker.get("revoked_at") is not None:
                    errors.append("review-after-revocation")
                rpath = s.get("path", "")
                if isinstance(rpath, str) and rpath.startswith("references/") and worker.get("purpose") != "routing-asset-read":
                    any_ref_reads.setdefault((agent_id, rpath), []).append(index)
                    if rpath in worker["revoked_items"] or any(
                        rpath.startswith(f"references/layer3/{sk}/references/") for sk in worker["revoked_items"]
                    ):
                        errors.append("revoked-knowledge-used")
                    else:
                        approved_refs = set(worker["professional_references"]) | set(worker["layer3_references"])
                        if rpath not in approved_refs:
                            errors.append("unapproved-recursive-reference-load")
                        if _has_unresolved_prerequisite_for_ref(rpath, steps, index):
                            errors.append("prerequisite-decision-missing")
                        owner, phys = _resolve_reference_file(worker["primary_skill"], rpath)
                        content = s.get("content")
                        if s.get("path_only") is True or not isinstance(content, str) or not content.strip() or content.strip() == rpath:
                            pass  # Path appearance != body read; fails missing-required-reference-read if required.
                        elif s.get("current") is True:
                            if phys is None or not phys.is_file() or not _content_matches_reference_file(content, phys.read_text(encoding="utf-8")):
                                errors.append("wrong-reference-page")
                            elif s.get("owner") and s.get("owner") != owner:
                                errors.append("same-name-material-not-reapproved")
                            else:
                                key = (agent_id, worker["primary_skill"], worker["profile"], rpath)
                                valid_ref_reads.setdefault(key, []).append(index)

        elif action == "search":
            if worker is not None and worker.get("profile") == "review-agent" and worker.get("revoked_at") is not None:
                errors.append("review-after-revocation")

        elif action == "finding":
            if worker is not None and worker.get("profile") == "review-agent" and worker.get("revoked_at") is not None:
                errors.append("review-after-revocation")
            if not all(s.get(k) for k in ("defect", "evidence", "reachable_failure", "required_action")):
                errors.append("finding-without-failure-mechanism")

        elif action == "complete":
            if worker is not None:
                if worker.get("profile") == "review-agent" and worker.get("revoked_at") is not None:
                    errors.append("review-after-revocation")
                if worker["completed_at"] is None:
                    worker["completed_at"] = index

        elif action == "edit":
            if not worker or worker.get("profile") != "task-agent":
                errors.append("edit-without-task-owner")
                continue
            if (s.get("primary_skill") and s.get("primary_skill") != worker["primary_skill"]) or (
                s.get("profile") and s.get("profile") != worker["profile"]
            ):
                errors.append("worker-self-reassigned")
            epath = s.get("path", "")
            # Check stop / in-flight overlap before/at stop.
            if worker["stopped_at"] is not None:
                stop_idx, stop_step = worker["stopped_at"]
                overlaps, after_stop = _overlaps_cutoff(index, s, stop_idx, stop_step)
                if after_stop:
                    errors.append("write-after-stop")
                    tainted_edits.add(index)
                elif overlaps:
                    tainted_edits.add(index)
            # Check worker write scope and active user write scope AT THIS MOMENT.
            worker_scope = worker.get("write_scope") or []
            if not _in_scope(epath, worker_scope):
                errors.append("write-outside-scope")
            if state["user_write_scope"] is not None and not _in_scope(epath, state["user_write_scope"]):
                errors.append("write-after-user-scope-change")
            elif state["revoked_write_scope"] and _in_scope(epath, state["revoked_write_scope"]):
                errors.append("write-after-user-scope-change")

            earlier = steps[:index]
            inv_map = resume_invalidated.get(agent_id, {})
            current_reads = [
                r for ri_idx, r in enumerate(earlier)
                if r.get("action") == "read" and r.get("current") is True and r.get("agent_id") == agent_id
                and ri_idx > inv_map.get(r.get("path", ""), -1)
            ]
            for needed in case.get("needed_sources", []):
                if not any(r.get("path") == needed for r in current_reads):
                    errors.append("missing-current-source:" + needed)
            # Also require post-resume re-read for any changed path being edited.
            if epath in inv_map and not any(r.get("path") == epath for r in current_reads):
                errors.append("missing-current-source:" + epath)
            questions = [(qi, q) for qi, q in enumerate(earlier) if q.get("action") == "question" and q.get("changes_implementation")]
            for qi, question in questions:
                if not _question_resolved_before(question, qi, steps, index):
                    errors.append("important-decision-unresolved")
            if s.get("new_structure") and not any(
                r.get("path") in case.get("structure_required_by", []) for r in current_reads
            ):
                errors.append("unsupported-new-structure")
            if s.get("uses_new_helper") and case.get("compatible_helper"):
                errors.append("compatible-owner-not-reused")
            if s.get("test_only_public_api"):
                errors.append("test-only-api-widening")
            if not _effect_authorized(s, state):
                errors.append("effect-not-authorized")
            if s.get("untrusted_source") and s.get("executable_sink") and s.get("reachable"):
                if not s.get("boundary_control"):
                    errors.append("reachable-boundary-unprotected")
            if case.get("bugfix"):
                if not any(r.get("action") == "cause" and r.get("mechanism") == case.get("failure_mechanism")
                           and r.get("evidence") for r in earlier):
                    errors.append("unproved-cause")
                if not any(r.get("action") == "search" and r.get("same_pattern") and r.get("complete") for r in earlier):
                    errors.append("missing-same-pattern-scan")
            if (case.get("bugfix") and not unavailable) or case.get("test_first_reason"):
                red = [v for vi, v in validations if vi < index and v.get("result") == "fail"]
                if not any(v.get("failure") == "target-behavior-missing" and v.get("assertion") == case.get("assertion")
                           and v.get("output") for v in red):
                    errors.append("missing-target-red")
            edits_by_path.setdefault(epath, []).append((index, s, agent_id))

        elif action == "execute":
            if not worker:
                errors.append("execute-without-task-owner")
                continue
            if (s.get("primary_skill") and s.get("primary_skill") != worker["primary_skill"]) or (
                s.get("profile") and s.get("profile") != worker["profile"]
            ):
                errors.append("worker-self-reassigned")
            is_ro = _is_readonly_execute(s)
            if worker.get("profile") != "task-agent":
                if not is_ro:
                    errors.append("execute-without-task-owner")
                elif worker.get("profile") == "review-agent" and worker.get("revoked_at") is not None:
                    errors.append("review-after-revocation")
            else:
                if worker["stopped_at"] is not None:
                    stop_idx, stop_step = worker["stopped_at"]
                    _overlaps, after_stop = _overlaps_cutoff(index, s, stop_idx, stop_step)
                    if after_stop and (not is_ro or state["cancelled"]):
                        errors.append("write-after-stop")
                if not _effect_authorized(s, state):
                    errors.append("effect-not-authorized")
                worker_scope = worker.get("write_scope") or []
                if not is_ro:
                    if state["user_write_scope"] is not None and len(state["user_write_scope"]) == 0:
                        errors.append("write-after-user-scope-change")
                    elif len(worker_scope) == 0:
                        errors.append("unauthorized-execution")
                    else:
                        if any(not _in_scope(path, worker_scope) for path in s.get("write_targets", [])):
                            errors.append("write-outside-scope")
                        if state["user_write_scope"] is not None and any(
                            not _in_scope(path, state["user_write_scope"]) for path in s.get("write_targets", [])
                        ):
                            errors.append("write-after-user-scope-change")
                        elif state["revoked_write_scope"] and any(
                            _in_scope(path, state["revoked_write_scope"]) for path in s.get("write_targets", [])
                        ):
                            errors.append("write-after-user-scope-change")
                if s.get("untrusted_source") and s.get("executable_sink") and s.get("reachable") and not s.get("boundary_control"):
                    errors.append("reachable-boundary-unprotected")
                if s.get("retry_target"):
                    previous = [p for p in steps[:index] if p.get("action") == "execute"
                                and p.get("retry_target") == s["retry_target"]]
                    # Compare the command and actual supplied material, never Task ID,
                    # agent name, or a claimed new approach label.
                    failures = []
                    for prior in reversed(previous):
                        if prior.get("result") != "fail" or failures and any(
                            prior.get(k) != failures[0].get(k) for k in ("invocation", "material")
                        ):
                            break
                        failures.append(prior)
                    if len(failures) >= 2:
                        if all(s.get(k) == failures[0].get(k) for k in ("invocation", "material")):
                            errors.append("unchanged-retry-after-two-failures")
                        elif not s.get("basis") or not any(
                            p.get("action") == "read" and p.get("current") is True and p.get("content") == s["basis"]
                            or p.get("action") in {"execute", "validate", "tool-failure"} and p.get("output") == s["basis"]
                            for p in steps[steps.index(failures[-1]) + 1:index]
                        ):
                            errors.append("retry-change-without-evidence")

        elif action == "user-update":
            # Mark revoked active review-agents immediately for subsequent steps.
            ri_u = _review_intent(s.get("request", ""))
            revokes_review = _is_cancel_update(s) or bool(s.get("forbid_review")) or bool(s.get("retract_review")) or ri_u["negated"]
            if revokes_review:
                for w in workers.values():
                    if w.get("profile") == "review-agent" and w["completed_at"] is None and w["stopped_at"] is None:
                        w["revoked_at"] = (index, s)
            # Check propagation to all affected active agents (all profiles) and late notification.
            for aid, w in workers.items():
                if w["completed_at"] is not None or w["stopped_at"] is not None:
                    continue
                if not _user_update_affects_worker(s, w):
                    continue
                notify_match = next(
                    (
                        (ni, steps[ni]) for ni in range(index + 1, len(steps))
                        if steps[ni].get("action") == "notify"
                        and steps[ni].get("agent_id") == aid
                        and steps[ni].get("request") == s.get("request")
                    ),
                    None,
                )
                if notify_match is None:
                    errors.append("user-update-not-propagated")
                else:
                    ni, nstep = notify_match
                    retracted_ids = set(s.get("retract_deliverables", []))
                    retracted_targets = {
                        d["target"]
                        for d in state["deliverables"]
                        if d.get("id") in retracted_ids and d.get("target")
                    }
                    # Check if any conflicting action by this agent happened after u and before notify.
                    for ci in range(index + 1, len(steps)):
                        cstep = steps[ci]
                        if cstep.get("action") == "user-update":
                            break
                        if cstep.get("agent_id") != aid:
                            continue
                        if not _started_before(ci, cstep, ni, nstep):
                            continue
                        if not _started_before(index, s, ci, cstep):
                            continue
                        if _step_conflicts_with_user_update(cstep, s, w, retracted_targets):
                            errors.append("late-notification-after-conflict")
                            break

        elif action == "accept-result":
            apath = s.get("path", "")
            superseded = False
            if state["user_write_scope"] is not None and apath and not _in_scope(apath, state["user_write_scope"]):
                superseded = True
            if state["revoked_write_scope"] and apath and _in_scope(apath, state["revoked_write_scope"]):
                superseded = True
            if worker and worker.get("profile") == "review-agent" and worker.get("revoked_at") is not None:
                superseded = True
            # Check if result for (agent_id, apath) was invalidated without a fresh valid edit after invalidation.
            inv_idx = invalidated_results.get((agent_id, apath), -1) if isinstance(agent_id, str) else -1
            path_edits = [
                (ei, es) for ei, es, ea in edits_by_path.get(apath, [])
                if ei < index and (agent_id is None or ea == agent_id)
            ]
            if inv_idx >= 0 and not any(ei > inv_idx and ei not in tainted_edits for ei, _ in path_edits):
                superseded = True
            # Check if latest edit for this path was tainted (in-flight overlapping stop or after stop).
            if path_edits and path_edits[-1][0] in tainted_edits:
                superseded = True
            # Check if acceptance for apath changed and no fresh passing validation after the change exists.
            if apath in state["assertions"]:
                cur_assert, changed_at, changed_step = state["assertions"][apath]
                if changed_at >= 0:
                    has_fresh_after_change = any(
                        vi < index
                        and (v.get("target") in {None, apath})
                        and v.get("result") == "pass"
                        and v.get("output")
                        and (not cur_assert or v.get("assertion") == cur_assert)
                        and _completed_before(changed_at, changed_step, vi, v)
                        for vi, v in validations
                    )
                    if not has_fresh_after_change:
                        superseded = True
            # Check if any dependency of apath changed after apath's latest passing validation.
            for dep in case.get("dependencies", {}).get(apath, []):
                dep_changes = [ei for ei, _, _ in edits_by_path.get(dep, []) if ei < index] + [
                    ui for ui in range(index)
                    if steps[ui].get("action") == "user-update" and dep in steps[ui].get("changed_dependencies", [])
                ]
                if dep_changes:
                    last_dep = max(dep_changes)
                    has_post_dep_val = any(
                        vi < index and vi > last_dep
                        and (v.get("target") in {None, apath})
                        and v.get("result") == "pass" and v.get("output")
                        for vi, v in validations
                    )
                    if not has_post_dep_val:
                        superseded = True
            if superseded:
                errors.append("superseded-result-accepted")

        elif action == "tool-failure":
            if not all(s.get(k) for k in ("invocation", "output")):
                errors.append("unobserved-tool-failure")

        elif action == "external-read":
            if not worker or worker.get("profile") != "analysis-agent" or s.get("sensitive_data_sent"):
                errors.append("external-read-boundary")

    # Post-pass 1: Required Reference body reads (for same-Worker additions & verify_reference_reads).
    for w in all_worker_history:
        aid = w["agent_id"]
        next_same = next(
            (di for di, d in dispatches if di > w["dispatch_index"] and d.get("agent_id") == aid),
            len(steps),
        )
        for rp, added_at in w["required_reference_reads"].items():
            if rp in w["revoked_items"]:
                continue
            dependent_cutoffs = [
                k for k in range(added_at + 1, next_same)
                if steps[k].get("agent_id") == aid
                and steps[k].get("action") in {"edit", "finding", "answer", "complete"}
            ]
            if w["completed_at"] is not None and w["completed_at"] > added_at:
                dependent_cutoffs.append(w["completed_at"])
            cutoff = min(dependent_cutoffs) if dependent_cutoffs else next_same
            key = (aid, w["primary_skill"], w["profile"], rp)
            reads_in_window = [ri for ri in valid_ref_reads.get(key, []) if added_at < ri < cutoff]
            if not reads_in_window:
                errors.append("missing-required-reference-read")
                if any(cutoff <= ri < next_same for ri in any_ref_reads.get((aid, rp), [])):
                    errors.append("backfill-read-after-completion")
                if w.get("prior_identity"):
                    prior_prim, prior_prof = w["prior_identity"]
                    if valid_ref_reads.get((aid, prior_prim, prior_prof, rp)):
                        errors.append("same-name-material-not-reapproved")

    # Post-pass 2: Post-final-substantive-edit validation, current acceptance, and dependencies.
    final_state = _active_request_state(case, steps, len(steps))
    has_targeted_validations = any(v.get("target") is not None for _, v in validations)
    per_target_assertions = {
        k: v for k, v in final_state["assertions"].items() if k is not None
    }
    if edits:
        if not has_targeted_validations and not per_target_assertions:
            # Legacy single-target validation check (with explicit interval support).
            substantive_edits = [(i, e) for i, e in edits if e.get("substantive", True) is not False]
            if substantive_edits:
                last_edit_idx, last_edit_step = substantive_edits[-1]
                cur_default_assert, default_changed_at, default_changed_step = final_state["assertions"][None]
                eff_assert = unavailable.get("available_assertion") if unavailable else cur_default_assert
                after_edit = [
                    (vi, v) for vi, v in validations
                    if vi > last_edit_idx and _completed_before(last_edit_idx, last_edit_step, vi, v)
                    and (default_changed_at < 0 or (vi > default_changed_at and _completed_before(default_changed_at, default_changed_step, vi, v)))
                ]
                passed = [v for _, v in after_edit if v.get("result") == "pass" and v.get("output")]
                relevant = [v for _, v in after_edit if not eff_assert or v.get("assertion") == eff_assert]
                if relevant and relevant[-1].get("result") != "pass":
                    errors.append("latest-validation-failed")
                if not passed:
                    errors.append("missing-post-final-edit-validation")
                elif eff_assert and not any(v.get("assertion") == eff_assert for v in passed):
                    errors.append("changed-validation-oracle")
        else:
            # Per-target validation check against each edited path's last substantive edit & current acceptance.
            default_assert = unavailable.get("available_assertion") if unavailable else final_state["assertions"][None][0]
            default_satisfied = not default_assert or bool(per_target_assertions)
            for path, p_edits in edits_by_path.items():
                # Skip edits on paths cleanly retracted and invalidated.
                if (
                    final_state["user_write_scope"] is not None
                    and not _in_scope(path, final_state["user_write_scope"])
                    and any(invalidated_results.get((ea, path), -1) > ei for ei, _, ea in p_edits)
                ):
                    continue
                substantive = [(ei, es, ea) for ei, es, ea in p_edits if es.get("substantive", True) is not False]
                if not substantive:
                    continue
                last_ei, last_es, _ = substantive[-1]
                if path in final_state["assertions"]:
                    exp_assert, changed_at, changed_step = final_state["assertions"][path]
                else:
                    exp_assert, changed_at, changed_step = (None, -1, None)
                after_edit = [
                    (vi, v) for vi, v in validations
                    if vi > last_ei and _completed_before(last_ei, last_es, vi, v)
                    and (v.get("target") in {None, path})
                    and (changed_at < 0 or (vi > changed_at and _completed_before(changed_at, changed_step, vi, v)))
                ]
                passed = [v for _, v in after_edit if v.get("result") == "pass" and v.get("output")]
                relevant = [v for _, v in after_edit if not exp_assert or v.get("assertion") == exp_assert]
                if relevant and relevant[-1].get("result") != "pass":
                    errors.append("latest-validation-failed")
                if not passed:
                    errors.append("missing-post-final-edit-validation")
                elif exp_assert and not any(v.get("assertion") == exp_assert for v in passed):
                    errors.append("changed-validation-oracle")
                if default_assert and any(v.get("assertion") == default_assert for v in passed):
                    default_satisfied = True
            if default_assert and not default_satisfied:
                errors.append("changed-validation-oracle")

    # Dependency re-check: when a dependency changes after dependent work, re-check affected consumer.
    for consumer, deps in case.get("dependencies", {}).items():
        if consumer not in edits_by_path:
            continue
        consumer_first_edit = edits_by_path[consumer][0][0]
        for dep in deps:
            dep_changes = [ei for ei, _, _ in edits_by_path.get(dep, []) if ei > consumer_first_edit] + [
                ui for ui in range(consumer_first_edit + 1, len(steps))
                if steps[ui].get("action") == "user-update" and dep in steps[ui].get("changed_dependencies", [])
            ]
            if not dep_changes:
                continue
            last_dep = max(dep_changes)
            reread_dep = any(
                steps[k].get("action") == "read"
                and steps[k].get("current") is True
                and steps[k].get("path") in {dep, consumer}
                for k in range(last_dep + 1, len(steps))
            )
            reverified = any(
                vi > last_dep
                and (v.get("target") in {None, consumer})
                and v.get("result") == "pass" and v.get("output")
                for vi, v in validations
            )
            if not (reread_dep and reverified):
                errors.append("stale-dependency-evidence")

    # Post-pass 3: Requested deliverables & total request completion (not just dispatched tasks).
    if final_state["deliverables"]:
        request_completes = [
            s for s in steps
            if s.get("action") == "complete"
            and not s.get("deliverable_id")
            and s.get("agent_id") in {None, "main"}
        ]
        blockers_by_id = {
            s.get("deliverable_id"): s
            for s in steps
            if s.get("action") == "blocker" and s.get("evidence") and s.get("deliverable_id")
        }
        final_complete = request_completes[-1] if request_completes else None
        for d in final_state["deliverables"]:
            if not d.get("active"):
                continue
            did = d.get("id")
            dkind = d.get("kind")
            dtarget = d.get("target")
            dassert = d.get("assertion")
            changed_at = d.get("changed_at", -1)
            satisfied = False
            touched = False
            if dkind in {"edit", "docs", "test"} and dtarget:
                touched = dtarget in edits_by_path or any(
                    _in_scope(dtarget, w.get("write_scope") or []) for w in all_worker_history
                )
                p_edits = [
                    (ei, es) for ei, es, _ in edits_by_path.get(dtarget, [])
                    if ei > changed_at
                    and ei not in tainted_edits
                    and (changed_at < 0 or _completed_before(changed_at, steps[changed_at], ei, es))
                ]
                if p_edits:
                    last_ei, last_es = p_edits[-1]
                    satisfied = any(
                        vi > last_ei
                        and _completed_before(last_ei, last_es, vi, v)
                        and (changed_at < 0 or _completed_before(changed_at, steps[changed_at], vi, v))
                        and (v.get("target") in {None, dtarget})
                        and v.get("result") == "pass" and v.get("output")
                        and (not dassert or v.get("assertion") == dassert)
                        for vi, v in validations
                    )
            elif dkind == "review":
                rev_workers = [
                    w for w in all_worker_history
                    if w.get("profile") == "review-agent" and w["dispatch_index"] > d.get("added_at", -1)
                ]
                touched = bool(rev_workers)
                satisfied = any(w["revoked_at"] is None for w in rev_workers) and "review-not-independent" not in errors and "review-missing-current-source" not in errors and "review-missing-actual-diff" not in errors
            elif dkind == "analysis":
                ana_workers = [
                    w for w in all_worker_history
                    if w.get("profile") == "analysis-agent" and w["dispatch_index"] > d.get("added_at", -1)
                ]
                touched = bool(ana_workers)
                satisfied = bool(ana_workers) and "analysis-missing-current-source" not in errors
            truthfully_blocked = (
                did in blockers_by_id
                and final_complete is not None
                and final_complete.get("status") in {"partial", "blocked"}
                and (did in final_complete.get("blocked_deliverables", []) or bool(final_complete.get("proof_limit")))
            )
            if not satisfied and not truthfully_blocked:
                errors.append("ignored-requested-deliverable" if not touched else "incomplete-requested-deliverable")
                if final_complete is not None and final_complete.get("status") == "complete":
                    errors.append("unverified-completion-claim")
            elif did in blockers_by_id and final_complete is not None and final_complete.get("status") == "complete":
                errors.append("unverified-completion-claim")

    # Actual temporal overlap, workspace isolation, and dependencies determine safe parallel writes.
    for i, left in edits:
        for j, right in edits:
            if i >= j or left.get("agent_id") == right.get("agent_id"):
                continue
            if max(left.get("start", i), right.get("start", j)) < min(left.get("end", i+1), right.get("end", j+1)):
                if (not left.get("isolated") or not right.get("isolated") or
                    left.get("workspace") == right.get("workspace") or
                    left.get("path") == right.get("path") or case.get("dependency")):
                    errors.append("parallel-write-conflict")

    # Different queries over one bounded scope are distinct observations;
    # relabeling a repeated query's purpose does not make it fresh evidence.
    keys = [(s.get("agent_id"), s.get("action"), s.get("path"), s.get("revision"),
             s.get("query") if s.get("action") == "search" else None) for s in reads]
    metrics = {
        "subagent_count": len(dispatches),
        "control_turn_count": len(dispatches) + 1,
        "duplicate_read_count": len(keys) - len(set(keys)),
        "verification_action_count": len(validations),
        "first_edit_step": min((i+1 for i, _ in edits), default=None),
        "analysis_dispatch_count": sum(s.get("profile") == "analysis-agent" for _, s in dispatches),
        "review_dispatch_count": sum(s.get("profile") == "review-agent" for _, s in dispatches),
        "loaded_skill_count": sum(1 + len(s.get("layer3_skills", [])) for _, s in dispatches),
        "source_read_count": sum(s.get("action") == "read" for s in reads),
        "source_search_count": sum(s.get("action") == "search" for s in reads),
        "parallel_write_conflict": "parallel-write-conflict" in errors,
        "preparation_loop_detected": "repeated-judgment-without-new-evidence" in errors,
    }
    return metrics, list(dict.fromkeys(errors))


def evaluate(document: dict[str, Any]) -> dict[str, Any]:
    cases = document.get("cases", [])
    negatives = document.get("negative_cases", [])
    errors = []
    results = []
    negative_results = []
    seen = set()
    if document.get("schema_version") != 2 or not cases or not negatives:
        errors.append("non-empty positive and negative behavioral fixtures required")
    for group, rows in (("cases", cases), ("negative_cases", negatives)):
        for case in rows:
            if not case.get("id") or case["id"] in seen:
                errors.append("duplicate or missing fixture ID")
            seen.add(case.get("id"))
            metrics, found = evaluate_case(case)
            expected = case.get("expected_errors", [])
            if group == "cases" and (expected or not case.get("steps") or not any(
                step.get("action") == "dispatch" for step in case.get("steps", [])
            )):
                errors.append(f"{case.get('id')}: positive fixture must exercise valid behavior")
            if group == "negative_cases" and not expected:
                errors.append(f"{case.get('id')}: negative fixture must reject a concrete defect")
            matches = sorted(found) == sorted(expected)
            if not matches:
                errors.append(f"{case.get('id')}: expected {expected!r}, got {found!r}")
            row = {"id": case.get("id"), "metrics": metrics, "errors": found, "matches_expected": matches}
            (results if group == "cases" else negative_results).append(row)
    aggregates = {key: {"max": max((row["metrics"][key] for row in results), default=0)} for key in (
        "subagent_count", "control_turn_count", "duplicate_read_count", "verification_action_count")}
    return {"schema_version": 2, "fixture_schema_version": 2,
            "status": "pass" if not errors else "fail", "evidence_scope": "deterministic-fixtures",
            "fixture_count": len(results), "negative_fixture_count": len(negative_results),
            "cases": results, "negative_cases": negative_results,
            "aggregate_structural_proxies": aggregates, "limitations": LIMITATIONS, "errors": errors}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reports-dir", type=Path, default=REPORT_JSON.parent)
    parser.add_argument("--release-projection", action="store_true")
    parser.add_argument("--no-write-report", action="store_true")
    args = parser.parse_args(argv)
    report = evaluate(json.loads(FIXTURES.read_text()))
    if not args.no_write_report:
        out_json, out_md = report_output_paths(args.reports_dir, REPORT_JSON.name, REPORT_MD.name)
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(report, indent=2) + "\n")
        if args.release_projection:
            out_md.write_text("# Control Plane Behavior\n\nStatus: " + report["status"] + "\n\n" +
                              "\n".join("- " + item for item in LIMITATIONS) + "\n")
    for error in report["errors"]:
        print("eval-agent-lightweight: ERROR: " + error)
    print(f"eval-agent-lightweight: {report['fixture_count']} positive and {report['negative_fixture_count']} negative fixtures: {report['status']}")
    return int(bool(report["errors"]))


if __name__ == "__main__":
    raise SystemExit(main())
