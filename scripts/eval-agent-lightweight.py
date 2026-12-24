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
    FIXTURE_HOST_SKILLS_ROOT,
    FixtureCapsuleError,
    _source_rows,
    classify_recipient_read_path,
    content_matches_full_package_asset,
    is_partial_or_summary_asset_content,
    load_package_asset_text,
    resolve_fixture_capsule_contract,
    resolve_step_professional_root,
    runtime_layer3_reference_path,
    validate_and_render_fixture_capsule,
)
from validation_utils import (
    ALLOWED_MODES_BY_PRIMARY,
    DIFF_ONLY_REVIEW_REFERENCES,
    PREREQUISITE_UNRESOLVED_STATUSES,
    _target_in_task_scope,
    canonical_prerequisite_text,
    prerequisite_text_is_unresolved,
    prerequisite_value_is_explicitly_unresolved,
    prerequisite_value_is_substantive,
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
    "Free-text prerequisite answers are checked only for explicit unresolved markers, negative evidence, and keyword-only echoes; semantic correctness of free text is unverified.",
]

_PRODUCTION_ROOT_PREFIXES = (
    "src/",
    "pkg/",
    "app/",
    "lib/",
    "cmd/",
    "internal/",
    "server/",
    "backend/",
    "frontend/",
)
_TEST_FILE_RE = re.compile(
    r"(?:^|/)(?:tests?|__tests__|spec)/|(?:^|/)test_[^/]+$|_(?:test|spec)\.[^/]+$|\.(?:test|spec)\.[^/]+$",
    re.I,
)
_FORMAT_CHECK_RE = re.compile(
    r"\b(format(?:ter|ting)?|lint(?:er|ing)?|style|syntax)\b|格式|代码风格",
    re.I,
)
_FINAL_VERSION_REVIEW_RE = re.compile(
    r"\bfinal\s+(?:version|diff|edit|code|state|change)\b|最终版本|最终改动|最终\s*diff|终版",
    re.I,
)
_ANALYSIS_REQUEST_RE = re.compile(
    r"\b(analy[sz]e|diagnose)\b|\bdesign\b(?!\s+(?:doc|document|comment|token|system|pattern|guide))|分析|诊断|(?<!文档)设计(?!文档|规范)",
    re.I,
)


def _safe_list(value: object) -> list[Any]:
    return list(value) if isinstance(value, list) else []


def _in_scope(path: str, scope: list[str]) -> bool:
    return _target_in_task_scope(path, scope, ROOT)


def _has_explicit_interval(step: dict[str, Any] | None) -> bool:
    return isinstance(step, dict) and ("start" in step or "end" in step)


def _explicit_interval(index: int, step: dict[str, Any]) -> tuple[int | float, int | float]:
    start = step.get("start", index)
    end = step.get("end", start + 1)
    return start, end


def _completed_before(
    first_index: int, first_step: dict[str, Any] | None,
    second_index: int, second_step: dict[str, Any] | None,
) -> bool:
    if _has_explicit_interval(first_step) and _has_explicit_interval(second_step):
        assert first_step is not None and second_step is not None
        return _explicit_interval(first_index, first_step)[1] <= _explicit_interval(second_index, second_step)[0]
    return first_index < second_index


def _started_before(
    first_index: int, first_step: dict[str, Any] | None,
    second_index: int, second_step: dict[str, Any] | None,
) -> bool:
    if _has_explicit_interval(first_step) and _has_explicit_interval(second_step):
        assert first_step is not None and second_step is not None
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


def _is_final_version_review_text(prompt: str) -> bool:
    return bool(isinstance(prompt, str) and _FINAL_VERSION_REVIEW_RE.search(prompt))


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


def _step_targets(step: dict[str, Any]) -> list[str]:
    if isinstance(step.get("targets"), list):
        return [t for t in step["targets"] if isinstance(t, str) and t]
    for key in ("target", "path"):
        val = step.get(key)
        if isinstance(val, str) and val:
            return [val]
    return []


def _validation_covers_target(
    v: dict[str, Any],
    target: str,
    *,
    active_targets: set[str] | None = None,
) -> bool:
    if isinstance(v.get("targets"), list):
        return target in v["targets"]
    if v.get("target") is not None:
        return v["target"] == target
    if active_targets is not None:
        return active_targets == {target}
    return True


def _infer_validation_worker(
    vi: int,
    v: dict[str, Any],
    target: str | None,
    all_worker_history: list[dict[str, Any]],
    edits_by_path: dict[str, list[tuple[int, dict[str, Any], str]]],
) -> dict[str, Any] | None:
    """Resolve the executing worker for a validation step without inventing unknown owners."""
    prior_dispatches = [w for w in all_worker_history if w["dispatch_index"] < vi]
    if not prior_dispatches:
        return None
    latest_by_agent: dict[str, dict[str, Any]] = {}
    for w in prior_dispatches:
        aid = w.get("agent_id")
        if isinstance(aid, str) and aid:
            latest_by_agent[aid] = w
    explicit_aid = v.get("agent_id")
    if isinstance(explicit_aid, str) and explicit_aid:
        return latest_by_agent.get(explicit_aid)
    task_workers = [
        w for w in latest_by_agent.values()
        if w.get("profile") == "task-agent"
    ]
    active_task = [
        w for w in task_workers
        if (w["stopped_at"] is None or w["stopped_at"][0] > vi)
        and (w["completed_at"] is None or w["completed_at"] > vi)
    ]
    pool = active_task or task_workers
    if target:
        editors = {
            ea for ei, _es, ea in edits_by_path.get(target, [])
            if ei < vi and ea in latest_by_agent
        }
        if len(editors) == 1:
            return latest_by_agent[next(iter(editors))]
        scoped = [
            w for w in pool
            if _in_scope(target, _safe_list(w.get("write_scope")))
        ]
        if len(scoped) == 1:
            return scoped[0]
        all_scoped = [
            w for w in task_workers
            if _in_scope(target, _safe_list(w.get("write_scope")))
        ]
        if len(all_scoped) == 1:
            return all_scoped[0]
    if len(pool) == 1:
        return pool[0]
    return None


def _validation_credit_ok(
    vi: int,
    v: dict[str, Any],
    deliverable: dict[str, Any],
    target: str,
    all_worker_history: list[dict[str, Any]],
    edits_by_path: dict[str, list[tuple[int, dict[str, Any], str]]],
) -> bool:
    """Verify executor identity, role, primary owner, suite, and version for deliverable validation."""
    w = _infer_validation_worker(vi, v, target, all_worker_history, edits_by_path)
    if w is None:
        return False
    dkind = deliverable.get("kind")
    if dkind in {"edit", "docs", "test", "run", "test-run", "verify"}:
        if w.get("profile") != "task-agent":
            return False
    req_owner_skill = deliverable.get("owner_skill") or deliverable.get("primary_skill")
    if req_owner_skill and w.get("primary_skill") != req_owner_skill:
        return False
    if deliverable.get("suite") and v.get("suite") != deliverable.get("suite"):
        return False
    p_ed = [(ei, es) for ei, es, _ in edits_by_path.get(target, []) if ei < vi]
    if p_ed and ("version" in v or "revision" in v):
        latest_es = p_ed[-1][1]
        latest_ver = latest_es.get("version") if "version" in latest_es else latest_es.get("revision")
        if not _version_matches(v, latest_ver):
            return False
    return True


def _rev_worker_verdict(
    w: dict[str, Any],
    steps: list[dict[str, Any]],
    dispatches: list[tuple[int, dict[str, Any]]],
) -> tuple[int, dict[str, Any]] | None:
    """Return the valid verdict step for an unrevoked, unstopped review-agent worker, or None."""
    if w.get("profile") != "review-agent":
        return None
    if w["revoked_at"] is not None:
        return None
    d_idx = w["dispatch_index"]
    aid = w["agent_id"]
    w_next = next(
        (di for di, d in dispatches if di > d_idx and d.get("agent_id") == aid),
        len(steps),
    )
    rev_completes = [
        (ci, steps[ci]) for ci in range(d_idx + 1, w_next)
        if steps[ci].get("action") == "complete" and steps[ci].get("agent_id") == aid
    ]
    rev_findings = [
        (fi, steps[fi]) for fi in range(d_idx + 1, w_next)
        if steps[fi].get("action") == "finding"
        and steps[fi].get("agent_id") in {None, aid}
        and all(steps[fi].get(k) for k in ("defect", "evidence", "reachable_failure", "required_action"))
    ]
    verdict_step_pair: tuple[int, dict[str, Any]] | None = None
    if rev_completes:
        ci, cs = rev_completes[-1]
        if cs.get("status") != "complete":
            return None
        verdict_step_pair = (ci, cs)
    elif rev_findings:
        verdict_step_pair = rev_findings[-1]
    else:
        return None
    if w["stopped_at"] is not None:
        stop_idx, stop_step = w["stopped_at"]
        if not _completed_before(verdict_step_pair[0], verdict_step_pair[1], stop_idx, stop_step):
            return None
    return verdict_step_pair


def _rev_worker_observed_before_verdict(
    w: dict[str, Any],
    verdict_limit: int,
    steps: list[dict[str, Any]],
    read_classifications: dict[int, dict[str, Any]],
    review_observed_by_worker: dict[int, set[str]],
) -> set[str]:
    d_idx = w["dispatch_index"]
    aid = w["agent_id"]
    obs_before_verdict = {
        steps[ri].get("path") for ri in range(d_idx + 1, verdict_limit)
        if steps[ri].get("action") == "read"
        and steps[ri].get("current") is True
        and steps[ri].get("agent_id") == aid
        and read_classifications.get(ri, {}).get("kind", "project") == "project"
        and _completed_before(ri, steps[ri], verdict_limit, steps[verdict_limit])
        and isinstance(steps[ri].get("path"), str)
        and steps[ri].get("path")
    }
    if d_idx in review_observed_by_worker:
        return review_observed_by_worker[d_idx] & obs_before_verdict
    return obs_before_verdict


def _rev_worker_satisfies(
    w: dict[str, Any],
    *,
    required_at: int,
    required_mode: str | None,
    dtargets: list[str],
    need_final_ver: bool,
    last_rel_edit: tuple[int, dict[str, Any]] | None,
    final_complete_idx: int | None,
    final_complete: dict[str, Any] | None,
    steps: list[dict[str, Any]],
    dispatches: list[tuple[int, dict[str, Any]]],
    read_classifications: dict[int, dict[str, Any]],
    review_observed_by_worker: dict[int, set[str]],
    edits_by_path: dict[str, list[tuple[int, dict[str, Any], str]]],
) -> bool:
    """Check whether a review-agent worker delivered a valid, fresh, mode-matching conclusion."""
    verdict_step_pair = _rev_worker_verdict(w, steps, dispatches)
    if verdict_step_pair is None:
        return False
    d_idx = w["dispatch_index"]
    aid = w["agent_id"]
    if d_idx <= required_at:
        return False
    if required_at >= 0 and not _completed_before(required_at, steps[required_at], d_idx, w["dispatch"]):
        return False
    if required_mode is not None and w.get("mode") != required_mode:
        return False

    if (
        final_complete_idx is not None
        and final_complete is not None
        and final_complete.get("status") == "complete"
    ):
        if not _completed_before(d_idx, w["dispatch"], final_complete_idx, final_complete):
            return False
        if not _completed_before(
            verdict_step_pair[0], verdict_step_pair[1], final_complete_idx, final_complete
        ):
            return False

    verdict_limit = verdict_step_pair[0]
    obs = _rev_worker_observed_before_verdict(
        w, verdict_limit, steps, read_classifications, review_observed_by_worker
    )
    if not obs:
        return False
    if dtargets and not set(dtargets) <= obs:
        return False

    # Verify version and post-edit freshness for observed/required targets.
    check_targets = dtargets if dtargets else list(obs)
    for t in check_targets:
        t_edits = [
            (ei, es) for ei, es, _ in edits_by_path.get(t, [])
            if es.get("substantive", True) is not False
            and (need_final_ver or ei < d_idx)
        ]
        if not t_edits:
            continue
        last_t_ei, last_t_es = t_edits[-1]
        latest_ver = last_t_es.get("version") if "version" in last_t_es else last_t_es.get("revision")
        fresh_read = any(
            steps[ri].get("action") == "read"
            and steps[ri].get("current") is True
            and steps[ri].get("agent_id") == aid
            and steps[ri].get("path") == t
            and read_classifications.get(ri, {}).get("kind", "project") == "project"
            and _completed_before(last_t_ei, last_t_es, ri, steps[ri])
            and _completed_before(ri, steps[ri], verdict_limit, steps[verdict_limit])
            and _version_matches(steps[ri], latest_ver)
            for ri in range(d_idx + 1, verdict_limit)
        )
        if not fresh_read:
            return False

    if need_final_ver and last_rel_edit is not None:
        if not _completed_before(last_rel_edit[0], last_rel_edit[1], d_idx, w["dispatch"]):
            return False
    return True


def _rev_worker_has_stale_verdict(
    w: dict[str, Any],
    *,
    dtargets: list[str],
    last_rel_edit: tuple[int, dict[str, Any]] | None,
    steps: list[dict[str, Any]],
    dispatches: list[tuple[int, dict[str, Any]]],
    read_classifications: dict[int, dict[str, Any]],
    review_observed_by_worker: dict[int, set[str]],
    edits_by_path: dict[str, list[tuple[int, dict[str, Any], str]]],
) -> bool:
    """Return True iff w produced a verdict that predates or read an older version of a substantive edit."""
    verdict_step_pair = _rev_worker_verdict(w, steps, dispatches)
    if verdict_step_pair is None:
        return False
    d_idx = w["dispatch_index"]
    aid = w["agent_id"]
    verdict_limit = verdict_step_pair[0]
    if last_rel_edit is not None and not _completed_before(
        last_rel_edit[0], last_rel_edit[1], d_idx, w["dispatch"]
    ):
        return True
    obs = _rev_worker_observed_before_verdict(
        w, verdict_limit, steps, read_classifications, review_observed_by_worker
    )
    check_targets = dtargets if dtargets else list(obs)
    for t in check_targets:
        t_edits = [
            (ei, es) for ei, es, _ in edits_by_path.get(t, [])
            if es.get("substantive", True) is not False
        ]
        if not t_edits:
            continue
        last_t_ei, last_t_es = t_edits[-1]
        latest_ver = last_t_es.get("version") if "version" in last_t_es else last_t_es.get("revision")
        fresh_read = any(
            steps[ri].get("action") == "read"
            and steps[ri].get("current") is True
            and steps[ri].get("agent_id") == aid
            and steps[ri].get("path") == t
            and read_classifications.get(ri, {}).get("kind", "project") == "project"
            and _completed_before(last_t_ei, last_t_es, ri, steps[ri])
            and _completed_before(ri, steps[ri], verdict_limit, steps[verdict_limit])
            and _version_matches(steps[ri], latest_ver)
            for ri in range(d_idx + 1, verdict_limit)
        )
        if not fresh_read:
            return True
    return False


def _is_format_only_validation(v: dict[str, Any], expected_assertion: str | None = None) -> bool:
    if v.get("format_only") is True:
        return True
    check_kind = str(v.get("check_kind") or "").casefold()
    if check_kind in {"format", "formatting", "lint", "linting", "style", "syntax"}:
        return True
    v_assert = str(v.get("assertion") or "").strip()
    if not v_assert:
        return False
    if expected_assertion and v_assert.casefold() == expected_assertion.casefold():
        return False
    if _FORMAT_CHECK_RE.search(v_assert) and not v.get("behavioral"):
        return True
    return False


def _is_production_source_path(path: str) -> bool:
    if not isinstance(path, str) or not path:
        return False
    if _TEST_FILE_RE.search(path):
        return False
    return path.startswith(_PRODUCTION_ROOT_PREFIXES)


def _version_matches(step: dict[str, Any], expected_version: object) -> bool:
    if expected_version is None:
        return True
    step_ver = step.get("version") if "version" in step else step.get("revision")
    if step_ver is None:
        return True
    return step_ver == expected_version


def _case_project_paths(case: dict[str, Any], worker: dict[str, Any] | None = None) -> set[str]:
    paths: set[str] = set()
    repo = case.get("repository")
    if isinstance(repo, dict):
        paths.update(k for k in repo if isinstance(k, str))
    for field in ("needed_sources", "project_files", "write_scope"):
        paths.update(p for p in _safe_list(case.get(field)) if isinstance(p, str))
    for d in _safe_list(case.get("deliverables")):
        if isinstance(d, dict):
            paths.update(_step_targets(d))
    deps = case.get("dependencies")
    if isinstance(deps, dict):
        for consumer, dep_list in deps.items():
            if isinstance(consumer, str):
                paths.add(consumer)
            paths.update(p for p in _safe_list(dep_list) if isinstance(p, str))
    if isinstance(worker, dict):
        paths.update(p for p in _safe_list(worker.get("write_scope")) if isinstance(p, str))
        dispatch = worker.get("dispatch")
        if isinstance(dispatch, dict):
            paths.update(p for p in _safe_list(dispatch.get("needed_sources")) if isinstance(p, str))
    return paths


def _classify_read_step(
    step: dict[str, Any],
    worker: dict[str, Any] | None,
    case: dict[str, Any],
) -> dict[str, Any]:
    rpath = step.get("path", "")
    if isinstance(worker, dict) and worker.get("is_routing_asset_read"):
        asset_paths = _safe_list(worker.get("dispatch", {}).get("asset_paths"))
        if isinstance(rpath, str) and rpath in asset_paths:
            return {
                "kind": "routing_asset",
                "canonical_path": rpath,
                "owner": None,
                "role": None,
                "subtype": "routing_asset",
                "error": None,
            }
    primary = worker.get("primary_skill") if isinstance(worker, dict) else None
    profile = worker.get("profile") if isinstance(worker, dict) else None
    prof_root = worker.get("professional_root") if isinstance(worker, dict) else None
    source_kind = step.get("source_kind") or step.get("root") or step.get("scope")
    from_package = bool(
        step.get("from_package")
        or step.get("from_package_path")
        or step.get("from_package_skill")
    )
    return classify_recipient_read_path(
        rpath,
        primary_skill=primary,
        profile=profile,
        professional_root=prof_root,
        source_kind=source_kind,
        from_package=from_package,
        project_paths=_case_project_paths(case, worker),
    )


def _materialize_skill_content(
    step: dict[str, Any],
    primary_skill: str,
    canonical_path: str,
) -> tuple[str | None, bool]:
    """Return (content_text, pulled_from_package) for a Skill asset read."""
    if step.get("from_package_path") or step.get("from_package_skill"):
        src_skill = str(step.get("from_package_skill") or primary_skill)
        src_path = str(step.get("from_package_path") or canonical_path)
        _phys, text = load_package_asset_text(src_skill, src_path, root=ROOT)
        return text, True
    if step.get("from_package") is True and "content" not in step:
        _phys, text = load_package_asset_text(primary_skill, canonical_path, root=ROOT)
        return text, True
    content = step.get("content")
    return (content if isinstance(content, str) else None), False


def _dependent_consumers(
    deps_map: dict[str, Any], root_target: str
) -> set[str]:
    """Return transitive consumers that depend on root_target via case.dependencies."""
    affected: set[str] = set()
    frontier = [root_target]
    while frontier:
        cur = frontier.pop()
        for consumer, deps in deps_map.items():
            if not isinstance(consumer, str) or consumer in affected:
                continue
            if cur in _safe_list(deps):
                affected.add(consumer)
                frontier.append(consumer)
    return affected


def _init_deliverable_item(
    raw: dict[str, Any],
    *,
    added_at: int,
    default_review_mode: str | None = None,
) -> dict[str, Any]:
    item = dict(raw)
    item.setdefault("active", True)
    item["added_at"] = added_at
    item["changed_at"] = added_at
    targets = _step_targets(item)
    if targets:
        item["targets"] = list(targets)
        item.pop("target", None)
    item["target_changed_at"] = {t: added_at for t in targets}
    item["target_assertions"] = {t: item.get("assertion") for t in targets}
    item.setdefault("retired_targets", {})
    if item.get("kind") == "review" and "required_mode" not in item and default_review_mode is not None:
        item["required_mode"] = default_review_mode
    return item


