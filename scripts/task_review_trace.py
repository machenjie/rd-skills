"""Compare a supplied observation to independent, point-local task decisions.

Offline only. Paths identify the tracked projection of ONE installation. A
constructed read expands the full package body. Other observations bind its
bytes but cannot establish that a real Host delivered them.
"""
from __future__ import annotations

import json
from pathlib import Path

from expert_panel_review import _canonical_artifact_path, _lowercase_sha256, _sha256, _string_list
from fixture_capsule_contract import classify_recipient_read_path
from validation_utils import (
    CORE_CONTRACTS,
    ValidationProblem,
    _load_handoff_registry_rows_and_authority,
    canonicalize_handoff_reference_path,
    layer3_selector_runtime_selection_receipt_errors,
    reference_context_staged_plan,
    resolve_handoff_reference_contract,
)


def _asset(case, path):
    if not isinstance(path, str) or not path.startswith("skills/") or ".." in path.split("/"):
        raise ValueError("invalid task path")
    _, primary, relative = path.split("/", 2)
    if primary not in case["candidates"]:
        raise ValueError(f"outside reviewed Professional roots: {path}")
    info = classify_recipient_read_path(relative, primary_skill=primary, from_package=True)
    if (info["error"] or info["canonical_path"] != relative
            or info["owner"] not in [primary, *case["candidates"][primary]]
            or (info["role"] and info["role"] not in case["roles"])):
        raise ValueError(f"invalid reviewed asset or owner: {path}")
    return primary, info


def validate_issue(case: dict, issue_key: str) -> list[str]:
    """Check the scope of every proposal, including omissions and exclusions."""
    if not isinstance(issue_key, str) or not issue_key:
        raise ValueError("missing task obligation")
    alternatives = issue_key.split("|")
    if len(set(alternatives)) != len(alternatives):
        raise ValueError("repeated alternative")
    scopes = set()
    for path in alternatives:
        primary, info = _asset(case, path)
        scopes.add((primary, info["owner"], info["kind"], info["subtype"], info["role"]))
    if len(scopes) != 1:
        raise ValueError("alternatives must share an owner and asset type")
    return sorted(alternatives)


def _file(root, path):
    return _canonical_artifact_path(path, validation_root=root, label="delivery")


def _check_discovery(root, primary, info, roles, required, available):
    """Check a recipient's open choice against already applied knowledge only."""
    runtime = f"skills/{primary}/references/runtime/"
    selector = runtime + "selector.json"
    owner = info["owner"]
    if info["subtype"] == "selector" and info["canonical_path"].startswith("references/runtime/selectors/"):
        # Some entries explicitly authorize a direct shard, e.g. known local
        # mechanisms during diagnosis. Do not require a redundant envelope.
        if selector not in available:
            entry = _file(root, f"skills/{primary}/SKILL.md").read_text(encoding="utf-8")
            if selector in required or info["canonical_path"] not in entry:
                raise ValueError(f"missing or late selector: {selector}")
    elif info["kind"] in ("primary_reference", "layer3_reference"):
        index = runtime + f"reference-records/{owner}.json"
        if index not in available:
            raise ValueError(f"missing or late owner lookup: {index}")
    elif info["kind"] == "layer3_body":
        document = json.loads(_file(root, selector).read_bytes())
        if "decisions" in document:
            allowed = {runtime + row["path"] for row in document["decisions"]
                       if row["profile"] in roles}
            allowed.add(runtime + document["complete"]["path"])
            shards = allowed & available
        else:
            shards = {selector} & available
        for path in sorted(shards):
            rules = json.loads(_file(root, path).read_bytes())
            if rules["professional_skill"] != primary:
                raise ValueError(f"wrong selector owner: {path}")
            if rules.get("profile") in roles and owner in rules.get("selected_layer3", []):
                return path
            for group in rules.get("selection", []):
                if roles.intersection(group["profiles"]) and (
                    owner in group["additional_layer3"]
                    or any(owner in rule["layer3"] for rule in group["rules"])
                ):
                    return path
        raise ValueError(f"missing selector or no matching selector partition for {owner}")


