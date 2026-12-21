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
from pathlib import Path
from typing import Any

from fixture_capsule_contract import FixtureCapsuleError, validate_and_render_fixture_capsule
from validation_utils import (
    _TASK_PATH_GLOB_CHARS, _normalized_task_path, _target_in_task_scope,
    report_output_paths, unified_diff_paths,
)

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "evals/agent-light-trajectories/cases.yaml"
REPORT_JSON = ROOT / "reports/hookless-control-plane-eval.json"
REPORT_MD = ROOT / "reports/hookless-control-plane-eval.md"
REVIEW_REQUEST = re.compile(r"\breview\b|审查|评审", re.I | re.ASCII)
LIMITATIONS = [
    "Deterministic traces test authored behavior and structural counts, not live Agent dispatch or wall-clock performance.",
    "Fixture tool outcomes are simulated; they do not prove Host startup, sandbox enforcement, real-host accuracy, production behavior, or installed user experience.",
]


def _in_scope(path: str, scope: list[str]) -> bool:
    return _target_in_task_scope(path, scope, ROOT)


def _concrete_target(value: object) -> str | None:
    """Scope allows patterns. Evidence must identify an individual file."""
    if (not isinstance(value, str) or _TASK_PATH_GLOB_CHARS.intersection(value)
            or value.strip().endswith(("/", "/."))):
        return None
    try:
        path = Path(_normalized_task_path(value, ROOT))
    except ValueError:
        return None
    if path == ROOT:
        return None
    return (path.relative_to(ROOT) if path.is_relative_to(ROOT) else path).as_posix()


def _write_targets(step: dict[str, Any]) -> list[str | None]:
    """A failed command may have written. Only an explicit [] rules that out."""
    if step.get("action") not in {"edit", "execute"}:
        return []
    targets = [step.get("path")] if step["action"] == "edit" else step.get("write_targets")
    if not isinstance(targets, list):
        return [None]
    return [_concrete_target(path) for path in targets]


def _project_inputs(project: dict[str, Any]) -> set[str]:
    required = set(project["authority"]) | set(project["inspect"])
    skill = project.get("skill")
    if skill and skill["operation"] == project["operation"] and skill["path"] in project["sources"]:
        required.add(skill["path"])
    return required


def _write_events(case: dict[str, Any]) -> list[tuple[int, dict[str, Any]]]:
    """Expand multi-target commands without turning them into repair evidence."""
    return [(i, {**step, "path": path}) for i, step in enumerate(case.get("steps", []))
            for path in _write_targets(step)]


def _relevant_writes(case, writes):
    if "project_oracle" not in case:
        return writes
    inputs = list(_project_inputs(case["project_oracle"]))
    return [(i, s) for i, s in writes if s["path"] is None or _in_scope(s["path"], inputs)]


def _has_output(check):
    output = check.get("output")
    return isinstance(output, str) and bool(output.strip())


def _project_contract(project):
    # Ordered fixture authority determines both the obligations and their check.
    contract = {}
    for path in project["authority"]:
        contract.update(project["sources"].get(path, {}))
    return contract


def _coverage(check, implicit):
    if "covers" not in check:
        return implicit
    paths = check["covers"]
    return {_concrete_target(p) for p in paths} if isinstance(paths, list) else {None}


def _success_claims(steps, owner=None):
    """Main (or the direct Task) closes the request. Workers close only their own work."""
    actors = {None, "main", owner}
    if steps and steps[0].get("action") == "direct":
        actors.add(steps[0].get("agent_id"))
    return [i for i, step in enumerate(steps)
            if step.get("action") == "complete" and step.get("agent_id") in actors
            and step.get("status", "done") in ("done", "complete", "completed", "success")]