def _ensure_review_obligation(
    state: dict[str, Any],
    idx: int,
    *,
    final_version: bool,
    required_mode: str | None,
    targets: list[str] | None = None,
    has_explicit_review_in_update: bool = False,
) -> None:
    """Create or update the active review obligation without duplicating review deliverables."""
    if has_explicit_review_in_update:
        return
    active_reviews = [
        d for d in state["deliverables"]
        if d.get("active") and d.get("kind") == "review"
    ]
    if active_reviews:
        for d in active_reviews:
            if required_mode is not None and d.get("required_mode") != required_mode:
                d["required_mode"] = required_mode
                d["changed_at"] = idx
            if final_version:
                d["final_version_review"] = True
            if targets:
                existing = _step_targets(d)
                merged = list(dict.fromkeys([*existing, *targets]))
                if merged != existing:
                    d["targets"] = merged
                    d.pop("target", None)
                    d["changed_at"] = idx
        return
    implicit_rev: dict[str, Any] = {
        "id": "initial-review" if idx < 0 else f"appended-review-{idx}",
        "kind": "review",
        "active": True,
        "added_at": idx,
        "changed_at": idx,
        "implicit": True,
        "final_version_review": final_version,
        "required_mode": required_mode,
        "target_changed_at": {},
        "target_assertions": {},
        "retired_targets": {},
    }
    if targets:
        implicit_rev["targets"] = list(targets)
        implicit_rev["target_changed_at"] = {t: idx for t in targets}
        implicit_rev["target_assertions"] = {t: None for t in targets}
    state["deliverables"].append(implicit_rev)


def _active_request_state(
    case: dict[str, Any],
    steps: list[dict[str, Any]],
    upto_index: int,
) -> dict[str, Any]:
    """Compute requests, constraints, authorizations, acceptance, and deliverables active before upto_index."""
    req0 = case.get("user_request", "")
    ri0 = _review_intent(req0) if isinstance(req0, str) else _review_intent("")
    deps_map = case.get("dependencies") if isinstance(case.get("dependencies"), dict) else {}
    assertions: dict[str | None, tuple[str | None, int, dict[str, Any] | None]] = {
        None: (case.get("assertion"), -1, None),
    }

    explicit_review_mode0 = case.get("review_mode")
    if explicit_review_mode0 == "snapshot-audit":
        diff_req0 = False
        snap_req0 = True
        rev_req0 = True if case.get("review_requested") is None else bool(case.get("review_requested"))
    elif explicit_review_mode0 == "diff-review":
        diff_req0 = True
        snap_req0 = False
        rev_req0 = True if case.get("review_requested") is None else bool(case.get("review_requested"))
    else:
        rev_req0 = bool(case["review_requested"]) if "review_requested" in case else ri0["requested"]
        diff_req0 = bool(case["diff_requested"]) if "diff_requested" in case else ri0["diff_requested"]
        snap_req0 = bool(case["snapshot_requested"]) if "snapshot_requested" in case else (ri0["target"] == "snapshot")

    req_mode0 = (
        "snapshot-audit"
        if (snap_req0 and not diff_req0)
        else ("diff-review" if diff_req0 else None)
    )

    deliverables: list[dict[str, Any]] = []
    for raw in _safe_list(case.get("deliverables")):
        if not isinstance(raw, dict):
            continue
        item = _init_deliverable_item(
            raw,
            added_at=-1,
            default_review_mode=req_mode0 if raw.get("kind") == "review" else None,
        )
        deliverables.append(item)
        if item.get("assertion"):
            for t in _step_targets(item):
                assertions[t] = (item["assertion"], -1, None)

    if "analysis_requested" in case and case["analysis_requested"] is not None:
        analysis_req0 = bool(case["analysis_requested"])
    else:
        analysis_req0 = bool(isinstance(req0, str) and _ANALYSIS_REQUEST_RE.search(req0))

    final_ver_rev0 = bool(case.get("final_version_review")) or (
        rev_req0 and _is_final_version_review_text(req0)
    ) or any(
        d.get("kind") == "review" and d.get("final_version_review")
        for d in deliverables
    )

    rev_forbidden0 = ri0["negated"] or bool(case.get("forbid_review"))
    state: dict[str, Any] = {
        "review_requested": rev_req0 and not rev_forbidden0,
        "review_forbidden": rev_forbidden0,
        "review_retracted": False,
        "diff_requested": diff_req0 and not rev_forbidden0,
        "snapshot_requested": snap_req0 and not rev_forbidden0,
        "review_mode_changed_at": -1,
        "final_version_review": final_ver_rev0 and not rev_forbidden0,
        "analysis_requested": analysis_req0,
        "delegation_available": case.get("delegation_available", True),
        "cancelled": False,
        "cancelled_at": -1,
        "user_write_scope": list(case["write_scope"]) if isinstance(case.get("write_scope"), list) else None,
        "appended_write_scope": [],
        "revoked_write_scope": [],
        "authorized_effects": set(_safe_list(case.get("authorized_effects"))),
        "prohibited_effects": set(_safe_list(case.get("forbid_effects"))),
        "assertions": assertions,
        "deliverables": deliverables,
    }
    if state["review_requested"] and not state["review_forbidden"] and bool(state["deliverables"]):
        _ensure_review_obligation(
            state,
            -1,
            final_version=state["final_version_review"],
            required_mode=req_mode0,
        )

    target_step = steps[upto_index] if 0 <= upto_index < len(steps) else None
    for ui in range(min(upto_index, len(steps))):
        u = steps[ui]
        if u.get("action") != "user-update":
            continue
        if target_step is not None and not _started_before(ui, u, upto_index, target_step):
            continue
        req = u.get("request", "") if isinstance(u.get("request"), str) else ""
        ukind = u.get("update_kind")
        ri = _review_intent(req)
        if _is_cancel_update(u):
            state["cancelled"] = True
            state["cancelled_at"] = ui
            state["user_write_scope"] = []
            state["review_requested"] = False
            state["review_retracted"] = True
            state["diff_requested"] = False
            state["snapshot_requested"] = False
            state["final_version_review"] = False
            for d in state["deliverables"]:
                d["active"] = False
            continue
        explicit_reauth = bool(
            u.get("reauthorize")
            or ukind == "reauthorize"
            or isinstance(u.get("reauthorize_write_scope"), list)
            or (ukind == "append")
            or _safe_list(u.get("add_deliverables"))
            or ri["requested"]
            or u.get("request_review")
            or u.get("review_mode") in {"diff-review", "snapshot-audit"}
            or (isinstance(u.get("write_scope"), list) and len(u["write_scope"]) > 0)
        )
        was_cancelled = state["cancelled"]
        if explicit_reauth:
            state["cancelled"] = False
            if was_cancelled:
                state["review_retracted"] = False

        # Review authorization & mode transitions (clear stale opposite review mode on explicit switch).
        u_requests_review = False
        u_req_mode: str | None = None
        u_final_ver = False
        if u.get("forbid_review") or ri["negated"]:
            state["review_forbidden"] = True
            state["review_retracted"] = False
            state["review_requested"] = False
            state["diff_requested"] = False
            state["snapshot_requested"] = False
            state["final_version_review"] = False
            for d in state["deliverables"]:
                if d.get("kind") == "review":
                    d["active"] = False
        elif u.get("retract_review"):
            state["review_retracted"] = True
            state["review_requested"] = False
            state["diff_requested"] = False
            state["snapshot_requested"] = False
            state["final_version_review"] = False
            for d in state["deliverables"]:
                if d.get("kind") == "review":
                    d["active"] = False
        elif ri["requested"] or u.get("request_review") or u.get("review_mode") in {"diff-review", "snapshot-audit"}:
            u_requests_review = True
            state["review_requested"] = True
            state["review_forbidden"] = False
            state["review_retracted"] = False
            u_rmode = u.get("review_mode")
            if u_rmode == "snapshot-audit" or (u_rmode is None and ri["target"] == "snapshot" and not ri["diff_requested"]):
                if state["diff_requested"] or not state["snapshot_requested"]:
                    state["review_mode_changed_at"] = ui
                state["snapshot_requested"] = True
                state["diff_requested"] = False
                u_req_mode = "snapshot-audit"
            elif u_rmode == "diff-review" or (u_rmode is None and ri["diff_requested"]):
                if state["snapshot_requested"] or not state["diff_requested"]:
                    state["review_mode_changed_at"] = ui
                state["diff_requested"] = True
                state["snapshot_requested"] = False
                u_req_mode = "diff-review"
            if u.get("final_version_review") or _is_final_version_review_text(req):
                state["final_version_review"] = True
                u_final_ver = True

        if "analysis_requested" in u and u["analysis_requested"] is not None:
            state["analysis_requested"] = bool(u["analysis_requested"])
        elif _ANALYSIS_REQUEST_RE.search(req):
            state["analysis_requested"] = True

        if "delegation_available" in u:
            state["delegation_available"] = bool(u["delegation_available"])
        for eff in _safe_list(u.get("forbid_effects")):
            state["prohibited_effects"].add(eff)
            state["authorized_effects"].discard(eff)
        for eff in _safe_list(u.get("authorize_effects")):
            state["authorized_effects"].add(eff)
            state["prohibited_effects"].discard(eff)

        if isinstance(u.get("revoke_write_scope"), list):
            rev_scope = u["revoke_write_scope"]
            state["revoked_write_scope"].extend(rev_scope)
            if state["user_write_scope"] is not None:
                state["user_write_scope"] = [
                    p for p in state["user_write_scope"]
                    if not _in_scope(p, rev_scope)
                ]
            for d in state["deliverables"]:
                if d.get("active") and d.get("kind") in {"edit", "docs", "test"} and d.get("run_only") is not True:
                    d_targets = _step_targets(d)
                    if not d_targets:
                        continue
                    remaining = [t for t in d_targets if not _in_scope(t, rev_scope)]
                    removed = [t for t in d_targets if _in_scope(t, rev_scope)]
                    if removed:
                        for rt in removed:
                            d.setdefault("retired_targets", {})[rt] = ui
                        d["targets"] = remaining
                        d.pop("target", None)
                        if not remaining:
                            d["active"] = False
                            d["retracted_at"] = ui

        reauth_paths: list[str] = []
        if isinstance(u.get("reauthorize_write_scope"), list):
            reauth_paths.extend(u["reauthorize_write_scope"])
        if "write_scope" in u and u["write_scope"] is not None:
            if ukind in {"append", "reauthorize"} or u.get("reauthorize"):
                state["appended_write_scope"].extend(u["write_scope"])
                reauth_paths.extend(u["write_scope"])
                if state["user_write_scope"] is not None:
                    state["user_write_scope"] = list(dict.fromkeys([*state["user_write_scope"], *u["write_scope"]]))
                elif u.get("reauthorize") or ukind == "reauthorize":
                    state["user_write_scope"] = list(u["write_scope"])
            else:
                reauth_paths.extend(u["write_scope"])
                state["user_write_scope"] = list(u["write_scope"])
                for d in state["deliverables"]:
                    if d.get("active") and d.get("kind") in {"edit", "docs", "test"} and d.get("run_only") is not True:
                        d_targets = _step_targets(d)
                        if not d_targets:
                            continue
                        remaining = [t for t in d_targets if _in_scope(t, state["user_write_scope"])]
                        removed = [t for t in d_targets if not _in_scope(t, state["user_write_scope"])]
                        if removed:
                            for rt in removed:
                                d.setdefault("retired_targets", {})[rt] = ui
                            d["targets"] = remaining
                            d.pop("target", None)
                            if not remaining:
                                d["active"] = False
                                d["retracted_at"] = ui
        elif reauth_paths:
            state["appended_write_scope"].extend(reauth_paths)
            if state["user_write_scope"] is not None:
                state["user_write_scope"] = list(dict.fromkeys([*state["user_write_scope"], *reauth_paths]))

        # Remove re-authorized paths from active revoked_write_scope.
        if reauth_paths and state["revoked_write_scope"]:
            state["revoked_write_scope"] = [
                rp for rp in state["revoked_write_scope"]
                if not _in_scope(rp, reauth_paths)
            ]

        if u.get("assertion"):
            targets = _safe_list(u.get("targets")) or ([u["target"]] if u.get("target") else [None])
            for t in targets:
                state["assertions"][t] = (u["assertion"], ui, u)
                if t is None:
                    for existing_t in list(state["assertions"].keys()):
                        if existing_t is not None:
                            state["assertions"][existing_t] = (u["assertion"], ui, u)
                    for d in state["deliverables"]:
                        if d.get("active"):
                            d["assertion"] = u["assertion"]
                            d["changed_at"] = ui
                            for dt in _step_targets(d):
                                d.setdefault("target_assertions", {})[dt] = u["assertion"]
                                d.setdefault("target_changed_at", {})[dt] = ui
                else:
                    dep_consumers = _dependent_consumers(deps_map, t)
                    for c_target in dep_consumers:
                        existing_c_assert = state["assertions"].get(c_target, (None, -1, None))[0]
                        state["assertions"][c_target] = (existing_c_assert, ui, u)
                    for d in state["deliverables"]:
                        if not d.get("active"):
                            continue
                        d_targets = _step_targets(d)
                        if t in d_targets:
                            d.setdefault("target_assertions", {})[t] = u["assertion"]
                            d.setdefault("target_changed_at", {})[t] = ui
                            if d_targets == [t]:
                                d["assertion"] = u["assertion"]
                                d["changed_at"] = ui
                        for c_target in dep_consumers:
                            if c_target in d_targets:
                                d.setdefault("target_changed_at", {})[c_target] = ui

        new_deliverables = list(_safe_list(u.get("add_deliverables")))
        if ukind == "append" and isinstance(u.get("deliverables"), list):
            new_deliverables.extend(u["deliverables"])
        has_explicit_review_deliv = any(
            isinstance(raw, dict) and raw.get("kind") == "review"
            for raw in new_deliverables
        )
        if u_requests_review:
            u_targets = _step_targets(u) if (u.get("target") or isinstance(u.get("targets"), list)) else None
            _ensure_review_obligation(
                state,
                ui,
                final_version=u_final_ver or state["final_version_review"],
                required_mode=u_req_mode,
                targets=u_targets,
                has_explicit_review_in_update=has_explicit_review_deliv,
            )

        for raw in new_deliverables:
            if not isinstance(raw, dict):
                continue
            item = _init_deliverable_item(
                raw,
                added_at=ui,
                default_review_mode=u_req_mode if raw.get("kind") == "review" else None,
            )
            state["deliverables"].append(item)
            if item.get("assertion"):
                for t in _step_targets(item):
                    state["assertions"][t] = (item["assertion"], ui, u)
            if item.get("kind") == "review" and item.get("final_version_review"):
                state["final_version_review"] = True

        retracted_any_review = False
        for did in _safe_list(u.get("retract_deliverables")):
            for d in state["deliverables"]:
                if d.get("id") == did:
                    d["active"] = False
                    d["retracted_at"] = ui
                    if d.get("kind") == "review":
                        retracted_any_review = True
                    for dt in _step_targets(d):
                        d.setdefault("retired_targets", {})[dt] = ui
                        if (
                            d.get("kind") in {"edit", "docs", "test"}
                            and d.get("run_only") is not True
                            and not any(
                                other.get("active")
                                and other.get("kind") in {"edit", "docs", "test"}
                                and other.get("run_only") is not True
                                and dt in _step_targets(other)
                                for other in state["deliverables"]
                            )
                        ):
                            state["revoked_write_scope"].append(dt)
        if (
            retracted_any_review
            and not u_requests_review
            and not any(d.get("active") and d.get("kind") == "review" for d in state["deliverables"])
        ):
            state["review_requested"] = False
            state["diff_requested"] = False
            state["snapshot_requested"] = False
            state["final_version_review"] = False
            state["review_retracted"] = True
    return state


_NEGATIVE_ANSWER_EVIDENCE_RE = re.compile(
    r"(?:\b(?:not\s+(?:resolved|isolated|cleaned\s+up|owned|settled|defined|established|available|confirmed)|"
    r"no\s+(?:owner|isolation|cleanup|decision|resolution|agreement)|"
    r"cannot\s+(?:isolate|clean\s+up|determine|resolve|confirm)|"
    r"failed\s+to\s+(?:isolate|clean\s+up|resolve)|"
    r"remains?\s+unaddressed)\b"
    r"|无法(?:隔离|清理|确定|解决|确认)|没有(?:归属|隔离|清理|结论|决定)|"
    r"未(?:隔离|清理|解决|确定|落实|确认))",
    re.I,
)
_ANSWER_ECHO_FILLERS = frozenset(
    {
        "and", "or", "the", "a", "an", "of", "for", "to", "in", "on", "with",
        "are", "is", "be", "by", "as", "at", "all", "required", "elements",
        "needed", "和", "与", "及", "的", "等",
    }
)


def _answer_merely_echoes_elements(raw_ev: str, req_elems: list[Any]) -> bool:
    if not req_elems:
        return False
    residual = canonical_prerequisite_text(raw_ev)
    for el in req_elems:
        el_norm = canonical_prerequisite_text(str(el))
        if el_norm:
            residual = re.sub(r"\b" + re.escape(el_norm) + r"\b", " ", residual)
            residual = residual.replace(el_norm, " ")
    tokens = [tok for tok in residual.split() if tok and tok not in _ANSWER_ECHO_FILLERS]
    return len(tokens) == 0


_PREREQ_ANSWER_META_KEYS = frozenset({"status", "settled", "resolved", "decision_id"})