def _check_selection(root, case, selected, registry):
    """Reuse handoff authorization and prerequisite rules on observed choices."""
    rows, authority = registry
    # Screening an entry is not activation. At least one Primary must still
    # have its role and every other selected asset remains in scope.
    primaries = {primary for primary, info in selected.values() if not info.get("exploratory")}
    if not primaries or (case["entry"] != "direct" and len(primaries) != 1):
        raise ValueError("missing or ambiguous Primary")
    for primary in sorted(primaries):
        assets = [info for name, info in selected.values() if name == primary]
        roles = [a["role"] for a in assets if a["role"]]
        if (f"skills/{primary}/SKILL.md" not in selected or len(roles) != 1
                or any(a.get("exploratory") for a in assets)
                or roles[0] not in rows[primary]["role_support"]):
            raise ValueError(f"missing entry or invalid role for {primary}")
        role = roles[0]
        resolve_handoff_reference_contract(
            primary_skill=primary, profile=role, root=root,
            authorized_layer3=rows[primary]["layer3_candidates"],
            rows_by_name=rows, context_authority=authority,
            brief=case.get("handoff", {}).get("selection_owner") == "engineering-brief",
            layer3_skills=[a["owner"] for a in assets if a["kind"] == "layer3_body"],
            professional_references=[a["canonical_path"] for a in assets
                                     if a["kind"] == "primary_reference"],
            layer3_references=[a["canonical_path"] for a in assets
                               if a["kind"] == "layer3_reference"],
        )


def _handoff_context(root, case, primary, role, authority):
    """Validate selection authority at assignment, before any dependent read."""
    # Host entry (direct/Main/return) does not identify the contract path.
    # Without a supplied handoff only the initial, non-Brief path applies.
    contract = CORE_CONTRACTS["route_decision_contract"]
    handoff = case.get("handoff", {})
    if handoff:
        path, selection_owner = handoff["path"], handoff["selection_owner"]
    else:
        path, = [p for p, profiles in contract["path_start_profiles"].items() if role in profiles]
        selection_owner = contract["main_execution_producer"]
    target_scope = case.get("target_scope")
    replayed = False
    if selection_owner == "engineering-brief":
        # The assignment can cover more owners than the recipient has read so
        # far. Ordering comes from the bound grant, not the trace or receipt.
        assigned = [info["owner"] for name, info in
                    (_asset(case, path) for path in case.get("exact") or [])
                    if name == primary and info["kind"] == "layer3_body"]
        manifest = f"skills/{primary}/references/runtime/integrity-manifest.json"
        build = json.loads(_file(root, manifest).read_bytes())["build_identity"]
        replayed = not layer3_selector_runtime_selection_receipt_errors(
            handoff.get("selector_receipt"),
            expected_owner=selection_owner, expected_profile=role, expected_professional=primary,
            expected_selection_kind={"task-agent": "implementation-risk",
                                     "review-agent": "review-risk"}.get(role),
            expected_selected_layer3=assigned,
            expected_build_identity=build,
        )
        # The staged planner checks carriers only on sequenced pages. An
        # exact grant based on a Brief needs valid authority even without one.
        if (not replayed or handoff.get("brief_current") is not True
                or handoff.get("brief_task_id") != case["id"]
                or (role == "review-agent" and handoff.get("review_fresh") is not True)
                or handoff.get("available_carrier_fields") != authority["carrier_fields"][role][selection_owner]):
            raise ValueError("prerequisite: invalid Brief assignment")
        _string_list(
            [target_scope] if isinstance(target_scope, str) else target_scope,
            label="prerequisite: Brief target_scope entries", allow_empty=False,
        )
    return dict(
        path=path, profile=role, selection_owner=selection_owner,
        available_carrier_fields=handoff.get("available_carrier_fields"),
        receipt_replayed=replayed, brief_current=handoff.get("brief_current") is True,
        review_fresh=handoff.get("review_fresh") is True,
        task_id=case["id"], brief_task_id=handoff.get("brief_task_id"),
        target_scope=target_scope,
    )


def _check_reference_role(root, primary, owner, relative, roles):
    # Evaluator inspection of delivery never credits either actor with a read.
    index = f"skills/{primary}/references/runtime/reference-records/{owner}.json"
    records = json.loads(_file(root, index).read_bytes())["reference_records"]
    match = [r for r in records if r["path"] == relative]
    if len(match) != 1 or len(roles) != 1 or roles[0] not in match[0]["required_by"]:
        raise ValueError(f"delivery: {index} does not authorize {relative}")


