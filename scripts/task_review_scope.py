"""Material dependencies of a task review. No reviewer sees this evaluator inventory."""

from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from pathlib import Path

import impact_graph
from expert_panel_attestation import canonical_json_sha256
from expert_panel_review import _canonical_artifact_path, _expertise_tags
from validation_utils import load_yaml_text


CASES = "evals/agent-behavior/task-review"
TRAJECTORIES = "evals/agent-light-trajectories/cases.yaml"
CORE = "src/control-model/core-contracts.json"
CONTROL = "engineering-control-plane"
REGISTRIES = {f"src/registry/{layer}-skills.yaml": f"{layer}_skills"
              for layer in ("professional", "foundation", "domain")}
ROUTING = {"name", "role_support", "routing_mode", "task_routable", "routing_family",
           "trigger_signals", "anti_trigger_signals", "boundary_signals", "activation", "used_by"}


def _read(root: Path, path: str) -> bytes | None:
    if path.split("/")[0] not in {"src", "skills", "scripts", "evals"}:
        raise ValueError(f"unexpected task material: {path}")
    source = _canonical_artifact_path(path, validation_root=root, label="task material",
                                      must_exist=False)
    return source.read_bytes() if source.exists() else None


@lru_cache(maxsize=6)
def _registry(path: str, raw: bytes | None) -> dict:
    # Key the parse by bytes, including in temporary copies used for mutation tests.
    if raw is None:
        raise ValueError(f"missing task registry: {path}")
    return load_yaml_text(raw.decode("utf-8"), Path(path))


def _owners(case: dict) -> set[str]:
    candidates = case["candidates"]
    if not candidates or case["entry"] not in {"direct", "main", "return"}:
        raise ValueError("task review needs an entry and candidate scope")
    return set(candidates).union(*candidates.values())


def _catalog(root: Path, case: dict) -> dict:
    wanted = _owners(case)
    rows = {}
    for path, key in REGISTRIES.items():
        for row in _registry(path, _read(root, path))[key]:
            name = row["name"]
            if name in wanted:
                if name in rows or (name in case["candidates"]) != (key == "professional_skills"):
                    raise ValueError(f"ambiguous task candidate: {name}")
                rows[name] = row
    if wanted != rows.keys():
        raise ValueError(f"unregistered task candidates: {sorted(wanted - rows.keys())}")
    return rows


def required_tags(root: Path, case: dict) -> list[str]:
    """Require coverage even for needed alternatives the current selector missed."""
    return sorted({tag for name, row in _catalog(root, case).items()
                   for tag in _expertise_tags(row["required_expertise_tags"],
                                              label=name, allow_architecture=False)})


def _eligible(row: dict, case: dict) -> bool:
    """A selector can propose more owners than the fixture anticipated."""
    return bool(set(row.get("used_by", [])) & case["candidates"].keys()
                and set(row["role_support"]).intersection(case["roles"]))


def _discovery_row(row: dict, case: dict) -> dict:
    projected = {field: row[field] for field in ROUTING if field in row}
    if not _eligible(row, case):
        return projected  # Only the discovery surface of another Professional.
    # A previously unlisted Foundation/Domain page can become necessary even
    # without a trigger change. Bind its applicable index and relationship rules.
    roles = set(case["roles"])
    records = [r for r in row["reference_index"] if roles.intersection(r["required_by"])]
    projected["reference_index"] = records
    if "context_admissibility" in row:
        context = row["context_admissibility"]
        paths = {r["path"] for r in records}
        projected["context_admissibility"] = {
            **context, "references": {k: v for k, v in context["references"].items() if k in paths},
        }
    return projected


def _selector_scope(authority: dict, rows: list[dict], case: dict) -> dict:
    # Mirror the Runtime's binding side. A review_skill does not acquire every
    # Foundation of a primary_skill that happens to hand off to that reviewer.
    sides = {"review_skill" if role == "review-agent" else "primary_skill"
             for role in case["roles"]}
    owners = {row["name"] for row in rows}

    def applies(binding):
        return any(binding[side] in case["candidates"] for side in sides)

    selectors = []
    for rule in authority["selectors"]:
        matched = [b for b in rule["owner_bindings"] if applies(b)]
        routes = [b for b in rule["route_bindings"] if applies(b)]
        if (matched or routes) and owners.intersection(rule["selectable_layer3"]):
            selectors.append({**rule, "owner_bindings": matched, "route_bindings": routes})
    aliases = [a for a in authority["aliases"] if applies(a)]
    subsets = authority["alias_member_subsets"]
    # Aggregate inventory counts are derived metadata, not local routing rules.
    return {**{k: v for k, v in authority.items() if k != "inventory"},
            "selectors": selectors, "aliases": aliases,
            "alias_member_subsets": {a["candidate_id"]: subsets[a["candidate_id"]]
                                     for a in aliases if a["candidate_id"] in subsets}}


