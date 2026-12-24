"""Render evaluator assignments for exact context measurement; no runtime protocol.

The consumer measures the text actually handed to a selected Profile. No digest,
readiness record, or mandatory Brief/Review is needed to render an assignment.
"""
from __future__ import annotations

import fnmatch
import re
from functools import lru_cache
from pathlib import Path, PurePosixPath
from typing import Any, Iterable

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


_SKILL_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
_ROLE_PROMPT_RE = re.compile(
    r"^references/(main-control-agent|analysis-agent|task-agent|review-agent)\.md$"
)
_SELECTOR_JSON_RE = re.compile(
    r"^references/runtime/(?:selector|selectors/[a-z0-9][a-z0-9-]*)\.json$"
)
_REFERENCE_INDEX_JSON_RE = re.compile(
    r"^references/runtime/reference-records/([a-z0-9][a-z0-9-]*)\.json$"
)
_LAYER3_BODY_RE = re.compile(r"^references/layer3/([a-z0-9][a-z0-9-]*)\.md$")
_LAYER3_REF_RE = re.compile(
    r"^references/layer3/([a-z0-9][a-z0-9-]*)/references/([a-z0-9][a-z0-9.-]*\.md)$"
)
_PRIMARY_REF_RE = re.compile(r"^references/([a-z0-9][a-z0-9.-]*\.md)$")


def runtime_layer3_reference_path(value: object, label: str = "layer3_reference") -> str:
    if not isinstance(value, str) or not re.fullmatch(
        r"references/layer3/[a-z0-9-]+/references/[a-z0-9][a-z0-9.-]*\.md", value
    ) or PurePosixPath(value).name in {"index.md", "catalog.md"}:
        raise FixtureCapsuleError(f"{label} must name one exact nested Layer 3 Reference")
    return value


def resolve_step_professional_root(
    primary_skill: str,
    *,
    professional_root: Path | str | None = None,
) -> Path:
    """Resolve and validate the recipient Professional Host root path."""
    if professional_root is None:
        host_root = FIXTURE_HOST_SKILLS_ROOT / primary_skill
    elif isinstance(professional_root, str):
        host_root = Path(professional_root)
    else:
        host_root = professional_root
    if (
        not isinstance(host_root, Path)
        or not host_root.is_absolute()
        or ".." in host_root.parts
        or host_root.name != primary_skill
    ):
        raise FixtureCapsuleError(
            "Host Professional root must be an absolute path for the assigned Primary"
        )
    return host_root


def resolve_package_root(
    primary_skill: str,
    *,
    root: Path | None = None,
) -> Path | None:
    """Return the built package root for a Professional Skill (dist/ preferred, skills/ fallback)."""
    if not isinstance(primary_skill, str) or not _SKILL_NAME_RE.fullmatch(primary_skill):
        return None
    base = Path(__file__).resolve().parents[1] if root is None else root
    for candidate in (
        base / "dist/universal/skills/recommended" / primary_skill,
        base / "skills" / primary_skill,
    ):
        if candidate.is_dir() and not candidate.is_symlink() and (candidate / "SKILL.md").is_file():
            return candidate
    return None


def load_package_asset_text(
    primary_skill: str,
    canonical_rel_path: str,
    *,
    root: Path | None = None,
) -> tuple[Path | None, str | None]:
    """Load an actual Skill asset verbatim on demand from the current built package."""
    if (
        not isinstance(canonical_rel_path, str)
        or not canonical_rel_path
        or "\\" in canonical_rel_path
        or "//" in canonical_rel_path
        or canonical_rel_path.startswith("/")
    ):
        return None, None
    posix = PurePosixPath(canonical_rel_path)
    if posix.is_absolute() or any(part in {"", ".", ".."} for part in posix.parts):
        return None, None
    pkg_root = resolve_package_root(primary_skill, root=root)
    if pkg_root is None:
        return None, None
    target = pkg_root / posix
    current = target
    while current != pkg_root and pkg_root in current.parents:
        if current.is_symlink():
            return None, None
        current = current.parent
    if target.is_symlink() or not target.is_file():
        return None, None
    try:
        resolved = target.resolve(strict=True)
        resolved.relative_to(pkg_root.resolve(strict=True))
    except (OSError, ValueError):
        return None, None
    return target, target.read_text(encoding="utf-8")


def _normalized_body_lines(text: str) -> list[str]:
    return [line.rstrip() for line in text.replace("\r\n", "\n").strip().splitlines()]


def content_matches_full_package_asset(content: object, expected_text: str) -> bool:
    """Require complete valid body equality against the current built package asset."""
    if not isinstance(content, str) or not content.strip() or not expected_text.strip():
        return False
    return _normalized_body_lines(content) == _normalized_body_lines(expected_text)