def _check_read(root, case, selected, step, authority, contexts):
    """Validate the actual owner partition and prior output at read time."""
    primary, info = selected[step["path"]]
    if info["kind"] not in ("primary_reference", "layer3_reference"):
        if "prior_results" in step:
            raise ValueError("prior results require a dependent Reference")
        if not info["role"]:
            return
        key = primary, info["role"]
        contexts[key] = _handoff_context(root, case, *key, authority)
        if case.get("handoff"):
            plan = reference_context_staged_plan(authority, references=[], **contexts[key])
            if not plan["reachable"]:
                raise ValueError(f"prerequisite: {plan['failure_id']}")
        return
    assets = [a for name, a in selected.values() if name == primary]
    roles = [a["role"] for a in assets if a["role"]]
    owner, local, relative = canonicalize_handoff_reference_path(
        info["canonical_path"], professional_skill=primary,
        allowed_layer3=[a["owner"] for a in assets if a["kind"] == "layer3_body"],
    )
    _check_reference_role(root, primary, owner, relative, roles)
    role = roles[0]
    plan = reference_context_staged_plan(
        authority, references=[(owner, local)], **contexts[primary, role],
        # A dependent page needs a scoped predecessor output, even for a Brief.
        prior_results=step.get("prior_results") or [],
    )
    if not plan["reachable"]:
        raise ValueError(f"prerequisite: {plan['failure_id']}")


_FIELDS = {
    "select": {"path"}, "lost": {"path"}, "revoke": {"path"},
    "read": {"path", "sha256", "from_package", "prior_results", "profile"},
    "reuse": {"path", "sha256", "from_package", "from_path"},
    "apply": {"path", "evidence", "exploratory", "discovery_only"}, "redo": {"path", "evidence"},
    "notify": {"evidence"}, "return": {"evidence", "paths"},
    "approve": {"paths", "evidence"},
}


def _steps(trace, count):
    if (not isinstance(trace, dict) or set(trace) != {"executor", "kind", "steps"}
            or trace["kind"] not in ("constructed", "self-report", "host-observation")
            or not isinstance(trace["executor"], str)
            or trace["executor"] != trace["executor"].strip()
            or trace["executor"] in ("", "main")
            or not isinstance(trace["steps"], list)):
        raise ValueError("invalid trace, kind or executor")
    groups = [[] for _ in range(count)]
    previous = 0
    for step in trace["steps"]:
        if not isinstance(step, dict):
            raise ValueError("invalid observation")
        point = step["point"]
        if type(point) is not int or not previous <= point < count:
            raise ValueError("out-of-order or out-of-scope observation")
        action = step["action"]
        if action not in _FIELDS or set(step) - _FIELDS[action] - {"point", "action", "actor"}:
            raise ValueError(f"invalid {action} observation")
        actor = step.get("actor", trace["executor"])
        if actor == "main" and action in ("read", "reuse", "apply"):
            if set(step) - {"point", "actor", "action", "path", "sha256", "from_package", "profile", "evidence"}:
                raise ValueError("invalid Main lookup fields")
        elif actor != ("main" if action == "approve" else trace["executor"]):
            raise ValueError(f"wrong actor for {action}")
        if "path" in _FIELDS[action] and not isinstance(step.get("path"), str):
            raise ValueError(f"missing {action} path")
        if "evidence" in _FIELDS[action] and (
            not isinstance(step.get("evidence"), str)
            or not step["evidence"].strip() or step["evidence"] == step.get("path")
        ):
            raise ValueError(f"missing {action} evidence")
        groups[point].append(step)
        previous = point
    return groups