def _digest(path: str, raw: bytes | None, case: dict) -> str | None:
    if raw is None:
        return None
    if path in REGISTRIES:
        doc = _registry(path, raw)
        key = REGISTRIES[path]
        # Bind the selection surface independently of what the observed agent chose.
        # A new trigger or newly eligible owner can displace the old winner.
        names = _owners(case)
        rows = [row if row["name"] in names else _discovery_row(row, case)
                for row in doc[key]
                if key == "professional_skills" or row["name"] in names
                or _eligible(row, case)]
        projection = {**doc, key: rows}
        if "selector_authority" in doc:
            projection["selector_authority"] = _selector_scope(doc["selector_authority"], rows, case)
        return canonical_json_sha256(projection)
    if path == CORE:
        doc = json.loads(raw)
        keys = {"runtime_asset_resolution_contract", "reference_contract",
                "layer3_selector_contract", "role_prompt_contract", "route_decision_contract"}
        roles = set(case["roles"])
        if case["entry"] != "direct":
            keys.update(("prompt_contract", "control_skill_contract"))
            roles.add("main-control-agent")
        return canonical_json_sha256({**{key: doc[key] for key in keys},
                                      "roles": {r: doc["roles"][r] for r in roles}})
    if path == "scripts/validation_utils.py" and "review-agent" not in case["roles"]:
        # Selectors, handoff and Reference admissibility are shared. The final
        # review intent section applies to review scenarios only.
        # If its marker changes, conservatively bind the whole file.
        shared, marker, _ = raw.partition(b"\n_REVIEW_CLAUSE_SPLIT_RE = ")
        raw = shared if marker else raw
    if path.endswith("/SKILL.md") and path.split("/")[-2] not in {*_owners(case), CONTROL}:
        # Other visible Professional descriptions participate in discovery,
        # but an unrelated package's private body is not visible at that point.
        raw = raw.partition(b"\n---\n")[0]
    if path == TRAJECTORIES:
        ids = case["trace_sources"]
        suite = json.loads(raw)
        rows = [row for group in ("cases", "negative_cases") for row in suite[group] if row["id"] in ids]
        return canonical_json_sha256(rows)
    return hashlib.sha256(raw).hexdigest()


def _materials(root: Path, case: dict) -> set[str]:
    rows = _catalog(root, case)
    paths = {CORE, *REGISTRIES, *case.get("sources", []), "src/host-product-surfaces.json",
             "scripts/build.py", "scripts/skills_distribution.py", "scripts/sync-skills.py",
             "scripts/validation_utils.py"}
    roles = set(case["roles"])
    if case["entry"] != "direct":
        roles.add("main-control-agent")
        registry = "src/registry/control-skills.yaml"
        control_row, = _registry(registry, _read(root, registry))["control_skills"]
        paths.update((registry, "scripts/deterministic_route_oracle.py",
                      "scripts/fixture_capsule_contract.py"))
        paths.add(f"skills/{CONTROL}/references/main-control-agent.md")
        for base in (control_row["path"], f"skills/{CONTROL}"):
            paths.add(f"{base}/SKILL.md")
            paths.update(f"{base}/{r['path']}" for r in control_row["reference_index"])
    paths.update(f"src/control-prompts/{role}.md" for role in roles)
    prof = "src/registry/professional-skills.yaml"
    for row in _registry(prof, _read(root, prof))["professional_skills"]:
        paths.add(f"{row['path']}/SKILL.md")
        paths.add(f"skills/{row['name']}/SKILL.md")
    for primary, layers in case["candidates"].items():
        base = f"skills/{primary}"
        runtime = f"{base}/references/runtime"
        if case.get("handoff", {}).get("selection_owner") == "engineering-brief":
            paths.add(f"{runtime}/integrity-manifest.json")
        paths.update(f"{base}/references/{role}.md" for role in roles & set(rows[primary]["role_support"]))
        selector = f"{runtime}/selector.json"
        paths.add(selector)
        rules = json.loads(_read(root, selector) or b"{}")
        if "complete" in rules:
            paths.add(f"{runtime}/{rules['complete']['path']}")
            paths.update(f"{runtime}/{s['path']}" for s in rules["decisions"] if s["profile"] in roles)
        for name in (primary, *layers):
            row = rows[name]
            paths.add(f"{row['path']}/SKILL.md")
            if name != primary:
                paths.add(f"{base}/references/layer3/{name}.md")
            index = f"{runtime}/reference-records/{name}.json"
            paths.add(index)
            records = json.loads(_read(root, index) or b'{"reference_records":[]}')["reference_records"]
            paths.update(f"{base}/{record['path']}" for record in records if roles.intersection(record["required_by"]))
            paths.update(f"{row['path']}/{record['path']}" for record in row["reference_index"]
                         if roles.intersection(record["required_by"]))
    return paths


def binding(root: Path, case: dict) -> dict:
    """Project current inputs separately from the trajectory and evaluator answers."""
    inputs = {k: v for k, v in case.items() if k != "trace_sources"}
    return {"@case": canonical_json_sha256(inputs),
            **{p: _digest(p, _read(root, p), case) for p in sorted(_materials(root, case))}}


def _known_files(root: Path, case: dict) -> set[str]:
    files = _materials(root, case)
    files.update(f"{CASES}/{case['id']}{suffix}" for suffix in (".json", ".trace.json", ".oracle.json"))
    if case.get("trace_sources"):
        files.add(TRAJECTORIES)
    return files