def is_partial_or_summary_asset_content(content: object, expected_text: str) -> bool:
    """Detect title-only, heading/snippet-only, index JSON, or short summary content."""
    if not isinstance(content, str) or not content.strip():
        return True
    stripped = content.strip()
    if stripped.startswith("{") and any(
        marker in stripped for marker in ('"reference_records"', '"load_when"', '"do_not_load_when"')
    ):
        return True
    if stripped.lower().startswith(("summary:", "tl;dr", "excerpt:", "index:")):
        return True
    got_lines = [line.strip() for line in stripped.splitlines() if line.strip()]
    exp_lines = [line.strip() for line in expected_text.splitlines() if line.strip()]
    if not got_lines:
        return True
    if len(got_lines) < len(exp_lines):
        width = len(got_lines)
        if any(exp_lines[i:i + width] == got_lines for i in range(len(exp_lines) - width + 1)):
            return True
        if got_lines[0] == exp_lines[0]:
            return True
    return False


def _classify_canonical_skill_relpath(
    rel_path: str,
    *,
    primary_skill: str,
) -> dict[str, Any]:
    """Classify one canonical relative path already bound to the recipient Professional root."""
    if (
        not rel_path
        or rel_path != rel_path.strip()
        or "\\" in rel_path
        or "//" in rel_path
        or rel_path.startswith("/")
    ):
        return {
            "kind": "invalid_skill_path",
            "canonical_path": None,
            "owner": None,
            "role": None,
            "subtype": None,
            "error": "invalid-skill-path",
        }
    posix = PurePosixPath(rel_path)
    if posix.is_absolute() or any(part in {"", ".", ".."} for part in posix.parts):
        return {
            "kind": "invalid_skill_path",
            "canonical_path": None,
            "owner": None,
            "role": None,
            "subtype": None,
            "error": "invalid-skill-path",
        }
    if rel_path == "SKILL.md":
        return {
            "kind": "entry_or_role",
            "canonical_path": "SKILL.md",
            "owner": primary_skill,
            "role": None,
            "subtype": "entry",
            "error": None,
        }
    role_match = _ROLE_PROMPT_RE.fullmatch(rel_path)
    if role_match is not None:
        return {
            "kind": "entry_or_role",
            "canonical_path": rel_path,
            "owner": primary_skill,
            "role": role_match.group(1),
            "subtype": "role_prompt",
            "error": None,
        }
    if _SELECTOR_JSON_RE.fullmatch(rel_path) is not None:
        return {
            "kind": "selector_or_index",
            "canonical_path": rel_path,
            "owner": primary_skill,
            "role": None,
            "subtype": "selector",
            "error": None,
        }
    idx_match = _REFERENCE_INDEX_JSON_RE.fullmatch(rel_path)
    if idx_match is not None:
        return {
            "kind": "selector_or_index",
            "canonical_path": rel_path,
            "owner": idx_match.group(1),
            "role": None,
            "subtype": "reference_index",
            "error": None,
        }
    l3_body_match = _LAYER3_BODY_RE.fullmatch(rel_path)
    if l3_body_match is not None:
        return {
            "kind": "layer3_body",
            "canonical_path": rel_path,
            "owner": l3_body_match.group(1),
            "role": None,
            "subtype": None,
            "error": None,
        }
    l3_ref_match = _LAYER3_REF_RE.fullmatch(rel_path)
    if l3_ref_match is not None:
        if l3_ref_match.group(2) in {"index.md", "catalog.md"}:
            return {
                "kind": "invalid_skill_path",
                "canonical_path": rel_path,
                "owner": l3_ref_match.group(1),
                "role": None,
                "subtype": "catalog_or_index",
                "error": "invalid-skill-path",
            }
        return {
            "kind": "layer3_reference",
            "canonical_path": rel_path,
            "owner": l3_ref_match.group(1),
            "role": None,
            "subtype": None,
            "error": None,
        }
    prim_ref_match = _PRIMARY_REF_RE.fullmatch(rel_path)
    if prim_ref_match is not None:
        if prim_ref_match.group(1) in {"index.md", "catalog.md"}:
            return {
                "kind": "invalid_skill_path",
                "canonical_path": rel_path,
                "owner": primary_skill,
                "role": None,
                "subtype": "catalog_or_index",
                "error": "invalid-skill-path",
            }
        return {
            "kind": "primary_reference",
            "canonical_path": rel_path,
            "owner": primary_skill,
            "role": None,
            "subtype": None,
            "error": None,
        }
    return {
        "kind": "invalid_skill_path",
        "canonical_path": None,
        "owner": None,
        "role": None,
        "subtype": None,
        "error": "invalid-skill-path",
    }