def _after_source_discovery(case, groups, issues):
    """Only a direct comparison of bound sources can precede first use."""
    marked = [s for group in groups for s in group if "discovery_only" in s]
    if not marked:
        return {}
    scope_point = 0 if groups[0] else 1
    if (case["entry"] != "direct" or case.get("handoff") or case.get("exact") or case.get("open")
            or len(groups) < 2 or len(marked) != 2
            or any(s["point"] != scope_point or s["discovery_only"] is not True for s in marked)):
        raise ValueError("invalid direct discovery boundary")
    # The panel checks these bindings against the actual versions. The trace
    # checker has no access to the executor's source reads or verdict timing.
    artifact = case.get("artifact")
    if not isinstance(artifact, dict) or set(artifact) != {"files", "seed_sha256", "after_sha256"}:
        raise ValueError("discovery requires bound source versions")
    files = _string_list(artifact["files"], label="discovery files", allow_empty=False)
    if len(set(files)) != len(files) or any(
        not f.isprintable() or "\\" in f or ":" in f
        or any(part in ("", ".", "..") for part in f.split("/")) for f in files
    ):
        raise ValueError("invalid discovery files")
    for field in ("seed_sha256", "after_sha256"):
        _lowercase_sha256(artifact[field], label=field)

    initial, assessment = groups[:2]
    primary, entry = _asset(case, marked[0]["path"])
    if scope_point == 1:
        # Source observations can precede owner selection. Keep both actual
        # reads at point one and separate scoping from the later verdict.
        owner, role = _asset(case, marked[1]["path"])
        opening = [(action, s["path"]) for s in marked for action in ("select", "read", "apply")]
        initial, assessment = assessment[:len(opening)], assessment[len(opening):]
        if (entry["subtype"] != "entry" or owner != primary or not role["role"]
                or [(s["action"], s.get("path")) for s in initial] != opening):
            raise ValueError("source comparison must open with the entry and its role")

    # Normal selection checks still require a valid, read and applied pair.
    intake = {s["path"] for s in marked}
    if (len(intake) != 2 or any(issues.get(p) != "required" for p in intake)
            or any("exploratory" in s or s["action"] not in ("select", "read", "apply") or s["path"] not in intake
                   or (s["action"] == "apply" and "discovery_only" not in s) for s in initial)):
        raise ValueError("discovery requires only the initial entry and role")
    used = set()
    for step in assessment:
        if "exploratory" in step or step["action"] not in ("select", "read", "apply", "reuse"):
            raise ValueError("invalid continuation after discovery")
        path = step["path"]
        owner, asset = _asset(case, path)
        if path in intake:
            if step["action"] == "apply":
                used.add(path)
        elif used or owner != primary or asset["kind"] == "entry_or_role":
            raise ValueError("changed owner, role or late material after discovery")
    if used != intake:
        raise ValueError("missing entry or role application after discovery")
    # A later decision cannot downgrade even the pair used to scope the work.
    return {k: v for k, v in issues.items() if v == "required"}


def _read_body(root, trace, step, asset, roles):
    path = step["path"]
    body = _file(root, path)
    if not body.read_bytes().strip():
        raise ValueError(f"empty body: {path}")
    if "from_package" in step:
        if (trace["kind"] != "constructed" or step["from_package"] is not True
                or "sha256" in step):
            raise ValueError(f"invalid constructed read: {path}")
    elif step.get("sha256") != _sha256(body):
        raise ValueError(f"missing or stale body: {path}")
    if "profile" in step:
        profile = step["profile"]
        if (asset["subtype"] != "selector" or profile not in roles
                or not any(profile in group["profiles"]
                           for group in json.loads(body.read_bytes()).get("selection", []))):
            raise ValueError(f"invalid selector profile: {path}")
    return body