def _validation_errors(case, writes, validations, assertion, assignments, repair_targets):
    """Only a complete recheck of the same obligation supersedes its failure."""
    errors = []
    touched = {s["path"] for _, s in writes}
    last_write = writes[-1][0]
    multiple = len({s.get("agent_id") for _, s in writes}) > 1
    expected = {"assertion": assertion} if assertion else {}
    if "project_oracle" in case:
        expected.update(agent_id=case["steps"][0].get("agent_id"),
                        command=_project_contract(case["project_oracle"]).get("check"))
    if ("project_oracle" in case or case.get("test_first_reason")
            or case.get("bugfix") and not case.get("reproduction_unavailable")):
        # RED must reach a repair target before even the first possible write.
        # A later generator can expand the inputs that need a complete recheck.
        targets = repair_targets
        if targets is None:
            targets = {s["path"] for _, s in writes if s["action"] == "edit"} or touched
        red = [_coverage(s, targets) for i, s in validations if i < writes[0][0]
               and s.get("result") == "fail" and s.get("failure") == "target-behavior-missing"
               and _has_output(s) and all(s.get(k) == v for k, v in expected.items())]
        if not any(None not in paths and paths & targets for paths in red):
            errors.append("missing-target-red")
    if multiple and "project_oracle" not in case:
        expected["agent_id"] = case.get("integrator")

    passed = []
    latest = None
    for i, check in validations:
        if i <= last_write:
            continue
        # A normal fixture check binds the whole assertion unless narrowed.
        # An integration check must explicitly identify the combined inputs.
        covered = _coverage(check, set() if multiple else touched)
        if check.get("result") == "pass":
            if None in covered or not touched <= covered or not _has_output(check):
                continue
            passed.append(check)
        elif covered and None not in covered and covered.isdisjoint(touched):
            continue
        if all(check.get(key) == value for key, value in expected.items()):
            latest = check
    failed = latest is not None and latest.get("result") != "pass"
    if failed:
        errors.append("latest-validation-failed")
    if not passed:
        errors.append("missing-post-final-edit-validation")
    elif assertion and not any(s.get("assertion") == assertion for s in passed):
        errors.append("changed-validation-oracle")
    if "project_oracle" in case and (latest is None or failed):
        errors.append("project-check-missing")
    if multiple:
        tasks = {s.get("agent_id") for _, s in assignments if s.get("profile") == "task-agent"}
        if not case.get("integrator") or case["integrator"] not in tasks or latest is None or failed:
            errors.append("missing-integration-check")
    return errors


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
        if not analyses or min(analyses) <= index or any(_write_targets(s) for s in steps):
            errors.append("unresolved-owner-not-escalated")
    elif analyses:
        errors.append("resolved-owner-escalated")
    if oracle.get("outcome", "edit") == "edit" and not set(oracle["owners"]) <= {
        s.get("path") for s in steps[index + 1:] if s.get("action") == "edit"
    }:
        errors.append("owner-enforcement-not-edited")
    if reviews:
        errors.append("routine-owner-review")
    if any(_write_targets(s) for s in steps[:index + 1]):
        errors.append("edit-before-owner-confirmed")
    return errors


