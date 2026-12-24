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
    ALLOWED_MODES_BY_PRIMARY,
    DIFF_ONLY_REVIEW_REFERENCES,
    ValidationProblem,
    canonicalize_handoff_reference_path,
    load_yaml_file,
    professional_routing_authority,
    reference_context_admissibility_authority,
    resolve_handoff_reference_contract,
)

# A versioned simulated installation input, not a discovered real Host path.
# Evaluators map this root to their actual built Professional root when reading.
FIXTURE_HOST_SKILLS_ROOT = Path("/rd-skills-fixture/skills")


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
        r"references/layer3/[a-z0-9-]+/references/[a-z0-9][a-z0-9.-]*\.md", value
    ) or PurePosixPath(value).name in {"index.md", "catalog.md"}:
        raise FixtureCapsuleError(f"{label} must name one exact nested Layer 3 Reference")
    return value


def resolve_fixture_capsule_contract(
    step: dict[str, Any], *, professional_root: Path | None = None,
) -> tuple[dict[str, Any], str]:
    """Validate and resolve the unified handoff contract, then render capsule text."""
    role = step.get("profile")
    primary = step.get("primary_skill")
    authority = professional_routing_authority()
    if primary not in authority["primary_skills_by_profile"].get(role, []):
        raise FixtureCapsuleError("Primary Professional is not authorized for this Profile")
    rows = _source_rows()
    root = Path(__file__).resolve().parents[1]
    layer3_input = step.get("layer3_skills") if "layer3_skills" in step else None
    try:
        resolved = resolve_handoff_reference_contract(
            primary_skill=primary,
            profile=role,
            layer3_skills=layer3_input,
            professional_references=step.get("professional_references"),
            layer3_references=step.get("layer3_references"),
            layer3_references_by_owner=step.get("layer3_references_by_owner"),
            mode=step.get("mode"),
            purpose=step.get("purpose"),
            goal=step.get("goal"),
            asset_paths=step.get("asset_paths"),
            require_asset_paths_for_routing_read=True,
            has_write_scope="write_scope" in step,
            write_scope=step.get("write_scope"),
            has_write_targets="write_targets" in step,
            write_targets=step.get("write_targets"),
            has_validation="validation" in step,
            validation=step.get("validation"),
            brief=step.get("brief"),
            authorized_layer3=authority["layer3_candidates_by_primary"][primary],
            rows_by_name=rows,
            context_authority=_context_admissibility_authority(),
            root=root,
            check_files_exist=True,
            allow_qualified_paths=False,
        )
    except ValidationProblem as exc:
        raise FixtureCapsuleError(str(exc)) from exc

    goal = step.get("goal")
    if not isinstance(goal, str) or not goal.strip():
        raise FixtureCapsuleError("assignment needs a concrete goal")
    # A caller can supply its actual Host root. The evaluator default is a fixed
    # simulated installation, independent of temporary checkout locations.
    host_root = professional_root if professional_root is not None else FIXTURE_HOST_SKILLS_ROOT / primary
    if (not isinstance(host_root, Path) or not host_root.is_absolute()
            or ".." in host_root.parts or host_root.name != primary):
        raise FixtureCapsuleError("Host Professional root must be an absolute path for the assigned Primary")

    layer3_unresolved = resolved["layer3_unresolved"]
    layer3 = resolved["selected_layer3"]
    prof_refs = resolved["professional_references"]
    l3_refs = resolved["layer3_references"]
    resolved_mode = resolved["mode"]
    unresolved_owners = resolved["unresolved_reference_owners"]
    partially_unresolved_l3 = resolved["partially_unresolved_l3"]

    lines = [goal, "", f"Role: {role}", f"Primary Professional Skill: {host_root / 'SKILL.md'}"]
    if resolved_mode is not None:
        lines.append(f"Mode: {resolved_mode}")
    elif primary == "engineering-change-analysis" and not resolved["is_routing_asset_read"] and resolved["mode_unresolved"]:
        lines.append("Mode: unresolved")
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
    for path in prof_refs or []:
        lines.append(f"- {host_root / path}")
    for path in l3_refs or []:
        lines.append(f"- {host_root / path}")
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
    return resolved, "\n".join(lines).rstrip() + "\n"


def validate_and_render_fixture_capsule(
    step: dict[str, Any], *, professional_root: Path | None = None,
) -> str:
    """Check the real role/expertise boundary and render only needed instructions."""
    _resolved, rendered = resolve_fixture_capsule_contract(
        step, professional_root=professional_root
    )
    return rendered
