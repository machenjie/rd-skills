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


def _owner_of_runtime_layer3_ref(path: str) -> str | None:
    match = _LAYER3_REF_RE.fullmatch(path)
    return match.group(1) if match is not None else None


def validate_supplied_bodies(
    step: dict[str, Any],
    *,
    primary_skill: str,
    profile: str,
    professional_root: Path | None = None,
    selected_layer3: Iterable[str] = (),
    layer3_unresolved: bool = False,
    authorized_layer3: Iterable[str] | None = None,
    approved_references: Iterable[str] = (),
    revoked_items: Iterable[str] = (),
    root: Path | None = None,
) -> dict[str, Any]:
    """Validate supplied_bodies/context_bodies aligned with recipient package loading.

    Accepts complete current bodies for ``SKILL.md``, the recipient's own role
    prompt, authorized Layer 3 bodies, and approved Professional/Layer 3
    References. Rejects wrong Professional roots/roles/skills, revoked items,
    unauthorized bodies, and partial/summary-only payloads.
    """
    body_sources: list[tuple[str, Any]] = []
    for field_name in ("supplied_bodies", "context_bodies"):
        if field_name in step and step.get(field_name) is not None:
            body_sources.append((field_name, step.get(field_name)))
    if not body_sources:
        return {"valid": {}, "errors": []}

    host_root = resolve_step_professional_root(
        primary_skill, professional_root=professional_root
    )
    selected_l3_set = set(selected_layer3)
    approved_ref_set = set(approved_references)
    revoked_set = set(revoked_items)
    rows = _source_rows()
    if authorized_layer3 is None:
        authority = professional_routing_authority()
        authorized_l3_set = set(
            authority["layer3_candidates_by_primary"].get(primary_skill, [])
        )
    else:
        authorized_l3_set = set(authorized_layer3)

    valid: dict[str, dict[str, Any]] = {}
    errors: list[dict[str, str]] = []
    combined_items: list[tuple[Any, Any]] = []
    for field_name, raw_map in body_sources:
        if not isinstance(raw_map, dict):
            errors.append(
                {
                    "path": "",
                    "code": "insufficient-reference-content",
                    "detail": f"{field_name} must be a mapping from path to content",
                }
            )
            continue
        combined_items.extend(raw_map.items())
    for raw_path, raw_content in combined_items:
        info = classify_recipient_read_path(
            raw_path,
            primary_skill=primary_skill,
            profile=profile,
            professional_root=host_root,
            source_kind="skill",
        )
        kind = info["kind"]
        canon_path = info["canonical_path"]
        owner = info["owner"]
        if kind == "invalid_skill_path" or not canon_path:
            code = info.get("error") or "wrong-reference-page"
            errors.append(
                {
                    "path": str(raw_path),
                    "code": code,
                    "detail": f"invalid supplied body path {raw_path!r}",
                }
            )
            continue
        if kind not in {
            "entry_or_role",
            "layer3_body",
            "primary_reference",
            "layer3_reference",
        }:
            errors.append(
                {
                    "path": str(raw_path),
                    "code": "wrong-reference-page",
                    "detail": f"unsupported supplied body kind {kind!r} for {raw_path!r}",
                }
            )
            continue

        if kind == "entry_or_role":
            if info["subtype"] == "role_prompt" and info["role"] != profile:
                errors.append(
                    {
                        "path": str(raw_path),
                        "code": "wrong-role-prompt",
                        "detail": (
                            f"supplied role prompt {canon_path!r} does not match "
                            f"recipient role {profile!r}"
                        ),
                    }
                )
                continue
        elif kind == "layer3_body":
            if owner in revoked_set or canon_path in revoked_set:
                errors.append(
                    {
                        "path": str(raw_path),
                        "code": "revoked-knowledge-used",
                        "detail": f"supplied Layer 3 body {owner!r} is revoked",
                    }
                )
                continue
            if layer3_unresolved:
                row = rows.get(owner or "")
                if (
                    owner not in authorized_l3_set
                    or not isinstance(row, dict)
                    or profile not in row.get("role_support", [])
                ):
                    errors.append(
                        {
                            "path": str(raw_path),
                            "code": "unapproved-recursive-reference-load",
                            "detail": f"supplied Layer 3 body {owner!r} is unauthorized",
                        }
                    )
                    continue
            elif owner not in selected_l3_set:
                errors.append(
                    {
                        "path": str(raw_path),
                        "code": "unapproved-recursive-reference-load",
                        "detail": f"supplied Layer 3 body {owner!r} was not selected",
                    }
                )
                continue
        else:
            if canon_path in revoked_set or (
                kind == "layer3_reference" and owner in revoked_set
            ):
                errors.append(
                    {
                        "path": str(raw_path),
                        "code": "revoked-knowledge-used",
                        "detail": f"supplied Reference {canon_path!r} is revoked",
                    }
                )
                continue
            if canon_path not in approved_ref_set:
                errors.append(
                    {
                        "path": str(raw_path),
                        "code": "unapproved-recursive-reference-load",
                        "detail": f"supplied Reference {canon_path!r} was not approved",
                    }
                )
                continue

        expected_target, expected_text = load_package_asset_text(
            primary_skill, canon_path, root=root
        )
        if expected_target is None or expected_text is None:
            errors.append(
                {
                    "path": str(raw_path),
                    "code": "wrong-reference-page",
                    "detail": f"package asset missing for {primary_skill}/{canon_path}",
                }
            )
            continue

        content_text: str | None = None
        source_mismatch = False
        if isinstance(raw_content, dict):
            has_src_skill = "from_package_skill" in raw_content
            has_src_path = "from_package_path" in raw_content
            src_skill = raw_content.get("from_package_skill")
            src_path = raw_content.get("from_package_path")
            if has_src_skill:
                if (
                    not isinstance(src_skill, str)
                    or not src_skill.strip()
                    or src_skill != primary_skill
                ):
                    source_mismatch = True
            if has_src_path:
                if (
                    not isinstance(src_path, str)
                    or not src_path.strip()
                    or src_path != canon_path
                ):
                    source_mismatch = True
            if not source_mismatch:
                if "content" in raw_content:
                    if isinstance(raw_content.get("content"), str):
                        content_text = raw_content["content"]
                    else:
                        errors.append(
                            {
                                "path": str(raw_path),
                                "code": "insufficient-reference-content",
                                "detail": f"supplied body content for {canon_path!r} must be a string",
                            }
                        )
                        continue
                elif (
                    raw_content.get("from_package") is not False
                    and (
                        has_src_skill
                        or has_src_path
                        or raw_content.get("from_package") is True
                    )
                ):
                    content_text = expected_text
                else:
                    errors.append(
                        {
                            "path": str(raw_path),
                            "code": "insufficient-reference-content",
                            "detail": f"supplied body for {canon_path!r} lacks full content",
                        }
                    )
                    continue
        elif isinstance(raw_content, str):
            content_text = raw_content
        else:
            errors.append(
                {
                    "path": str(raw_path),
                    "code": "insufficient-reference-content",
                    "detail": f"supplied body for {canon_path!r} must be text or package ref",
                }
            )
            continue

        if source_mismatch:
            errors.append(
                {
                    "path": str(raw_path),
                    "code": "wrong-reference-page",
                    "detail": (
                        f"supplied body package source mismatches recipient target "
                        f"{primary_skill}/{canon_path}"
                    ),
                }
            )
            continue

        if content_text is not None and content_matches_full_package_asset(
            content_text, expected_text
        ):
            valid[canon_path] = {
                "kind": kind,
                "owner": owner,
                "role": info["role"],
                "subtype": info["subtype"],
                "canonical_path": canon_path,
                "target_path": expected_target,
                "text": expected_text,
            }
        elif is_partial_or_summary_asset_content(content_text, expected_text):
            errors.append(
                {
                    "path": str(raw_path),
                    "code": "insufficient-reference-content",
                    "detail": f"supplied body for {canon_path!r} is partial or summary-only",
                }
            )
        else:
            errors.append(
                {
                    "path": str(raw_path),
                    "code": "wrong-reference-page",
                    "detail": f"supplied body for {canon_path!r} does not match package asset",
                }
            )

    return {"valid": valid, "errors": errors}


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
    constraints = step.get("constraints")
    if "constraints" in step and constraints is not None:
        if not isinstance(constraints, list) or not all(
            isinstance(item, str) and bool(item.strip()) for item in constraints
        ):
            raise FixtureCapsuleError("constraints must be a list of non-empty strings")
    try:
        resolved = resolve_handoff_reference_contract(
            primary_skill=primary,
            profile=role,
            layer3_skills=layer3_input,
            professional_references=step.get("professional_references"),
            layer3_references=step.get("layer3_references"),
            layer3_references_by_owner=step.get("layer3_references_by_owner"),
            has_layer3_references="layer3_references" in step,
            has_layer3_references_by_owner="layer3_references_by_owner" in step,
            mode=step.get("mode"),
            purpose=step.get("purpose"),
            goal=step.get("goal"),
            asset_paths=step.get("asset_paths"),
            require_asset_paths_for_routing_read=True,
            has_write_scope="write_scope" in step,
            write_scope=step.get("write_scope"),
            has_host_write_scope="host_write_scope" in step,
            host_write_scope=step.get("host_write_scope"),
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

    approved_refs = [
        *(resolved["professional_references"] or []),
        *(resolved["layer3_references"] or []),
    ]
    supplied_result = validate_supplied_bodies(
        step,
        primary_skill=primary,
        profile=role,
        professional_root=host_root,
        selected_layer3=resolved["selected_layer3"],
        layer3_unresolved=resolved["layer3_unresolved"],
        authorized_layer3=authority["layer3_candidates_by_primary"][primary],
        approved_references=approved_refs,
        root=root,
    )
    if supplied_result["errors"]:
        first_err = supplied_result["errors"][0]
        raise FixtureCapsuleError(
            f"invalid supplied_bodies ({first_err['code']}): {first_err['detail']}"
        )
    resolved["supplied_bodies"] = supplied_result["valid"]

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
    if resolved["is_routing_asset_read"] and resolved["asset_paths"]:
        lines.extend(["", "Routing assets:", *[f"- {item}" for item in resolved["asset_paths"]]])
    if constraints:
        lines.extend(["", "Constraints:", *[f"- {item}" for item in constraints]])
    if role == "task-agent" and resolved["writes_forbidden"]:
        lines.extend(["", "Write scope: [] (writes forbidden)"])
    elif resolved["write_scope"]:
        lines.extend(["", "Write scope:", *[f"- {item}" for item in resolved["write_scope"]]])
    if resolved["write_targets"]:
        lines.extend(["", "Write targets:", *[f"- {item}" for item in resolved["write_targets"]]])
    if step.get("validation"):
        lines.extend(["", f"Validation: {step['validation']}"])
    if step.get("brief"):
        lines.extend(["", step["brief"]])
    if layer3_unresolved:
        lines.extend(
            [
                "",
                f"Layer 3 unresolved: read {host_root / 'references/runtime/selector.json'}",
            ]
        )
        if step.get("layer3_references") is None and not isinstance(step.get("layer3_references_by_owner"), dict):
            lines.append("Read each newly selected owner's Reference partition after selection.")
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
    if step.get("professional_references") == [] and (unresolved_owners or layer3_unresolved):
        lines.append("Primary References exact: []; skip Primary Reference selection.")
    if step.get("layer3_references") == [] and step.get("professional_references") is None:
        lines.append("Layer 3 References exact: []; skip Layer 3 Reference selection.")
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
    elif not layer3_unresolved or (step.get("layer3_references") is not None or isinstance(step.get("layer3_references_by_owner"), dict)):
        lines.append("References exact: " + ("as listed above" if prof_refs or l3_refs else "[]") + "; skip Reference selection.")
    else:
        lines.append("References unresolved: resolve Layer 3 first, then read selected owner partitions.")
    return resolved, "\n".join(lines).rstrip() + "\n"


def unresolved_reference_owners(step: dict[str, Any]) -> list[str]:
    """Only known owners with unresolved Reference selections need partitions."""
    owners = [step["primary_skill"]] if step.get("professional_references") is None else []
    selected_l3 = step.get("layer3_skills") or []
    by_owner = step.get("layer3_references_by_owner")
    if isinstance(by_owner, dict):
        for owner in selected_l3:
            if owner not in by_owner or by_owner[owner] is None:
                owners.append(owner)
    elif step.get("layer3_references") is None:
        owners.extend(selected_l3)
    return owners


def validate_and_render_fixture_capsule(
    step: dict[str, Any], *, professional_root: Path | None = None,
) -> str:
    """Check the real role/expertise boundary and render only needed instructions."""
    _resolved, rendered = resolve_fixture_capsule_contract(
        step, professional_root=professional_root
    )
    return rendered


def render_notify_handoff_text(step: dict[str, Any]) -> str:
    """Render deterministic canonical text for a same-worker notify update."""
    parts: list[str] = []
    if step.get("request"):
        parts.append(f"Update: {step['request']}")
    if step.get("goal"):
        parts.append(f"Goal: {step['goal']}")
    if step.get("update_kind"):
        parts.append(f"Update kind: {step['update_kind']}")
    if step.get("cancel") is True or step.get("cancelled") is True:
        parts.append("Cancel: true")
    if "mode" in step:
        mode_val = step["mode"]
        parts.append(f"Mode: {mode_val if mode_val is not None else 'unresolved'}")
    if "constraints" in step and isinstance(step["constraints"], list) and step["constraints"]:
        parts.append("Constraints: " + "; ".join(str(item) for item in step["constraints"]))
    if "write_scope" in step:
        ws = step["write_scope"]
        if ws is None:
            parts.append("Write scope: unresolved")
        elif isinstance(ws, list):
            parts.append(
                "Write scope: [] (writes forbidden)"
                if not ws
                else "Write scope: " + ", ".join(str(item) for item in ws)
            )
    if "host_write_scope" in step:
        hws = step["host_write_scope"]
        if hws is None:
            parts.append("Host write scope: unresolved")
        elif isinstance(hws, list):
            parts.append(
                "Host write scope: [] (writes forbidden)"
                if not hws
                else "Host write scope: " + ", ".join(str(item) for item in hws)
            )
    if "write_targets" in step and isinstance(step["write_targets"], list):
        wt = step["write_targets"]
        parts.append(
            "Write targets: []"
            if not wt
            else "Write targets: " + ", ".join(str(item) for item in wt)
        )
    for field, label in (
        ("revoke_write_scope", "Revoke Write Scope"),
        ("reauthorize_write_scope", "Reauthorize Write Scope"),
    ):
        values = step.get(field)
        if isinstance(values, list) and values:
            parts.append(f"{label}: " + ", ".join(str(item) for item in values))
    if step.get("validation"):
        parts.append(f"Validation: {step['validation']}")
    if step.get("brief"):
        parts.append(f"Brief: {step['brief']}")
    for field, label in (
        ("layer3_skills", "Layer 3"),
        ("professional_references", "Professional References"),
        ("layer3_references", "Layer 3 References"),
    ):
        if field in step:
            raw_val = step[field]
            if raw_val is None:
                parts.append(f"{label}: unresolved")
            elif isinstance(raw_val, list):
                parts.append(
                    f"{label}: []"
                    if not raw_val
                    else f"{label}: " + ", ".join(str(item) for item in raw_val)
                )
    if "layer3_references_by_owner" in step:
        raw_map = step["layer3_references_by_owner"]
        if raw_map is None:
            parts.append("Layer 3 References By Owner: unresolved")
        elif isinstance(raw_map, dict):
            rendered_entries = []
            for owner_key in sorted(raw_map):
                owner_vals = raw_map[owner_key]
                if owner_vals is None:
                    rendered_entries.append(f"{owner_key}=unresolved")
                elif isinstance(owner_vals, list):
                    rendered_entries.append(
                        f"{owner_key}=[]"
                        if not owner_vals
                        else f"{owner_key}=" + ",".join(str(v) for v in owner_vals)
                    )
            parts.append("Layer 3 References By Owner: " + "; ".join(rendered_entries))
    for field, label in (
        ("add_layer3_skills", "Add Layer 3"),
        ("add_professional_references", "Add Professional References"),
        ("add_layer3_references", "Add Layer 3 References"),
        ("revoke_layer3_skills", "Revoke Layer 3"),
        ("revoke_professional_references", "Revoke Professional References"),
        ("revoke_layer3_references", "Revoke Layer 3 References"),
        ("preserve_prerequisites", "Preserve Prerequisites"),
    ):
        values = step.get(field)
        if isinstance(values, list) and values:
            parts.append(f"{label}: " + ", ".join(str(item) for item in values))
    return "\n".join(parts)


def initial_handoff_state(
    dispatch_step: dict[str, Any],
    resolved: dict[str, Any] | None = None,
    *,
    professional_root: Path | None = None,
) -> dict[str, Any]:
    """Build normalized initial worker handoff state from a validated dispatch step."""
    raw_root = (
        professional_root
        if professional_root is not None
        else dispatch_step.get("professional_root")
    )
    if resolved is None:
        resolved, _rendered = resolve_fixture_capsule_contract(
            dispatch_step, professional_root=raw_root
        )
    primary = str(dispatch_step["primary_skill"])
    host_root = resolve_step_professional_root(primary, professional_root=raw_root)
    l3_skills = list(resolved["selected_layer3"])
    l3_owner_states = dict(resolved["layer3_owner_states"])
    l3_by_owner = {
        owner: (
            None
            if l3_owner_states.get(owner) == "unresolved"
            else [rp for o, _, rp in resolved["layer3_canonical"] if o == owner]
        )
        for owner in l3_skills
    }
    return {
        "profile": str(dispatch_step["profile"]),
        "primary_skill": primary,
        "professional_root": host_root,
        "goal": dispatch_step.get("goal"),
        "purpose": dispatch_step.get("purpose"),
        "asset_paths": list(resolved.get("asset_paths", [])),
        "brief": dispatch_step.get("brief"),
        "constraints": (
            list(dispatch_step["constraints"])
            if isinstance(dispatch_step.get("constraints"), list)
            else None
        ),
        "has_validation": "validation" in dispatch_step and dispatch_step.get("validation") is not None,
        "validation": dispatch_step.get("validation"),
        "has_write_scope": "write_scope" in dispatch_step and dispatch_step.get("write_scope") is not None,
        "write_scope": (
            list(resolved["write_scope"])
            if resolved.get("write_scope") is not None
            else None
        ),
        "has_host_write_scope": "host_write_scope" in dispatch_step and dispatch_step.get("host_write_scope") is not None,
        "host_write_scope": (
            list(resolved["host_write_scope"])
            if resolved.get("host_write_scope") is not None
            else None
        ),
        "revoked_write_scope": [],
        "writes_forbidden": bool(resolved.get("writes_forbidden", False)),
        "has_write_targets": "write_targets" in dispatch_step and dispatch_step.get("write_targets") is not None,
        "write_targets": (
            list(resolved["write_targets"])
            if resolved.get("write_targets") is not None
            else None
        ),
        "mode": resolved["mode"],
        "mode_unresolved": bool(resolved["mode_unresolved"]),
        "is_routing_asset_read": bool(resolved["is_routing_asset_read"]),
        "layer3_unresolved": bool(resolved["layer3_unresolved"]),
        "layer3_state": resolved["layer3_state"],
        "selected_layer3": l3_skills,
        "primary_reference_state": resolved["primary_reference_state"],
        "professional_references": (
            None
            if resolved["professional_references"] is None
            else list(resolved["professional_references"])
        ),
        "layer3_owner_states": l3_owner_states,
        "layer3_references_by_owner": l3_by_owner,
        "layer3_references": (
            None
            if resolved["layer3_references"] is None
            else list(resolved["layer3_references"])
        ),
        "unresolved_reference_owners": list(resolved["unresolved_reference_owners"]),
        "partially_unresolved_l3": list(resolved["partially_unresolved_l3"]),
        "reference_selection_complete": bool(resolved["reference_selection_complete"]),
        "revoked_items": set(),
        "cancelled": False,
    }


def apply_notify_handoff_update(
    current_state: dict[str, Any],
    notify_step: dict[str, Any],
    *,
    professional_root: Path | None = None,
    root: Path | None = None,
) -> dict[str, Any]:
    """Apply and validate a same-worker notify update against the unified handoff contract.

    Preserves omitted fields, applies clear/reopen/replace/incremental updates per
    field contract (new Layer 3 owners never inherit an old empty ``[]`` set),
    validates post-notify state via ``resolve_fixture_capsule_contract``, validates
    ``supplied_bodies``, and renders deterministic notify handoff text.
    """
    state = {
        **current_state,
        "asset_paths": list(current_state.get("asset_paths") or []),
        "constraints": (
            list(current_state["constraints"])
            if isinstance(current_state.get("constraints"), list)
            else None
        ),
        "write_scope": (
            list(current_state["write_scope"])
            if isinstance(current_state.get("write_scope"), list)
            else None
        ),
        "host_write_scope": (
            list(current_state["host_write_scope"])
            if isinstance(current_state.get("host_write_scope"), list)
            else None
        ),
        "revoked_write_scope": list(current_state.get("revoked_write_scope") or []),
        "write_targets": (
            list(current_state["write_targets"])
            if isinstance(current_state.get("write_targets"), list)
            else None
        ),
        "selected_layer3": list(current_state.get("selected_layer3") or []),
        "professional_references": (
            None
            if current_state.get("professional_references") is None
            else list(current_state["professional_references"])
        ),
        "layer3_owner_states": dict(current_state.get("layer3_owner_states") or {}),
        "layer3_references_by_owner": {
            k: (None if v is None else list(v))
            for k, v in (current_state.get("layer3_references_by_owner") or {}).items()
        },
        "layer3_references": (
            None
            if current_state.get("layer3_references") is None
            else list(current_state["layer3_references"])
        ),
        "unresolved_reference_owners": list(current_state.get("unresolved_reference_owners") or []),
        "revoked_items": set(current_state.get("revoked_items") or ()),
    }

    primary = str(state["primary_skill"])
    profile = str(state["profile"])
    host_root = resolve_step_professional_root(
        primary,
        professional_root=(
            professional_root
            if professional_root is not None
            else state.get("professional_root")
        ),
    )

    if notify_step.get("primary_skill") and notify_step["primary_skill"] != primary:
        raise FixtureCapsuleError("notify cannot change assigned primary_skill")
    if notify_step.get("profile") and notify_step["profile"] != profile:
        raise FixtureCapsuleError("notify cannot change assigned profile")

    def _list_field(name: str) -> list[str]:
        if name not in notify_step or notify_step[name] is None:
            return []
        raw = notify_step[name]
        if not isinstance(raw, list) or not all(isinstance(v, str) and v for v in raw):
            raise FixtureCapsuleError(f"notify {name} must be a list of non-empty strings")
        return list(raw)

    add_prof = _list_field("add_professional_references")
    rev_prof = _list_field("revoke_professional_references")
    add_l3_sk = _list_field("add_layer3_skills")
    rev_l3_sk = _list_field("revoke_layer3_skills")
    add_l3_ref = _list_field("add_layer3_references")
    rev_l3_ref = _list_field("revoke_layer3_references")
    rev_ws = _list_field("revoke_write_scope")
    reauth_ws = _list_field("reauthorize_write_scope")

    if (
        (set(add_prof) & set(rev_prof))
        or (set(add_l3_sk) & set(rev_l3_sk))
        or (set(add_l3_ref) & set(rev_l3_ref))
        or (set(rev_ws) & set(reauth_ws))
    ):
        raise FixtureCapsuleError("contradictory notify add and revoke")
    if "professional_references" in notify_step and (add_prof or rev_prof):
        raise FixtureCapsuleError(
            "contradictory notify full replace and delta for professional_references"
        )
    if "layer3_skills" in notify_step and (add_l3_sk or rev_l3_sk):
        raise FixtureCapsuleError(
            "contradictory notify full replace and delta for layer3_skills"
        )
    if ("layer3_references" in notify_step or "layer3_references_by_owner" in notify_step) and (
        add_l3_ref or rev_l3_ref
    ):
        raise FixtureCapsuleError(
            "contradictory notify full replace and delta for layer3_references"
        )
    if "write_scope" in notify_step and (rev_ws or reauth_ws):
        raise FixtureCapsuleError(
            "contradictory notify full replace and delta for write_scope"
        )

    prev_mode = state.get("mode")
    prev_l3 = list(state["selected_layer3"])
    prev_l3_unresolved = bool(state["layer3_unresolved"])
    prev_unresolved_owners = set(state["unresolved_reference_owners"])
    prev_prof_refs = list(state["professional_references"] or [])
    prev_l3_refs = list(state["layer3_references"] or [])

    if "goal" in notify_step and notify_step["goal"] is not None:
        state["goal"] = notify_step["goal"]
    if "constraints" in notify_step:
        state["constraints"] = notify_step["constraints"]
    if "brief" in notify_step:
        state["brief"] = notify_step["brief"]
    if "validation" in notify_step:
        state["has_validation"] = notify_step["validation"] is not None
        state["validation"] = notify_step["validation"]

    def _validate_safe_write_paths(entries: list[str], label: str) -> None:
        for entry in entries:
            if (
                not isinstance(entry, str)
                or not entry
                or entry != entry.strip()
                or "\\" in entry
                or "//" in entry
                or entry.startswith("/")
            ):
                raise FixtureCapsuleError(
                    f"notify {label} entries must be non-empty safe relative paths"
                )
            posix = PurePosixPath(entry)
            if posix.is_absolute() or any(part in {"", ".", ".."} for part in posix.parts):
                raise FixtureCapsuleError(
                    f"notify {label} entries must not escape or contain non-canonical segments"
                )

    _validate_safe_write_paths(rev_ws, "revoke_write_scope")
    _validate_safe_write_paths(reauth_ws, "reauthorize_write_scope")
    if "host_write_scope" in notify_step:
        raw_hws = notify_step["host_write_scope"]
        if raw_hws is not None:
            if profile in {"analysis-agent", "review-agent"}:
                raise FixtureCapsuleError(f"{profile} assignment must not carry host_write_scope")
            if not isinstance(raw_hws, list):
                raise FixtureCapsuleError(
                    "notify host_write_scope must be null or a list of safe relative paths"
                )
            _validate_safe_write_paths(raw_hws, "host_write_scope")
        state["has_host_write_scope"] = raw_hws is not None
        state["host_write_scope"] = list(raw_hws) if isinstance(raw_hws, list) else None

    authority = professional_routing_authority()
    rows = _source_rows()
    authorized_l3 = set(authority["layer3_candidates_by_primary"].get(primary, []))
    base_root = Path(__file__).resolve().parents[1] if root is None else root

    def _validate_known_reference_entry(
        owner: str, local_path: str, label: str
    ) -> None:
        owner_row = rows.get(owner)
        if not isinstance(owner_row, dict):
            raise FixtureCapsuleError(f"notify {label} names unknown owner {owner!r}")
        entry = next(
            (
                item
                for item in owner_row.get("reference_index", [])
                if isinstance(item, dict) and item.get("path") == local_path
            ),
            None,
        )
        if (
            not entry
            or entry.get("type") == "index"
            or profile not in entry.get("required_by", [])
        ):
            raise FixtureCapsuleError(
                f"notify {label} names unauthorized or unknown reference {local_path!r}"
            )
        physical = base_root / owner_row["path"] / local_path
        if physical.is_symlink() or not physical.is_file():
            raise FixtureCapsuleError(
                f"notify {label} names missing package reference {local_path!r}"
            )

    for sk in rev_l3_sk:
        sk_row = rows.get(sk)
        if (
            sk not in authorized_l3
            or not isinstance(sk_row, dict)
            or profile not in sk_row.get("role_support", [])
        ):
            raise FixtureCapsuleError(
                f"notify revoke_layer3_skills names unauthorized or unknown Layer 3 skill {sk!r}"
            )
    for rp in rev_prof:
        try:
            owner_rp, local_rp, _runtime_rp = canonicalize_handoff_reference_path(
                rp,
                professional_skill=primary,
                allowed_layer3=authorized_l3,
                expected_owner=primary,
                allow_qualified=False,
                label="revoke_professional_references",
            )
        except ValidationProblem as exc:
            raise FixtureCapsuleError(str(exc)) from exc
        _validate_known_reference_entry(owner_rp, local_rp, "revoke_professional_references")
    for rp in rev_l3_ref:
        try:
            owner_rp, local_rp, _runtime_rp = canonicalize_handoff_reference_path(
                rp,
                professional_skill=primary,
                allowed_layer3=authorized_l3,
                allow_qualified=False,
                label="revoke_layer3_references",
            )
        except ValidationProblem as exc:
            raise FixtureCapsuleError(str(exc)) from exc
        if owner_rp == primary:
            raise FixtureCapsuleError(
                f"notify revoke_layer3_references must name a Layer 3 Reference, not {rp!r}"
            )
        _validate_known_reference_entry(owner_rp, local_rp, "revoke_layer3_references")

    cancelled = bool(
        notify_step.get("cancel") is True
        or notify_step.get("cancelled") is True
        or notify_step.get("update_kind") == "cancel"
    )
    if cancelled:
        if (
            reauth_ws
            or ("write_scope" in notify_step and notify_step["write_scope"] != [])
            or ("write_targets" in notify_step and bool(notify_step["write_targets"]))
            or ("host_write_scope" in notify_step and bool(notify_step["host_write_scope"]))
        ):
            raise FixtureCapsuleError(
                "contradictory notify cancel with non-empty or reopened write authorization"
            )
        state["cancelled"] = True
        if profile == "task-agent":
            state["has_write_scope"] = True
            state["write_scope"] = []
            state["writes_forbidden"] = True
            state["has_write_targets"] = False
            state["write_targets"] = None

    if "write_scope" in notify_step:
        if state.get("cancelled") and not cancelled and notify_step["write_scope"] is None:
            raise FixtureCapsuleError(
                "cancelled worker cannot reopen write_scope to null without explicit reauthorization"
            )
        state["has_write_scope"] = notify_step["write_scope"] is not None
        state["write_scope"] = notify_step["write_scope"]
        if (
            not cancelled
            and isinstance(notify_step["write_scope"], list)
            and notify_step["write_scope"]
        ):
            state["cancelled"] = False
            state["revoked_write_scope"] = [
                p for p in state["revoked_write_scope"] if p not in set(notify_step["write_scope"])
            ]
    else:
        if rev_ws:
            if profile in {"analysis-agent", "review-agent"}:
                raise FixtureCapsuleError(f"{profile} assignment must not carry revoke_write_scope")
            state["revoked_write_scope"] = list(
                dict.fromkeys([*state["revoked_write_scope"], *rev_ws])
            )
            if state["write_scope"] is not None:
                current_ws = list(state["write_scope"])
                state["has_write_scope"] = True
                state["write_scope"] = [p for p in current_ws if p not in set(rev_ws)]
                state["writes_forbidden"] = len(state["write_scope"]) == 0
        if reauth_ws:
            if profile in {"analysis-agent", "review-agent"}:
                raise FixtureCapsuleError(f"{profile} assignment must not carry reauthorize_write_scope")
            current_ws = list(state["write_scope"] or [])
            state["has_write_scope"] = True
            state["write_scope"] = list(dict.fromkeys([*current_ws, *reauth_ws]))
            state["writes_forbidden"] = len(state["write_scope"]) == 0
            state["revoked_write_scope"] = [
                p for p in state["revoked_write_scope"] if p not in set(reauth_ws)
            ]
            state["cancelled"] = False
    if "write_targets" in notify_step:
        state["has_write_targets"] = notify_step["write_targets"] is not None
        state["write_targets"] = notify_step["write_targets"]

    mode_changed = "mode" in notify_step and notify_step.get("mode") != prev_mode
    if mode_changed:
        if state["is_routing_asset_read"]:
            raise FixtureCapsuleError("routing-asset-read cannot switch into a business mode")
        new_mode = notify_step.get("mode")
        if (
            primary == "ai-code-review-refactor"
            and {prev_mode, new_mode} == {"diff-review", "snapshot-audit"}
        ):
            raise FixtureCapsuleError(
                "switching ai-code-review-refactor between diff-review and snapshot-audit requires rebuilding handoff"
            )
        state["mode"] = new_mode
        state["mode_unresolved"] = state["mode"] is None

    revoked_l3: list[str] = []
    revoked_refs: list[str] = []
    removed_l3: list[str] = []
    removed_refs: list[str] = []
    added_l3: list[str] = []
    added_refs: list[str] = []

    l3_skills = list(state["selected_layer3"])
    l3_owner_states = dict(state["layer3_owner_states"])
    l3_by_owner = dict(state["layer3_references_by_owner"])
    prof_refs = list(state["professional_references"] or [])
    l3_refs = list(state["layer3_references"] or [])
    primary_ref_state = str(state["primary_reference_state"])
    layer3_unresolved = bool(state["layer3_unresolved"])

    # 1. Explicit revocations
    for sk in rev_l3_sk:
        revoked_l3.append(sk)
        state["revoked_items"].add(sk)
        state["revoked_items"].add(f"references/layer3/{sk}.md")
        if sk in l3_skills:
            l3_skills.remove(sk)
        l3_owner_states.pop(sk, None)
        l3_by_owner.pop(sk, None)
        for rp in list(l3_refs):
            if rp.startswith(f"references/layer3/{sk}/references/"):
                l3_refs.remove(rp)
                state["revoked_items"].add(rp)
                if rp not in revoked_refs:
                    revoked_refs.append(rp)
    for rp in rev_prof:
        state["revoked_items"].add(rp)
        if rp not in revoked_refs:
            revoked_refs.append(rp)
        if rp in prof_refs:
            prof_refs.remove(rp)
        if primary_ref_state == "specified" and not prof_refs:
            primary_ref_state = "empty"
    for rp in rev_l3_ref:
        state["revoked_items"].add(rp)
        if rp not in revoked_refs:
            revoked_refs.append(rp)
        if rp in l3_refs:
            l3_refs.remove(rp)
        owner_rp = _owner_of_runtime_layer3_ref(rp)
        if owner_rp and isinstance(l3_by_owner.get(owner_rp), list):
            if rp in l3_by_owner[owner_rp]:
                l3_by_owner[owner_rp].remove(rp)
            if not l3_by_owner[owner_rp]:
                l3_owner_states[owner_rp] = "empty"

    # 2. Layer 3 replacement or incremental addition (new owners NEVER inherit old [])
    if "layer3_skills" in notify_step:
        new_l3 = notify_step["layer3_skills"]
        if new_l3 is None:
            for sk in l3_skills:
                if sk not in removed_l3:
                    removed_l3.append(sk)
            for rp in l3_refs:
                if rp not in removed_refs:
                    removed_refs.append(rp)
            layer3_unresolved = True
            l3_skills = []
            l3_owner_states = {}
            l3_by_owner = {}
            l3_refs = []
        elif isinstance(new_l3, list):
            old_set = set(l3_skills)
            new_set = set(new_l3)
            for sk in l3_skills:
                if sk not in new_set:
                    removed_l3.append(sk)
                    l3_owner_states.pop(sk, None)
                    l3_by_owner.pop(sk, None)
                    for rp in list(l3_refs):
                        if rp.startswith(f"references/layer3/{sk}/references/"):
                            l3_refs.remove(rp)
                            if rp not in removed_refs:
                                removed_refs.append(rp)
            layer3_unresolved = False
            l3_skills = list(new_l3)
            for sk in new_l3:
                if sk not in old_set:
                    added_l3.append(sk)
                    l3_owner_states[sk] = "unresolved"
                    l3_by_owner[sk] = None
                    state["revoked_items"].discard(sk)
                    state["revoked_items"].discard(f"references/layer3/{sk}.md")
                    child_prefix = f"references/layer3/{sk}/references/"
                    for item_r in [it for it in state["revoked_items"] if it.startswith(child_prefix)]:
                        state["revoked_items"].discard(item_r)
        else:
            raise FixtureCapsuleError("layer3_skills must be null or a list")

    for sk in add_l3_sk:
        if layer3_unresolved:
            layer3_unresolved = False
        if sk not in l3_skills:
            l3_skills.append(sk)
            added_l3.append(sk)
            l3_owner_states[sk] = "unresolved"
            l3_by_owner[sk] = None
        state["revoked_items"].discard(sk)
        state["revoked_items"].discard(f"references/layer3/{sk}.md")
        child_prefix = f"references/layer3/{sk}/references/"
        for item_r in [it for it in state["revoked_items"] if it.startswith(child_prefix)]:
            state["revoked_items"].discard(item_r)

    # 3. Primary References replacement or incremental addition
    if "professional_references" in notify_step:
        new_prof = notify_step["professional_references"]
        if new_prof is None:
            for rp in prof_refs:
                if rp not in removed_refs:
                    removed_refs.append(rp)
            prof_refs = []
            primary_ref_state = "unresolved"
        elif isinstance(new_prof, list):
            new_prof_set = set(new_prof)
            for rp in prof_refs:
                if rp not in new_prof_set and rp not in removed_refs:
                    removed_refs.append(rp)
            for rp in new_prof:
                if rp not in prof_refs and rp not in added_refs:
                    added_refs.append(rp)
                state["revoked_items"].discard(rp)
            prof_refs = list(new_prof)
            primary_ref_state = "specified" if prof_refs else "empty"
        else:
            raise FixtureCapsuleError("professional_references must be null or a list")

    for rp in add_prof:
        if rp not in prof_refs:
            prof_refs.append(rp)
            if rp not in added_refs:
                added_refs.append(rp)
        primary_ref_state = "specified"
        state["revoked_items"].discard(rp)

    # 4. Layer 3 References (both flat+grouped, grouped-only, flat-only, or delta)
    both_l3_fields = (
        ("layer3_references" in notify_step)
        and ("layer3_references_by_owner" in notify_step)
    )
    if not both_l3_fields:
        if "layer3_references_by_owner" in notify_step:
            raw_map = notify_step["layer3_references_by_owner"]
            if raw_map is None:
                for rp in l3_refs:
                    if rp not in removed_refs:
                        removed_refs.append(rp)
                l3_refs = []
                for owner in l3_skills:
                    l3_owner_states[owner] = "unresolved"
                    l3_by_owner[owner] = None
            elif isinstance(raw_map, dict):
                for owner_k, owner_vals in raw_map.items():
                    old_owner_refs = list(l3_by_owner.get(owner_k) or [])
                    if owner_vals is None:
                        for rp in old_owner_refs:
                            if rp in l3_refs:
                                l3_refs.remove(rp)
                            if rp not in removed_refs:
                                removed_refs.append(rp)
                        l3_owner_states[owner_k] = "unresolved"
                        l3_by_owner[owner_k] = None
                    elif isinstance(owner_vals, list):
                        new_set_o = set(owner_vals)
                        for rp in old_owner_refs:
                            if rp not in new_set_o:
                                if rp in l3_refs:
                                    l3_refs.remove(rp)
                                if rp not in removed_refs:
                                    removed_refs.append(rp)
                        for rp in owner_vals:
                            if rp not in l3_refs:
                                l3_refs.append(rp)
                                if rp not in added_refs:
                                    added_refs.append(rp)
                            state["revoked_items"].discard(rp)
                        l3_by_owner[owner_k] = list(owner_vals)
                        l3_owner_states[owner_k] = "specified" if owner_vals else "empty"
                    else:
                        raise FixtureCapsuleError(
                            f"invalid layer3_references_by_owner[{owner_k!r}]"
                        )
            else:
                raise FixtureCapsuleError("layer3_references_by_owner must be a mapping or null")
        elif "layer3_references" in notify_step:
            new_l3_refs = notify_step["layer3_references"]
            if new_l3_refs is None:
                for rp in l3_refs:
                    if rp not in removed_refs:
                        removed_refs.append(rp)
                l3_refs = []
                for owner in l3_skills:
                    l3_owner_states[owner] = "unresolved"
                    l3_by_owner[owner] = None
            elif isinstance(new_l3_refs, list):
                new_l3_set = set(new_l3_refs)
                for rp in l3_refs:
                    if rp not in new_l3_set and rp not in removed_refs:
                        removed_refs.append(rp)
                for rp in new_l3_refs:
                    if rp not in l3_refs and rp not in added_refs:
                        added_refs.append(rp)
                    state["revoked_items"].discard(rp)
                l3_refs = list(new_l3_refs)
                if new_l3_refs == []:
                    for owner in l3_skills:
                        l3_owner_states[owner] = "empty"
                        l3_by_owner[owner] = []
                else:
                    grouped: dict[str, list[str]] = {}
                    for rp in new_l3_refs:
                        o = _owner_of_runtime_layer3_ref(rp)
                        if o:
                            grouped.setdefault(o, []).append(rp)
                    for owner in l3_skills:
                        if owner in grouped:
                            l3_owner_states[owner] = "specified"
                            l3_by_owner[owner] = grouped[owner]
                        else:
                            l3_owner_states[owner] = "unresolved"
                            l3_by_owner[owner] = None
            else:
                raise FixtureCapsuleError("layer3_references must be null or a list")

    for rp in add_l3_ref:
        if rp not in l3_refs:
            l3_refs.append(rp)
            if rp not in added_refs:
                added_refs.append(rp)
        owner_rp = _owner_of_runtime_layer3_ref(rp)
        if owner_rp and owner_rp in l3_skills:
            cur_list = list(l3_by_owner.get(owner_rp) or [])
            if rp not in cur_list:
                cur_list.append(rp)
            l3_by_owner[owner_rp] = cur_list
            l3_owner_states[owner_rp] = "specified"
        state["revoked_items"].discard(rp)

    # 5. Build effective step and validate through single contract owner
    effective_step: dict[str, Any] = {
        "profile": profile,
        "primary_skill": primary,
        "goal": state["goal"],
        "layer3_skills": None if layer3_unresolved else list(l3_skills),
        "professional_references": (
            None if primary_ref_state == "unresolved" else list(prof_refs)
        ),
    }
    if state.get("mode") is not None:
        effective_step["mode"] = state["mode"]
    if state.get("purpose") is not None:
        effective_step["purpose"] = state["purpose"]
    if state.get("asset_paths"):
        effective_step["asset_paths"] = list(state["asset_paths"])
    if state.get("brief") is not None:
        effective_step["brief"] = state["brief"]
    if state.get("constraints") is not None:
        effective_step["constraints"] = list(state["constraints"])
    if state.get("has_validation"):
        effective_step["validation"] = state["validation"]
    if state.get("has_write_scope"):
        effective_step["write_scope"] = state["write_scope"]
    if state.get("has_host_write_scope"):
        effective_step["host_write_scope"] = state["host_write_scope"]
    if state.get("has_write_targets"):
        effective_step["write_targets"] = state["write_targets"]

    raw_l3_refs_in_notify = (
        "layer3_references" in notify_step and notify_step["layer3_references"] is not None
    )
    raw_l3_map_in_notify = (
        "layer3_references_by_owner" in notify_step
        and notify_step["layer3_references_by_owner"] is not None
    )
    if both_l3_fields:
        effective_step["layer3_references"] = notify_step["layer3_references"]
        effective_step["layer3_references_by_owner"] = notify_step["layer3_references_by_owner"]
    elif not layer3_unresolved:
        all_map_owners = list(dict.fromkeys([*l3_skills, *l3_by_owner.keys()]))
        if all_map_owners:
            effective_step["layer3_references_by_owner"] = {
                o: (None if l3_by_owner.get(o) is None else list(l3_by_owner[o]))
                for o in all_map_owners
            }
            covered_in_map = {
                r
                for vals in effective_step["layer3_references_by_owner"].values()
                for r in (vals or [])
            }
            if any(rp not in covered_in_map for rp in l3_refs):
                effective_step["layer3_references"] = list(l3_refs)
        elif l3_refs:
            effective_step["layer3_references"] = list(l3_refs)
        else:
            effective_step["layer3_references"] = []
    else:
        if raw_l3_map_in_notify:
            effective_step["layer3_references_by_owner"] = notify_step["layer3_references_by_owner"]
        if raw_l3_refs_in_notify:
            effective_step["layer3_references"] = notify_step["layer3_references"]
        elif l3_refs:
            effective_step["layer3_references"] = list(l3_refs)

    resolved_eff, _rendered_eff = resolve_fixture_capsule_contract(
        effective_step, professional_root=host_root
    )
    if both_l3_fields:
        old_l3_set = set(prev_l3_refs)
        new_l3_list = list(resolved_eff["layer3_references"] or [])
        new_l3_set = set(new_l3_list)
        for rp in prev_l3_refs:
            if rp not in new_l3_set and rp not in removed_refs:
                removed_refs.append(rp)
        for rp in new_l3_list:
            if rp not in old_l3_set and rp not in added_refs:
                added_refs.append(rp)
            state["revoked_items"].discard(rp)

    # 6. Validate supplied_bodies on notify_step against post-notify resolved state
    approved_after = [
        *(resolved_eff["professional_references"] or []),
        *(resolved_eff["layer3_references"] or []),
    ]
    authority = professional_routing_authority()
    supplied_res = validate_supplied_bodies(
        notify_step,
        primary_skill=primary,
        profile=profile,
        professional_root=host_root,
        selected_layer3=resolved_eff["selected_layer3"],
        layer3_unresolved=resolved_eff["layer3_unresolved"],
        authorized_layer3=authority["layer3_candidates_by_primary"][primary],
        approved_references=approved_after,
        revoked_items=state["revoked_items"],
        root=root,
    )
    if supplied_res["errors"]:
        first_err = supplied_res["errors"][0]
        raise FixtureCapsuleError(
            f"invalid notify supplied_bodies ({first_err['code']}): {first_err['detail']}"
        )

    next_state = initial_handoff_state(
        effective_step, resolved_eff, professional_root=host_root
    )
    next_state["revoked_items"] = set(state["revoked_items"])
    next_state["revoked_write_scope"] = list(state["revoked_write_scope"])
    next_state["cancelled"] = bool(state["cancelled"])

    reopened_owners = [
        owner
        for owner in resolved_eff["unresolved_reference_owners"]
        if owner not in prev_unresolved_owners
    ]
    newly_unresolved_l3 = bool(resolved_eff["layer3_unresolved"] and not prev_l3_unresolved)

    return {
        "state": next_state,
        "resolved": resolved_eff,
        "effective_step": effective_step,
        "rendered_notify": render_notify_handoff_text(notify_step),
        "added_layer3": added_l3,
        "removed_layer3": removed_l3,
        "revoked_layer3": revoked_l3,
        "added_references": added_refs,
        "removed_references": removed_refs,
        "revoked_references": revoked_refs,
        "reopened_owners": reopened_owners,
        "newly_unresolved_layer3": newly_unresolved_l3,
        "supplied_bodies": supplied_res["valid"],
        "cancelled": bool(next_state["cancelled"]),
        "mode_changed": mode_changed,
        "previous_mode": prev_mode,
        "previous_layer3": prev_l3,
        "previous_professional_references": prev_prof_refs,
        "previous_layer3_references": prev_l3_refs,
    }