def _review_surface(path: str) -> bool:
    # Integrity metadata is not a decision input unless a Brief receipt uses
    # it. Such explicit dependencies are checked via _known_files regardless.
    if path.endswith("/references/runtime/integrity-manifest.json"):
        return False
    return path.startswith(("src/", "skills/", f"{CASES}/")) or path == TRAJECTORIES


def _other_role_pages(root: Path, case: dict, rows: dict, eligible: list[dict],
                      unknown: set[str]) -> set[str]:
    """Exclude exact Layer 3 pages without treating the owner as a bound candidate."""
    excluded = set()
    for row in eligible:
        other = set(row["role_support"]).difference(case["roles"])
        pages = {r["path"]: set(r["required_by"]) for r in row["reference_index"]
                 if r["required_by"] and set(r["required_by"]) <= other}
        excluded.update(f"{row['path']}/{path}" for path in pages)
        for primary in case["candidates"].keys() & set(row["used_by"]):
            base = f"skills/{primary}"
            prefix = f"{base}/references/layer3/{row['name']}/"
            copies = {prefix + path: roles for path, roles in pages.items() if prefix + path in unknown}
            if not copies:
                continue
            # The build copies all pages, but omits unsupported roles from the
            # Runtime index. Never suppress a copy made applicable by that index.
            index = f"{base}/references/runtime/reference-records/{row['name']}.json"
            records = json.loads(_read(root, index) or b'{"reference_records":[]}')["reference_records"]
            for path, roles in copies.items():
                matches = [set(r["required_by"]) for r in records if f"{base}/{r['path']}" == path]
                if matches and all(m and m <= other for m in matches):
                    excluded.add(path)
                elif not matches and roles.isdisjoint(rows[primary]["role_support"]):
                    excluded.add(path)
    return excluded


def plan(root: Path, base: str, head: str, cases: list[dict]) -> dict:
    """Map cases to changed inputs and account for unmatched material in the diff."""
    if not all(impact_graph._valid_revision(rev) for rev in (base, head)):
        raise ValueError("task review requires full base and head commit IDs")
    for rev in (base, head):
        if impact_graph._run_git(root, ["cat-file", "-e", f"{rev}^{{commit}}"]).returncode:
            raise ValueError(f"unknown task review commit: {rev}")
    diff = impact_graph._run_git(root, ["diff", "--name-status", "-z", "--no-renames",
                                         "--no-ext-diff", "--no-textconv", base, head, "--"])
    if diff.returncode:
        raise ValueError("cannot compare task review commits")
    changed = {path: status for status, path in impact_graph._parse_name_status_z(diff.stdout)}

    @lru_cache(maxsize=None)
    def read(rev: str, path: str) -> bytes | None:
        if changed[path] == ("D" if rev == head else "A"):
            return None
        shown = impact_graph._run_git(root, ["show", f"{rev}:{path}"])
        if shown.returncode:
            raise ValueError(f"cannot read changed task material: {path}")
        return shown.stdout

    result = {}
    uncovered = {p for p in changed if _review_surface(p)}
    for case in cases:
        case_id = case["id"]
        files = _known_files(root, case)
        hits = {p for p in changed.keys() & files
                if _digest(p, read(base, p), case) != _digest(p, read(head, p), case)}
        uncovered.difference_update(hits)
        # An unindexed change or omitted candidate is reason to revisit this
        # group, not proof that the current packet can cover the changed file.
        groups = [f"skills/{p}/" for p in case["candidates"]]
        rows = _catalog(root, case)
        groups.extend(f"{row['path']}/" for row in rows.values())
        eligible = [row for path, key in REGISTRIES.items() if key != "professional_skills"
                    for row in _registry(path, _read(root, path))[key] if _eligible(row, case)]
        groups.extend(f"{row['path']}/" for row in eligible)
        if case["entry"] != "direct":
            groups.extend(("src/control-skills/", f"skills/{CONTROL}/"))
        unknown = {p for p in changed.keys() - files
                   if _review_surface(p) and p.startswith(tuple(groups))}
        if unknown:
            # An indexed page, role prompt or shard for a different role is
            # known to be out of scope; do not turn it into an unknown.
            all_roles = sorted(set().union(*(set(r["role_support"]) for r in rows.values())))
            unknown.difference_update(_materials(root, dict(case, roles=all_roles)))
            hits.update(unknown - _other_role_pages(root, case, rows, eligible, unknown))
        if hits:
            result[case_id] = sorted(hits)
    return {"affected": result, "uncovered": sorted(uncovered)}


def affected(root: Path, base: str, head: str, cases: list[dict]) -> dict[str, list[str]]:
    return plan(root, base, head, cases)["affected"]


def unbound_changes(root: Path, original_head: str, current_head: str, case: dict) -> list[str]:
    """Do not carry judgments across a change outside the packet's known bindings."""
    if original_head == current_head:
        return []
    hits = affected(root, original_head, current_head, [case]).get(case["id"], [])
    return sorted(set(hits) - _known_files(root, case))