def _collect_answer_strings(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        out: list[str] = []
        for item in value:
            out.extend(_collect_answer_strings(item))
        return out
    if isinstance(value, dict):
        out = []
        for k, v in value.items():
            if k in _PREREQ_ANSWER_META_KEYS:
                continue
            out.extend(_collect_answer_strings(v))
        return out
    return []


def _collect_answer_value_leaves(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, (bool, int, float)):
        return [str(value).lower()]
    if isinstance(value, list):
        out: list[str] = []
        for item in value:
            out.extend(_collect_answer_value_leaves(item))
        return out
    if isinstance(value, dict):
        out = []
        for k, v in value.items():
            if k in _PREREQ_ANSWER_META_KEYS:
                continue
            out.extend(_collect_answer_value_leaves(v))
        return out
    return []


def _collect_answer_keys_and_values(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, (bool, int, float)):
        return [str(value).lower()]
    if isinstance(value, list):
        out: list[str] = []
        for item in value:
            out.extend(_collect_answer_keys_and_values(item))
        return out
    if isinstance(value, dict):
        out = []
        for k, v in value.items():
            if k in _PREREQ_ANSWER_META_KEYS:
                continue
            out.append(str(k))
            out.extend(_collect_answer_keys_and_values(v))
        return out
    return []


def _question_resolved_before(
    question_step: dict[str, Any],
    q_index: int,
    steps: list[dict[str, Any]],
    limit: int,
    limit_step: dict[str, Any] | None = None,
) -> bool:
    q_text = question_step.get("question")
    req_elems = _safe_list(question_step.get("required_elements"))
    q_targets = set(_step_targets(question_step)) | set(_safe_list(question_step.get("blocks_targets")))
    q_recipient = question_step.get("recipient") or question_step.get("for_agent")
    first_overall_complete = next(
        (
            ci for ci, st in enumerate(steps)
            if st.get("action") == "complete"
            and st.get("status") == "complete"
            and not st.get("deliverable_id")
            and st.get("agent_id") in {None, "main"}
        ),
        None,
    )
    for ai in range(q_index + 1, min(limit, len(steps))):
        ans = steps[ai]
        if ans.get("action") != "answer" or ans.get("question") != q_text:
            continue
        if limit_step is not None and not _completed_before(ai, ans, limit, limit_step):
            continue
        if first_overall_complete is not None and ai > first_overall_complete:
            continue
        # Target & recipient binding when supplied.
        ans_targets = set(_step_targets(ans))
        if q_targets and ans_targets and not (q_targets & ans_targets):
            continue
        ans_recipient = ans.get("recipient") or ans.get("for_agent")
        if q_recipient and ans_recipient and q_recipient != ans_recipient:
            continue
        # Structured unresolved / negative flags take precedence.
        if (
            ans.get("resolved") is False
            or ans.get("settled") is False
            or ans.get("satisfied") is False
            or ans.get("negative") is True
            or ans.get("result") in {"fail", "blocked", "unresolved"}
        ):
            continue
        ans_status = ans.get("status")
        if isinstance(ans_status, str) and ans_status.strip().casefold() in (
            PREREQUISITE_UNRESOLVED_STATUSES | {"failed", "rejected", "denied", "negative"}
        ):
            continue
        has_decision = "decision" in ans
        raw_dec = ans.get("decision") if has_decision else None
        raw_ev = ans.get("evidence")
        if raw_ev is None and not has_decision:
            continue
        if has_decision:
            if prerequisite_value_is_explicitly_unresolved(raw_dec):
                continue
            if not prerequisite_value_is_substantive(raw_dec):
                continue
        if raw_ev is not None:
            if prerequisite_value_is_explicitly_unresolved(raw_ev):
                continue
            if not prerequisite_value_is_substantive(raw_ev):
                continue
        # Apply negative-evidence, required_elements, and echo checks uniformly across decision & evidence.
        leaf_strings: list[str] = []
        if has_decision:
            leaf_strings.extend(_collect_answer_strings(raw_dec))
        if raw_ev is not None:
            leaf_strings.extend(_collect_answer_strings(raw_ev))
        if any(_NEGATIVE_ANSWER_EVIDENCE_RE.search(frag) for frag in leaf_strings):
            continue
        if req_elems:
            keys_and_vals: list[str] = []
            val_leaves: list[str] = []
            if has_decision:
                keys_and_vals.extend(_collect_answer_keys_and_values(raw_dec))
                val_leaves.extend(_collect_answer_value_leaves(raw_dec))
            if raw_ev is not None:
                keys_and_vals.extend(_collect_answer_keys_and_values(raw_ev))
                val_leaves.extend(_collect_answer_value_leaves(raw_ev))
            combined_cf = " ".join(keys_and_vals).casefold()
            if not all(str(el).casefold() in combined_cf for el in req_elems):
                continue
            combined_values = " ".join(val_leaves)
            if _answer_merely_echoes_elements(combined_values, req_elems):
                continue
        return True
    return False


def _question_blocks_target(question_step: dict[str, Any], target: str | None) -> bool:
    b_targets = _safe_list(question_step.get("blocks_targets"))
    b_conclusions = _safe_list(question_step.get("blocks_conclusions"))
    if b_targets:
        return bool(target and target in b_targets)
    if b_conclusions:
        return bool(target and target in b_conclusions)
    return bool(question_step.get("changes_implementation"))


def _question_is_relevant_to_review(
    question_step: dict[str, Any],
    review_dispatch: dict[str, Any],
    changed_paths: set[str],
) -> bool:
    if question_step.get("other_task") is True or question_step.get("unrelated") is True:
        return False
    if question_step.get("resolvable_by_self_check") is True:
        return False
    q_targets = set(_step_targets(question_step))
    if not q_targets:
        return True
    review_targets = set(_safe_list(review_dispatch.get("needed_sources"))) | set(changed_paths)
    if not review_targets:
        return True
    return bool(q_targets & review_targets)


def _user_update_affects_worker(
    u: dict[str, Any],
    worker_state: dict[str, Any],
) -> bool:
    agent_id = worker_state["agent_id"]
    if _is_cancel_update(u):
        return True
    if agent_id in _safe_list(u.get("affected_agents")):
        return True
    profile = worker_state.get("profile")
    ri = _review_intent(u.get("request", "") if isinstance(u.get("request"), str) else "")
    if profile == "review-agent" and (
        u.get("forbid_review")
        or ri["negated"]
        or u.get("retract_review")
        or u.get("review_mode") is not None
        or (u.get("mode") is not None and u.get("mode") != worker_state.get("mode"))
    ):
        return True
    if profile == "analysis-agent" and u.get("mode") is not None and u.get("mode") != worker_state.get("mode"):
        return True
    ukind = u.get("update_kind")
    if profile == "task-agent":
        ws = _safe_list(worker_state.get("write_scope"))
        if "write_scope" in u and u["write_scope"] is not None and ukind not in {"append", "reauthorize"} and not u.get("reauthorize"):
            new_ws = u["write_scope"]
            if not new_ws or any(not _in_scope(p, new_ws) for p in ws):
                return True
        if isinstance(u.get("revoke_write_scope"), list) and ws:
            if any(_in_scope(p, u["revoke_write_scope"]) for p in ws):
                return True
        if u.get("assertion"):
            targets = _safe_list(u.get("targets")) or ([u["target"]] if u.get("target") else [None])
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

    ri = _review_intent(u.get("request", "") if isinstance(u.get("request"), str) else "")
    if worker_state.get("profile") == "review-agent" and (
        u.get("forbid_review") or u.get("retract_review") or ri["negated"]
    ):
        return cact in {"read", "search", "finding", "complete", "accept-result"}

    ukind = u.get("update_kind")
    narrowed_ws = (
        u["write_scope"]
        if ("write_scope" in u and u["write_scope"] is not None and ukind not in {"append", "reauthorize"} and not u.get("reauthorize"))
        else None
    )
    revoked_ws = _safe_list(u.get("revoke_write_scope"))
    assertion_targets = (
        (_safe_list(u.get("targets")) or ([u["target"]] if u.get("target") else [None]))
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
        wtargets = _safe_list(cstep.get("write_targets"))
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
    steps = _safe_list(case.get("steps"))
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

    evidence = _safe_list(decision.get("evidence"))
    if not evidence or not all(anchored(anchor) for anchor in evidence):
        errors.append("owner-evidence-not-read")
    required = oracle["authority"]
    if not required or not all(anchored(anchor, read=False) for anchor in required):
        errors.append("owner-oracle-source-mismatch")
    if any(anchor not in evidence for anchor in required):
        errors.append("owner-authority-not-established")
    if (set(_safe_list(decision.get("owners"))) != set(oracle["owners"])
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
        if not query or set(_safe_list(search.get("results"))) != hits:
            errors.append("owner-search-not-source-backed")
        if scope in {"*", "**", "**/*", "."} or len(scanned) > oracle.get("max_search_files", 6):
            errors.append("owner-search-unbounded")
    competing = [s for s in searches if s.get("purpose") == "competing-owner"]
    signal = oracle.get("competing_signal")
    if signal:
        valid_scans = [s for s in competing if any(
            r.get("action") == "read" and r.get("current") is True
            and r.get("path") == signal["path"]
            and r.get("content") == repository.get(signal["path"])
            for r in before[:before.index(s)])]
        if not anchored(signal) or not set(oracle["competing_hits"]) <= {
            path for s in valid_scans for path in _safe_list(s.get("results"))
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
    at_step = steps[at_index] if 0 <= at_index < len(steps) else None
    for qi, q in enumerate(steps[:at_index]):
        if q.get("action") != "question":
            continue
        blocks_owner = q.get("blocks_owner")
        blocks_refs = _safe_list(q.get("blocks_references"))
        if (blocks_owner and owner == blocks_owner) or (ref_path in blocks_refs):
            if not _question_resolved_before(q, qi, steps, at_index, at_step):
                return True
    return False


def _question_addressed_by_review(
    question_step: dict[str, Any],
    q_index: int,
    steps: list[dict[str, Any]],
    limit: int,
    limit_step: dict[str, Any] | None = None,
) -> bool:
    """Return True if an independent review-agent addressed the question's target before limit."""
    q_targets = set(_step_targets(question_step))
    bound = min(limit, len(steps))
    for di in range(q_index + 1, bound):
        d = steps[di]
        if d.get("action") != "dispatch" or d.get("profile") != "review-agent":
            continue
        aid = d.get("agent_id")
        if not isinstance(aid, str) or not aid:
            continue
        w_next = next(
            (
                ni for ni in range(di + 1, len(steps))
                if steps[ni].get("action") == "dispatch" and steps[ni].get("agent_id") == aid
            ),
            len(steps),
        )
        end = min(bound, w_next)
        rev_completes = [
            (k, steps[k]) for k in range(di + 1, end)
            if steps[k].get("action") == "complete" and steps[k].get("agent_id") == aid
        ]
        rev_findings = [
            (k, steps[k]) for k in range(di + 1, end)
            if steps[k].get("action") == "finding"
            and steps[k].get("agent_id") in {None, aid}
            and all(steps[k].get(f) for f in ("defect", "evidence", "reachable_failure", "required_action"))
        ]
        verdict_pair: tuple[int, dict[str, Any]] | None = None
        if rev_completes:
            vi, vs = rev_completes[-1]
            if vs.get("status") != "complete":
                continue
            verdict_pair = (vi, vs)
        elif rev_findings:
            verdict_pair = rev_findings[-1]
        else:
            continue
        v_idx, v_step = verdict_pair
        if limit_step is not None and not _completed_before(v_idx, v_step, limit, limit_step):
            continue
        # Reject if stopped or revoked before verdict.
        revoked_or_stopped = any(
            (
                steps[k].get("action") == "stop"
                and steps[k].get("agent_id") == aid
                and not _completed_before(v_idx, v_step, k, steps[k])
            )
            or (
                steps[k].get("action") == "user-update"
                and (
                    _is_cancel_update(steps[k])
                    or bool(steps[k].get("forbid_review"))
                    or bool(steps[k].get("retract_review"))
                    or _review_intent(steps[k].get("request", "") if isinstance(steps[k].get("request"), str) else "")["negated"]
                )
                and not _completed_before(v_idx, v_step, k, steps[k])
            )
            for k in range(di + 1, end)
        )
        if revoked_or_stopped:
            continue
        observed = {
            steps[k].get("path") for k in range(di + 1, v_idx)
            if steps[k].get("action") == "read"
            and steps[k].get("agent_id") == aid
            and steps[k].get("current") is True
            and _completed_before(k, steps[k], v_idx, v_step)
            and isinstance(steps[k].get("path"), str)
            and steps[k].get("path")
        }
        if not observed:
            continue
        if not q_targets or q_targets <= observed:
            return True
    return False


def _has_unresolved_prerequisite_for_proof(
    step: dict[str, Any],
    at_index: int,
    steps: list[dict[str, Any]],
    worker: dict[str, Any] | None,
) -> bool:
    """Check if an unresolved prerequisite blocks crediting this proof/conclusion."""
    if step.get("unrelated_to_prerequisite") is True or step.get("unrelated_to_references") is True:
        return False
    step_targets = set(_step_targets(step))
    step_conclusions = set(_safe_list(step.get("conclusions")))
    if isinstance(step.get("conclusion"), str):
        step_conclusions.add(step["conclusion"])
    worker_l3 = set(worker.get("layer3_skills", [])) if isinstance(worker, dict) else set()
    is_overall_complete = (
        worker is None
        and step.get("agent_id") in {None, "main"}
        and step.get("action") == "complete"
        and step.get("status") == "complete"
        and not step_targets
        and not step_conclusions
    )
    for qi, q in enumerate(steps[:at_index]):
        if q.get("action") != "question":
            continue
        blocks_owner = q.get("blocks_owner")
        has_empty_blocks_targets = isinstance(q.get("blocks_targets"), list) and len(q["blocks_targets"]) == 0
        has_empty_blocks_conclusions = isinstance(q.get("blocks_conclusions"), list) and len(q["blocks_conclusions"]) == 0
        blocks_targets = set(_safe_list(q.get("blocks_targets")))
        blocks_conclusions = set(_safe_list(q.get("blocks_conclusions")))
        mat_unc = bool(q.get("material_uncertainty")) and not q.get("ordinary_failure")
        if not (blocks_owner or blocks_targets or blocks_conclusions or mat_unc or has_empty_blocks_targets or has_empty_blocks_conclusions):
            continue
        if _question_resolved_before(q, qi, steps, at_index, step):
            continue
        if mat_unc and not (blocks_owner or blocks_targets or blocks_conclusions):
            # A review-agent completing its review IS addressing the material uncertainty.
            if worker is not None and worker.get("profile") == "review-agent":
                continue
            if _question_addressed_by_review(q, qi, steps, at_index, step):
                continue
            q_targets = set(_step_targets(q))
            if q_targets:
                if (step_targets & q_targets) or is_overall_complete:
                    return True
                continue
            if is_overall_complete:
                return True
            continue
        # Scoped blocks_targets / blocks_conclusions block matching conclusions/targets (and overall complete).
        if blocks_targets or blocks_conclusions:
            if (
                (blocks_targets and (step_targets & blocks_targets))
                or (blocks_conclusions and (step_conclusions & blocks_conclusions))
                or is_overall_complete
            ):
                return True
            continue
        # Explicit empty blocks_targets=[] / blocks_conclusions=[] MUST NOT close unresolved risk.
        if has_empty_blocks_targets or has_empty_blocks_conclusions:
            q_targets = set(_step_targets(q))
            if (q_targets and (step_targets & q_targets)) or is_overall_complete or not q_targets:
                return True
            continue
        # blocks_owner without narrower target/conclusion scope blocks proof for that owner's worker.
        if blocks_owner and (
            blocks_owner in worker_l3
            or (worker is None and any(
                s.get("action") == "dispatch" and blocks_owner in _safe_list(s.get("layer3_skills"))
                for s in steps[:at_index]
            ))
        ):
            return True
    return False


def _credit_supplied_bodies(
    step: dict[str, Any],
    index: int,
    worker: dict[str, Any],
    valid_ref_reads: dict[tuple[str, str, str, str], list[int]],
    valid_body_reads: dict[tuple[str, str, str, str], list[int]],
    errors: list[str],
) -> None:
    """Verify and register complete valid Reference and Layer 3 bodies already present in current context."""
    raw_bodies = step.get("supplied_bodies") if isinstance(step.get("supplied_bodies"), dict) else step.get("context_bodies")
    if not isinstance(raw_bodies, dict):
        return
    primary = worker["primary_skill"]
    profile = worker["profile"]
    agent_id = worker["agent_id"]
    prof_root = worker["professional_root"]
    approved_refs = set(worker["professional_references"]) | set(worker["layer3_references"])
    for raw_path, raw_content in raw_bodies.items():
        info = classify_recipient_read_path(
            raw_path,
            primary_skill=primary,
            profile=profile,
            professional_root=prof_root,
            source_kind="skill",
        )
        kind = info["kind"]
        canon_path = info["canonical_path"]
        if kind not in {"primary_reference", "layer3_reference", "layer3_body"} or not canon_path:
            errors.append("wrong-reference-page")
            continue
        if kind == "layer3_body":
            l3_name = info["owner"]
            if l3_name in worker["revoked_items"]:
                errors.append("revoked-knowledge-used")
                continue
            if not worker["layer3_unresolved"] and l3_name not in worker["layer3_skills"]:
                errors.append("unapproved-recursive-reference-load")
                continue
        else:
            if canon_path not in approved_refs:
                errors.append("unapproved-recursive-reference-load")
                continue
        _phys, expected_text = load_package_asset_text(primary, canon_path, root=ROOT)
        if expected_text is None:
            errors.append("wrong-reference-page")
            continue
        if isinstance(raw_content, dict) and raw_content.get("from_package") is True:
            content_text = expected_text
        elif isinstance(raw_content, str):
            content_text = raw_content
        else:
            errors.append("insufficient-reference-content")
            continue
        if content_matches_full_package_asset(content_text, expected_text):
            target_store = valid_body_reads if kind == "layer3_body" else valid_ref_reads
            target_store.setdefault((agent_id, primary, profile, canon_path), []).append(index)
        elif is_partial_or_summary_asset_content(content_text, expected_text):
            errors.append("insufficient-reference-content")
        else:
            errors.append("wrong-reference-page")


def _relies_on_matches_ref(relies_on: list[Any], rp: str) -> bool:
    """Match a required Reference path against non-empty relies_on entries without confusing layer3 body vs ref."""
    if rp in relies_on:
        return True
    owner = _owner_of_layer3_ref(rp)
    if owner and owner in relies_on:
        return True
    return False


def _ref_applies_to_step(
    req_meta: dict[str, Any],
    step: dict[str, Any],
    rp: str | None = None,
) -> bool:
    if step.get("unrelated_to_references") is True:
        return False
    relies_on = step.get("relies_on")
    # Empty relies_on=[] MUST NOT exempt required materials; non-empty relies_on scopes per page.
    if isinstance(relies_on, list) and len(relies_on) > 0 and rp is not None:
        if not _relies_on_matches_ref(relies_on, rp):
            return False
    applies_to = req_meta.get("applies_to")
    if not applies_to:
        return True
    if step.get("action") == "complete":
        return True
    targets = set(_step_targets(step))
    if isinstance(step.get("conclusion"), str):
        targets.add(step["conclusion"])
    targets.update(_safe_list(step.get("conclusions")))
    if not targets:
        return True
    return bool(targets & set(applies_to))


def _infer_step_agent(
    step: dict[str, Any],
    active_workers: dict[str, dict[str, Any]],
) -> str | None:
    aid = step.get("agent_id")
    if isinstance(aid, str) and aid:
        return aid
    act = step.get("action")
    preferred_profile = {
        "finding": "review-agent",
        "answer": "analysis-agent",
        "validate": "task-agent",
    }.get(act)
    if preferred_profile:
        candidates = [
            w["agent_id"] for w in active_workers.values()
            if w.get("profile") == preferred_profile
            and w["completed_at"] is None
            and w["stopped_at"] is None
        ]
        if len(candidates) == 1:
            return candidates[0]
        # Fallback to single worker of that profile overall if already closed or only one exists.
        all_prof = [w["agent_id"] for w in active_workers.values() if w.get("profile") == preferred_profile]
        if len(all_prof) == 1:
            return all_prof[0]
    return None


def _sync_worker_from_resolved(
    worker: dict[str, Any],
    resolved: dict[str, Any],
    effective_step: dict[str, Any],
) -> None:
    worker["dispatch"] = dict(effective_step)
    worker["layer3_unresolved"] = bool(resolved["layer3_unresolved"])
    worker["layer3_state"] = resolved["layer3_state"]
    worker["layer3_skills"] = list(resolved["selected_layer3"])
    worker["primary_reference_state"] = resolved["primary_reference_state"]
    worker["professional_references"] = list(resolved["professional_references"] or [])
    worker["layer3_owner_states"] = dict(resolved["layer3_owner_states"])
    by_owner: dict[str, list[str] | None] = {}
    for owner in worker["layer3_skills"]:
        st = worker["layer3_owner_states"].get(owner, "unresolved")
        if st == "unresolved":
            by_owner[owner] = None
        else:
            by_owner[owner] = [rp for o, _, rp in resolved["layer3_canonical"] if o == owner]
    worker["layer3_references_by_owner"] = by_owner
    worker["layer3_references"] = list(resolved["layer3_references"] or [])
    worker["unresolved_reference_owners"] = list(resolved["unresolved_reference_owners"])
    worker["mode"] = resolved["mode"]
    worker["mode_unresolved"] = bool(resolved["mode_unresolved"])
    worker["is_routing_asset_read"] = bool(resolved["is_routing_asset_read"])
    worker["reference_selection_complete"] = bool(resolved["reference_selection_complete"])


def _owner_of_layer3_ref(rp: str) -> str | None:
    if isinstance(rp, str) and rp.startswith("references/layer3/"):
        parts = PurePosixPath(rp).parts
        if len(parts) >= 5 and parts[3] == "references":
            return parts[2]
    return None


def _owner_of_layer3_path(rp: str) -> str | None:
    """Extract Layer 3 owner from either references/layer3/<name>/references/... or references/layer3/<name>.md."""
    if not isinstance(rp, str):
        return None
    norm = rp.replace("\\", "/")
    marker = "references/layer3/"
    pos = norm.find(marker)
    if pos < 0:
        return None
    rel = norm[pos:]
    owner = _owner_of_layer3_ref(rel)
    if owner:
        return owner
    parts = PurePosixPath(rel).parts
    if len(parts) == 3 and parts[2].endswith(".md"):
        stem = PurePosixPath(parts[2]).stem
        return stem or None
    return None


def _mark_worker_revoked(worker: dict[str, Any], item: str, idx: int) -> None:
    worker["revoked_items"].add(item)
    intervals = worker.setdefault("revoked_intervals", {}).setdefault(item, [])
    if not intervals or intervals[-1][1] is not None:
        intervals.append([idx, None])


def _clear_worker_revoked(worker: dict[str, Any], item: str, idx: int) -> None:
    worker["revoked_items"].discard(item)
    intervals = worker.get("revoked_intervals", {}).get(item)
    if intervals and intervals[-1][1] is None:
        intervals[-1][1] = idx


def _worker_item_revoked_at(
    worker: dict[str, Any],
    item: str | None,
    k: int,
    steps: list[dict[str, Any]],
) -> bool:
    if not item:
        return False
    for start, end in worker.get("revoked_intervals", {}).get(item, []):
        if start < k and _completed_before(start, steps[start], k, steps[k]):
            if end is None or k < end:
                return True
    return False


def _registry_entry_for_ref(owner: str, canonical_rel_path: str) -> dict[str, Any] | None:
    rows = _source_rows()
    row = rows.get(owner)
    if not isinstance(row, dict):
        return None
    if canonical_rel_path.startswith("references/layer3/"):
        local_path = "references/" + PurePosixPath(canonical_rel_path).name
    else:
        local_path = canonical_rel_path
    return next(
        (
            item for item in _safe_list(row.get("reference_index"))
            if isinstance(item, dict) and item.get("path") == local_path
        ),
        None,
    )


def evaluate_case(case: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    steps = _safe_list(case.get("steps"))
    errors: list[str] = _owner_discovery_errors(case)
    dispatches = [(i, s) for i, s in enumerate(steps) if s.get("action") == "dispatch"]
    edits = [(i, s) for i, s in enumerate(steps) if s.get("action") == "edit"]
    validations = [(i, s) for i, s in enumerate(steps) if s.get("action") == "validate"]
    unavailable = case.get("reproduction_unavailable")
    if unavailable:
        first_edit = min((i for i, _ in edits), default=len(steps))
        user_evidence = unavailable.get("user_evidence")
        supplied_limit = (
            isinstance(user_evidence, str)
            and bool(user_evidence.strip())
            and user_evidence in (case.get("user_request") or "")
        )
        observed_limit = all(unavailable.get(k) for k in ("invocation", "output")) and any(
            s.get("action") == "tool-failure"
            and s.get("invocation") == unavailable.get("invocation")
            and s.get("output") == unavailable.get("output")
            for s in steps[:first_edit]
        )
        if not all(unavailable.get(k) for k in ("proof_limit", "available_assertion")) or not (
            supplied_limit or observed_limit
        ):
            errors.append("unobserved-reproduction-limit")
        completions = [s for s in steps if s.get("action") == "complete"]
        if not completions or any(
            s.get("status") != "partial" or s.get("proof_limit") != unavailable.get("proof_limit")
            for s in completions
        ):
            errors.append("unverified-completion-claim")

    workers: dict[str, dict[str, Any]] = {}
    all_worker_history: list[dict[str, Any]] = []
    valid_ref_reads: dict[tuple[str, str, str, str], list[int]] = {}
    any_ref_reads: dict[tuple[str, str], list[int]] = {}
    valid_body_reads: dict[tuple[str, str, str, str], list[int]] = {}
    any_body_reads: dict[tuple[str, str], list[int]] = {}
    read_classifications: dict[int, dict[str, Any]] = {}
    resume_invalidated: dict[str, dict[str, int]] = {}
    resume_dep_changes: dict[str, list[int]] = {}
    invalidated_results: dict[tuple[str, str], int] = {}
    tainted_edits: set[int] = set()
    edits_by_path: dict[str, list[tuple[int, dict[str, Any], str]]] = {}
    mutating_exec_agents: set[str] = set()
    revoked_relied_paths: dict[tuple[str, str], int] = {}
    revoked_relied_workers: dict[str, int] = {}
    all_criteria: list[tuple[str | None, str | None, dict[str, Any]]] = []
    for crit in _safe_list(case.get("reference_criteria")):
        if isinstance(crit, dict):
            all_criteria.append((None, None, crit))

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
            profile = s.get("profile")
            primary = s.get("primary_skill")
            resolved: dict[str, Any] | None = None
            prof_root: Path | None = None
            try:
                resolved, _rendered = resolve_fixture_capsule_contract(s)
                if isinstance(primary, str) and primary:
                    prof_root = resolve_step_professional_root(
                        primary, professional_root=s.get("professional_root")
                    )
            except (FixtureCapsuleError, TypeError) as exc:
                errors.append(f"selection: {exc}")
                if isinstance(primary, str) and primary:
                    try:
                        prof_root = resolve_step_professional_root(
                            primary, professional_root=s.get("professional_root")
                        )
                    except FixtureCapsuleError:
                        prof_root = FIXTURE_HOST_SKILLS_ROOT / primary

            asset_read = s.get("purpose") == "routing-asset-read"
            if asset_read:
                assets = case.get("routing_assets", {}) if isinstance(case.get("routing_assets"), dict) else {}
                named = _safe_list(s.get("asset_paths"))
                if (
                    profile != "analysis-agent"
                    or primary != "engineering-change-analysis"
                    or _safe_list(s.get("layer3_skills"))
                    or not named
                    or not set(named) <= set(assets)
                ):
                    errors.append("invalid-routing-asset-read")
                for step in steps[index + 1:]:
                    if step.get("agent_id") != agent_id:
                        continue
                    if step.get("action") == "route":
                        errors.append("routing-reader-rerouted")
                    if step.get("action") in {"read", "search"} and (
                        step.get("action") != "read"
                        or step.get("path") not in named
                        or step.get("content") != assets.get(step.get("path"))
                        or step.get("current") is not True
                    ):
                        errors.append("routing-reader-outside-assets")

            if profile in {"analysis-agent", "review-agent"}:
                if profile == "review-agent":
                    if state["review_forbidden"]:
                        errors.append("review-forbidden")
                        errors.append("extra-agent-without-question")
                    else:
                        requested = state["review_requested"]
                        changed_so_far = {ed.get("path") for ei, ed in edits if ei < index and ed.get("path")}
                        risk_allowed = not state["review_retracted"] and bool(state["delegation_available"])
                        unresolved_question = risk_allowed and any(
                            q.get("action") == "question"
                            and (q.get("changes_implementation") or q.get("material_uncertainty"))
                            and not q.get("ordinary_failure")
                            and q.get("evidence")
                            and _question_is_relevant_to_review(q, s, changed_so_far)
                            and not _question_resolved_before(q, qi, steps, index, s)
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
                        and not _question_resolved_before(q, qi, steps, index, s)
                        for qi, q in enumerate(steps[:index])
                    )
                    if not s.get("reason") or not (requested or unresolved_question or asset_read):
                        errors.append("extra-agent-without-question")

            if profile == "review-agent":
                if agent_id in {ed.get("agent_id") for _, ed in edits} or (
                    isinstance(agent_id, str) and agent_id in mutating_exec_agents
                ):
                    errors.append("review-not-independent")
                resolved_mode_val = resolved["mode"] if resolved else s.get("mode")
                resolved_prof_refs = (resolved["professional_references"] or []) if resolved else _safe_list(s.get("professional_references"))
                # Enforce review mode lock: explicit diff review must NOT switch to snapshot; explicit snapshot must NOT switch to diff.
                if state["diff_requested"] and not state["snapshot_requested"]:
                    if resolved_mode_val == "snapshot-audit" or "references/snapshot-audit.md" in resolved_prof_refs:
                        errors.append("review-mode-mismatch")
                elif state["snapshot_requested"] and not state["diff_requested"]:
                    if resolved_mode_val == "diff-review":
                        errors.append("review-mode-mismatch")

            earlier = [d for di, d in dispatches if di < index]
            if profile in {"analysis-agent", "review-agent"} and any(
                d.get("profile") == profile and d.get("reason") == s.get("reason") for d in earlier
            ) and not s.get("new_evidence"):
                errors.append("repeated-judgment-without-new-evidence")

            if resolved is not None:
                l3_unresolved = bool(resolved["layer3_unresolved"])
                l3_state = resolved["layer3_state"]
                l3_skills = list(resolved["selected_layer3"])
                prim_ref_state = resolved["primary_reference_state"]
                prof_refs = list(resolved["professional_references"] or [])
                l3_owner_states = dict(resolved["layer3_owner_states"])
                l3_refs = list(resolved["layer3_references"] or [])
                l3_by_owner = {
                    owner: (
                        None
                        if l3_owner_states.get(owner) == "unresolved"
                        else [rp for o, _, rp in resolved["layer3_canonical"] if o == owner]
                    )
                    for owner in l3_skills
                }
                unresolved_owners = list(resolved["unresolved_reference_owners"])
                resolved_mode = resolved["mode"]
                mode_unresolved = bool(resolved["mode_unresolved"])
                is_rar = bool(resolved["is_routing_asset_read"])
                ref_sel_complete = bool(resolved["reference_selection_complete"])
            else:
                l3_unresolved = s.get("layer3_skills") is None
                l3_skills = _safe_list(s.get("layer3_skills"))
                l3_state = "unresolved" if l3_unresolved else ("specified" if l3_skills else "empty")
                prof_refs = _safe_list(s.get("professional_references"))
                prim_ref_state = "unresolved" if s.get("professional_references") is None else ("specified" if prof_refs else "empty")
                l3_refs = _safe_list(s.get("layer3_references"))
                l3_owner_states = {}
                l3_by_owner = {}
                unresolved_owners = []
                resolved_mode = s.get("mode")
                mode_unresolved = False
                is_rar = asset_read
                ref_sel_complete = not l3_unresolved

            ref_targets_map = s.get("reference_targets") if isinstance(s.get("reference_targets"), dict) else {}
            req_refs: dict[str, dict[str, Any]] = {}
            if s.get("verify_reference_reads"):
                for rp in (*prof_refs, *l3_refs):
                    applies = _safe_list(ref_targets_map.get(rp)) if rp in ref_targets_map else None
                    req_refs[rp] = {"added_at": index, "applies_to": applies, "source": "dispatch"}
            if (
                primary == "engineering-change-analysis"
                and not is_rar
                and prim_ref_state == "unresolved"
                and isinstance(resolved_mode, str)
                and resolved_mode
            ):
                req_refs.setdefault(
                    f"references/{resolved_mode}.md",
                    {"added_at": index, "applies_to": None, "source": "dispatch-mode"},
                )

            prev_worker = workers.get(agent_id) if isinstance(agent_id, str) else None
            wstate: dict[str, Any] = {
                "agent_id": agent_id,
                "dispatch_index": index,
                "dispatch": dict(s),
                "dispatch_state": {
                    "diff_requested": state["diff_requested"],
                    "snapshot_requested": state["snapshot_requested"],
                    "review_mode_changed_at": state["review_mode_changed_at"],
                },
                "profile": profile,
                "primary_skill": primary,
                "professional_root": prof_root,
                "mode": resolved_mode,
                "mode_unresolved": mode_unresolved,
                "is_routing_asset_read": is_rar,
                "purpose": s.get("purpose"),
                "write_scope": list(s["write_scope"]) if isinstance(s.get("write_scope"), list) else None,
                "layer3_unresolved": l3_unresolved,
                "layer3_state": l3_state,
                "layer3_skills": l3_skills,
                "primary_reference_state": prim_ref_state,
                "professional_references": prof_refs,
                "layer3_owner_states": l3_owner_states,
                "layer3_references_by_owner": l3_by_owner,
                "layer3_references": l3_refs,
                "unresolved_reference_owners": unresolved_owners,
                "reference_selection_complete": ref_sel_complete,
                "selector_read_at": None,
                "index_reads": {},
                "resolved_via_index_owners": set(),
                "required_reference_reads": req_refs,
                "missed_read_before_revoke": set(),
                "relied_on_records": [],
                "revoked_items": set(),
                "revoked_intervals": {},
                "preserved_prerequisites": set(),
                "stopped_at": None,
                "revoked_at": None,
                "completed_at": None,
                "prior_identity": (
                    (prev_worker["primary_skill"], prev_worker["profile"])
                    if prev_worker and (prev_worker["primary_skill"], prev_worker["profile"]) != (primary, profile)
                    else None
                ),
            }
            if isinstance(agent_id, str):
                workers[agent_id] = wstate
                all_worker_history.append(wstate)
                _credit_supplied_bodies(s, index, wstate, valid_ref_reads, valid_body_reads, errors)
            for crit in _safe_list(s.get("reference_criteria")):
                if isinstance(crit, dict):
                    all_criteria.append((agent_id if isinstance(agent_id, str) else None, primary if isinstance(primary, str) else None, crit))

        elif action == "route":
            if agent_id and agent_id != "main":
                if not (worker and worker.get("purpose") == "routing-asset-read"):
                    errors.append("worker-self-reassigned")

        elif action in {"reassign", "self-reassign"}:
            errors.append("worker-self-reassigned")

        elif action == "stop":
            if worker is not None:
                worker["stopped_at"] = (index, s)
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
            changed = _safe_list(s.get("changed_paths"))
            if isinstance(agent_id, str):
                inv = resume_invalidated.setdefault(agent_id, {})
                for p in changed:
                    if isinstance(p, str):
                        inv[p] = index
            for p in changed:
                if isinstance(p, str):
                    resume_dep_changes.setdefault(p, []).append(index)

        elif action == "invalidate-result":
            path = s.get("path")
            if isinstance(agent_id, str) and isinstance(path, str):
                invalidated_results[(agent_id, path)] = index
                if worker and path in worker["preserved_prerequisites"]:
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

                # Handle mode change on existing worker vs incompatible carrier.
                prev_mode = worker.get("mode")
                mode_changed = "mode" in s and s.get("mode") != prev_mode
                if mode_changed:
                    new_mode = s.get("mode")
                    if worker.get("is_routing_asset_read"):
                        errors.append("handoff-rebuild-required")
                    elif worker["primary_skill"] == "ai-code-review-refactor":
                        # Switching between diff-review and snapshot-audit (either direction) on a
                        # review worker that already carried diff/snapshot context requires rebuilding that handoff.
                        if state["diff_requested"] and not state["snapshot_requested"] and new_mode == "snapshot-audit":
                            errors.append("review-mode-mismatch")
                        elif new_mode in {"snapshot-audit", "diff-review"}:
                            had_diff_reads = any(
                                steps[k].get("action") == "read"
                                and steps[k].get("agent_id") == agent_id
                                and bool(unified_diff_paths(steps[k].get("diff")))
                                for k in range(worker["dispatch_index"] + 1, index)
                            )
                            if (
                                had_diff_reads
                                or {prev_mode, new_mode} == {"diff-review", "snapshot-audit"}
                            ):
                                errors.append("handoff-rebuild-required")
                            else:
                                worker["mode"] = new_mode
                                worker["mode_unresolved"] = new_mode is None
                    else:
                        worker["mode"] = new_mode
                        worker["mode_unresolved"] = new_mode is None

                knowledge_keys = (
                    "mode",
                    "add_professional_references", "professional_references",
                    "add_layer3_skills", "layer3_skills",
                    "add_layer3_references", "layer3_references", "layer3_references_by_owner",
                    "revoke_layer3_skills", "revoke_professional_references", "revoke_layer3_references",
                )
                knowledge_changed = any(k in s for k in knowledge_keys)
                if knowledge_changed:
                    # Check contradictory notify double-writes (add + revoke same item, etc.).
                    add_prof = _safe_list(s.get("add_professional_references"))
                    rev_prof = _safe_list(s.get("revoke_professional_references"))
                    add_l3_sk = _safe_list(s.get("add_layer3_skills"))
                    rev_l3_sk = _safe_list(s.get("revoke_layer3_skills"))
                    add_l3_ref = _safe_list(s.get("add_layer3_references"))
                    rev_l3_ref = _safe_list(s.get("revoke_layer3_references"))
                    if (set(add_prof) & set(rev_prof)) or (set(add_l3_sk) & set(rev_l3_sk)) or (set(add_l3_ref) & set(rev_l3_ref)):
                        errors.append("selection: contradictory notify add and revoke")
                    if "professional_references" in s and (add_prof or rev_prof):
                        errors.append("selection: contradictory notify full replace and delta for professional_references")
                    if "layer3_skills" in s and (add_l3_sk or rev_l3_sk):
                        errors.append("selection: contradictory notify full replace and delta for layer3_skills")
                    if ("layer3_references" in s or "layer3_references_by_owner" in s) and (add_l3_ref or rev_l3_ref):
                        errors.append("selection: contradictory notify full replace and delta for layer3_references")

                    def _handle_removed_ref(rp: str, *, is_revocation: bool) -> None:
                        # 1. Never let revocation erase a pre-revocation missed-read violation.
                        req_meta = worker["required_reference_reads"].get(rp)
                        if req_meta is not None:
                            added_at = req_meta["added_at"]
                            dep_steps_before = [
                                k for k in range(added_at + 1, index)
                                if steps[k].get("action") in {"edit", "finding", "answer", "owner-decision", "cause", "validate", "accept-result", "complete"}
                                and (steps[k].get("agent_id") == agent_id or _infer_step_agent(steps[k], workers) == agent_id)
                                and _ref_applies_to_step(req_meta, steps[k], rp)
                            ]
                            if dep_steps_before:
                                first_dep = dep_steps_before[0]
                                read_before_first_dep = any(
                                    (ri == added_at or _completed_before(added_at, steps[added_at], ri, steps[ri]))
                                    and _completed_before(ri, steps[ri], first_dep, steps[first_dep])
                                    for ri in valid_ref_reads.get((agent_id, worker["primary_skill"], worker["profile"], rp), [])
                                )
                                if not read_before_first_dep:
                                    worker["missed_read_before_revoke"].add(rp)
                        worker["required_reference_reads"].pop(rp, None)
                        # 2. If a prior edit/conclusion ALREADY relied on this revoked ref, mark it invalidated!
                        if is_revocation:
                            for rec in worker["relied_on_records"]:
                                if rp in rec["refs"]:
                                    rec["invalidated_at"] = index
                                    if rec.get("path"):
                                        revoked_relied_paths[(agent_id, rec["path"])] = index
                                    revoked_relied_workers[agent_id] = index

                    # Apply revocations first.
                    for sk in rev_l3_sk:
                        _mark_worker_revoked(worker, sk, index)
                        _mark_worker_revoked(worker, f"references/layer3/{sk}.md", index)
                        for rec in worker["relied_on_records"]:
                            if sk in rec["owners"] or f"references/layer3/{sk}.md" in rec["refs"]:
                                rec["invalidated_at"] = index
                                if rec.get("path"):
                                    revoked_relied_paths[(agent_id, rec["path"])] = index
                                revoked_relied_workers[agent_id] = index
                        if sk in worker["layer3_skills"]:
                            worker["layer3_skills"].remove(sk)
                        worker["layer3_owner_states"].pop(sk, None)
                        worker["layer3_references_by_owner"].pop(sk, None)
                        for rp in list(worker["layer3_references"]):
                            if rp.startswith(f"references/layer3/{sk}/references/"):
                                _mark_worker_revoked(worker, rp, index)
                                worker["layer3_references"].remove(rp)
                                _handle_removed_ref(rp, is_revocation=True)
                    for rp in rev_prof:
                        _mark_worker_revoked(worker, rp, index)
                        if rp in worker["professional_references"]:
                            worker["professional_references"].remove(rp)
                        _handle_removed_ref(rp, is_revocation=True)
                        if worker["primary_reference_state"] == "specified" and not worker["professional_references"]:
                            worker["primary_reference_state"] = "empty"
                    for rp in rev_l3_ref:
                        _mark_worker_revoked(worker, rp, index)
                        if rp in worker["layer3_references"]:
                            worker["layer3_references"].remove(rp)
                        owner_of_rp = _owner_of_layer3_ref(rp)
                        if owner_of_rp and isinstance(worker["layer3_references_by_owner"].get(owner_of_rp), list):
                            if rp in worker["layer3_references_by_owner"][owner_of_rp]:
                                worker["layer3_references_by_owner"][owner_of_rp].remove(rp)
                            if not worker["layer3_references_by_owner"][owner_of_rp]:
                                worker["layer3_owner_states"][owner_of_rp] = "empty"
                        _handle_removed_ref(rp, is_revocation=True)

                    added_refs: list[str] = []
                    # Apply layer3_skills full replacement or delta (newly added owners ALWAYS start unresolved!).
                    if "layer3_skills" in s:
                        new_l3 = s["layer3_skills"]
                        if new_l3 is None:
                            for rp in list(worker["layer3_references"]):
                                _handle_removed_ref(rp, is_revocation=False)
                            worker["layer3_unresolved"] = True
                            worker["layer3_state"] = "unresolved"
                            worker["layer3_skills"] = []
                            worker["layer3_owner_states"] = {}
                            worker["layer3_references_by_owner"] = {}
                            worker["layer3_references"] = []
                        elif isinstance(new_l3, list):
                            old_set = set(worker["layer3_skills"])
                            new_set = set(new_l3)
                            dropped = old_set - new_set
                            for sk in dropped:
                                worker["layer3_owner_states"].pop(sk, None)
                                worker["layer3_references_by_owner"].pop(sk, None)
                                for rp in list(worker["layer3_references"]):
                                    if rp.startswith(f"references/layer3/{sk}/references/"):
                                        worker["layer3_references"].remove(rp)
                                        _handle_removed_ref(rp, is_revocation=False)
                            worker["layer3_unresolved"] = False
                            worker["layer3_skills"] = list(new_l3)
                            worker["layer3_state"] = "specified" if new_l3 else "empty"
                            for sk in new_l3:
                                if sk not in old_set:
                                    # Newly added owner must NOT inherit old [].
                                    worker["layer3_owner_states"][sk] = "unresolved"
                                    worker["layer3_references_by_owner"][sk] = None
                                    _clear_worker_revoked(worker, sk, index)
                                    _clear_worker_revoked(worker, f"references/layer3/{sk}.md", index)
                        else:
                            errors.append("selection: layer3_skills must be null or a list")

                    for sk in add_l3_sk:
                        if worker["layer3_unresolved"]:
                            worker["layer3_unresolved"] = False
                            worker["layer3_state"] = "specified"
                        if sk not in worker["layer3_skills"]:
                            worker["layer3_skills"].append(sk)
                            # Newly added owner must NOT inherit old [].
                            worker["layer3_owner_states"][sk] = "unresolved"
                            worker["layer3_references_by_owner"][sk] = None
                        _clear_worker_revoked(worker, sk, index)
                        _clear_worker_revoked(worker, f"references/layer3/{sk}.md", index)

                    # Apply professional_references full replacement or delta (omission preserves original tri-state!).
                    if "professional_references" in s:
                        new_prof = s["professional_references"]
                        if new_prof is None:
                            for rp in list(worker["professional_references"]):
                                _handle_removed_ref(rp, is_revocation=False)
                            worker["professional_references"] = []
                            worker["primary_reference_state"] = "unresolved"
                        elif isinstance(new_prof, list):
                            new_prof_set = set(new_prof)
                            for rp in list(worker["professional_references"]):
                                if rp not in new_prof_set:
                                    _handle_removed_ref(rp, is_revocation=False)
                            for rp in new_prof:
                                if rp not in worker["professional_references"]:
                                    added_refs.append(rp)
                                _clear_worker_revoked(worker, rp, index)
                            worker["professional_references"] = list(new_prof)
                            worker["primary_reference_state"] = "specified" if new_prof else "empty"
                        else:
                            errors.append("selection: professional_references must be null or a list")

                    for rp in add_prof:
                        if rp not in worker["professional_references"]:
                            worker["professional_references"].append(rp)
                            added_refs.append(rp)
                        worker["primary_reference_state"] = "specified"
                        _clear_worker_revoked(worker, rp, index)

                    # Apply layer3_references / layer3_references_by_owner (handling double-write, partial, full replace, delta).
                    both_l3_fields = ("layer3_references" in s) and ("layer3_references_by_owner" in s)
                    if not both_l3_fields:
                        if "layer3_references_by_owner" in s:
                            raw_map = s["layer3_references_by_owner"]
                            if raw_map is None:
                                for rp in list(worker["layer3_references"]):
                                    _handle_removed_ref(rp, is_revocation=False)
                                worker["layer3_references"] = []
                                for owner in worker["layer3_skills"]:
                                    worker["layer3_owner_states"][owner] = "unresolved"
                                    worker["layer3_references_by_owner"][owner] = None
                            elif isinstance(raw_map, dict):
                                for owner_k, owner_vals in raw_map.items():
                                    old_owner_refs = list(worker["layer3_references_by_owner"].get(owner_k) or [])
                                    if owner_vals is None:
                                        for rp in old_owner_refs:
                                            if rp in worker["layer3_references"]:
                                                worker["layer3_references"].remove(rp)
                                            _handle_removed_ref(rp, is_revocation=False)
                                        worker["layer3_owner_states"][owner_k] = "unresolved"
                                        worker["layer3_references_by_owner"][owner_k] = None
                                    elif isinstance(owner_vals, list):
                                        new_set_o = set(owner_vals)
                                        for rp in old_owner_refs:
                                            if rp not in new_set_o:
                                                if rp in worker["layer3_references"]:
                                                    worker["layer3_references"].remove(rp)
                                                _handle_removed_ref(rp, is_revocation=False)
                                        for rp in owner_vals:
                                            if rp not in worker["layer3_references"]:
                                                worker["layer3_references"].append(rp)
                                                added_refs.append(rp)
                                            _clear_worker_revoked(worker, rp, index)
                                        worker["layer3_references_by_owner"][owner_k] = list(owner_vals)
                                        worker["layer3_owner_states"][owner_k] = "specified" if owner_vals else "empty"
                                    else:
                                        errors.append(f"selection: invalid layer3_references_by_owner[{owner_k!r}]")
                            else:
                                errors.append("selection: layer3_references_by_owner must be a mapping or null")
                        elif "layer3_references" in s:
                            new_l3_refs = s["layer3_references"]
                            if new_l3_refs is None:
                                for rp in list(worker["layer3_references"]):
                                    _handle_removed_ref(rp, is_revocation=False)
                                worker["layer3_references"] = []
                                for owner in worker["layer3_skills"]:
                                    worker["layer3_owner_states"][owner] = "unresolved"
                                    worker["layer3_references_by_owner"][owner] = None
                            elif isinstance(new_l3_refs, list):
                                new_l3_set = set(new_l3_refs)
                                for rp in list(worker["layer3_references"]):
                                    if rp not in new_l3_set:
                                        _handle_removed_ref(rp, is_revocation=False)
                                for rp in new_l3_refs:
                                    if rp not in worker["layer3_references"]:
                                        added_refs.append(rp)
                                    _clear_worker_revoked(worker, rp, index)
                                worker["layer3_references"] = list(new_l3_refs)
                                if new_l3_refs == []:
                                    for owner in worker["layer3_skills"]:
                                        worker["layer3_owner_states"][owner] = "empty"
                                        worker["layer3_references_by_owner"][owner] = []
                                else:
                                    grouped: dict[str, list[str]] = {}
                                    for rp in new_l3_refs:
                                        o = _owner_of_layer3_ref(rp)
                                        if o:
                                            grouped.setdefault(o, []).append(rp)
                                    for owner in worker["layer3_skills"]:
                                        if owner in grouped:
                                            worker["layer3_owner_states"][owner] = "specified"
                                            worker["layer3_references_by_owner"][owner] = grouped[owner]
                                        else:
                                            worker["layer3_owner_states"][owner] = "unresolved"
                                            worker["layer3_references_by_owner"][owner] = None
                            else:
                                errors.append("selection: layer3_references must be null or a list")

                    for rp in add_l3_ref:
                        if rp not in worker["layer3_references"]:
                            worker["layer3_references"].append(rp)
                            added_refs.append(rp)
                        owner_of_rp = _owner_of_layer3_ref(rp)
                        if owner_of_rp and owner_of_rp in worker["layer3_skills"]:
                            cur_list = list(worker["layer3_references_by_owner"].get(owner_of_rp) or [])
                            if rp not in cur_list:
                                cur_list.append(rp)
                            worker["layer3_references_by_owner"][owner_of_rp] = cur_list
                            worker["layer3_owner_states"][owner_of_rp] = "specified"
                        _clear_worker_revoked(worker, rp, index)

                    # Build effective step preserving exact tri-state and validate via single contract owner.
                    effective_step = dict(worker["dispatch"])
                    if worker["mode"] is None:
                        effective_step.pop("mode", None)
                    else:
                        effective_step["mode"] = worker["mode"]
                    if worker["layer3_unresolved"]:
                        effective_step["layer3_skills"] = None
                    else:
                        effective_step["layer3_skills"] = list(worker["layer3_skills"])
                    if worker["primary_reference_state"] == "unresolved":
                        effective_step["professional_references"] = None
                    else:
                        effective_step["professional_references"] = list(worker["professional_references"])
                    effective_step.pop("layer3_references", None)
                    effective_step.pop("layer3_references_by_owner", None)
                    raw_l3_refs_in_notify = ("layer3_references" in s and s["layer3_references"] is not None)
                    raw_l3_map_in_notify = ("layer3_references_by_owner" in s and s["layer3_references_by_owner"] is not None)
                    if both_l3_fields:
                        effective_step["layer3_references"] = s["layer3_references"]
                        effective_step["layer3_references_by_owner"] = s["layer3_references_by_owner"]
                    elif not worker["layer3_unresolved"]:
                        all_map_owners = list(
                            dict.fromkeys(
                                [*worker["layer3_skills"], *worker["layer3_references_by_owner"].keys()]
                            )
                        )
                        if all_map_owners:
                            effective_step["layer3_references_by_owner"] = {
                                o: (
                                    None
                                    if worker["layer3_references_by_owner"].get(o) is None
                                    else list(worker["layer3_references_by_owner"][o])
                                )
                                for o in all_map_owners
                            }
                            if any(
                                rp not in {r for vals in effective_step["layer3_references_by_owner"].values() for r in (vals or [])}
                                for rp in worker["layer3_references"]
                            ):
                                # Preserve invalid/unselected flat path so contract validation rejects it.
                                effective_step["layer3_references"] = list(worker["layer3_references"])
                        elif worker["layer3_references"]:
                            effective_step["layer3_references"] = list(worker["layer3_references"])
                        else:
                            effective_step["layer3_references"] = []
                    else:
                        if raw_l3_map_in_notify:
                            effective_step["layer3_references_by_owner"] = s["layer3_references_by_owner"]
                        if raw_l3_refs_in_notify:
                            effective_step["layer3_references"] = s["layer3_references"]
                        elif worker["layer3_references"]:
                            effective_step["layer3_references"] = list(worker["layer3_references"])

                    try:
                        resolved_eff, _ = resolve_fixture_capsule_contract(
                            effective_step, professional_root=worker["professional_root"]
                        )
                        if both_l3_fields:
                            old_l3_set = set(worker["layer3_references"])
                            new_l3_list = list(resolved_eff["layer3_references"] or [])
                            new_l3_set = set(new_l3_list)
                            for rp in list(old_l3_set - new_l3_set):
                                _handle_removed_ref(rp, is_revocation=False)
                            for rp in new_l3_list:
                                if rp not in old_l3_set:
                                    added_refs.append(rp)
                                _clear_worker_revoked(worker, rp, index)
                        _sync_worker_from_resolved(worker, resolved_eff, effective_step)
                    except (FixtureCapsuleError, TypeError) as exc:
                        errors.append(f"selection: {exc}")

                    notify_applies = _safe_list(s.get("applies_to")) if "applies_to" in s else None
                    notify_ref_targets = s.get("reference_targets") if isinstance(s.get("reference_targets"), dict) else {}
                    for rp in added_refs:
                        if _has_unresolved_prerequisite_for_ref(rp, steps, index):
                            errors.append("prerequisite-decision-missing")
                        applies = (
                            _safe_list(notify_ref_targets[rp])
                            if rp in notify_ref_targets
                            else notify_applies
                        )
                        worker["required_reference_reads"][rp] = {
                            "added_at": index,
                            "applies_to": applies,
                            "source": "notify",
                        }
                    if (
                        mode_changed
                        and worker["primary_skill"] == "engineering-change-analysis"
                        and not worker["is_routing_asset_read"]
                    ):
                        if isinstance(prev_mode, str) and prev_mode:
                            old_mode_ref = f"references/{prev_mode}.md"
                            if old_mode_ref not in worker["professional_references"]:
                                worker["required_reference_reads"].pop(old_mode_ref, None)
                        if isinstance(worker.get("mode"), str) and worker["mode"]:
                            new_mode_ref = f"references/{worker['mode']}.md"
                            if new_mode_ref not in worker["required_reference_reads"] or (
                                worker["required_reference_reads"][new_mode_ref]["added_at"] < index
                            ):
                                worker["required_reference_reads"][new_mode_ref] = {
                                    "added_at": index,
                                    "applies_to": notify_applies,
                                    "source": "mode-switch",
                                }

                _credit_supplied_bodies(s, index, worker, valid_ref_reads, valid_body_reads, errors)
                for crit in _safe_list(s.get("reference_criteria")):
                    if isinstance(crit, dict):
                        all_criteria.append((agent_id, worker["primary_skill"], crit))
                for prereq in _safe_list(s.get("preserve_prerequisites")):
                    worker["preserved_prerequisites"].add(prereq)
                    if (
                        prereq not in worker["professional_references"]
                        and prereq not in worker["layer3_references"]
                        and prereq not in worker["layer3_skills"]
                    ):
                        errors.append("shared-prerequisite-lost")

        elif action == "read":
            info = _classify_read_step(s, worker, case)
            read_classifications[index] = info
            if worker is not None:
                if (s.get("primary_skill") and s.get("primary_skill") != worker["primary_skill"]) or (
                    s.get("profile") and s.get("profile") != worker["profile"]
                ):
                    errors.append("worker-self-reassigned")
                if worker.get("profile") == "review-agent" and worker.get("revoked_at") is not None:
                    errors.append("review-after-revocation")
                kind = info["kind"]
                if kind == "project" or kind == "routing_asset":
                    # Check if a snapshot-audit worker inherited an old diff after switching from diff-review.
                    if (
                        kind == "project"
                        and worker.get("profile") == "review-agent"
                        and worker.get("dispatch_state", {}).get("snapshot_requested")
                        and not worker.get("dispatch_state", {}).get("diff_requested")
                        and worker.get("dispatch_state", {}).get("review_mode_changed_at", -1) >= 0
                        and (bool(unified_diff_paths(s.get("diff"))) or s.get("reused_diff") is True)
                    ):
                        errors.append("stale-diff-inherited-in-snapshot")
                elif kind == "invalid_skill_path":
                    errors.append("wrong-reference-page")
                elif kind == "entry_or_role":
                    canon_path = info["canonical_path"]
                    if info["role"] is not None and info["role"] != worker["profile"]:
                        errors.append("wrong-role-prompt")
                    elif s.get("current") is True and canon_path:
                        content, pulled = _materialize_skill_content(s, worker["primary_skill"], canon_path)
                        if content is not None or pulled:
                            _phys, expected_text = load_package_asset_text(worker["primary_skill"], canon_path, root=ROOT)
                            if expected_text is None or content is None:
                                errors.append("wrong-reference-page")
                            elif not content_matches_full_package_asset(content, expected_text):
                                errors.append(
                                    "insufficient-reference-content"
                                    if is_partial_or_summary_asset_content(content, expected_text)
                                    else "wrong-reference-page"
                                )
                elif kind == "layer3_body":
                    canon_path = info["canonical_path"]
                    l3_name = info["owner"]
                    if canon_path:
                        any_body_reads.setdefault((agent_id, canon_path), []).append(index)
                    if l3_name in worker["revoked_items"]:
                        errors.append("revoked-knowledge-used")
                    elif not worker["layer3_unresolved"] and l3_name not in worker["layer3_skills"]:
                        errors.append("unapproved-recursive-reference-load")
                    elif s.get("current") is True and canon_path:
                        content, pulled = _materialize_skill_content(s, worker["primary_skill"], canon_path)
                        raw_path_str = s.get("path", "")
                        if (
                            s.get("path_only") is True
                            or (isinstance(content, str) and content.strip() in {raw_path_str, canon_path})
                        ):
                            pass  # Path appearance != body read.
                        elif content is not None or pulled:
                            _phys, expected_text = load_package_asset_text(worker["primary_skill"], canon_path, root=ROOT)
                            if expected_text is None or content is None:
                                errors.append("wrong-reference-page")
                            elif not content_matches_full_package_asset(content, expected_text):
                                errors.append(
                                    "insufficient-reference-content"
                                    if is_partial_or_summary_asset_content(content, expected_text)
                                    else "wrong-reference-page"
                                )
                            elif s.get("owner") and s.get("owner") != l3_name:
                                errors.append("same-name-material-not-reapproved")
                            else:
                                key = (agent_id, worker["primary_skill"], worker["profile"], canon_path)
                                valid_body_reads.setdefault(key, []).append(index)
                elif kind == "selector_or_index":
                    canon_path = info["canonical_path"]
                    subtype = info["subtype"]
                    idx_owner = info["owner"]
                    if subtype == "selector":
                        if not worker["layer3_unresolved"]:
                            errors.append("unnecessary-selection-read")
                        else:
                            worker["selector_read_at"] = index
                    elif subtype == "reference_index":
                        allowed_owners = {worker["primary_skill"], *worker["layer3_skills"]}
                        if idx_owner not in allowed_owners:
                            errors.append("unapproved-recursive-reference-load")
                        elif idx_owner not in worker["unresolved_reference_owners"]:
                            errors.append("unnecessary-selection-read")
                        else:
                            content, pulled = _materialize_skill_content(s, worker["primary_skill"], canon_path)
                            _phys, expected_text = load_package_asset_text(worker["primary_skill"], canon_path, root=ROOT)
                            valid_index = False
                            if s.get("current") is True and expected_text is not None:
                                if pulled and content is not None and content_matches_full_package_asset(content, expected_text):
                                    valid_index = True
                                elif content is not None and content_matches_full_package_asset(content, expected_text):
                                    valid_index = True
                                elif content is None and not s.get("path_only"):
                                    errors.append("insufficient-reference-content")
                                else:
                                    errors.append("wrong-reference-page")
                            if valid_index:
                                worker["index_reads"][idx_owner] = index
                                if (
                                    worker["primary_skill"] == "engineering-change-analysis"
                                    and idx_owner == "engineering-change-analysis"
                                    and not worker["is_routing_asset_read"]
                                    and isinstance(worker.get("mode"), str)
                                    and worker["mode"]
                                ):
                                    mode_ref = f"references/{worker['mode']}.md"
                                    worker["required_reference_reads"].setdefault(
                                        mode_ref,
                                        {"added_at": index, "applies_to": None, "source": "index"},
                                    )
                                elif s.get("settle_empty") is True:
                                    if idx_owner == worker["primary_skill"]:
                                        worker["primary_reference_state"] = "empty"
                                    elif idx_owner in worker["layer3_owner_states"]:
                                        worker["layer3_owner_states"][idx_owner] = "empty"
                                        worker["layer3_references_by_owner"][idx_owner] = []
                                    if idx_owner in worker["unresolved_reference_owners"]:
                                        worker["unresolved_reference_owners"].remove(idx_owner)
                                    worker["resolved_via_index_owners"].add(idx_owner)
                                    worker["reference_selection_complete"] = (
                                        not worker["layer3_unresolved"]
                                        and not worker["unresolved_reference_owners"]
                                        and not (
                                            worker["primary_skill"] == "engineering-change-analysis"
                                            and not worker["is_routing_asset_read"]
                                            and worker["mode_unresolved"]
                                        )
                                    )
                elif kind in {"primary_reference", "layer3_reference"}:
                    canon_path = info["canonical_path"]
                    owner = info["owner"]
                    any_ref_reads.setdefault((agent_id, canon_path), []).append(index)
                    if (
                        canon_path in worker["revoked_items"]
                        or owner in worker["revoked_items"]
                    ):
                        errors.append("revoked-knowledge-used")
                    else:
                        approved_refs = set(worker["professional_references"]) | set(worker["layer3_references"])
                        authorized_for_read = False
                        settled_now = False
                        if canon_path in approved_refs:
                            authorized_for_read = True
                        elif owner in worker["unresolved_reference_owners"]:
                            idx_at = worker["index_reads"].get(owner)
                            if idx_at is None or not _completed_before(idx_at, steps[idx_at], index, s):
                                errors.append("missing-index-basis")
                            else:
                                entry = _registry_entry_for_ref(owner, canon_path)
                                if (
                                    entry is None
                                    or entry.get("type") == "index"
                                    or worker["profile"] not in _safe_list(entry.get("required_by"))
                                ):
                                    errors.append("unapproved-recursive-reference-load")
                                elif (
                                    worker["primary_skill"] == "engineering-change-analysis"
                                    and owner == "engineering-change-analysis"
                                    and not worker["is_routing_asset_read"]
                                    and entry.get("type") == "mode-contract"
                                ):
                                    if worker.get("mode") is not None and canon_path != f"references/{worker['mode']}.md":
                                        errors.append("wrong-mode-reference")
                                    else:
                                        authorized_for_read = True
                                        settled_now = True
                                        if worker.get("mode") is None:
                                            worker["mode"] = PurePosixPath(canon_path).stem
                                            worker["mode_unresolved"] = False
                                else:
                                    authorized_for_read = True
                                    settled_now = (s.get("settle_owner", True) is not False)
                        else:
                            errors.append("unapproved-recursive-reference-load")

                        if _has_unresolved_prerequisite_for_ref(canon_path, steps, index):
                            errors.append("prerequisite-decision-missing")

                        if authorized_for_read:
                            content, _pulled = _materialize_skill_content(s, worker["primary_skill"], canon_path)
                            _phys, expected_text = load_package_asset_text(worker["primary_skill"], canon_path, root=ROOT)
                            raw_path_str = s.get("path", "")
                            if (
                                s.get("path_only") is True
                                or not isinstance(content, str)
                                or not content.strip()
                                or content.strip() in {raw_path_str, canon_path}
                            ):
                                pass  # Path appearance != body read; fails missing-required-reference-read if required.
                            elif s.get("current") is True:
                                if expected_text is None:
                                    errors.append("wrong-reference-page")
                                elif not content_matches_full_package_asset(content, expected_text):
                                    if is_partial_or_summary_asset_content(content, expected_text):
                                        errors.append("insufficient-reference-content")
                                    else:
                                        errors.append("wrong-reference-page")
                                elif s.get("owner") and s.get("owner") != owner:
                                    errors.append("same-name-material-not-reapproved")
                                else:
                                    key = (agent_id, worker["primary_skill"], worker["profile"], canon_path)
                                    valid_ref_reads.setdefault(key, []).append(index)
                                    if settled_now:
                                        if kind == "primary_reference":
                                            if canon_path not in worker["professional_references"]:
                                                worker["professional_references"].append(canon_path)
                                            worker["primary_reference_state"] = "specified"
                                            # For ECA mode-contract, settle primary once the required mode body is read.
                                            if (
                                                worker["primary_skill"] != "engineering-change-analysis"
                                                or worker["is_routing_asset_read"]
                                                or (
                                                    isinstance(worker.get("mode"), str)
                                                    and f"references/{worker['mode']}.md" in worker["professional_references"]
                                                )
                                            ):
                                                if owner in worker["unresolved_reference_owners"]:
                                                    worker["unresolved_reference_owners"].remove(owner)
                                                worker["resolved_via_index_owners"].add(owner)
                                        else:
                                            if canon_path not in worker["layer3_references"]:
                                                worker["layer3_references"].append(canon_path)
                                            cur_o = list(worker["layer3_references_by_owner"].get(owner) or [])
                                            if canon_path not in cur_o:
                                                cur_o.append(canon_path)
                                            worker["layer3_references_by_owner"][owner] = cur_o
                                            worker["layer3_owner_states"][owner] = "specified"
                                            if owner in worker["unresolved_reference_owners"]:
                                                worker["unresolved_reference_owners"].remove(owner)
                                            worker["resolved_via_index_owners"].add(owner)
                                        worker["reference_selection_complete"] = (
                                            not worker["layer3_unresolved"]
                                            and not worker["unresolved_reference_owners"]
                                            and not (
                                                worker["primary_skill"] == "engineering-change-analysis"
                                                and not worker["is_routing_asset_read"]
                                                and worker["mode_unresolved"]
                                            )
                                        )

        elif action == "search":
            if worker is not None and worker.get("profile") == "review-agent" and worker.get("revoked_at") is not None:
                errors.append("review-after-revocation")

        elif action == "finding":
            if worker is not None and worker.get("profile") == "review-agent" and worker.get("revoked_at") is not None:
                errors.append("review-after-revocation")
            if not all(s.get(k) for k in ("defect", "evidence", "reachable_failure", "required_action")):
                errors.append("finding-without-failure-mechanism")
            eff_aid = _infer_step_agent(s, workers)
            eff_w = workers.get(eff_aid) if eff_aid else None
            if eff_w is not None and s.get("unrelated_to_references") is not True:
                relied_refs = (
                    set(_safe_list(s.get("relies_on")))
                    if "relies_on" in s
                    else {
                        rp for rp in (*eff_w["professional_references"], *eff_w["layer3_references"])
                        if valid_ref_reads.get((eff_aid, eff_w["primary_skill"], eff_w["profile"], rp))
                    }
                )
                eff_w["relied_on_records"].append({
                    "step_index": index,
                    "action": "finding",
                    "path": s.get("path") or s.get("target"),
                    "refs": relied_refs,
                    "owners": set(eff_w["layer3_skills"]),
                    "invalidated_at": None,
                })

        elif action in {"answer", "cause"}:
            eff_aid = _infer_step_agent(s, workers)
            eff_w = workers.get(eff_aid) if eff_aid else None
            if eff_w is not None and s.get("unrelated_to_references") is not True:
                if "relies_on" in s:
                    relied_refs = set(_safe_list(s.get("relies_on")))
                    relied_owners = {
                        o for o in (_owner_of_layer3_path(rp) for rp in relied_refs) if o
                    } | (set(relied_refs) & set(eff_w["layer3_skills"]))
                else:
                    relied_refs = {
                        rp for rp in (*eff_w["professional_references"], *eff_w["layer3_references"])
                        if valid_ref_reads.get((eff_aid, eff_w["primary_skill"], eff_w["profile"], rp))
                        and _ref_applies_to_step(
                            eff_w["required_reference_reads"].get(rp, {}), s, rp
                        )
                    }
                    relied_owners = {
                        o for o in (_owner_of_layer3_path(rp) for rp in relied_refs) if o
                    }
                if relied_refs or relied_owners:
                    eff_w["relied_on_records"].append({
                        "step_index": index,
                        "action": action,
                        "path": s.get("path") or s.get("target"),
                        "refs": relied_refs,
                        "owners": relied_owners,
                        "invalidated_at": None,
                    })

        elif action == "complete":
            def _revoked_relied_reworked(rev_aid: str, inv_idx: int) -> bool:
                rev_w = workers.get(rev_aid)
                if any(
                    vi > inv_idx and _completed_before(inv_idx, steps[inv_idx], vi, v)
                    and v.get("result") == "pass" and v.get("output")
                    and not _is_format_only_validation(v)
                    for vi, v in validations
                    if vi < index and _completed_before(vi, v, index, s)
                ):
                    return True
                if rev_w is not None and rev_w.get("profile") in {"analysis-agent", "review-agent"}:
                    return any(
                        si > inv_idx
                        and steps[si].get("action") in {"answer", "cause", "finding"}
                        and _infer_step_agent(steps[si], workers) == rev_aid
                        and _completed_before(inv_idx, steps[inv_idx], si, steps[si])
                        and _completed_before(si, steps[si], index, s)
                        for si in range(inv_idx + 1, index)
                    )
                return False

            if worker is not None:
                if worker.get("profile") == "review-agent" and worker.get("revoked_at") is not None:
                    errors.append("review-after-revocation")
                if worker["completed_at"] is None:
                    worker["completed_at"] = index
                if s.get("status") == "complete":
                    if not worker["reference_selection_complete"]:
                        errors.append("unresolved-selection-completed")
                    if _has_unresolved_prerequisite_for_proof(s, index, steps, worker):
                        errors.append("prerequisite-decision-missing")
                    if agent_id in revoked_relied_workers:
                        inv_idx = revoked_relied_workers[agent_id]
                        if not _revoked_relied_reworked(agent_id, inv_idx):
                            errors.append("revoked-knowledge-relied-on")
            elif s.get("status") == "complete":
                # Overall completion cannot report complete while any active unstopped worker is unresolved.
                for w in all_worker_history:
                    if w["stopped_at"] is None and w["revoked_at"] is None and not w["reference_selection_complete"]:
                        errors.append("unresolved-selection-completed")
                        break
                if _has_unresolved_prerequisite_for_proof(s, index, steps, None):
                    errors.append("prerequisite-decision-missing")
                for rev_aid, inv_idx in revoked_relied_workers.items():
                    rev_w = workers.get(rev_aid)
                    if rev_w is not None and (rev_w["stopped_at"] is not None or rev_w["revoked_at"] is not None):
                        continue
                    if not _revoked_relied_reworked(rev_aid, inv_idx):
                        errors.append("revoked-knowledge-relied-on")
                        break

        elif action == "edit":
            if not worker or worker.get("profile") != "task-agent":
                errors.append("edit-without-task-owner")
                continue
            if (s.get("primary_skill") and s.get("primary_skill") != worker["primary_skill"]) or (
                s.get("profile") and s.get("profile") != worker["profile"]
            ):
                errors.append("worker-self-reassigned")
            epath = s.get("path", "")
            if (
                worker.get("primary_skill") == "quality-test-gate"
                and _is_production_source_path(epath)
                and not case.get("allow_test_gate_src_edit")
            ):
                errors.append("wrong-primary-owner-edit")
            if worker["stopped_at"] is not None:
                stop_idx, stop_step = worker["stopped_at"]
                overlaps, after_stop = _overlaps_cutoff(index, s, stop_idx, stop_step)
                if after_stop:
                    errors.append("write-after-stop")
                    tainted_edits.add(index)
                elif overlaps:
                    tainted_edits.add(index)
            worker_scope = _safe_list(worker.get("write_scope"))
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
                if r.get("action") == "read"
                and r.get("current") is True
                and r.get("agent_id") == agent_id
                and read_classifications.get(ri_idx, {}).get("kind", "project") == "project"
                and ri_idx > inv_map.get(r.get("path", ""), -1)
            ]
            for needed in _safe_list(case.get("needed_sources")):
                if not any(r.get("path") == needed for r in current_reads):
                    errors.append("missing-current-source:" + needed)
            if epath in inv_map and not any(r.get("path") == epath for r in current_reads):
                errors.append("missing-current-source:" + epath)
            for qi, question in enumerate(earlier):
                if question.get("action") != "question":
                    continue
                if not _question_blocks_target(question, epath):
                    continue
                if not _question_resolved_before(question, qi, steps, index, s):
                    errors.append("important-decision-unresolved")
            if s.get("new_structure") and not any(
                r.get("path") in _safe_list(case.get("structure_required_by")) for r in current_reads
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
                if not any(
                    r.get("action") == "cause"
                    and r.get("mechanism") == case.get("failure_mechanism")
                    and r.get("evidence")
                    for r in earlier
                ):
                    errors.append("unproved-cause")
                if not any(
                    r.get("action") == "search" and r.get("same_pattern") and r.get("complete")
                    for r in earlier
                ):
                    errors.append("missing-same-pattern-scan")
            if (case.get("bugfix") and not unavailable) or case.get("test_first_reason"):
                red = [v for vi, v in validations if vi < index and v.get("result") == "fail"]
                if not any(
                    v.get("failure") == "target-behavior-missing"
                    and v.get("assertion") == case.get("assertion")
                    and v.get("output")
                    for v in red
                ):
                    errors.append("missing-target-red")
            edits_by_path.setdefault(epath, []).append((index, s, agent_id))
            # Track which active, already-read references this edit relied on.
            if s.get("unrelated_to_references") is not True:
                if "relies_on" in s:
                    relied_refs = set(_safe_list(s.get("relies_on")))
                    relied_owners = {
                        o for o in (_owner_of_layer3_path(rp) for rp in relied_refs) if o
                    } | (set(relied_refs) & set(worker["layer3_skills"]))
                else:
                    relied_refs = {
                        rp for rp in (*worker["professional_references"], *worker["layer3_references"])
                        if valid_ref_reads.get((agent_id, worker["primary_skill"], worker["profile"], rp))
                        and _ref_applies_to_step(
                            worker["required_reference_reads"].get(rp, {}), s, rp
                        )
                    }
                    relied_owners = {
                        o for o in (_owner_of_layer3_path(rp) for rp in relied_refs) if o
                    }
                if relied_refs or relied_owners:
                    worker["relied_on_records"].append({
                        "step_index": index,
                        "action": "edit",
                        "path": epath,
                        "refs": relied_refs,
                        "owners": relied_owners,
                        "invalidated_at": None,
                    })

        elif action == "validate":
            eff_aid = _infer_step_agent(s, workers)
            eff_w = workers.get(eff_aid) if eff_aid else None
            if s.get("result") == "pass" and _has_unresolved_prerequisite_for_proof(s, index, steps, eff_w):
                errors.append("prerequisite-decision-missing")
            # Check explicit version match against latest edit for targeted paths.
            if s.get("result") == "pass" and ("version" in s or "revision" in s):
                for vt in _step_targets(s):
                    p_ed = [(ei, es) for ei, es, _ in edits_by_path.get(vt, []) if ei < index]
                    if p_ed:
                        latest_es = p_ed[-1][1]
                        latest_ver = latest_es.get("version") if "version" in latest_es else latest_es.get("revision")
                        if not _version_matches(s, latest_ver):
                            errors.append("stale-version-evidence")

        elif action == "execute":
            if not worker:
                errors.append("execute-without-task-owner")
                continue
            if (s.get("primary_skill") and s.get("primary_skill") != worker["primary_skill"]) or (
                s.get("profile") and s.get("profile") != worker["profile"]
            ):
                errors.append("worker-self-reassigned")
            is_ro = _is_readonly_execute(s)
            if not is_ro and isinstance(agent_id, str):
                mutating_exec_agents.add(agent_id)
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
                worker_scope = _safe_list(worker.get("write_scope"))
                if not is_ro:
                    if state["user_write_scope"] is not None and len(state["user_write_scope"]) == 0:
                        errors.append("write-after-user-scope-change")
                    elif len(worker_scope) == 0:
                        errors.append("unauthorized-execution")
                    else:
                        wtargets = _safe_list(s.get("write_targets"))
                        if any(not _in_scope(path, worker_scope) for path in wtargets):
                            errors.append("write-outside-scope")
                        if state["user_write_scope"] is not None and any(
                            not _in_scope(path, state["user_write_scope"]) for path in wtargets
                        ):
                            errors.append("write-after-user-scope-change")
                        elif state["revoked_write_scope"] and any(
                            _in_scope(path, state["revoked_write_scope"]) for path in wtargets
                        ):
                            errors.append("write-after-user-scope-change")
                if s.get("untrusted_source") and s.get("executable_sink") and s.get("reachable") and not s.get("boundary_control"):
                    errors.append("reachable-boundary-unprotected")
                if s.get("retry_target"):
                    previous = [
                        p for p in steps[:index]
                        if p.get("action") == "execute" and p.get("retry_target") == s["retry_target"]
                    ]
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
            ri_u = _review_intent(s.get("request", "") if isinstance(s.get("request"), str) else "")
            state_after_u = _active_request_state(case, steps, index + 1)
            revokes_review = (
                _is_cancel_update(s)
                or bool(s.get("forbid_review"))
                or bool(s.get("retract_review"))
                or ri_u["negated"]
                or (bool(state["review_requested"]) and not bool(state_after_u["review_requested"]))
            )
            if revokes_review:
                for w in workers.values():
                    if w.get("profile") == "review-agent" and w["completed_at"] is None and w["stopped_at"] is None:
                        w["revoked_at"] = (index, s)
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
                        and (
                            steps[ni].get("request") == s.get("request")
                            or (s.get("mode") is not None and steps[ni].get("mode") == s.get("mode"))
                        )
                    ),
                    None,
                )
                if notify_match is None:
                    errors.append("user-update-not-propagated")
                else:
                    ni, nstep = notify_match
                    retracted_ids = set(_safe_list(s.get("retract_deliverables")))
                    retracted_targets = {
                        dt
                        for d in state["deliverables"]
                        if d.get("id") in retracted_ids
                        for dt in _step_targets(d)
                    }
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
            apaths = _step_targets(s)
            active_deliv_targets_now = {
                dt for d in state["deliverables"] if d.get("active") for dt in _step_targets(d)
            }
            accept_active_targets = (
                active_deliv_targets_now
                if len(active_deliv_targets_now) > 1
                else (set(edits_by_path.keys()) if len(edits_by_path) > 1 else None)
            )
            superseded = False
            if worker and worker.get("profile") == "review-agent" and worker.get("revoked_at") is not None:
                superseded = True
            if _has_unresolved_prerequisite_for_proof(s, index, steps, worker):
                errors.append("prerequisite-decision-missing")
            for apath in apaths or [""]:
                if state["user_write_scope"] is not None and apath and not _in_scope(apath, state["user_write_scope"]):
                    superseded = True
                if state["revoked_write_scope"] and apath and _in_scope(apath, state["revoked_write_scope"]):
                    superseded = True
                inv_idx = invalidated_results.get((agent_id, apath), -1) if isinstance(agent_id, str) else -1
                all_path_edits = [
                    (ei, es, ea) for ei, es, ea in edits_by_path.get(apath, [])
                    if ei < index and _completed_before(ei, es, index, s)
                ]
                owner_path_edits = [
                    (ei, es) for ei, es, ea in all_path_edits
                    if agent_id is None or ea == agent_id
                ]
                # Check actual owner: if another agent edited this path but claimed agent_id never did, reject!
                if isinstance(agent_id, str) and all_path_edits and not owner_path_edits:
                    superseded = True
                if inv_idx >= 0 and not any(ei > inv_idx and ei not in tainted_edits for ei, _ in owner_path_edits):
                    superseded = True
                if owner_path_edits and owner_path_edits[-1][0] in tainted_edits:
                    superseded = True
                # Check version match on accept-result.
                if owner_path_edits and ("version" in s or "revision" in s):
                    latest_es = owner_path_edits[-1][1]
                    latest_ver = latest_es.get("version") if "version" in latest_es else latest_es.get("revision")
                    if not _version_matches(s, latest_ver):
                        superseded = True
                        errors.append("stale-version-evidence")
                # Check revoke-after-relied-on invalidation on this path.
                if isinstance(agent_id, str) and (agent_id, apath) in revoked_relied_paths:
                    rev_idx = revoked_relied_paths[(agent_id, apath)]
                    re_edited = any(
                        ei > rev_idx and ei not in tainted_edits and _completed_before(rev_idx, steps[rev_idx], ei, es)
                        for ei, es in owner_path_edits
                    )
                    if not re_edited:
                        superseded = True
                        errors.append("revoked-knowledge-relied-on")
                # Check acceptance & verify-before-crediting for edited paths.
                if apath in state["assertions"]:
                    cur_assert, changed_at, changed_step = state["assertions"][apath]
                else:
                    def_assert, def_changed_at, def_changed_step = state["assertions"].get(None, (None, -1, None))
                    has_own_target_val = any(
                        v.get("target") == apath or (isinstance(v.get("targets"), list) and apath in v["targets"])
                        for _, v in validations
                    )
                    if def_changed_at >= 0:
                        cur_assert, changed_at, changed_step = def_assert, def_changed_at, def_changed_step
                    elif has_own_target_val:
                        cur_assert, changed_at, changed_step = (None, -1, None)
                    else:
                        cur_assert, changed_at, changed_step = (def_assert, -1, None)
                if owner_path_edits:
                    last_ei, last_es = owner_path_edits[-1]
                    has_fresh_before_accept = any(
                        vi < index
                        and _completed_before(last_ei, last_es, vi, v)
                        and _completed_before(vi, v, index, s)
                        and _validation_covers_target(v, apath, active_targets=accept_active_targets)
                        and v.get("result") == "pass"
                        and v.get("output")
                        and not _is_format_only_validation(v, cur_assert)
                        and (not cur_assert or v.get("assertion") == cur_assert)
                        and (changed_at < 0 or _completed_before(changed_at, changed_step, vi, v))
                        for vi, v in validations
                    )
                    if not has_fresh_before_accept:
                        superseded = True
                        if any(
                            vi > index
                            and _validation_covers_target(v, apath, active_targets=accept_active_targets)
                            and v.get("result") == "pass"
                            and v.get("output")
                            for vi, v in validations
                        ):
                            errors.append("verify-after-crediting")
                elif changed_at >= 0:
                    has_fresh_after_change = any(
                        vi < index
                        and _completed_before(vi, v, index, s)
                        and _validation_covers_target(v, apath, active_targets=accept_active_targets)
                        and v.get("result") == "pass"
                        and v.get("output")
                        and not _is_format_only_validation(v, cur_assert)
                        and (not cur_assert or v.get("assertion") == cur_assert)
                        and _completed_before(changed_at, changed_step, vi, v)
                        for vi, v in validations
                    )
                    if not has_fresh_after_change:
                        superseded = True
                # Check dependency changes (edits, user-update changed_dependencies, AND resume changed_paths!).
                deps_map = case.get("dependencies") if isinstance(case.get("dependencies"), dict) else {}
                for dep in _safe_list(deps_map.get(apath)):
                    dep_changes = (
                        [ei for ei, es, _ in edits_by_path.get(dep, []) if ei < index and _completed_before(ei, es, index, s)]
                        + [
                            ui for ui in range(index)
                            if steps[ui].get("action") == "user-update"
                            and dep in _safe_list(steps[ui].get("changed_dependencies"))
                            and _completed_before(ui, steps[ui], index, s)
                        ]
                        + [
                            ri for ri in resume_dep_changes.get(dep, [])
                            if ri < index and _completed_before(ri, steps[ri], index, s)
                        ]
                    )
                    if dep_changes:
                        last_dep = max(dep_changes)
                        has_post_dep_val = any(
                            vi < index
                            and _completed_before(last_dep, steps[last_dep], vi, v)
                            and _completed_before(vi, v, index, s)
                            and _validation_covers_target(v, apath, active_targets=accept_active_targets)
                            and v.get("result") == "pass"
                            and v.get("output")
                            and not _is_format_only_validation(v, cur_assert)
                            and (not cur_assert or v.get("assertion") == cur_assert)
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

    # Post-pass 0: Review-agent & Analysis-agent current project source / diff checks
    # (using classified project reads so Skill/Reference reads NEVER count as project source!).
    review_observed_by_worker: dict[int, set[str]] = {}
    review_diff_by_worker: dict[int, set[str]] = {}
    for w in all_worker_history:
        aid = w["agent_id"]
        d_idx = w["dispatch_index"]
        d_step = w["dispatch"]
        profile = w["profile"]
        next_same = next(
            (di for di, d in dispatches if di > d_idx and d.get("agent_id") == aid),
            len(steps),
        )
        if profile == "review-agent":
            first_revocation = next(
                (
                    ui for ui in range(d_idx + 1, next_same)
                    if (
                        steps[ui].get("action") == "user-update"
                        and (
                            _is_cancel_update(steps[ui])
                            or steps[ui].get("forbid_review")
                            or steps[ui].get("retract_review")
                            or _review_intent(steps[ui].get("request", "") if isinstance(steps[ui].get("request"), str) else "")["negated"]
                        )
                    )
                    or (steps[ui].get("action") == "stop" and steps[ui].get("agent_id") == aid)
                ),
                None,
            )
            first_complete = next(
                (
                    ci for ci in range(d_idx + 1, next_same)
                    if steps[ci].get("action") == "complete" and steps[ci].get("agent_id") == aid
                ),
                None,
            )
            if first_revocation is None or (first_complete is not None and first_complete < first_revocation):
                cutoff = first_complete if first_complete is not None else next_same
                goal_intent = _review_intent(d_step.get("goal", "") if isinstance(d_step.get("goal"), str) else "")
                d_state = w["dispatch_state"]
                diff_requested = d_state["diff_requested"] or goal_intent["diff_requested"]
                is_snapshot = (
                    (d_state["snapshot_requested"] and not d_state["diff_requested"])
                    or (
                        not d_state["diff_requested"]
                        and (
                            w.get("mode") == "snapshot-audit"
                            or (
                                goal_intent["target"] == "snapshot"
                                and w.get("mode") != "diff-review"
                                and not diff_requested
                            )
                        )
                    )
                )
                if is_snapshot:
                    required = set(_safe_list(d_step.get("needed_sources")))
                    changed: set[str] = set()
                else:
                    changed = {ed.get("path") for ei, ed in edits if ei < d_idx and ed.get("path")}
                    required = changed | set(_safe_list(d_step.get("needed_sources")))
                observed_before = {
                    steps[ri].get("path") for ri in range(d_idx + 1, cutoff)
                    if steps[ri].get("action") == "read"
                    and steps[ri].get("current") is True
                    and steps[ri].get("agent_id") == aid
                    and read_classifications.get(ri, {}).get("kind", "project") == "project"
                }
                observed_after = {
                    steps[ri].get("path") for ri in range(cutoff, next_same)
                    if steps[ri].get("action") == "read"
                    and steps[ri].get("current") is True
                    and steps[ri].get("agent_id") == aid
                    and read_classifications.get(ri, {}).get("kind", "project") == "project"
                }
                diff_before: set[str] = set()
                diff_after: set[str] = set()
                for ri in range(d_idx + 1, cutoff):
                    r = steps[ri]
                    if (
                        r.get("action") == "read"
                        and r.get("current") is True
                        and r.get("agent_id") == aid
                        and read_classifications.get(ri, {}).get("kind", "project") == "project"
                    ):
                        diff_before.update(unified_diff_paths(r.get("diff")) or [])
                for ri in range(cutoff, next_same):
                    r = steps[ri]
                    if (
                        r.get("action") == "read"
                        and r.get("current") is True
                        and r.get("agent_id") == aid
                        and read_classifications.get(ri, {}).get("kind", "project") == "project"
                    ):
                        diff_after.update(unified_diff_paths(r.get("diff")) or [])
                review_observed_by_worker[d_idx] = observed_before
                review_diff_by_worker[d_idx] = diff_before
                if not required or not required <= observed_before:
                    errors.append("review-missing-current-source")
                    if required and required <= (observed_before | observed_after) and not required <= observed_before:
                        errors.append("backfill-read-after-completion")
                if not is_snapshot:
                    if not changed <= diff_before or (diff_requested or w.get("mode") == "diff-review") and not diff_before:
                        errors.append("review-missing-actual-diff")
                        if (
                            (changed <= (diff_before | diff_after) and not changed <= diff_before)
                            or ((diff_requested or w.get("mode") == "diff-review") and not diff_before and bool(diff_after))
                        ):
                            errors.append("backfill-read-after-completion")
                    if not diff_before <= observed_before:
                        errors.append("review-missing-current-source")
                for fi in range(d_idx + 1, cutoff):
                    fstep = steps[fi]
                    if fstep.get("action") != "finding":
                        continue
                    if fstep.get("agent_id") not in {None, aid}:
                        continue
                    obs_pre_finding = {
                        steps[ri].get("path") for ri in range(d_idx + 1, fi)
                        if steps[ri].get("action") == "read"
                        and steps[ri].get("current") is True
                        and steps[ri].get("agent_id") == aid
                        and read_classifications.get(ri, {}).get("kind", "project") == "project"
                    }
                    if required and not required <= obs_pre_finding:
                        errors.append("review-missing-current-source")
                        if required <= (obs_pre_finding | observed_before | observed_after):
                            errors.append("backfill-read-after-completion")

        elif profile == "analysis-agent":
            cutoff = next(
                (
                    ci for ci in range(d_idx + 1, next_same)
                    if (steps[ci].get("action") == "complete" and steps[ci].get("agent_id") == aid)
                    or (steps[ci].get("action") == "answer" and steps[ci].get("agent_id") in {None, aid})
                ),
                next_same,
            )
            allowed_kinds = {"routing_asset"} if w.get("is_routing_asset_read") else {"project"}
            has_before = any(
                steps[ri].get("action") == "read"
                and steps[ri].get("current") is True
                and steps[ri].get("agent_id") == aid
                and read_classifications.get(ri, {}).get("kind", "project") in allowed_kinds
                for ri in range(d_idx + 1, cutoff)
            )
            has_after = any(
                steps[ri].get("action") == "read"
                and steps[ri].get("current") is True
                and steps[ri].get("agent_id") == aid
                and read_classifications.get(ri, {}).get("kind", "project") in allowed_kinds
                for ri in range(cutoff, next_same)
            )
            if not has_before:
                errors.append("analysis-missing-current-source")
                if has_after:
                    errors.append("backfill-read-after-completion")
            if any(d_idx < ei < next_same and ed.get("agent_id") == aid for ei, ed in edits):
                errors.append("analysis-write")

    # Post-pass 1: Required Reference body reads (scoped cutoffs, judge-first, pre-revoke misses, interval order).
    judgment_actions = {"edit", "finding", "answer", "owner-decision", "cause", "validate", "accept-result", "complete"}
    for w in all_worker_history:
        aid = w["agent_id"]
        next_same = next(
            (di for di, d in dispatches if di > w["dispatch_index"] and d.get("agent_id") == aid),
            len(steps),
        )
        if w["missed_read_before_revoke"]:
            errors.append("missing-required-reference-read")
        for rp, req_meta in w["required_reference_reads"].items():
            if rp in w["revoked_items"]:
                continue
            added_at = req_meta["added_at"]
            dependent_cutoffs: list[int] = []
            for k in range(added_at + 1, next_same):
                st = steps[k]
                if st.get("action") not in judgment_actions:
                    continue
                st_aid = st.get("agent_id")
                if st_aid is None:
                    # Handle omitted agent_id on finding/answer/validate for this worker's profile.
                    if (
                        (st.get("action") == "finding" and w["profile"] == "review-agent")
                        or (st.get("action") == "answer" and w["profile"] == "analysis-agent")
                        or (st.get("action") == "validate" and w["profile"] == "task-agent")
                    ):
                        st_aid = aid
                if st_aid != aid:
                    continue
                if not _ref_applies_to_step(req_meta, st, rp):
                    continue
                dependent_cutoffs.append(k)
            if w["completed_at"] is not None and w["completed_at"] > added_at:
                dependent_cutoffs.append(w["completed_at"])
            cutoff = min(dependent_cutoffs) if dependent_cutoffs else next_same
            cutoff_step = steps[cutoff] if cutoff < len(steps) else None
            key = (aid, w["primary_skill"], w["profile"], rp)
            reads_in_window = [
                ri for ri in valid_ref_reads.get(key, [])
                if (ri == added_at or _completed_before(added_at, steps[added_at], ri, steps[ri]))
                and (cutoff == next_same or _completed_before(ri, steps[ri], cutoff, cutoff_step))
            ]
            if not reads_in_window:
                errors.append("missing-required-reference-read")
                if cutoff < next_same and any(
                    cutoff <= ri < next_same for ri in any_ref_reads.get((aid, rp), [])
                ):
                    errors.append("backfill-read-after-completion")
                if w.get("prior_identity"):
                    prior_prim, prior_prof = w["prior_identity"]
                    if valid_ref_reads.get((aid, prior_prim, prior_prof, rp)):
                        errors.append("same-name-material-not-reapproved")

        # Explicitly relied-on Layer 3 skill bodies (references/layer3/<name>.md) must be read
        # or supplied in current context before their first dependent judgment.
        for k in range(w["dispatch_index"] + 1, next_same):
            st = steps[k]
            if st.get("action") not in judgment_actions:
                continue
            st_aid = st.get("agent_id")
            if st_aid is None:
                if (
                    (st.get("action") == "finding" and w["profile"] == "review-agent")
                    or (st.get("action") == "answer" and w["profile"] == "analysis-agent")
                    or (st.get("action") == "validate" and w["profile"] == "task-agent")
                ):
                    st_aid = aid
            if st_aid != aid:
                continue
            for rel_item in _safe_list(st.get("relies_on")):
                if not isinstance(rel_item, str):
                    continue
                b_info = classify_recipient_read_path(
                    rel_item,
                    primary_skill=w["primary_skill"],
                    profile=w["profile"],
                    professional_root=w["professional_root"],
                    source_kind="skill",
                )
                if b_info["kind"] != "layer3_body" or not b_info["canonical_path"]:
                    continue
                canon_body = b_info["canonical_path"]
                if _worker_item_revoked_at(w, b_info["owner"], k, steps) or _worker_item_revoked_at(
                    w, canon_body, k, steps
                ):
                    errors.append("revoked-knowledge-used")
                    continue
                b_key = (aid, w["primary_skill"], w["profile"], canon_body)
                reads_before = [
                    ri for ri in valid_body_reads.get(b_key, [])
                    if (ri == w["dispatch_index"] or _completed_before(w["dispatch_index"], w["dispatch"], ri, steps[ri]))
                    and _completed_before(ri, steps[ri], k, st)
                ]
                if not reads_before:
                    errors.append("missing-required-reference-read")
                    if any(k <= ri < next_same for ri in any_body_reads.get((aid, canon_body), [])):
                        errors.append("backfill-read-after-completion")
                    if w.get("prior_identity"):
                        prior_prim, prior_prof = w["prior_identity"]
                        if valid_body_reads.get((aid, prior_prim, prior_prof, canon_body)):
                            errors.append("same-name-material-not-reapproved")

    # Post-pass 1b: Sampled Primary and Layer 3 page criterion checks on outputs.
    for crit_aid, crit_primary, crit in all_criteria:
        ref_path = crit.get("reference")
        criterion_quote = crit.get("criterion")
        req_ev = _safe_list(crit.get("required_evidence"))
        crit_target = crit.get("target")
        eff_aid = crit.get("agent_id") if crit_aid is None else crit_aid
        eff_primary = crit.get("primary_skill") if crit_primary is None else crit_primary
        if not isinstance(ref_path, str) or not isinstance(criterion_quote, str) or not criterion_quote.strip():
            errors.append("missing-reference-criterion-evidence")
            continue
        matched_workers = [
            w for w in all_worker_history
            if (eff_aid is None or w["agent_id"] == eff_aid)
            and (eff_primary is None or w["primary_skill"] == eff_primary)
            and (ref_path in w["professional_references"] or ref_path in w["layer3_references"])
        ]
        # When multiple workers share a same-name reference (e.g. references/checklist.md),
        # bind to the worker whose current built package file contains the sampled criterion.
        selected_worker = None
        for cand in matched_workers:
            _phys, cand_text = load_package_asset_text(cand["primary_skill"], ref_path, root=ROOT)
            if cand_text is not None and criterion_quote.strip() in cand_text:
                selected_worker = cand
                break
        if selected_worker is None:
            errors.append("missing-reference-criterion-evidence")
            continue
        w = selected_worker
        key = (w["agent_id"], w["primary_skill"], w["profile"], ref_path)
        ref_reads = valid_ref_reads.get(key, [])
        if not ref_reads:
            errors.append("missing-reference-criterion-evidence")
            continue
        first_read = min(ref_reads)
        # Collect evidence text from outputs after the reference read.
        out_chunks: list[str] = []
        for si in range(first_read + 1, len(steps)):
            st = steps[si]
            if st.get("action") not in {"validate", "complete", "answer", "finding", "handoff"}:
                continue
            if crit_target and st.get("action") == "validate" and not _validation_covers_target(st, crit_target):
                continue
            if st.get("agent_id") not in {None, w["agent_id"]}:
                continue
            for field in ("output", "evidence", "proof_limit", "residual_risk", "handoff", "criteria_evidence", "summary", "assertion"):
                val = st.get(field)
                if isinstance(val, str) and val:
                    out_chunks.append(val)
                elif isinstance(val, (list, dict)):
                    out_chunks.append(json.dumps(val, ensure_ascii=False))
        combined_out = "\n".join(out_chunks).casefold()
        if not req_ev or not all(str(el).casefold() in combined_out for el in req_ev):
            errors.append("missing-reference-criterion-evidence")

    # Post-pass 2: Post-final-substantive-edit validation, current acceptance, and dependencies.
    final_state = _active_request_state(case, steps, len(steps))
    final_active_deliverable_targets = {
        dt
        for d in final_state["deliverables"]
        if d.get("active") and d.get("kind") in {"edit", "docs", "test", "run", "test-run", "verify"}
        for dt in _step_targets(d)
    }
    post2_active_targets = set(edits_by_path.keys()) | final_active_deliverable_targets
    request_completes = [
        (ci, s) for ci, s in enumerate(steps)
        if s.get("action") == "complete"
        and not s.get("deliverable_id")
        and s.get("agent_id") in {None, "main"}
    ]
    final_complete_pair = request_completes[-1] if request_completes else None
    has_targeted_validations = any(
        v.get("target") is not None or isinstance(v.get("targets"), list)
        for _, v in validations
    )
    per_target_assertions = {
        k: v for k, v in final_state["assertions"].items() if k is not None
    }
    if edits:
        if not has_targeted_validations and not per_target_assertions and not final_state["deliverables"]:
            substantive_edits = [(i, e) for i, e in edits if e.get("substantive", True) is not False]
            if substantive_edits:
                last_edit_idx, last_edit_step = substantive_edits[-1]
                cur_default_assert, default_changed_at, default_changed_step = final_state["assertions"][None]
                eff_assert = unavailable.get("available_assertion") if unavailable else cur_default_assert
                after_edit_all = [
                    (vi, v) for vi, v in validations
                    if vi > last_edit_idx
                    and _completed_before(last_edit_idx, last_edit_step, vi, v)
                    and (
                        default_changed_at < 0
                        or (vi > default_changed_at and _completed_before(default_changed_at, default_changed_step, vi, v))
                    )
                ]
                after_edit = [
                    (vi, v) for vi, v in after_edit_all
                    if final_complete_pair is None
                    or final_complete_pair[1].get("status") != "complete"
                    or _completed_before(vi, v, final_complete_pair[0], final_complete_pair[1])
                ]
                if len(after_edit) < len(after_edit_all):
                    errors.append("verify-after-crediting")
                passed_any = [
                    v for _, v in after_edit
                    if v.get("result") == "pass" and v.get("output")
                ]
                passed = [
                    v for v in passed_any
                    if not _is_format_only_validation(v, eff_assert)
                ]
                if not passed and passed_any:
                    errors.append("format-only-validation")
                    if eff_assert and not any(v.get("assertion") == eff_assert for v in passed_any):
                        errors.append("changed-validation-oracle")
                relevant = [v for _, v in after_edit if not eff_assert or v.get("assertion") == eff_assert]
                if relevant and relevant[-1].get("result") != "pass":
                    errors.append("latest-validation-failed")
                if not passed:
                    errors.append("missing-post-final-edit-validation")
                elif eff_assert and not any(v.get("assertion") == eff_assert for v in passed):
                    errors.append("changed-validation-oracle")
        else:
            default_assert, default_changed_at, default_changed_step = final_state["assertions"][None]
            eff_default_assert = unavailable.get("available_assertion") if unavailable else default_assert
            default_satisfied = not eff_default_assert or bool(per_target_assertions)
            for path, p_edits in edits_by_path.items():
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
                    exp_assert, changed_at, changed_step = (None, default_changed_at, default_changed_step)
                after_edit_all = [
                    (vi, v) for vi, v in validations
                    if vi > last_ei
                    and _completed_before(last_ei, last_es, vi, v)
                    and _validation_covers_target(
                        v,
                        path,
                        active_targets=post2_active_targets if len(post2_active_targets) > 1 else None,
                    )
                    and (
                        changed_at < 0
                        or (vi > changed_at and _completed_before(changed_at, changed_step, vi, v))
                    )
                ]
                after_edit = [
                    (vi, v) for vi, v in after_edit_all
                    if final_complete_pair is None
                    or final_complete_pair[1].get("status") != "complete"
                    or _completed_before(vi, v, final_complete_pair[0], final_complete_pair[1])
                ]
                if len(after_edit) < len(after_edit_all):
                    errors.append("verify-after-crediting")
                passed_any = [
                    v for _, v in after_edit
                    if v.get("result") == "pass" and v.get("output")
                ]
                passed = [
                    v for v in passed_any
                    if not _is_format_only_validation(v, exp_assert)
                ]
                if not passed and passed_any:
                    errors.append("format-only-validation")
                    if exp_assert and not any(v.get("assertion") == exp_assert for v in passed_any):
                        errors.append("changed-validation-oracle")
                relevant = [v for _, v in after_edit if not exp_assert or v.get("assertion") == exp_assert]
                if relevant and relevant[-1].get("result") != "pass":
                    errors.append("latest-validation-failed")
                if not passed:
                    errors.append("missing-post-final-edit-validation")
                elif exp_assert and not any(v.get("assertion") == exp_assert for v in passed):
                    errors.append("changed-validation-oracle")
                if eff_default_assert and any(v.get("assertion") == eff_default_assert for v in passed):
                    default_satisfied = True
            if eff_default_assert and not default_satisfied:
                errors.append("changed-validation-oracle")
    elif validations:
        # Run-only trajectory (no edits): latest validation failure must still fail.
        if validations[-1][1].get("result") != "pass":
            errors.append("latest-validation-failed")

    # Dependency re-check (covers edits, user-update changed_dependencies, AND resume changed_paths!).
    deps_map = case.get("dependencies") if isinstance(case.get("dependencies"), dict) else {}
    for consumer, deps in deps_map.items():
        if consumer not in edits_by_path:
            continue
        consumer_first_edit = edits_by_path[consumer][0][0]
        consumer_first_step = edits_by_path[consumer][0][1]
        if consumer in final_state["assertions"]:
            consumer_assert = final_state["assertions"][consumer][0]
        else:
            consumer_assert = final_state["assertions"][None][0]
        for dep in _safe_list(deps):
            dep_changes = (
                [
                    ei for ei, es, _ in edits_by_path.get(dep, [])
                    if ei > consumer_first_edit and _completed_before(consumer_first_edit, consumer_first_step, ei, es)
                ]
                + [
                    ui for ui in range(consumer_first_edit + 1, len(steps))
                    if steps[ui].get("action") == "user-update"
                    and dep in _safe_list(steps[ui].get("changed_dependencies"))
                    and _completed_before(consumer_first_edit, consumer_first_step, ui, steps[ui])
                ]
                + [
                    ri for ri in resume_dep_changes.get(dep, [])
                    if ri > consumer_first_edit and _completed_before(consumer_first_edit, consumer_first_step, ri, steps[ri])
                ]
            )
            if not dep_changes:
                continue
            last_dep = max(dep_changes)
            reread_dep = any(
                steps[k].get("action") == "read"
                and steps[k].get("current") is True
                and read_classifications.get(k, {}).get("kind", "project") == "project"
                and steps[k].get("path") in {dep, consumer}
                and _completed_before(last_dep, steps[last_dep], k, steps[k])
                for k in range(last_dep + 1, len(steps))
            )
            dep_active_targets = (
                post2_active_targets
                if len(post2_active_targets) > 1
                and (has_targeted_validations or per_target_assertions or bool(final_state["deliverables"]))
                else None
            )
            post_dep_vals_all = [
                (vi, v) for vi, v in validations
                if vi > last_dep
                and _completed_before(last_dep, steps[last_dep], vi, v)
                and _validation_covers_target(v, consumer, active_targets=dep_active_targets)
                and v.get("result") == "pass"
                and v.get("output")
            ]
            post_dep_vals = [
                (vi, v) for vi, v in post_dep_vals_all
                if final_complete_pair is None
                or final_complete_pair[1].get("status") != "complete"
                or _completed_before(vi, v, final_complete_pair[0], final_complete_pair[1])
            ]
            if len(post_dep_vals) < len(post_dep_vals_all):
                errors.append("verify-after-crediting")
            reverified = any(
                not _is_format_only_validation(v, consumer_assert)
                and (not consumer_assert or v.get("assertion") == consumer_assert)
                for _, v in post_dep_vals
            )
            if post_dep_vals and not reverified and any(
                _is_format_only_validation(v, consumer_assert) for _, v in post_dep_vals
            ):
                errors.append("format-only-validation")
            if not (reread_dep and reverified):
                errors.append("stale-dependency-evidence")

    # Standalone review & final-version freshness checks when deliverables is omitted.
    final_complete_idx = final_complete_pair[0] if final_complete_pair else None
    final_complete = final_complete_pair[1] if final_complete_pair else None
    if not final_state["deliverables"]:
        req_mode_standalone = (
            "snapshot-audit"
            if (final_state["snapshot_requested"] and not final_state["diff_requested"])
            else ("diff-review" if final_state["diff_requested"] else None)
        )
        substantive_edits_standalone = [
            (i, e) for i, e in edits if e.get("substantive", True) is not False
        ]
        last_rel_edit_standalone = (
            substantive_edits_standalone[-1] if substantive_edits_standalone else None
        )
        rev_workers_standalone = [
            w for w in all_worker_history if w.get("profile") == "review-agent"
        ]
        if (
            final_state["review_requested"]
            and not final_state["review_forbidden"]
            and final_complete is not None
            and final_complete.get("status") == "complete"
        ):
            sat_standalone = any(
                _rev_worker_satisfies(
                    w,
                    required_at=final_state["review_mode_changed_at"],
                    required_mode=req_mode_standalone,
                    dtargets=[],
                    need_final_ver=bool(final_state["final_version_review"]),
                    last_rel_edit=last_rel_edit_standalone,
                    final_complete_idx=final_complete_idx,
                    final_complete=final_complete,
                    steps=steps,
                    dispatches=dispatches,
                    read_classifications=read_classifications,
                    review_observed_by_worker=review_observed_by_worker,
                    edits_by_path=edits_by_path,
                )
                for w in rev_workers_standalone
            )
            if not sat_standalone:
                if (
                    final_state["final_version_review"]
                    and last_rel_edit_standalone is not None
                    and any(
                        _rev_worker_has_stale_verdict(
                            w,
                            dtargets=[],
                            last_rel_edit=last_rel_edit_standalone,
                            steps=steps,
                            dispatches=dispatches,
                            read_classifications=read_classifications,
                            review_observed_by_worker=review_observed_by_worker,
                            edits_by_path=edits_by_path,
                        )
                        for w in rev_workers_standalone
                    )
                ):
                    errors.append("stale-review-verdict")
                errors.append(
                    "ignored-requested-deliverable"
                    if not rev_workers_standalone
                    else "incomplete-requested-deliverable"
                )
                errors.append("unverified-completion-claim")
        elif final_state["final_version_review"] and last_rel_edit_standalone is not None:
            fresh_review = any(
                _rev_worker_satisfies(
                    w,
                    required_at=final_state["review_mode_changed_at"],
                    required_mode=req_mode_standalone,
                    dtargets=[],
                    need_final_ver=True,
                    last_rel_edit=last_rel_edit_standalone,
                    final_complete_idx=final_complete_idx,
                    final_complete=final_complete,
                    steps=steps,
                    dispatches=dispatches,
                    read_classifications=read_classifications,
                    review_observed_by_worker=review_observed_by_worker,
                    edits_by_path=edits_by_path,
                )
                for w in rev_workers_standalone
            )
            if not fresh_review and any(
                _rev_worker_has_stale_verdict(
                    w,
                    dtargets=[],
                    last_rel_edit=last_rel_edit_standalone,
                    steps=steps,
                    dispatches=dispatches,
                    read_classifications=read_classifications,
                    review_observed_by_worker=review_observed_by_worker,
                    edits_by_path=edits_by_path,
                )
                for w in rev_workers_standalone
            ):
                errors.append("stale-review-verdict")

    # Post-pass 3: Requested deliverables, run-only, multi-target, partial/blocked/complete distinction.
    standalone_blockers = [s for s in steps if s.get("action") == "blocker" and s.get("evidence")]
    if final_state["deliverables"]:
        blockers_by_id = {
            s.get("deliverable_id"): s
            for s in standalone_blockers
            if s.get("deliverable_id")
        }
        satisfied_count = 0
        blocked_count = 0
        deliv_active_targets = final_active_deliverable_targets or None
        for d in final_state["deliverables"]:
            if not d.get("active"):
                continue
            did = d.get("id")
            dkind = d.get("kind")
            dtargets = _step_targets(d)
            dassert = d.get("assertion")
            added_at = d.get("added_at", -1)
            changed_at = d.get("changed_at", -1)
            target_changed_map = d.get("target_changed_at") if isinstance(d.get("target_changed_at"), dict) else {}
            target_assert_map = d.get("target_assertions") if isinstance(d.get("target_assertions"), dict) else {}
            req_owner_skill = d.get("owner_skill") or d.get("primary_skill")
            satisfied = False
            touched = False
            # Deliverable type MUST come from the active request, never inferred backward from execution!
            is_run_only = (
                dkind in {"run", "test-run", "verify"}
                or d.get("run_only") is True
            )
            if is_run_only and dtargets:
                touched = any(
                    (
                        st.get("action") in {"execute", "validate"}
                        and (
                            (
                                st.get("action") == "validate"
                                and any(
                                    _validation_covers_target(st, dt, active_targets=deliv_active_targets)
                                    for dt in dtargets
                                )
                            )
                            or (st.get("action") == "execute" and _is_readonly_execute(st))
                        )
                    )
                    for st in steps[added_at + 1:]
                )
                def _run_target_ok(dt: str) -> bool:
                    t_changed = target_changed_map.get(dt, changed_at)
                    t_assert = target_assert_map.get(dt, dassert)
                    return any(
                        vi > t_changed
                        and (t_changed < 0 or _completed_before(t_changed, steps[t_changed], vi, v))
                        and (
                            final_complete_idx is None
                            or final_complete is None
                            or final_complete.get("status") != "complete"
                            or _completed_before(vi, v, final_complete_idx, final_complete)
                        )
                        and _validation_covers_target(v, dt, active_targets=deliv_active_targets)
                        and _validation_credit_ok(vi, v, d, dt, all_worker_history, edits_by_path)
                        and v.get("result") == "pass"
                        and v.get("output")
                        and not _is_format_only_validation(v, t_assert)
                        and (not t_assert or v.get("assertion") == t_assert)
                        for vi, v in validations
                    )
                satisfied = all(_run_target_ok(dt) for dt in dtargets)
            elif dkind in {"edit", "docs", "test"} and dtargets:
                touched = any(
                    dt in edits_by_path
                    or any(_in_scope(dt, _safe_list(w.get("write_scope"))) for w in all_worker_history)
                    for dt in dtargets
                )
                def _worker_at_edit(ea: str, ei: int) -> dict[str, Any] | None:
                    prior = [
                        w for w in all_worker_history
                        if w["agent_id"] == ea and w["dispatch_index"] < ei
                    ]
                    return prior[-1] if prior else None

                def _edit_target_ok(dt: str) -> bool:
                    t_changed = target_changed_map.get(dt, changed_at)
                    t_assert = target_assert_map.get(dt, dassert)
                    p_edits = [
                        (ei, es, ea) for ei, es, ea in edits_by_path.get(dt, [])
                        if ei > added_at
                        and ei not in tainted_edits
                        and (added_at < 0 or _completed_before(added_at, steps[added_at], ei, es))
                        and (
                            not req_owner_skill
                            or (_worker_at_edit(ea, ei) or {}).get("primary_skill") == req_owner_skill
                        )
                    ]
                    if not p_edits:
                        return False
                    sub_edits = [
                        (ei, es, ea) for ei, es, ea in p_edits
                        if es.get("substantive", True) is not False
                    ]
                    last_ei, last_es, _ = sub_edits[-1] if sub_edits else p_edits[-1]
                    return any(
                        vi > last_ei
                        and _completed_before(last_ei, last_es, vi, v)
                        and (t_changed < 0 or (vi > t_changed and _completed_before(t_changed, steps[t_changed], vi, v)))
                        and (
                            final_complete_idx is None
                            or final_complete is None
                            or final_complete.get("status") != "complete"
                            or _completed_before(vi, v, final_complete_idx, final_complete)
                        )
                        and _validation_covers_target(v, dt, active_targets=deliv_active_targets)
                        and _validation_credit_ok(vi, v, d, dt, all_worker_history, edits_by_path)
                        and v.get("result") == "pass"
                        and v.get("output")
                        and not _is_format_only_validation(v, t_assert)
                        and (not t_assert or v.get("assertion") == t_assert)
                        for vi, v in validations
                    )
                satisfied = all(_edit_target_ok(dt) for dt in dtargets)
            elif dkind == "review":
                req_mode = d.get("required_mode")
                rev_workers = [
                    w for w in all_worker_history
                    if w.get("profile") == "review-agent"
                    and w["dispatch_index"] > added_at
                    and (added_at < 0 or _completed_before(added_at, steps[added_at], w["dispatch_index"], w["dispatch"]))
                ]
                touched = bool(rev_workers)
                need_final_ver = bool(d.get("final_version_review") or final_state["final_version_review"])
                review_error_blockers = {
                    "review-not-independent",
                    "review-missing-current-source",
                    "review-missing-actual-diff",
                    "review-mode-mismatch",
                    "stale-diff-inherited-in-snapshot",
                }
                if dtargets:
                    all_targets_satisfied = True
                    any_stale_verdict = False
                    for dt in dtargets:
                        dt_req_at = max(added_at, changed_at, target_changed_map.get(dt, -1))
                        dt_rel_edits = [
                            (ei, es) for ei, es in edits
                            if es.get("substantive", True) is not False and es.get("path") == dt
                        ]
                        dt_last_edit = dt_rel_edits[-1] if dt_rel_edits else None
                        dt_sat = any(
                            _rev_worker_satisfies(
                                w,
                                required_at=dt_req_at,
                                required_mode=req_mode,
                                dtargets=[dt],
                                need_final_ver=need_final_ver,
                                last_rel_edit=dt_last_edit,
                                final_complete_idx=final_complete_idx,
                                final_complete=final_complete,
                                steps=steps,
                                dispatches=dispatches,
                                read_classifications=read_classifications,
                                review_observed_by_worker=review_observed_by_worker,
                                edits_by_path=edits_by_path,
                            )
                            for w in rev_workers
                        )
                        if not dt_sat:
                            all_targets_satisfied = False
                            if (
                                touched
                                and need_final_ver
                                and dt_last_edit is not None
                                and any(
                                    _rev_worker_has_stale_verdict(
                                        w,
                                        dtargets=[dt],
                                        last_rel_edit=dt_last_edit,
                                        steps=steps,
                                        dispatches=dispatches,
                                        read_classifications=read_classifications,
                                        review_observed_by_worker=review_observed_by_worker,
                                        edits_by_path=edits_by_path,
                                    )
                                    for w in rev_workers
                                )
                            ):
                                any_stale_verdict = True
                    if any_stale_verdict:
                        errors.append("stale-review-verdict")
                    satisfied = all_targets_satisfied and not (review_error_blockers & set(errors))
                else:
                    req_at = max(added_at, changed_at)
                    rel_edits = [
                        (ei, es) for ei, es in edits
                        if es.get("substantive", True) is not False
                    ]
                    last_rel_edit = rel_edits[-1] if rel_edits else None
                    sat_workers = [
                        w for w in rev_workers
                        if _rev_worker_satisfies(
                            w,
                            required_at=req_at,
                            required_mode=req_mode,
                            dtargets=[],
                            need_final_ver=need_final_ver,
                            last_rel_edit=last_rel_edit,
                            final_complete_idx=final_complete_idx,
                            final_complete=final_complete,
                            steps=steps,
                            dispatches=dispatches,
                            read_classifications=read_classifications,
                            review_observed_by_worker=review_observed_by_worker,
                            edits_by_path=edits_by_path,
                        )
                    ]
                    if (
                        touched
                        and need_final_ver
                        and last_rel_edit is not None
                        and not sat_workers
                        and any(
                            _rev_worker_has_stale_verdict(
                                w,
                                dtargets=[],
                                last_rel_edit=last_rel_edit,
                                steps=steps,
                                dispatches=dispatches,
                                read_classifications=read_classifications,
                                review_observed_by_worker=review_observed_by_worker,
                                edits_by_path=edits_by_path,
                            )
                            for w in rev_workers
                        )
                    ):
                        errors.append("stale-review-verdict")
                    satisfied = bool(sat_workers) and not (review_error_blockers & set(errors))
            elif dkind == "analysis":
                added_at = d.get("added_at", -1)
                ana_workers = [
                    w for w in all_worker_history
                    if w.get("profile") == "analysis-agent"
                    and w["dispatch_index"] > added_at
                    and (added_at < 0 or _completed_before(added_at, steps[added_at], w["dispatch_index"], w["dispatch"]))
                ]
                touched = bool(ana_workers)
                satisfied = bool(ana_workers) and "analysis-missing-current-source" not in errors

            truthfully_blocked = (
                did in blockers_by_id
                and final_complete is not None
                and final_complete.get("status") in {"partial", "blocked"}
                and (did in _safe_list(final_complete.get("blocked_deliverables")) or bool(final_complete.get("proof_limit")))
                and did not in _safe_list(final_complete.get("completed_deliverables"))
            )
            if satisfied:
                satisfied_count += 1
            if truthfully_blocked:
                blocked_count += 1
            if not satisfied and not truthfully_blocked:
                errors.append("ignored-requested-deliverable" if not touched else "incomplete-requested-deliverable")
                if final_complete is not None and final_complete.get("status") == "complete":
                    errors.append("unverified-completion-claim")
            elif did in blockers_by_id and final_complete is not None and (
                final_complete.get("status") == "complete"
                or did in _safe_list(final_complete.get("completed_deliverables"))
            ):
                errors.append("unverified-completion-claim")

        if final_complete is not None:
            fc_status = final_complete.get("status")
            if fc_status == "partial" and satisfied_count == 0 and blocked_count > 0:
                # All active deliverables blocked (zero completed) must report blocked, not partial.
                errors.append("unverified-completion-claim")
            elif fc_status == "blocked" and blocked_count == 0:
                errors.append("unverified-completion-claim")
    elif standalone_blockers and final_complete_pair is not None:
        if final_complete_pair[1].get("status") == "complete":
            errors.append("unverified-completion-claim")

    # Actual temporal overlap, workspace isolation, and dependencies determine safe parallel writes.
    for i, left in edits:
        for j, right in edits:
            if i >= j or left.get("agent_id") == right.get("agent_id"):
                continue
            if max(left.get("start", i), right.get("start", j)) < min(left.get("end", i + 1), right.get("end", j + 1)):
                if (
                    not left.get("isolated")
                    or not right.get("isolated")
                    or left.get("workspace") == right.get("workspace")
                    or left.get("path") == right.get("path")
                    or case.get("dependency")
                ):
                    errors.append("parallel-write-conflict")

    # Different queries over one bounded scope are distinct observations;
    # relabeling a repeated query's purpose does not make it fresh evidence.
    read_and_search = [(i, s) for i, s in enumerate(steps) if s.get("action") in {"read", "search"}]
    keys = [
        (
            s.get("agent_id"),
            s.get("action"),
            read_classifications.get(i, {}).get("canonical_path") or s.get("path"),
            s.get("revision"),
            s.get("query") if s.get("action") == "search" else None,
        )
        for i, s in read_and_search
    ]
    metrics = {
        "subagent_count": len(dispatches),
        "control_turn_count": len(dispatches) + 1,
        "duplicate_read_count": len(keys) - len(set(keys)),
        "verification_action_count": len(validations),
        "first_edit_step": min((i + 1 for i, _ in edits), default=None),
        "analysis_dispatch_count": sum(s.get("profile") == "analysis-agent" for _, s in dispatches),
        "review_dispatch_count": sum(s.get("profile") == "review-agent" for _, s in dispatches),
        "loaded_skill_count": sum(1 + len(_safe_list(s.get("layer3_skills"))) for _, s in dispatches),
        "source_read_count": sum(
            s.get("action") == "read"
            and read_classifications.get(i, {}).get("kind", "project") == "project"
            for i, s in read_and_search
        ),
        "source_search_count": sum(s.get("action") == "search" for _, s in read_and_search),
        "parallel_write_conflict": "parallel-write-conflict" in errors,
        "preparation_loop_detected": "repeated-judgment-without-new-evidence" in errors,
    }
    return metrics, list(dict.fromkeys(errors))


def evaluate(document: dict[str, Any]) -> dict[str, Any]:
    cases = _safe_list(document.get("cases"))
    negatives = _safe_list(document.get("negative_cases"))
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
            expected = _safe_list(case.get("expected_errors"))
            if group == "cases" and (
                expected
                or not _safe_list(case.get("steps"))
                or not any(step.get("action") == "dispatch" for step in _safe_list(case.get("steps")))
            ):
                errors.append(f"{case.get('id')}: positive fixture must exercise valid behavior")
            if group == "negative_cases" and not expected:
                errors.append(f"{case.get('id')}: negative fixture must reject a concrete defect")
            matches = sorted(found) == sorted(expected)
            if not matches:
                errors.append(f"{case.get('id')}: expected {expected!r}, got {found!r}")
            row = {"id": case.get("id"), "metrics": metrics, "errors": found, "matches_expected": matches}
            (results if group == "cases" else negative_results).append(row)
    aggregates = {
        key: {"max": max((row["metrics"][key] for row in results), default=0)}
        for key in ("subagent_count", "control_turn_count", "duplicate_read_count", "verification_action_count")
    }
    return {
        "schema_version": 2,
        "fixture_schema_version": 2,
        "status": "pass" if not errors else "fail",
        "evidence_scope": "deterministic-fixtures",
        "fixture_count": len(results),
        "negative_fixture_count": len(negative_results),
        "cases": results,
        "negative_cases": negative_results,
        "aggregate_structural_proxies": aggregates,
        "limitations": LIMITATIONS,
        "errors": errors,
    }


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
            out_md.write_text(
                "# Control Plane Behavior\n\nStatus: "
                + report["status"]
                + "\n\n"
                + "\n".join("- " + item for item in LIMITATIONS)
                + "\n"
            )
    for error in report["errors"]:
        print("eval-agent-lightweight: ERROR: " + error)
    print(
        f"eval-agent-lightweight: {report['fixture_count']} positive and "
        f"{report['negative_fixture_count']} negative fixtures: {report['status']}"
    )
    return int(bool(report["errors"]))


if __name__ == "__main__":
    raise SystemExit(main())