def _matches_project_path(raw_path: str, project_paths: Iterable[str]) -> bool:
    """Return True if raw_path matches an explicit project path or specific scope glob."""
    norm = raw_path.lstrip("./")
    for pattern in project_paths:
        if not isinstance(pattern, str) or not pattern.strip():
            continue
        pat = pattern.strip().lstrip("./")
        if not pat or pat in {"*", "**", "./*", "./**"}:
            continue
        if norm == pat or raw_path == pattern:
            return True
        if any(ch in pat for ch in "*?["):
            if pat.endswith("/**"):
                prefix = pat[:-3].rstrip("/")
                if prefix and (norm == prefix or norm.startswith(prefix + "/")):
                    return True
            elif pat.endswith("/*"):
                prefix = pat[:-2].rstrip("/")
                if (
                    prefix
                    and norm.startswith(prefix + "/")
                    and "/" not in norm[len(prefix) + 1 :]
                ):
                    return True
            if fnmatch.fnmatchcase(norm, pat):
                return True
    return False


def classify_recipient_read_path(
    raw_path: object,
    *,
    primary_skill: str | None,
    profile: str | None = None,
    professional_root: Path | None = None,
    source_kind: object = None,
    from_package: bool = False,
    project_paths: Iterable[str] = (),
) -> dict[str, Any]:
    """Classify a read path strictly by recipient root without tail/basename matching.

    Returns one of six valid kinds: ``project``, ``entry_or_role``,
    ``selector_or_index``, ``layer3_body``, ``primary_reference``,
    ``layer3_reference`` — or ``invalid_skill_path`` when a Skill read escapes
    the assigned Professional root, uses a tail/basename, or targets a catalog.
    """
    _ = profile  # Role binding is verified by the caller against returned ``role``.
    if not isinstance(raw_path, str) or not raw_path.strip():
        return {
            "kind": "project",
            "canonical_path": raw_path if isinstance(raw_path, str) else None,
            "owner": None,
            "role": None,
            "subtype": None,
            "error": None,
        }
    explicit_project = source_kind in {"project", "workspace", "repository"}
    explicit_skill = source_kind == "skill" or bool(from_package)
    if explicit_project and not explicit_skill:
        return {
            "kind": "project",
            "canonical_path": raw_path,
            "owner": None,
            "role": None,
            "subtype": None,
            "error": None,
        }
    if not primary_skill:
        return {
            "kind": "invalid_skill_path" if explicit_skill else "project",
            "canonical_path": raw_path,
            "owner": None,
            "role": None,
            "subtype": None,
            "error": "invalid-skill-path" if explicit_skill else None,
        }

    host_root = (
        professional_root
        if isinstance(professional_root, Path)
        else FIXTURE_HOST_SKILLS_ROOT / primary_skill
    )
    posix_raw = PurePosixPath(raw_path)
    if raw_path.startswith("/") or posix_raw.is_absolute():
        if "\\" in raw_path or "//" in raw_path or any(part in {".", ".."} for part in posix_raw.parts):
            return {
                "kind": "invalid_skill_path",
                "canonical_path": None,
                "owner": None,
                "role": None,
                "subtype": None,
                "error": "wrong-professional-root",
            }
        root_parts = PurePosixPath(host_root.as_posix()).parts
        raw_parts = posix_raw.parts
        if len(raw_parts) > len(root_parts) and raw_parts[: len(root_parts)] == root_parts:
            rel_path = "/".join(raw_parts[len(root_parts):])
            return _classify_canonical_skill_relpath(rel_path, primary_skill=primary_skill)
        # Detect cross-Primary reads under the same Skills root (e.g. another Professional's directory).
        parent_parts = PurePosixPath(host_root.parent.as_posix()).parts
        fixture_parts = PurePosixPath(FIXTURE_HOST_SKILLS_ROOT.as_posix()).parts
        in_skills_parent = (
            (len(raw_parts) > len(parent_parts) and raw_parts[: len(parent_parts)] == parent_parts)
            or (len(raw_parts) > len(fixture_parts) and raw_parts[: len(fixture_parts)] == fixture_parts)
        )
        if in_skills_parent or explicit_skill:
            return {
                "kind": "invalid_skill_path",
                "canonical_path": None,
                "owner": None,
                "role": None,
                "subtype": None,
                "error": "wrong-professional-root",
            }
        return {
            "kind": "project",
            "canonical_path": raw_path,
            "owner": None,
            "role": None,
            "subtype": None,
            "error": None,
        }

    # Relative path: project files with identical dir/filename must NOT impersonate Skill materials.
    if not explicit_skill and _matches_project_path(raw_path, project_paths):
        return {
            "kind": "project",
            "canonical_path": raw_path,
            "owner": None,
            "role": None,
            "subtype": None,
            "error": None,
        }
    if explicit_skill:
        return _classify_canonical_skill_relpath(raw_path, primary_skill=primary_skill)
    if raw_path.startswith("references/"):
        return _classify_canonical_skill_relpath(raw_path, primary_skill=primary_skill)
    return {
        "kind": "project",
        "canonical_path": raw_path,
        "owner": None,
        "role": None,
        "subtype": None,
        "error": None,
    }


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
    raw_root = (
        professional_root
        if professional_root is not None
        else step.get("professional_root")
    )
    host_root = resolve_step_professional_root(primary, professional_root=raw_root)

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
