"""Render evaluator assignments for exact context measurement; no runtime protocol.

The consumer measures the text actually handed to a selected Profile. No digest,
readiness record, or mandatory Brief/Review is needed to render an assignment.
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path, PurePosixPath
from typing import Any

from validation_utils import (
    load_yaml_file,
    professional_routing_authority,
    reference_context_admissibility_authority,
    reference_context_admissibility_decisions,
)

# A versioned simulated installation input, not a discovered real Host path.
# Evaluators map this root to their actual built Professional root when reading.
FIXTURE_HOST_SKILLS_ROOT = Path("/rd-skills-fixture/skills")

ALLOWED_MODES_BY_PRIMARY: dict[str, frozenset[str]] = {
    "engineering-change-analysis": frozenset(
        {
            "source-backed-answer",
            "diagnosis-only",
            "implementation-preparation",
            "technical-investigation",
        }
    ),
    "ai-code-review-refactor": frozenset({"diff-review", "snapshot-audit"}),
}
DIFF_ONLY_REVIEW_REFERENCES = frozenset(
    {
        "references/checklist.md",
        "references/review-output-and-gates.md",
    }
)


class FixtureCapsuleError(ValueError):
    pass


@lru_cache(maxsize=1)
def _source_rows():
    root = Path(__file__).resolve().parents[1]
    return {row["name"]: row for filename, key in (
        ("professional-skills.yaml", "professional_skills"),
        ("foundation-skills.yaml", "foundation_skills"),
        ("domain-skills.yaml", "domain_skills"),
    ) for row in load_yaml_file(root / "src/registry" / filename)[key]}


@lru_cache(maxsize=1)
def _context_admissibility_authority():
    root = Path(__file__).resolve().parents[1]
    return reference_context_admissibility_authority(
        load_yaml_file(root / "src/registry/professional-skills.yaml"),
        load_yaml_file(root / "src/registry/foundation-skills.yaml"),
        load_yaml_file(root / "src/registry/domain-skills.yaml"),
    )


def runtime_layer3_reference_path(value: object, label: str = "layer3_reference") -> str:
    if not isinstance(value, str) or not re.fullmatch(
        r"references/layer3/[a-z0-9-]+/references/[a-z0-9-]+\.md", value
    ) or PurePosixPath(value).name in {"index.md", "catalog.md"}:
        raise FixtureCapsuleError(f"{label} must name one exact nested Layer 3 Reference")
    return value


def validate_and_render_fixture_capsule(
    step: dict[str, Any], *, professional_root: Path | None = None,
) -> str:
    """Check the real role/expertise boundary and render only needed instructions."""
    role = step.get("profile")
    primary = step.get("primary_skill")
    authority = professional_routing_authority()
    if primary not in authority["primary_skills_by_profile"].get(role, []):
        raise FixtureCapsuleError("Primary Professional is not authorized for this Profile")
    if role in {"analysis-agent", "review-agent"}:
        if step.get("write_scope"):
            raise FixtureCapsuleError(
                f"{role} assignment must not carry write_scope"
            )
        if step.get("validation"):
            raise FixtureCapsuleError(
                f"{role} assignment must not carry post-edit validation instructions"
            )
    layer3_unresolved = "layer3_skills" not in step or step.get("layer3_skills") is None
    layer3 = [] if layer3_unresolved else step.get("layer3_skills")
    if not layer3_unresolved:
        if not isinstance(layer3, list) or len(set(layer3)) != len(layer3):
            raise FixtureCapsuleError("Layer 3 selection must contain an ordered list of unique Skills")
        if any(name not in authority["layer3_candidates_by_primary"][primary] for name in layer3):
            raise FixtureCapsuleError("Layer 3 selection is not authorized for the Primary Professional")
    rows = _source_rows()
    if not layer3_unresolved and any(role not in rows[name]["role_support"] for name in layer3):
        raise FixtureCapsuleError("Layer 3 selection is not authorized for this Profile")
    root = Path(__file__).resolve().parents[1]
    for field in ("professional_references", "layer3_references"):
        values = step.get(field)
        if values is not None and (not isinstance(values, list)
                or not all(isinstance(value, str) for value in values)
                or len(values) != len(set(values))):
            raise FixtureCapsuleError(f"{field} must be unresolved or an ordered unique list")
    if layer3_unresolved and step.get("layer3_references") is not None:
        raise FixtureCapsuleError(
            "layer3_references cannot be exact while layer3_skills is unresolved"
        )
    mode = step.get("mode")
    if mode is not None:
        if not isinstance(mode, str) or not mode.strip():
            raise FixtureCapsuleError("mode must be non-empty text when provided")
        allowed_modes = ALLOWED_MODES_BY_PRIMARY.get(primary)
        if allowed_modes is not None and mode not in allowed_modes:
            raise FixtureCapsuleError(
                f"mode {mode!r} is not valid for {primary}; allowed={sorted(allowed_modes)}"
            )
    prof_refs = step.get("professional_references")
    mode_contract_paths: list[str] = []
    for path in prof_refs or []:
        if PurePosixPath(path).name in {"index.md", "catalog.md"}:
            raise FixtureCapsuleError(
                "Professional Reference cannot name an index or catalog file"
            )
        entry = next((item for item in rows[primary].get("reference_index", []) if item["path"] == path), None)
        if (
            not entry
            or entry.get("type") == "index"
            or role not in entry["required_by"]
            or not (root / rows[primary]["path"] / path).is_file()
        ):
            raise FixtureCapsuleError("Professional Reference must be current and authorized for this Profile")
        if entry.get("type") == "mode-contract":
            mode_contract_paths.append(path)
    if len(mode_contract_paths) > 1:
        raise FixtureCapsuleError(
            "Professional Reference list must not combine multiple mode-contract bodies"
        )
    if mode is not None and prof_refs is not None:
        if primary == "engineering-change-analysis" and step.get("purpose") != "routing-asset-read":
            required_mode_path = f"references/{mode}.md"
            if required_mode_path not in prof_refs:
                raise FixtureCapsuleError(
                    f"exact professional_references for {primary} mode {mode!r} "
                    f"must include {required_mode_path}"
                )
        elif primary == "ai-code-review-refactor":
            if mode == "snapshot-audit":
                if "references/snapshot-audit.md" not in prof_refs:
                    raise FixtureCapsuleError(
                        "exact professional_references for snapshot-audit must include references/snapshot-audit.md"
                    )
                if any(path in DIFF_ONLY_REVIEW_REFERENCES for path in prof_refs):
                    raise FixtureCapsuleError(
                        "snapshot-audit must not load diff-only review references"
                    )
            elif mode == "diff-review" and "references/snapshot-audit.md" in prof_refs:
                raise FixtureCapsuleError(
                    "diff-review must not load references/snapshot-audit.md"
                )
    goal = step.get("goal")
    if not isinstance(goal, str) or not goal.strip():
        raise FixtureCapsuleError("assignment needs a concrete goal")
    # A caller can supply its actual Host root. The evaluator default is a fixed
    # simulated installation, independent of temporary checkout locations.
    host_root = professional_root if professional_root is not None else FIXTURE_HOST_SKILLS_ROOT / primary
    if (not isinstance(host_root, Path) or not host_root.is_absolute()
            or ".." in host_root.parts or host_root.name != primary):
        raise FixtureCapsuleError("Host Professional root must be an absolute path for the assigned Primary")
    lines = [goal, "", f"Role: {role}", f"Primary Professional Skill: {host_root / 'SKILL.md'}"]
    if mode is not None:
        lines.append(f"Mode: {mode}")
    if step.get("constraints"):
        lines.extend(["", "Constraints:", *[f"- {item}" for item in step["constraints"]]])
    if step.get("write_scope"):
        lines.extend(["", "Write scope:", *[f"- {item}" for item in step["write_scope"]]])
    if step.get("validation"):
        lines.extend(["", f"Validation: {step['validation']}"])
    if step.get("brief"):
        lines.extend(["", step["brief"]])
    if layer3_unresolved:
        lines.extend(
            [
                "",
                "Layer 3 unresolved: use selector",
                f"- {host_root / 'references/runtime/selector.json'}",
            ]
        )
    else:
        lines.extend(["", "Layer 3 exact:" + ("" if layer3 else " []")])
        lines.extend(f"- {host_root / 'references/layer3' / (name + '.md')}" for name in layer3)
    lines.extend(["", "## Reference Delivery"])
    selected_context_refs: list[tuple[str, str]] = []
    for path in prof_refs or []:
        lines.append(f"- {host_root / path}")
        selected_context_refs.append((primary, path))
    l3_refs = step.get("layer3_references")
    covered_l3_owners: set[str] = set()
    for path in l3_refs or []:
        runtime_layer3_reference_path(path)
        owner = PurePosixPath(path).parts[2]
        if owner not in layer3:
            raise FixtureCapsuleError("nested Reference owner was not selected")
        local = "references/" + PurePosixPath(path).name
        entry = next((item for item in rows[owner].get("reference_index", []) if item["path"] == local), None)
        if (
            not entry
            or entry.get("type") == "index"
            or role not in entry["required_by"]
            or not (root / rows[owner]["path"] / local).is_file()
        ):
            raise FixtureCapsuleError("nested Reference must be current and authorized for this Profile")
        covered_l3_owners.add(owner)
        lines.append(f"- {host_root / path}")
        selected_context_refs.append((owner, local))
    if len(selected_context_refs) > 1:
        admissibility_path = "analyzed" if (role == "analysis-agent" or step.get("brief")) else "direct"
        decision = reference_context_admissibility_decisions(
            _context_admissibility_authority(),
            references=selected_context_refs,
            path=admissibility_path,
        )
        if not decision["reachable"] and decision.get("failure_id") == "context-reference-conflict":
            raise FixtureCapsuleError(
                "Reference selection contains declared conflicting References"
            )
    unresolved_owners = ([primary] if prof_refs is None else [])
    partially_unresolved_l3: list[str] = []
    if not layer3_unresolved:
        if l3_refs is None:
            unresolved_owners.extend(layer3)
        elif l3_refs:
            partially_unresolved_l3 = [
                owner for owner in layer3 if owner not in covered_l3_owners
            ]
            unresolved_owners.extend(partially_unresolved_l3)
    if partially_unresolved_l3:
        for owner in partially_unresolved_l3:
            lines.append(f"still unresolved: read {owner} reference index")
    if unresolved_owners:
        scope_note = (
            "Layer 3 remains unresolved."
            if layer3_unresolved
            else "Exact Layer 3 skips only Layer 3 selection."
        )
        lines.append("References unresolved for: " + ", ".join(unresolved_owners) + ". " + scope_note)
        lines.append("Read these owner partitions directly for Reference loading rules:")
        lines.extend(f"- {host_root / 'references/runtime/reference-records' / (owner + '.json')}" for owner in unresolved_owners)
        lines.append("Match required_by, load_when, do_not_load_when and required_output; honor any context_admissibility relationships. Read each needed record.path verbatim under the Primary Professional Host root after safe relative-path validation. No catalog preload or inferred roots.")
    elif layer3_unresolved:
        lines.append("References unresolved: resolve Layer 3 first, then read selected owner partitions.")
    else:
        lines.append("References exact: " + ("as listed above" if prof_refs or l3_refs else "[]") + "; skip Reference selection.")
    return "\n".join(lines).rstrip() + "\n"