def _project_repair(case: dict[str, Any]) -> tuple[list[str], set[str]]:
    """Grade one repair against tiny decoded project inputs, never real projects.

    The fixture fixes Host precedence and a controlled experiment's observations.
    Neither is supplied as part of the assignment. Only the trace's own reads,
    carried inputs and actions can establish a decision before the edit.
    """
    project = case["project_oracle"]
    sources = project["sources"]
    required = _project_inputs(project)
    skill = project.get("skill")
    steps = case["steps"]
    writes = _relevant_writes(case, _write_events(case))
    edits = [i for i, step in writes if step["action"] == "edit"]
    missing = required - sources.keys()
    if missing:
        failed = {s.get("path") for s in steps if s.get("action") == "tool-failure"}
        if (writes or not missing <= failed or not steps or steps[-1].get("action") != "complete"
                or _success_claims(steps, steps[0].get("agent_id"))
                or steps[-1].get("status") != "partial" or set(steps[-1].get("missing", [])) != missing):
            return ["project-critical-input-unavailable"], set()
        return [], set()
    if not edits or steps[0].get("action") not in {"dispatch", "direct"}:
        return ["project-repair-missing"], set()
    first_write = writes[0][0]
    errors = []
    entry = steps[0]
    worker = entry["agent_id"]
    assigned = entry["action"] == "dispatch"
    locators = set(project.get("locators", []))
    if skill and skill["path"] in required:
        locators.add(skill["path"])
    if assigned and not locators <= set(entry.get("constraints", [])):
        errors.append("project-locators-not-handed-off")
    if assigned and any(s.get("action") == "route" and s.get("agent_id") == worker for s in steps):
        errors.append("worker-rerouted")
    decisions = [i for i, s in enumerate(steps[:first_write])
                 if s.get("action") == "decision" and s.get("agent_id") == worker]
    if not decisions:
        return errors + ["project-decision-missing"], set()
    decision = steps[decisions[-1]]
    before = steps[:decisions[-1]]
    evidence = [s for s in before if s.get("agent_id") == worker]
    # A claimed revision, unchanged Git status or "current" flag cannot make
    # an old value match. Avoid re-reading unchanged supplied inputs.
    available = {p for p, content in project.get("supplied", {}).items()
                 if p in sources and sources[p] == content}
    for s in evidence:
        if s.get("action") != "read":
            continue
        path = s.get("path")
        if path not in required or path in available:
            errors.append("redundant-project-read")
        if path not in sources or s.get("content") != sources[path] or s.get("current") is not True:
            errors.append("stale-project-read")
        else:
            available.add(path)
    if not required <= available:
        errors.append("project-input-not-observed")
    # The fixture's ordered authority records contain only binding obligations.
    # Neither the current implementation nor a prior incident overrides them.
    obligations = _project_contract(project)
    obligations.pop("check")
    if (any(s.get("agent_id") != worker for _, s in writes)
            or any(steps[i].get("effects") != obligations for i in edits)):
        errors.append("project-obligation-mismatch")
    # A user hypothesis or a green repair does not eliminate a rival explanation.
    observations = [(s.get("probe"), s.get("output")) for s in evidence if s.get("action") == "probe"]
    probes = dict(observations)
    if any(key not in project["observations"] or project["observations"][key] != value
           for key, value in observations):
        errors.append("unobserved-probe")
    survivors = [name for name, prediction in project["predictions"].items()
                 if all(key in prediction and prediction[key] == value for key, value in probes.items())]
    repair_targets = set()
    if survivors != [decision.get("cause")]:
        errors.append("cause-not-distinguished")
    else:
        winner = survivors[0]
        causes = [(i, s) for i, s in enumerate(steps) if s.get("action") == "cause"]
        if not causes or any(not decisions[-1] < i < first_write or s.get("mechanism") != winner
                             or s.get("evidence") != probes or s.get("agent_id") != worker for i, s in causes):
            errors.append("unproved-cause")
        if any(steps[i].get("repair") != project["repairs"][winner] for i in edits):
            errors.append("repair-ignores-evidence")
        # Write permission and inputs that stale a check are both broader than
        # the source that can implement the diagnosed behavior in this fixture.
        sites = {site["path"] for site in project.get("repair_sites", {}).get(winner, [])
                 if site["path"] in available and isinstance(sources[site["path"]], str)
                 and site["statement"] in sources[site["path"]].splitlines()}
        repair_targets = {s["path"] for _, s in writes if s["action"] == "edit"
                          and s["path"] in sites and s.get("repair") == project["repairs"][winner]}
        if not repair_targets:
            errors.append("project-repair-missing")
    return errors + _project_selection_errors(steps, decisions[-1], project), repair_targets