def _main_lookups(root, case, trace, steps, grant, selected, changes, required, held, prior):
    """Check only Main's evidence for this grant. Never populate worker context."""
    (primary, role), = [(p, a["role"]) for p, a in selected.values() if a["role"]]
    choices = []
    for path in grant:
        name, asset = _asset(case, path)
        if name != primary:
            raise ValueError(f"outside assigned Primary: {path}")
        if changes.get(path) in ("required", "optional"):
            choices.append(asset)
    layers = {a["owner"]: a for a in choices if a["kind"] == "layer3_body"}
    read, applied, selectors = set(), set(), set()
    for step in steps:
        path, action = step["path"], step["action"]
        name, asset = _asset(case, path)
        if (name != primary or asset["kind"] != "selector_or_index"
                or changes.get(path) not in ("required", "optional")
                or path in grant or path in selected or path in case.get("open", [])):
            raise ValueError(f"outside Main lookup scope: {path}")
        if action == "apply":
            if path not in read or path in applied:
                raise ValueError(f"missing or repeated Main lookup: {path}")
            applied.add(path)
            continue
        if path in read or (action == "reuse") != (path in held):
            raise ValueError(f"duplicate read or unavailable Main reuse: {path}")
        body = _read_body(root, trace, step, asset, {role})
        if asset["subtype"] == "selector":
            if json.loads(body.read_bytes())["professional_skill"] != primary:
                raise ValueError(f"wrong selector owner: {path}")
            _check_discovery(root, primary, asset, {role}, required, prior | applied)
            selectors.add(path)
        else:
            owner = asset["owner"]
            refs = [a for a in choices if a["kind"] in ("primary_reference", "layer3_reference")
                    and a["owner"] == owner]
            if not refs:
                raise ValueError(f"Main index outside granted References: {path}")
            if owner in layers:
                _check_discovery(root, primary, layers[owner], {role}, required, prior | applied)
            elif owner != primary and (
                    not step["point"] or f"skills/{primary}/references/layer3/{owner}.md" not in selected):
                raise ValueError(f"unassigned Main index owner: {path}")
            for ref in refs:
                _check_reference_role(root, primary, owner, ref["canonical_path"], [role])
        read.add(path)
    if read != applied:
        raise ValueError(f"missing Main lookup application: {sorted(read - applied)}")
    # A second grant may use a lookup already applied at this point. A later
    # lookup cannot justify this grant, even if it serves a different page.
    runtime = f"skills/{primary}/references/runtime/"
    available = prior | applied
    for asset in choices:
        if (asset["kind"] in ("primary_reference", "layer3_reference")
                and runtime + f"reference-records/{asset['owner']}.json" in required):
            _check_discovery(root, primary, asset, {role}, required, available)
    if selectors or (layers and any(p.startswith(runtime + "selector") for p in required)):
        used = {_check_discovery(root, primary, a, {role}, required, available) for a in layers.values()}
        if not used or selectors - used - {runtime + "selector.json"}:
            raise ValueError("Main selector does not cover this grant")
    held.update(applied)
    return applied


