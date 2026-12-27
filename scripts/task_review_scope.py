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


def _digest(path: str, raw: bytes | None, case: dict) -> str | None:
    if raw is None:
        return None
    if path in REGISTRIES:
        doc = _registry(path, raw)
        key = REGISTRIES[path]
        # Bind the selection surface independently of what the observed agent chose.
        # A new trigger or newly eligible owner can displace the old winner.
        names = _owners(case)
        rows = [row if row["name"] in names else
                {field: row[field] for field in ROUTING if field in row}
                for row in doc[key]
                if key == "professional_skills" or row["name"] in names
                or set(row.get("used_by", [])) & case["candidates"].keys()]
        return canonical_json_sha256({**doc, key: rows})
    if path == CORE:
        doc = json.loads(raw)
        keys = {"runtime_asset_resolution_contract", "reference_contract",
                "layer3_selector_contract", "role_prompt_contract"}
        roles = set(case["roles"])
        if case["entry"] != "direct":
            keys.update(("prompt_contract", "control_skill_contract", "route_decision_contract"))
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


def affected(root: Path, base: str, head: str, cases: list[dict]) -> dict[str, list[str]]:
    """Report changed material or traces by scenario, preserving both sides of renames."""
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
    for case in cases:
        case_id = case["id"]
        files = _known_files(root, case)
        # Unclassified additions/removals inside an involved package can signal
        # missing index coverage. Widen to that owner, never to unrelated docs.
        groups = [f"skills/{p}/" for p in case["candidates"]]
        groups.extend(f"{row['path']}/" for row in _catalog(root, case).values())
        if case["entry"] != "direct":
            groups.extend(("src/control-skills/", f"skills/{CONTROL}/"))
        hits = [p for p, status in changed.items()
                if (p in files or (status in {"A", "D"} and p.startswith(tuple(groups))))
                and _digest(p, read(base, p), case) != _digest(p, read(head, p), case)]
        if hits:
            result[case_id] = sorted(hits)
    return result


def unbound_changes(root: Path, original_head: str, current_head: str, case: dict) -> list[str]:
    """Flag package additions/removals outside known material and trace bindings."""
    if original_head == current_head:
        return []
    hits = affected(root, original_head, current_head, [case]).get(case["id"], [])
    return sorted(set(hits) - _known_files(root, case))