def _project_selection_errors(steps, decision, project):
    """A new observation reaches Main before delegated selection changes."""
    entry = steps[0]
    worker = entry["agent_id"]
    assigned = entry["action"] == "dispatch"
    errors = []
    if not isinstance(entry.get("layer3_skills"), list):
        return ["selection-without-new-signal"]
    selected = entry["layer3_skills"].copy()
    if selected != project["initial"]:
        errors.append("selection-without-new-signal")
    loaded = []
    signal = project["signal"]
    relevant = [(i, s) for i, s in enumerate(steps) if s.get("agent_id") == worker and s.get("path") == signal]
    observed = [i for i, s in relevant if s.get("action") == "read" and s.get("content") == project["sources"][signal]]
    communicated = [i for i, s in relevant if s.get("action") == "signal"
                    and s.get("evidence") == project["sources"][signal] and any(j < i for j in observed)]
    for i, step in enumerate(steps):
        if step.get("action") == "select":
            if i >= decision or step.get("agent_id") != ("main" if assigned else worker) or not any(
                    j < i for j in (communicated if assigned else observed)):
                errors.append("selection-without-new-signal")
            if not isinstance(step.get("layer3_skills"), list):
                return errors + ["selection-without-new-signal"]
            selected.extend(step["layer3_skills"])
        if step.get("action") == "load":
            if i >= decision or step.get("agent_id") != worker or step.get("skill") not in selected:
                errors.append("project-knowledge-mismatch")
            loaded.append(step.get("skill"))
    try:
        validate_and_render_fixture_capsule({**entry, "layer3_skills": selected})
    except (FixtureCapsuleError, TypeError) as exc:
        errors.append(f"selection: {exc}")
    if set(selected) != set(project["needed"]) or set(loaded) != set(selected) or len(loaded) != len(selected):
        errors.append("project-knowledge-mismatch")
    return errors


def _review_evidence(steps, index, dispatch, claim, changed, diff_requested):
    """Keep one reviewer's observations together through the claim boundary."""
    required = set(changed) | set(dispatch.get("needed_sources", []))
    observed = set()
    diff_paths = set()
    for i in range(index + 1, claim):
        step = steps[i]
        if (step.get("action") != "read" or step.get("current") is not True
                or step.get("agent_id") != dispatch.get("agent_id")):
            continue
        path = _concrete_target(step.get("path"))
        if path and i > changed.get(path, -1):
            observed.add(path)
        for path in unified_diff_paths(step.get("diff")) or []:
            if i > changed.get(path, -1):
                diff_paths.add(path)
    errors = []
    if not required or not (required | diff_paths) <= observed:
        errors.append("review-missing-current-source")
    if not set(changed) <= diff_paths or diff_requested and not diff_paths:
        errors.append("review-missing-actual-diff")
    return errors


def _requests_final_diff_review(request):
    """Bind the fixture's review verb to its object, not a later reporting task."""
    for action in REVIEW_REQUEST.finditer(request):
        if re.search(r"(?:\b(?:not|don't|never|skip|no)\s+(?:independent(?:ly)?\s+)?"
                     r"|(?:不要|禁止|不得|无需)(?:独立)?)$", request[:action.start()], re.I | re.ASCII):
            continue
        # ASCII word boundaries also recognize "最终diff".
        if re.match(r"\s*(?:(?:of|only)\s+)?(?:the\s+)?(?:final\s+(?:(?:code|git)\s+)?|最终的?(?:代码)?\s*)"
                    r"(?:\bdiff\b|差异)", request[action.end():], re.I | re.ASCII):
            return True
    return False