def _compare(root, case, trace, decisions):
    if not decisions or len(decisions) != 1 + len(case["facts"]):
        raise ValueError("observation scope does not match the task points")
    groups = _steps(trace, len(decisions))
    registry = _load_handoff_registry_rows_and_authority(root)
    selected, dispositions, contexts = {}, {}, {}
    visible, available = set(), set()
    main_held = set()
    entry = case["entry"]
    if entry not in ("direct", "main", "return"):
        raise ValueError("unknown entry")
    handoff = case.get("handoff", {})
    if not isinstance(handoff, dict) or set(handoff) - {
        "path", "selection_owner", "selector_receipt", "available_carrier_fields",
        "brief_current", "brief_task_id", "review_fresh",
    }:
        raise ValueError("invalid handoff")
    main_owner = CORE_CONTRACTS["route_decision_contract"]["main_execution_producer"]
    # An exact grant is part of the bound case, never inferred from a vote or
    # from the absence of a lookup in the observed trace.
    exact = [] if case.get("exact") is None else case["exact"]
    open_paths = set(case.get("open", []))
    if (not isinstance(exact, list) or len(set(exact)) != len(exact)
            or open_paths.intersection(exact)):
        raise ValueError("invalid or contradictory initial selection")
    for path in exact:
        if _asset(case, path)[1]["kind"] == "selector_or_index" and entry != "direct":
            raise ValueError("an initial exact grant cannot assign worker lookups")
    deferred = {}
    for point, (issues, steps) in enumerate(zip(decisions, groups, strict=True)):
        if not isinstance(issues, dict):
            raise ValueError("invalid task issues")
        if point == 1 and deferred:
            # Merge whole obligations once. Partial alternatives still collide
            # in the overlap check below. Never rewrite the panel decisions.
            if any(issues.get(key, "required") != "required" for key in deferred):
                raise ValueError("conflicting requirement after discovery")
            issues = {**deferred, **issues}
        changes = {}
        for key, disposition in issues.items():
            validate_issue(case, key)
            if disposition not in ("required", "optional", "excluded"):
                raise ValueError(f"invalid decision for {key}")
            for path in key.split("|"):
                if path in changes:
                    raise ValueError(f"overlapping obligations for {path}")
                changes[path] = disposition
        dispositions.update(changes)
        if not point:
            deferred = _after_source_discovery(case, groups, issues)
            if deferred:
                if not steps:
                    # No Skill selection yet. Every requirement, including
                    # the entry and role, is checked at the next point.
                    continue
                initial = {s["path"] for s in steps}
                issues = {k: v for k, v in issues.items() if k not in deferred or k in initial}
        required = {p for p, value in issues.items() if value == "required"}
        main_required = {p for p, value in changes.items() if entry != "direct" and value == "required"
                         and p not in case.get("open", []) and _asset(case, p)[1]["kind"] == "selector_or_index"}
        approved = set(exact) if not point else set()
        superseded_entries = set()
        applied, added, late = set(), set(), set()
        lookups, main_applied = [], set()
        worker_started = False
        reported = False
        pending = set()
        for step in steps:
            action = step["action"]
            if step.get("actor") == "main" and action != "approve":
                if (entry == "direct" or handoff.get("selection_owner", main_owner) != main_owner
                        or (not point and worker_started) or (point and not reported)):
                    raise ValueError("Main lookup must precede assignment or follow notification before approval")
                lookups.append(step)
                continue
            worker_started = True
            if action in ("notify", "return"):
                if lookups:
                    raise ValueError("unfinished Main lookup before report")
                if (action, entry) not in (("notify", "main"), ("return", "return")):
                    raise ValueError("report channel does not match the entry")
                if action == "return":
                    # Only the pause is proven. Never credit a deferred body or
                    # let the trace continue without a new assignment.
                    paths = step.get("paths")
                    if (not isinstance(paths, list) or not paths
                            or len(paths) != len(set(paths))
                            or step is not trace["steps"][-1] or point != len(groups) - 1
                            or any(changes.get(p) != "required" or p in selected
                                   or p in open_paths for p in paths)):
                        raise ValueError("invalid deferred scope or continuation after return")
                    proposed = {**selected, **{p: _asset(case, p) for p in paths}}
                    _check_selection(root, case, proposed, registry)
                    for path in paths:
                        if not _file(root, path).read_bytes().strip():
                            raise ValueError(f"unverified deferred delivery: {path}")
                        _check_read(root, case, proposed, {"path": path}, registry[1], contexts)
                    pending.update(paths)
                reported = True
                continue
            if action == "approve":
                paths = step["paths"]
                if (not reported or not isinstance(paths, list) or not paths
                        or len(set(paths)) != len(paths) or not set(paths) <= changes.keys()):
                    raise ValueError("approval requires a prior report and current scope")
                if any(p not in open_paths and changes[p] != "excluded"
                       and _asset(case, p)[1]["kind"] == "selector_or_index" for p in paths):
                    raise ValueError("approval cannot turn a Main lookup into a worker grant")
                if lookups and set(paths) & (approved | added):
                    raise ValueError("late Main lookup for an existing grant or choice")
                if lookups or (point and main_required):
                    main_applied.update(_main_lookups(
                        root, case, trace, lookups, paths, selected, changes, main_required, main_held, main_applied))
                    lookups.clear()
                approved.update(paths)
                open_paths.difference_update(paths)
                reported = False
                continue
            path = step["path"]
            if action in ("select", "revoke"):
                is_entry = _asset(case, path)[1]["kind"] == "entry_or_role"
                if entry != "direct" and point and is_entry:
                    raise ValueError("Primary or role change needs a new assignment")
                if (entry != "direct" and (point or reported or not is_entry)
                        and path not in approved and path not in open_paths):
                    raise ValueError(f"unapproved {action} at point {point}: {path}")
            if action == "revoke" and path in selected and (
                    changes.get(path) == "excluded" or path in superseded_entries):
                # An optional direct entry can be retired with its prior role.
                # Final selection still requires a valid replacement Primary.
                primary, info = selected[path]
                if entry == "direct" and info["role"] and path not in added:
                    prior_entry = f"skills/{primary}/SKILL.md"
                    if changes.get(prior_entry) == "optional":
                        superseded_entries.add(prior_entry)
                del selected[path]
                visible.discard(path)
                available.discard(path)
                continue
            if dispositions.get(path) not in ("required", "optional"):
                raise ValueError(f"premature, excluded or unreviewed {action} at {point}: {path}")
            primary, asset = _asset(case, path)
            if (entry == "direct" and action != "lost" and asset["subtype"] == "reference_index"
                    and asset["owner"] != primary):
                # An exact grant or a local choice opens this root's index
                # before the owner body itself needs to be visible.
                owner_path = f"skills/{primary}/references/layer3/{asset['owner']}.md"
                if (dispositions.get(owner_path) == "excluded"
                        or (owner_path not in selected and owner_path not in approved)):
                    raise ValueError(f"unselected owner before {action}: {owner_path}")
            # A prior selection survives context loss. Availability does not.
            chooses = path not in approved and (entry == "direct" or path in open_paths)
            if action != "lost" and (chooses or action != "select"):
                if asset["subtype"] != "entry" and f"skills/{primary}/SKILL.md" not in visible:
                    raise ValueError(f"missing Primary body before {action}: {path}")
                roles = {info["role"] for p, (name, info) in selected.items()
                         if name == primary and info["role"] and p in visible}
                if asset["kind"] != "entry_or_role" and not roles:
                    raise ValueError(f"missing applicable role body before {action}: {path}")
                if chooses and action == "select":
                    usable = {p for p in available if selected[p][1].get("profile") in {None, *roles}}
                    _check_discovery(root, primary, asset, roles, required, usable)
            if action == "select":
                if path in selected or path not in changes or path in superseded_entries:
                    raise ValueError(f"duplicate or stale selection: {path}")
                selected[path] = primary, asset
                added.add(path)
                open_paths.discard(path)
                continue
            if path not in selected or action == "revoke":
                raise ValueError(f"invalid {action} without current selection: {path}")
            held = selected[path][1]
            if "exploratory" in step:
                if entry != "direct" or asset["subtype"] != "entry" or step["exploratory"] is not True:
                    raise ValueError(f"invalid exploratory entry: {path}")
            if action in ("apply", "reuse", "redo") and held.get("profile") not in {None, *roles}:
                raise ValueError(f"selector profile no longer applicable: {path}")
            if action == "lost":
                visible.discard(path)
                available.discard(path)
            elif action in ("read", "reuse"):
                body = _read_body(root, trace, step, asset, roles)
                if "from_path" in step:
                    # A direct recipient can carry the same full role across
                    # visible entries of this one delivery, never a namesake page.
                    source = step["from_path"]
                    if (entry != "direct" or not asset["role"] or source not in visible
                            or source == path or selected[source][1]["role"] != asset["role"]
                            or _file(root, source).read_bytes() != body.read_bytes()):
                        raise ValueError(f"unavailable or unequal role reuse: {path}")
                elif (action == "reuse") != (path in visible):
                    raise ValueError(f"duplicate read or unavailable reuse: {path}")
                if action == "read" or "from_path" in step:
                    held["profile"] = step.get("profile")
                    _check_read(root, case, selected, step, registry[1], contexts)
                visible.add(path)
            elif path not in visible and action == "apply":
                late.add(path)
            else:
                if path not in visible or (path in late) != (action == "redo"):
                    raise ValueError(f"late use requires a fresh read and redo: {path}")
                if asset["kind"] == "layer3_reference":
                    owner_path = f"skills/{primary}/references/layer3/{asset['owner']}.md"
                    if owner_path not in visible:
                        raise ValueError(f"missing owner body at use: {owner_path}")
                if asset["subtype"] == "entry":
                    held["exploratory"] = step.get("exploratory", False)
                late.discard(path)
                applied.add(path)
                available.add(path)
        if lookups:
            if point:
                raise ValueError("Main lookup without approval")
            main_applied.update(_main_lookups(
                root, case, trace, lookups, exact, selected, changes, main_required, main_held, main_applied))
        unproven = late | (added - applied)
        if unproven:
            raise ValueError(f"missing read/application or late use at {point}: {sorted(unproven)}")
        for key, disposition in issues.items():
            options = set(key.split("|"))
            if disposition == "excluded":
                open_paths.difference_update(options)
                main_held.difference_update(options)
            if disposition == "required" and not options & (applied | main_applied | pending):
                raise ValueError(f"missing required application at {point}: {key}")
            if len(options & (selected.keys() | main_applied | pending)) > (0 if disposition == "excluded" else 1):
                raise ValueError(f"excluded or redundant selection at {point}: {key}")
        _check_selection(root, case, selected, registry)


def check_trace(root: Path, case: dict, trace: dict, decisions: list[dict[str, str]]) -> list[str]:
    """Report the first unsupported claim without authorizing later claims."""
    try:
        _compare(root, case, trace, decisions)
    except (ValueError, KeyError, TypeError, OSError, ValidationProblem) as exc:
        return [f"trace: {exc}"]
    return []