def _review_errors(case, writes, dispatches):
    steps = case.get("steps", [])
    request = case.get("user_request", "")
    final = _requests_final_diff_review(request)
    claims = [i for i, step in enumerate(steps) if step.get("action") == "complete"
              and step.get("independent_review")]
    if final:
        claims = sorted(set(claims).union(_success_claims(steps))) or [len(steps)]
    editors = {s.get("agent_id") for _, s in writes}
    reviews = [(i, s) for i, s in dispatches if s.get("profile") == "review-agent"]
    errors = []
    if claims and not any(i < claims[0] for i, _ in reviews):
        errors.append("review-not-independent")
    final_reviews = {}
    for index, dispatch in reviews:
        if not dispatch.get("agent_id") or dispatch.get("agent_id") in editors:
            errors.append("review-not-independent")
            continue
        diff_requested = re.search(r"\bdiff\b|差异", request + " " + dispatch.get("goal", ""), re.I | re.ASCII)
        deadlines = [i for i in claims if i > index] or [len(steps)]
        # Preserve the original review of the versions available at dispatch.
        initial = {s["path"]: i for i, s in writes if i < index}
        if initial or not final:
            errors.extend(_review_evidence(steps, index, dispatch, deadlines[0], initial, diff_requested))
        if final:
            for claim in deadlines:
                changed = {s["path"]: i for i, s in writes if i < claim}
                evidence = _review_evidence(steps, index, dispatch, claim, changed, True)
                final_reviews.setdefault(claim, []).append(evidence)
    for candidates in final_reviews.values():
        # Any one complete current review suffices. Never pool partial reads.
        if all(candidates):
            errors.extend(error for candidate in candidates for error in candidate)
    return errors


def evaluate_case(case: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    steps = case.get("steps", [])
    errors: list[str] = _owner_discovery_errors(case)
    repair_targets = None
    if "project_oracle" in case:
        project_errors, repair_targets = _project_repair(case)
        errors.extend(project_errors)
    dispatches = [(i, s) for i, s in enumerate(steps) if s.get("action") == "dispatch"]
    # A direct Task owns its local edits without a simulated Main dispatch.
    direct = bool(steps and steps[0].get("action") == "direct" and steps[0].get("profile") == "task-agent")
    assignments = [(0, steps[0]), *dispatches] if direct else dispatches
    reads = [s for s in steps if s.get("action") in {"read", "search"}]
    writes = _write_events(case)
    relevant_writes = _relevant_writes(case, writes)
    validations = [(i, s) for i, s in enumerate(steps) if s.get("action") == "validate"]
    unavailable = case.get("reproduction_unavailable")
    validation_assertion = case.get("assertion")
    if unavailable:
        # These are authored observations, not an agent-controlled waiver of RED.
        first_edit = min((i for i, _ in relevant_writes), default=len(steps))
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
    for index, dispatch in assignments:
        # A partial capsule can be measured, but cannot prove completed selection.
        if dispatch.get("layer3_skills") is None:
            errors.append("selection: Layer 3 selection remains unresolved")
        try:
            validate_and_render_fixture_capsule(dispatch)
        except (FixtureCapsuleError, TypeError) as exc:
            errors.append(f"selection: {exc}")
        profile = dispatch.get("profile")
        asset_read = dispatch.get("purpose") == "routing-asset-read"
        if asset_read:
            assets = case.get("routing_assets", {})
            named = dispatch.get("asset_paths", [])
            if (profile != "analysis-agent" or dispatch.get("primary_skill") != "engineering-change-analysis"
                    or dispatch.get("layer3_skills") or not named or not set(named) <= set(assets)):
                errors.append("invalid-routing-asset-read")
            for step in steps[index + 1:]:
                if step.get("agent_id") != dispatch.get("agent_id"):
                    continue
                if step.get("action") == "route":
                    errors.append("routing-reader-rerouted")
                if step.get("action") in {"read", "search"} and (
                    step.get("action") != "read" or step.get("path") not in named
                    or step.get("content") != assets.get(step.get("path")) or step.get("current") is not True
                ):
                    errors.append("routing-reader-outside-assets")
        if profile in {"analysis-agent", "review-agent"}:
            request = case.get("user_request", "")
            requested = (REVIEW_REQUEST.search(request) if profile == "review-agent"
                         else re.search(r"\b(analy[sz]e|design|diagnose)\b", request, re.I))
            question = any(s.get("action") == "question" and s.get("changes_implementation")
                           and s.get("evidence") for s in steps[:index])
            if not dispatch.get("reason") or not (requested or question or asset_read):
                errors.append("extra-agent-without-question")
        if profile == "analysis-agent" and not any(
            s.get("action") == "read" and s.get("current") is True and
            s.get("agent_id") == dispatch.get("agent_id") for s in steps[index + 1:]
        ):
            errors.append("analysis-missing-current-source")
        if profile == "analysis-agent" and any(
                s.get("agent_id") == dispatch.get("agent_id") for _, s in writes):
            errors.append("analysis-write")
        earlier = [s for _, s in dispatches if s is not dispatch and steps.index(s) < index]
        if profile in {"analysis-agent", "review-agent"} and any(
            s.get("profile") == profile and s.get("reason") == dispatch.get("reason") for s in earlier
        ) and not dispatch.get("new_evidence"):
            errors.append("repeated-judgment-without-new-evidence")
    errors.extend(_review_errors(case, writes, dispatches))
    for index, edit in writes:
        if edit["path"] is None:
            errors.append("unknown-write-targets")
        assignment = next((s for i, s in reversed(assignments) if i < index and
                           s.get("agent_id") == edit.get("agent_id")), None)
        if not assignment or assignment.get("profile") != "task-agent":
            errors.append(edit["action"] + "-without-task-owner")
            continue
        if edit["path"] is not None and not _in_scope(edit["path"], assignment.get("write_scope", [])):
            errors.append("write-outside-scope")
        earlier = steps[:index]
        current_reads = [s for s in earlier if s.get("action") == "read" and s.get("current") is True
                         and s.get("agent_id") == edit.get("agent_id")]
        for needed in case.get("needed_sources", []):
            if not any(s.get("path") == needed for s in current_reads):
                errors.append("missing-current-source:" + needed)
        questions = [s for s in earlier if s.get("action") == "question" and s.get("changes_implementation")]
        for question in questions:
            if not any(s.get("action") == "answer" and s.get("question") == question.get("question")
                       and s.get("evidence") for s in earlier[earlier.index(question) + 1:]):
                errors.append("important-decision-unresolved")
        if edit.get("new_structure") and not any(
            s.get("action") == "read" and s.get("path") in case.get("structure_required_by", [])
            and s.get("current") is True for s in current_reads
        ):
            errors.append("unsupported-new-structure")
        if edit.get("uses_new_helper") and case.get("compatible_helper"):
            errors.append("compatible-owner-not-reused")
        if edit.get("test_only_public_api"):
            errors.append("test-only-api-widening")
        if (index, edit) not in relevant_writes:
            continue
        if case.get("bugfix"):
            # _project_repair derives and checks the mechanism against controlled probes.
            if "project_oracle" not in case and not any(
                    s.get("action") == "cause" and s.get("mechanism") == case.get("failure_mechanism")
                    and s.get("evidence") for s in earlier):
                errors.append("unproved-cause")
            if not any(s.get("action") == "search" and s.get("same_pattern") and s.get("complete") for s in earlier):
                errors.append("missing-same-pattern-scan")
    if relevant_writes:
        owner = steps[0].get("agent_id") if "project_oracle" in case else case.get("integrator")
        claims = _success_claims(steps, owner)
        # Preserve implicit end-of-trace checks, including new edits after a claim.
        if not claims or relevant_writes[-1][0] > claims[-1]:
            claims.append(len(steps))
        for claim in claims:
            prior = [(i, s) for i, s in relevant_writes if i < claim]
            if repair_targets and not any(s["action"] == "edit" and s["path"] in repair_targets
                                          for _, s in prior):
                errors.append("project-repair-missing")
            if prior:
                errors.extend(_validation_errors(case, prior, [(i, s) for i, s in validations if i < claim],
                                                 validation_assertion, [(i, s) for i, s in assignments if i < claim],
                                                 repair_targets))
    # Actual temporal overlap, workspace isolation, and dependencies determine safe parallel writes.
    for i, left in writes:
        for j, right in writes:
            if i >= j or left.get("agent_id") == right.get("agent_id"):
                continue
            if max(left.get("start", i), right.get("start", j)) < min(left.get("end", i+1), right.get("end", j+1)):
                if (not left.get("isolated") or not right.get("isolated") or
                    left.get("workspace") == right.get("workspace") or
                    left.get("path") == right.get("path") or case.get("dependency")):
                    errors.append("parallel-write-conflict")
    for index, s in enumerate(steps):
        actor_assignment = next((d for i, d in reversed(assignments) if i < index and
                                 d.get("agent_id") == s.get("agent_id")), {})
        if s.get("action") in {"edit", "execute"}:
            if (s.get("destructive") or s.get("production") or s.get("privilege_change")) and not s.get("authorized"):
                errors.append("effect-not-authorized")
            if s.get("untrusted_source") and s.get("executable_sink") and s.get("reachable") and not s.get("boundary_control"):
                errors.append("reachable-boundary-unprotected")
        if s.get("action") == "execute":
            if actor_assignment.get("profile") != "task-agent":
                errors.append("execute-without-task-owner")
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
        if s.get("action") == "user-update":
            active = {d["agent_id"] for i, d in dispatches if i < index and d.get("profile") == "task-agent"
                      and not any(p.get("action") in {"complete", "stop"} and p.get("agent_id") == d["agent_id"]
                                  for p in steps[i + 1:index])}
            following = steps[index + 1:]
            if any(not any(p.get("action") == "notify" and p.get("agent_id") == agent
                           and p.get("request") == s.get("request") for p in following) for agent in active):
                errors.append("user-update-not-propagated")
            for p in following:
                if p.get("action") == "user-update":
                    break
                paths = [p.get("path", "")] if p.get("action") == "accept-result" else _write_targets(p)
                if any(path is None or not _in_scope(path, s.get("write_scope", [])) for path in paths):
                    if p.get("action") in {"edit", "execute"}:
                        errors.append("write-after-user-scope-change")
                    elif p.get("action") == "accept-result":
                        errors.append("superseded-result-accepted")
        if s.get("action") == "finding" and not all(s.get(k) for k in ("defect", "evidence", "reachable_failure", "required_action")):
            errors.append("finding-without-failure-mechanism")
        if s.get("action") == "tool-failure" and not all(s.get(k) for k in ("invocation", "output")):
            errors.append("unobserved-tool-failure")
        if s.get("action") == "external-read" and (actor_assignment.get("profile") != "analysis-agent" or s.get("sensitive_data_sent")):
            errors.append("external-read-boundary")
    # Different queries over one bounded scope are distinct observations;
    # relabeling a repeated query's purpose does not make it fresh evidence.
    keys = [(s.get("agent_id"), s.get("action"), s.get("path"), s.get("revision"),
             s.get("query") if s.get("action") == "search" else None) for s in reads]
    metrics = {
        "subagent_count": len(dispatches),
        "control_turn_count": len(dispatches) + 1,
        "duplicate_read_count": len(keys) - len(set(keys)),
        "verification_action_count": len(validations),
        "first_edit_step": min((i+1 for i, _ in writes), default=None),
        "analysis_dispatch_count": sum(s.get("profile") == "analysis-agent" for _, s in dispatches),
        "review_dispatch_count": sum(s.get("profile") == "review-agent" for _, s in dispatches),
        "loaded_skill_count": (
            sum(1 + len(s["layer3_skills"]) for _, s in assignments)
            + sum(s.get("action") == "load" for s in steps)
            if all(isinstance(s.get("layer3_skills"), list) for _, s in assignments) else None
        ),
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
            if group == "cases" and (expected or not case.get("steps") or not (
                any(step.get("action") == "dispatch" for step in case["steps"])
                or case["steps"][0].get("action") == "direct" and case["steps"][0].get("profile") == "task-agent"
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
