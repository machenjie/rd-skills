#!/usr/bin/env python3
"""Exact token and admissible JIT-context measurement of built instructions."""
from __future__ import annotations
import argparse
import copy
import hashlib
import importlib.util
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unicodedata
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from functools import lru_cache
from itertools import combinations, islice
from pathlib import Path, PurePosixPath
from typing import Any
from validation_utils import (
    EXPECTED_CONTROL_SKILL_COUNT,
    EXPECTED_PROFESSIONAL_SKILL_COUNT,
    BEHAVIOR_EVAL_MODEL,
    COMPILED_LAYER3_FORMAT,
    CONTEXT_BUDGET_MODEL,
    CORE_CONTRACTS,
    ValidationProblem,
    _o200k_base_encoding,
    authoritative_build_input_snapshot,
    behavior_eval_authority,
    count_o200k_base_tokens,
    derived_context_budget_limits,
    layer3_selector_authority,
    layer3_selector_control_projections,
    layer3_selector_expand_runtime_projection,
    layer3_selector_resolve_control_projection,
    layer3_selector_runtime_projection,
    layer3_selector_runtime_selection_receipt,
    layer3_selector_runtime_selection_receipt_errors,
    layer3_selector_validate_exact_selection,
    load_yaml_file,
    parse_frontmatter,
    reference_context_admissibility_authority,
    reference_context_admissibility_decisions,
    reference_context_staged_plan,
    reference_paths,
    report_output_paths,
    runtime_asset_build_identity,
    runtime_reference_record_target,
    runtime_reference_partition_errors,
)
from fixture_capsule_contract import (
    FIXTURE_HOST_SKILLS_ROOT,
    FixtureCapsuleError,
    classify_recipient_read_path,
    resolve_fixture_capsule_contract,
    resolve_step_professional_root,
    runtime_layer3_reference_path,
    validate_and_render_fixture_capsule,
)
ROOT = Path(__file__).resolve().parents[1]


FIXTURES = ROOT / "evals" / "agent-light-trajectories" / "cases.yaml"


DIST_SKILLS = ROOT / "dist" / "universal" / "skills"


CONTROL_PROMPT = ROOT / "src" / "control-prompts" / "main-control-agent.md"


REPORT_JSON = ROOT / "reports" / "rendered-context-budget.json"


REPORT_MD = ROOT / "reports" / "rendered-context-budget.md"


LIGHTWEIGHT_REPORT = ROOT / "reports" / "hookless-control-plane-eval.json"


IMPLEMENTATION_HANDOFF_TEMPLATE = (
    ROOT
    / "src"
    / "control-skills"
    / "engineering-control-plane"
    / "references"
    / "implementation-handoff-template.md"
)


REVIEW_HANDOFF_TEMPLATE = IMPLEMENTATION_HANDOFF_TEMPLATE.with_name(
    "review-handoff-template.md"
)


PROFESSIONAL_REGISTRY = ROOT / "src" / "registry" / "professional-skills.yaml"


FOUNDATION_REGISTRY = ROOT / "src" / "registry" / "foundation-skills.yaml"


DOMAIN_REGISTRY = ROOT / "src" / "registry" / "domain-skills.yaml"


RUNTIME_NAME = "recommended"


def _host_prompt_roots(root: Path) -> dict[str, Path]:
    return {
        host: root / "dist" / host / "project" / config / "skills"
        / RUNTIME_NAME
        for host, config in (
            ("codex", ".agents"),
            ("claude", ".claude"),
            ("copilot", ".github"),
            ("antigravity", ".agents"),
        )
    }


HOST_PROMPT_ROOTS = _host_prompt_roots(ROOT)


@contextmanager
def _subject_configuration(
    root: Path,
    fixtures: Path,
    lightweight_report: Path,
):
    global ROOT, FIXTURES, DIST_SKILLS, CONTROL_PROMPT, LIGHTWEIGHT_REPORT
    global IMPLEMENTATION_HANDOFF_TEMPLATE, REVIEW_HANDOFF_TEMPLATE
    global PROFESSIONAL_REGISTRY, FOUNDATION_REGISTRY, DOMAIN_REGISTRY
    global HOST_PROMPT_ROOTS
    names = (
        "ROOT",
        "FIXTURES",
        "DIST_SKILLS",
        "CONTROL_PROMPT",
        "LIGHTWEIGHT_REPORT",
        "IMPLEMENTATION_HANDOFF_TEMPLATE",
        "REVIEW_HANDOFF_TEMPLATE",
        "PROFESSIONAL_REGISTRY",
        "FOUNDATION_REGISTRY",
        "DOMAIN_REGISTRY",
        "HOST_PROMPT_ROOTS",
    )
    saved = {name: globals()[name] for name in names}
    ROOT = root.resolve()
    FIXTURES = fixtures.resolve()
    DIST_SKILLS = ROOT / "dist/universal/skills"
    CONTROL_PROMPT = ROOT / "src/control-prompts/main-control-agent.md"
    LIGHTWEIGHT_REPORT = lightweight_report.resolve()
    IMPLEMENTATION_HANDOFF_TEMPLATE = ROOT / (
        "src/control-skills/engineering-control-plane/references/"
        "implementation-handoff-template.md"
    )
    REVIEW_HANDOFF_TEMPLATE = IMPLEMENTATION_HANDOFF_TEMPLATE.with_name(
        "review-handoff-template.md"
    )
    PROFESSIONAL_REGISTRY = ROOT / "src/registry/professional-skills.yaml"
    FOUNDATION_REGISTRY = ROOT / "src/registry/foundation-skills.yaml"
    DOMAIN_REGISTRY = ROOT / "src/registry/domain-skills.yaml"
    HOST_PROMPT_ROOTS = _host_prompt_roots(ROOT)
    try:
        yield
    finally:
        globals().update(saved)


CONTEXT_BUDGET_LIMITS = derived_context_budget_limits(CONTEXT_BUDGET_MODEL)


DISPATCH_COMPOSITION_CLASSES = tuple(
    CONTEXT_BUDGET_MODEL["context_taxonomy"]["dispatch_composition"]["classes"]
)


ADMISSIBLE_BUDGET_CLASSES = tuple(
    budget_class
    for budget_class in DISPATCH_COMPOSITION_CLASSES
    if budget_class != "utility"
)


ADMISSIBLE_COMPOSITION_CONTRACT = (
    "changeforge.admissible-context-composition-eval/v1"
)


CONTEXT_COMPONENT_SEPARATOR_TOKENS = count_o200k_base_tokens("\n\n")


DUPLICATE_TOKEN_RATIO_MAX = CONTEXT_BUDGET_MODEL[
    "duplicate_rule_token_ratio_max"
]


MIN_DUPLICATE_BLOCK_CHARS = 50


MIN_DUPLICATE_BLOCK_TOKENS = 12


def _registry_mode_references() -> dict[str, str]:
    registry = load_yaml_file(ROOT / "src" / "registry" / "professional-skills.yaml")
    modes: dict[str, str] = {}
    for skill in registry.get("professional_skills", []):
        if skill.get("name") != "engineering-change-analysis":
            continue
        for entry in skill.get("reference_index", []):
            if entry.get("type") == "mode-contract" and isinstance(entry.get("path"), str):
                modes[Path(entry["path"]).stem] = entry["path"]
    return modes


MODE_REFERENCES = _registry_mode_references()


LIMITATIONS = (
    "Assignment paths use the fixed simulated Host installation /rd-skills-fixture/skills; each Professional-relative asset is read and validated from the actual subject dist/universal/skills/recommended tree. Counts do not measure a real Host's path lengths or dispatch bytes.",
    "Counts cover deterministic rendered rd-skills instructions and canonical Capsules rendered from versioned checked-in fixture data, not a host-observed model request.",
    "Counts exclude host system prompts, tool schemas, user conversation history, repository reads, diffs, command output, and other dynamic evidence.",
    "Host loaders may transform prompt or Skill files and may expose discovery metadata differently; this report does not prove real-host accuracy.",
    "Token counts do not prove wall-clock performance, production accuracy, prompt execution, or the installed user experience.",
    "Duplicate-token measurement detects exact normalized Markdown rule blocks, not semantic paraphrases.",
    "Reference body counts include only explicitly named fixture files. Unresolved selections count only current Primary/selected Layer 3 owner indexes and remain incomplete until body selection is supplied; catalogs and recursively linked files are never loaded.",
)


FIXTURE_SCHEMA_VERSION = 2


_LIST_ITEM_RE = re.compile(r"^\s*(?:[-+*]|\d+[.)])\s+(.*)$")


_HEADING_RE = re.compile(r"^\s{0,3}#{1,6}(?:\s+|$)")


_TABLE_SEPARATOR_RE = re.compile(r"^\s*\|?(?:\s*:?-+:?\s*\|)+\s*:?-+:?\s*\|?\s*$")


_HTML_COMMENT_RE = re.compile(r"^\s*<!--.*?-->\s*$")


_MARKDOWN_LINK_RE = re.compile(r"\[([^]]+)\]\([^)]+\)")


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _relative(path: Path) -> str:
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def _component(kind: str, path: str, text: str) -> dict[str, Any]:
    return {
        "kind": kind,
        "path": path,
        "sha256": _sha256_text(text),
        "tokens": count_o200k_base_tokens(text),
        "_text": text,
    }


def _file_component(kind: str, path: Path) -> dict[str, Any]:
    return _component(kind, _relative(path), path.read_text(encoding="utf-8"))


def _strip_frontmatter(text: str) -> str:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return text
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            return "\n".join(lines[index + 1 :])
    return text


def _normalize_rule_block(block: str) -> str:
    value = unicodedata.normalize("NFKC", block)
    value = _MARKDOWN_LINK_RE.sub(r"\1", value)
    value = re.sub(r"[`*_~>]", "", value)
    value = " ".join(value.casefold().split())
    return value.strip()


def _markdown_rule_blocks(text: str) -> list[str]:
    """Return non-overlapping normalized prose/list blocks for exact copy checks."""

    blocks: list[str] = []
    current: list[str] = []
    in_fence = False

    def flush() -> None:
        if not current:
            return
        normalized = _normalize_rule_block(" ".join(current))
        current.clear()
        if len(normalized) < MIN_DUPLICATE_BLOCK_CHARS:
            return
        if count_o200k_base_tokens(normalized) < MIN_DUPLICATE_BLOCK_TOKENS:
            return
        blocks.append(normalized)

    for raw_line in _strip_frontmatter(text).splitlines():
        stripped = raw_line.strip()
        if stripped.startswith(("```", "~~~")):
            flush()
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if not stripped:
            flush()
            continue
        if (
            _HEADING_RE.match(raw_line)
            or _HTML_COMMENT_RE.match(raw_line)
            or _TABLE_SEPARATOR_RE.match(raw_line)
            or (stripped.startswith("|") and stripped.endswith("|"))
        ):
            flush()
            continue
        list_match = _LIST_ITEM_RE.match(raw_line)
        if list_match:
            flush()
            current.append(list_match.group(1))
            continue
        current.append(stripped)
    flush()
    return blocks


def _duplicate_block_metrics(components: list[dict[str, Any]]) -> dict[str, Any]:
    occurrences: dict[str, list[str]] = defaultdict(list)
    for component in components:
        component_id = f"{component['kind']}:{component['path']}"
        for block in _markdown_rule_blocks(component["_text"]):
            occurrences[block].append(component_id)

    duplicate_tokens = 0
    duplicate_blocks: list[dict[str, Any]] = []
    for block, source_occurrences in occurrences.items():
        if len(source_occurrences) < 2:
            continue
        block_tokens = count_o200k_base_tokens(block)
        repeated_tokens = block_tokens * (len(source_occurrences) - 1)
        source_counts: dict[str, int] = defaultdict(int)
        for source in source_occurrences:
            source_counts[source] += 1
        duplicate_tokens += repeated_tokens
        duplicate_blocks.append(
            {
                "sha256": _sha256_text(block),
                "tokens_per_extra_copy": block_tokens,
                "occurrence_count": len(source_occurrences),
                "extra_copy_count": len(source_occurrences) - 1,
                "duplicate_tokens": repeated_tokens,
                "sources": [
                    {"component": source, "occurrences": count}
                    for source, count in sorted(source_counts.items())
                ],
                "preview": block[:160],
            }
        )
    duplicate_blocks.sort(
        key=lambda item: (-item["duplicate_tokens"], item["sha256"])
    )
    return {
        "duplicate_rule_tokens": duplicate_tokens,
        "duplicate_blocks": duplicate_blocks,
    }


def _canonical_json_text(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _measure_context(
    components: list[dict[str, Any]],
    *,
    budget_class: str,
) -> dict[str, Any]:
    limit = CONTEXT_BUDGET_LIMITS[budget_class]
    combined = "\n\n".join(component["_text"].rstrip() for component in components)
    total_tokens = count_o200k_base_tokens(combined)
    duplicates = _duplicate_block_metrics(components)
    duplicate_tokens = duplicates["duplicate_rule_tokens"]
    ratio = duplicate_tokens / total_tokens if total_tokens else 0.0
    public_components = [
        {key: value for key, value in component.items() if key != "_text"}
        for component in components
    ]
    within_soft_target = total_tokens <= limit["soft_target"]
    within_hard_ceiling = total_tokens <= limit["hard_ceiling"]
    return {
        "budget_class": budget_class,
        "soft_target": limit["soft_target"],
        "hard_ceiling": limit["hard_ceiling"],
        "calibration_status": limit["calibration_status"],
        "total_tokens": total_tokens,
        "sum_component_tokens": sum(item["tokens"] for item in public_components),
        "duplicate_rule_tokens": duplicate_tokens,
        "duplicate_rule_token_ratio": round(ratio, 6),
        "within_soft_target": within_soft_target,
        "within_hard_ceiling": within_hard_ceiling,
        "soft_margin_tokens": limit["soft_target"] - total_tokens,
        "hard_margin_tokens": limit["hard_ceiling"] - total_tokens,
        "budget_signal": (
            "hard-ceiling-exceeded"
            if not within_hard_ceiling
            else "growth-advisory"
            if not within_soft_target
            else None
        ),
        "within_duplicate_budget": ratio <= DUPLICATE_TOKEN_RATIO_MAX,
        "components": public_components,
        "duplicate_blocks": duplicates["duplicate_blocks"],
    }


def evaluate_route_obligation_context(
    components: list[dict[str, Any]],
    *,
    required_route_obligations: dict[str, Any],
    budget_class: str,
) -> dict[str, Any]:
    """Evaluate token pressure while preserving one closed route obligation input."""

    required_fields = {
        "primary_professional_skill",
        "implementation_layer3",
        "domain",
        "required_review_skills",
    }
    if (
        not isinstance(required_route_obligations, dict)
        or set(required_route_obligations) != required_fields
        or not isinstance(
            required_route_obligations["primary_professional_skill"], str
        )
        or not required_route_obligations["primary_professional_skill"]
        or any(
            not isinstance(required_route_obligations[field], list)
            or any(
                not isinstance(item, str) or not item
                for item in required_route_obligations[field]
            )
            for field in (
                "implementation_layer3",
                "domain",
                "required_review_skills",
            )
        )
    ):
        raise ValueError("route obligations must use the exact closed contract")
    obligation_components = [
        component
        for component in components
        if isinstance(component, dict)
        and component.get("kind") == "route-obligations"
    ]
    observed: object = None
    if len(obligation_components) == 1:
        try:
            observed = json.loads(obligation_components[0]["_text"])
        except (KeyError, TypeError, json.JSONDecodeError):
            observed = None
    preserved = observed == required_route_obligations
    if not preserved:
        return {
            "failure_id": "context-route-obligation-mismatch",
            "outcome": "fail-closed",
            "continue_allowed": False,
            "route_obligations_preserved": False,
            "required_route_obligations": required_route_obligations,
            "observed_route_obligations": observed,
        }
    measurement = _measure_context(
        components,
        budget_class=budget_class,
    )
    overflow = measurement["within_hard_ceiling"] is False
    return {
        **measurement,
        "failure_id": (
            "context-token-budget-overflow" if overflow else None
        ),
        "outcome": "fail-closed" if overflow else "continue",
        "continue_allowed": not overflow,
        "route_obligations_preserved": True,
        "required_route_obligations": required_route_obligations,
        "observed_route_obligations": observed,
    }


def _profile_path(host: str, skill: str, role: str) -> Path:
    return HOST_PROMPT_ROOTS[host] / skill / "references" / f"{role}.md"


def _load_runtime_manifest(errors: list[str]) -> dict[str, Any] | None:
    path = DIST_SKILLS / RUNTIME_NAME / ".changeforge-build-manifest.json"
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(
            f"{_relative(path)} is unavailable or malformed; run the Runtime build first: {exc}"
        )
        return None
    if not isinstance(value, dict) or value.get("profile") != RUNTIME_NAME:
        errors.append(f"{_relative(path)} does not describe Runtime {RUNTIME_NAME!r}")
        return None
    if value.get("compiled_layer3_format") != COMPILED_LAYER3_FORMAT:
        errors.append(
            f"{_relative(path)} compiled_layer3_format must equal "
            f"{COMPILED_LAYER3_FORMAT!r}"
        )
        return None
    top_level = value.get("top_level_skills")
    control = value.get("control_skills")
    professional = value.get("professional_skills")
    foundation = value.get("foundation_skills")
    domain = value.get("domain_skills")
    if not all(
        isinstance(items, list)
        and all(isinstance(item, str) and item for item in items)
        for items in (top_level, control, professional, foundation, domain)
    ):
        errors.append(f"{_relative(path)} has malformed Runtime inventory lists")
        return None
    expected_top_level = [*control, *professional]
    if (
        len(top_level) != EXPECTED_CONTROL_SKILL_COUNT + EXPECTED_PROFESSIONAL_SKILL_COUNT
        or len(top_level) != len(set(top_level))
        or set(top_level) != set(expected_top_level)
        or set(top_level) & (set(foundation) | set(domain))
    ):
        errors.append(
            f"{_relative(path)} Runtime discovery must contain exactly one Control "
            f"and {EXPECTED_PROFESSIONAL_SKILL_COUNT} Professional Skills with no Foundation or Domain top-level Skill"
        )
        return None
    return value


def _validate_profile_digest(
    host: str,
    role: str,
    profile_path: Path,
    errors: list[str],
) -> None:
    source = CONTROL_PROMPT.with_name(f"{role}.md")
    if profile_path.is_symlink() or source.read_bytes() != profile_path.read_bytes():
        errors.append(f"{_relative(profile_path)} differs from the {host} role prompt source")


def _layer3_path(
    runtime_name: str,
    primary: str,
    name: str,
    manifest: dict[str, Any],
) -> Path:
    compiled = manifest.get("compiled_layer3_references", {}).get(primary, [])
    is_compiled = name in compiled
    is_top_level = name in manifest.get("top_level_skills", [])
    if is_compiled == is_top_level:
        raise ValueError(
            f"{runtime_name}:{primary} must resolve routed Layer 3 Skill {name!r} "
            "through exactly one compiled or top-level delivery path"
        )
    if is_compiled:
        return DIST_SKILLS / runtime_name / primary / "references" / "layer3" / f"{name}.md"
    return DIST_SKILLS / runtime_name / name / "SKILL.md"


def _runtime_reference_partition(
    professional_root: Path,
    primary: str,
    owner: str,
) -> dict[str, Any]:
    partition_path = (
        professional_root
        / "references/runtime/reference-records"
        / f"{owner}.json"
    )
    if partition_path.is_symlink() or not partition_path.is_file():
        raise ValueError(
            f"{primary}: Runtime Reference partition for {owner!r} is missing or symlinked"
        )
    try:
        partition = json.loads(partition_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(
            f"{primary}: Runtime Reference partition for {owner!r} is unreadable"
        ) from exc
    if runtime_reference_partition_errors(
        partition, expected_professional_skill=primary,
        expected_owner_skill=owner, context=f"{primary}:{owner}"):
        raise ValueError(
            f"{primary}: Runtime Reference partition for {owner!r} is malformed"
        )
    return partition


def _runtime_reference_record(
    professional_root: Path,
    primary: str,
    record_path: str,
) -> dict[str, Any]:
    """Select only the exact record named by the Runtime ``path`` field."""

    parsed = PurePosixPath(record_path)
    if parsed.parts[:2] == ("references", "layer3"):
        runtime_layer3_reference_path(record_path)
        owner = parsed.parts[2]
    elif (
        not parsed.is_absolute()
        and len(parsed.parts) == 2
        and parsed.parts[0] == "references"
        and re.fullmatch(r"[a-z0-9][a-z0-9.-]*\.md", parsed.parts[1])
    ):
        owner = primary
    else:
        raise ValueError(
            f"{primary}: Runtime Reference path is not one exact generated record path"
        )
    partition = _runtime_reference_partition(professional_root, primary, owner)
    matches = [
        record
        for record in partition["reference_records"]
        if isinstance(record, dict) and record.get("path") == record_path
    ]
    if len(matches) != 1:
        raise ValueError(
            f"{primary}: Runtime Reference path {record_path!r} does not name one record"
        )
    return matches[0]


def _runtime_reference_record_and_target(
    professional_root: Path,
    primary: str,
    record_path: str,
) -> tuple[dict[str, Any], Path]:
    """Resolve only an exact generated record ``path`` under one root."""

    record = _runtime_reference_record(
        professional_root,
        primary,
        record_path,
    )
    try:
        target = runtime_reference_record_target(
            professional_root,
            record,
            expected_professional_skill=primary,
            context=f"{primary}: Runtime Reference {record_path}",
        )
    except ValidationProblem as exc:
        raise ValueError(str(exc)) from exc
    return record, target


def _runtime_reference_target_for_authoring_entry(
    runtime_name: str,
    primary: str,
    owner: str,
    entry: dict[str, Any],
) -> tuple[str, Path]:
    """Compare source authority to Build output without projecting its path."""

    professional_root = DIST_SKILLS / runtime_name / primary
    partition = _runtime_reference_partition(professional_root, primary, owner)
    semantic_fields = (
        "type",
        "load_when",
        "do_not_load_when",
        "required_by",
        "required_output",
    )
    matches = [
        record
        for record in partition["reference_records"]
        if isinstance(record, dict)
        and all(record.get(field) == entry.get(field) for field in semantic_fields)
    ]
    if len(matches) != 1:
        raise ValueError(
            f"{primary}:{owner}: source Reference does not bind one Runtime record"
        )
    record = matches[0]
    try:
        target = runtime_reference_record_target(
            professional_root,
            record,
            expected_professional_skill=primary,
            context=f"{primary}:{owner}: Runtime Reference",
        )
    except ValidationProblem as exc:
        raise ValueError(str(exc)) from exc
    return str(record["path"]), target


def _uses_symlink(path: Path, boundary: Path) -> bool:
    current = path
    while current != boundary and boundary in current.parents:
        if current.is_symlink():
            return True
        current = current.parent
    return current.is_symlink()


def _layer3_reference_registry_errors(
    case_id: str,
    index: int,
    step: dict[str, Any],
) -> list[str]:
    if "utility_capsule" in step:
        return []
    raw = step.get("layer3_references")
    by_owner = step.get("layer3_references_by_owner")
    if raw is None and by_owner is None:
        return []
    errors: list[str] = []
    if raw is not None and not isinstance(raw, list):
        return [f"{case_id}: dispatch step {index} layer3_references must be a list"]
    if by_owner is not None and not isinstance(by_owner, dict):
        return [
            f"{case_id}: dispatch step {index} layer3_references_by_owner must be a mapping"
        ]
    selected = step.get("layer3_skills")
    if not isinstance(selected, list):
        return [f"{case_id}: dispatch step {index} layer3_skills must be a list"]
    all_raw_paths: list[object] = list(raw or [])
    if isinstance(by_owner, dict):
        for owner_key, owner_paths in by_owner.items():
            if owner_key not in selected:
                errors.append(
                    f"{case_id}: dispatch step {index} Layer 3 Reference owner "
                    f"{owner_key!r} is not selected"
                )
            if isinstance(owner_paths, list):
                all_raw_paths.extend(owner_paths)
    seen_paths: set[str] = set()
    for raw_path in all_raw_paths:
        try:
            record_path = runtime_layer3_reference_path(raw_path)
        except FixtureCapsuleError as exc:
            errors.append(f"{case_id}: dispatch step {index}: {exc}")
            continue
        if record_path in seen_paths:
            continue
        seen_paths.add(record_path)
        owner = PurePosixPath(record_path).parts[2]
        if owner not in selected:
            errors.append(
                f"{case_id}: dispatch step {index} Layer 3 Reference "
                f"{record_path!r} owner is not selected"
            )
    return errors


TRAJECTORY_RECEIVED_CONTEXT_CONTRACT = (
    "changeforge.trajectory-received-context-o200k-estimate/v1"
)
TRAJECTORY_COST_LIMITATIONS = (
    "Trajectory received-context counts are deterministic o200k_base estimates over built Skill artifacts and canonical handoff text, not live Host billed usage.",
    "Revocation stops future use without refunding historical tokens already received by a worker.",
    "Same-worker supplemental reads are counted incrementally on the existing worker without re-dispatching just for counting and without truncating required materials.",
)


def _received_context_bucket(kind: str) -> str:
    if kind in {"worker_prompt", "primary_skill", "control_prompt", "control_skill"}:
        return "entry"
    if kind == "layer3_selector":
        return "selector"
    if kind == "reference_index":
        return "index"
    if kind in {"layer3", "targeted_reference", "mode_reference", "layer3_reference"}:
        return "body"
    if kind in {"dispatch_capsule", "dispatch_assignment", "notify_handoff"}:
        return "handoff"
    raise ValueError(f"unsupported received-context component kind {kind!r}")


def _render_notify_handoff_text(step: dict[str, Any]) -> str:
    """Render deterministic canonical text for a same-worker notify update."""

    parts: list[str] = []
    if step.get("request"):
        parts.append(f"Update: {step['request']}")
    if "mode" in step:
        mode_val = step["mode"]
        parts.append(f"Mode: {mode_val if mode_val is not None else 'unresolved'}")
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


def _trajectory_project_paths(case: dict[str, Any], dispatch_step: dict[str, Any]) -> set[str]:
    paths: set[str] = set()
    repo = case.get("repository")
    if isinstance(repo, dict):
        paths.update(k for k in repo if isinstance(k, str))
    for field in ("needed_sources", "project_files", "write_scope"):
        raw = case.get(field)
        if isinstance(raw, list):
            paths.update(p for p in raw if isinstance(p, str))
    for item in case.get("deliverables") or []:
        if isinstance(item, dict):
            t = item.get("target")
            if isinstance(t, str):
                paths.add(t)
            for p in item.get("targets") or []:
                if isinstance(p, str):
                    paths.add(p)
    deps = case.get("dependencies")
    if isinstance(deps, dict):
        for consumer, dep_list in deps.items():
            if isinstance(consumer, str):
                paths.add(consumer)
            if isinstance(dep_list, list):
                paths.update(p for p in dep_list if isinstance(p, str))
    for field in ("write_scope", "needed_sources"):
        raw = dispatch_step.get(field)
        if isinstance(raw, list):
            paths.update(p for p in raw if isinstance(p, str))
    return paths


def measure_trajectory_received_context(
    case: dict[str, Any],
    *,
    host: str = "codex",
    runtime_name: str = RUNTIME_NAME,
    runtime_manifest: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Estimate cumulative o200k_base received context across dispatch, notify, read, and revoke.

    Does not re-dispatch for counting, never truncates required materials, and
    never refunds historical received tokens upon revocation.
    """

    if host not in HOST_PROMPT_ROOTS:
        raise ValueError(f"unsupported host {host!r}")
    errors: list[str] = []
    manifest = (
        _load_runtime_manifest(errors)
        if runtime_manifest is None
        else runtime_manifest
    )
    if manifest is None or errors:
        raise ValueError("; ".join(errors) or "Runtime manifest unavailable")
    case_id = str(case.get("id") or "anonymous")
    steps = case.get("steps")
    if not isinstance(steps, list):
        raise ValueError(f"{case_id}: steps must be a list")

    workers: dict[str, dict[str, Any]] = {}
    worker_order: list[str] = []
    dispatch_count = 0
    same_worker_notify_count = 0
    supplemental_body_read_count = 0
    dispatch_only_tokens = 0

    for index, step in enumerate(steps):
        if not isinstance(step, dict):
            continue
        action = step.get("action")
        agent_id = str(step.get("agent_id") or f"worker-{index}")
        if action == "dispatch":
            dispatch_count += 1
            role = str(step.get("profile"))
            primary = str(step.get("primary_skill") or "")
            host_prof_root = resolve_step_professional_root(
                primary, professional_root=step.get("professional_root")
            )
            resolved, capsule = resolve_fixture_capsule_contract(
                step, professional_root=host_prof_root
            )
            prof_root = DIST_SKILLS / runtime_name / primary
            profile_path = _profile_path(host, primary, role)
            components: list[dict[str, Any]] = [
                _file_component("worker_prompt", profile_path),
                _file_component("primary_skill", prof_root / "SKILL.md"),
            ]
            preloaded_canonical_paths: set[str] = {
                "SKILL.md",
                f"references/{role}.md",
            }
            if resolved["layer3_unresolved"]:
                components.append(
                    _file_component(
                        "layer3_selector",
                        prof_root / "references/runtime/selector.json",
                    )
                )
                preloaded_canonical_paths.add("references/runtime/selector.json")
            for owner in resolved["unresolved_reference_owners"]:
                components.append(
                    _file_component(
                        "reference_index",
                        prof_root
                        / "references/runtime/reference-records"
                        / f"{owner}.json",
                    )
                )
                preloaded_canonical_paths.add(
                    f"references/runtime/reference-records/{owner}.json"
                )
            for ref in resolved["professional_references"] or []:
                ref_kind = (
                    "mode_reference"
                    if primary == "engineering-change-analysis"
                    and ref == MODE_REFERENCES.get(resolved["mode"])
                    else "targeted_reference"
                )
                _, ref_target = _runtime_reference_record_and_target(
                    prof_root, primary, ref
                )
                components.append(_file_component(ref_kind, ref_target))
                preloaded_canonical_paths.add(ref)
            for layer3_name in resolved["selected_layer3"]:
                l3_path = _layer3_path(runtime_name, primary, layer3_name, manifest)
                components.append(_file_component("layer3", l3_path))
                preloaded_canonical_paths.add(f"references/layer3/{layer3_name}.md")
            for l3_ref in resolved["layer3_references"] or []:
                _, l3_target = _runtime_reference_record_and_target(
                    prof_root, primary, l3_ref
                )
                components.append(_file_component("layer3_reference", l3_target))
                preloaded_canonical_paths.add(l3_ref)
            components.append(
                _component(
                    "dispatch_capsule",
                    f"fixture:{case_id}:step:{index}:canonical-capsule",
                    capsule,
                )
            )
            dispatch_measurement = _measure_context(
                components,
                budget_class=_budget_class(step, str(case.get("kind") or ""), steps),
            )
            dispatch_only_tokens += dispatch_measurement["total_tokens"]
            buckets = {
                "entry": 0,
                "selector": 0,
                "index": 0,
                "body": 0,
                "handoff": 0,
            }
            for comp in components:
                buckets[_received_context_bucket(comp["kind"])] += comp["tokens"]
            received_paths = {
                comp["path"]
                for comp in components
                if comp["kind"] != "dispatch_capsule"
            }
            worker_key = (
                agent_id
                if agent_id not in workers
                else f"{agent_id}@step-{index}"
            )
            worker_order.append(worker_key)
            workers[agent_id] = {
                "worker_key": worker_key,
                "agent_id": agent_id,
                "dispatch_step": index,
                "profile": role,
                "primary_skill": primary,
                "mode": resolved["mode"],
                "prof_root": prof_root,
                "host_prof_root": host_prof_root,
                "project_paths": _trajectory_project_paths(case, step),
                "active_layer3_skills": set(resolved["selected_layer3"]),
                "components": components,
                "received_paths": received_paths,
                "unfulfilled_initial_refs": preloaded_canonical_paths,
                "revoked_historical_unrefunded": [],
                "revoked_unread_paths": [],
                "buckets": buckets,
                "duplicate_asset_tokens": 0,
                "dispatch_tokens": dispatch_measurement["total_tokens"],
                "supplemental_body_tokens": 0,
                "supplemental_handoff_tokens": 0,
                "notify_count": 0,
            }
            workers[worker_key] = workers[agent_id]
        elif action == "notify" and agent_id in workers:
            worker = workers[agent_id]
            same_worker_notify_count += 1
            worker["notify_count"] += 1
            if "mode" in step:
                worker["mode"] = step["mode"]
            notify_text = _render_notify_handoff_text(step)
            if notify_text:
                notify_comp = _component(
                    "notify_handoff",
                    f"fixture:{case_id}:step:{index}:notify",
                    notify_text,
                )
                worker["components"].append(notify_comp)
                worker["buckets"]["handoff"] += notify_comp["tokens"]
                worker["supplemental_handoff_tokens"] += notify_comp["tokens"]

            def _deliver_notify_component(kind: str, target_path: Path, canonical_path: str) -> None:
                nonlocal supplemental_body_read_count
                comp = _file_component(kind, target_path)
                if comp["path"] in worker["received_paths"]:
                    worker["duplicate_asset_tokens"] += comp["tokens"]
                worker["components"].append(comp)
                worker["received_paths"].add(comp["path"])
                worker["unfulfilled_initial_refs"].add(canonical_path)
                bucket = _received_context_bucket(kind)
                worker["buckets"][bucket] += comp["tokens"]
                if bucket == "body":
                    worker["supplemental_body_tokens"] += comp["tokens"]
                    supplemental_body_read_count += 1

            # Full-replace layer3_skills loads newly added Layer 3 bodies without duplicating retained ones.
            if "layer3_skills" in step:
                raw_l3 = step["layer3_skills"]
                if raw_l3 is None:
                    worker["active_layer3_skills"].clear()
                    sel_path = worker["prof_root"] / "references/runtime/selector.json"
                    if sel_path.is_file() and _relative(sel_path) not in worker["received_paths"]:
                        _deliver_notify_component(
                            "layer3_selector", sel_path, "references/runtime/selector.json"
                        )
                elif isinstance(raw_l3, list):
                    prev_active = set(worker["active_layer3_skills"])
                    worker["active_layer3_skills"] = {str(item) for item in raw_l3}
                    for layer3_name in raw_l3:
                        l3_str = str(layer3_name)
                        if l3_str in prev_active:
                            continue
                        l3_path = _layer3_path(
                            runtime_name, worker["primary_skill"], l3_str, manifest
                        )
                        _deliver_notify_component(
                            "layer3", l3_path, f"references/layer3/{l3_str}.md"
                        )
            for layer3_name in step.get("add_layer3_skills", []) or []:
                l3_str = str(layer3_name)
                worker["active_layer3_skills"].add(l3_str)
                l3_path = _layer3_path(
                    runtime_name, worker["primary_skill"], l3_str, manifest
                )
                _deliver_notify_component(
                    "layer3", l3_path, f"references/layer3/{l3_str}.md"
                )
            # Full-replace professional_references / layer3_references / layer3_references_by_owner:
            # load newly delivered bodies not already received and mark them preloaded so a subsequent
            # read consumes them once without double-counting.
            if "professional_references" in step and isinstance(step["professional_references"], list):
                for ref in step["professional_references"]:
                    ref_str = str(ref)
                    try:
                        _, target = _runtime_reference_record_and_target(
                            worker["prof_root"], worker["primary_skill"], ref_str
                        )
                    except ValueError:
                        continue
                    if _relative(target) in worker["received_paths"]:
                        continue
                    ref_kind = (
                        "mode_reference"
                        if worker["primary_skill"] == "engineering-change-analysis"
                        and ref_str == MODE_REFERENCES.get(worker["mode"])
                        else "targeted_reference"
                    )
                    _deliver_notify_component(ref_kind, target, ref_str)
            full_replace_l3_refs: list[str] = []
            if "layer3_references" in step and isinstance(step["layer3_references"], list):
                full_replace_l3_refs.extend(str(r) for r in step["layer3_references"])
            if "layer3_references_by_owner" in step and isinstance(step["layer3_references_by_owner"], dict):
                for owner_vals in step["layer3_references_by_owner"].values():
                    if isinstance(owner_vals, list):
                        for r in owner_vals:
                            if str(r) not in full_replace_l3_refs:
                                full_replace_l3_refs.append(str(r))
            for ref_str in full_replace_l3_refs:
                try:
                    _, target = _runtime_reference_record_and_target(
                        worker["prof_root"], worker["primary_skill"], ref_str
                    )
                except ValueError:
                    continue
                if _relative(target) in worker["received_paths"]:
                    continue
                _deliver_notify_component("layer3_reference", target, ref_str)

            for layer3_name in step.get("revoke_layer3_skills", []) or []:
                l3_str = str(layer3_name)
                worker["active_layer3_skills"].discard(l3_str)
                l3_path = _layer3_path(
                    runtime_name, worker["primary_skill"], l3_str, manifest
                )
                rel = _relative(l3_path)
                if rel in worker["received_paths"]:
                    worker["revoked_historical_unrefunded"].append(
                        {
                            "path": rel,
                            "tokens": count_o200k_base_tokens(
                                l3_path.read_text(encoding="utf-8")
                            ),
                        }
                    )
                else:
                    worker["revoked_unread_paths"].append(rel)
            for ref_field in (
                "revoke_professional_references",
                "revoke_layer3_references",
            ):
                for ref_path in step.get(ref_field, []) or []:
                    _, target = _runtime_reference_record_and_target(
                        worker["prof_root"], worker["primary_skill"], str(ref_path)
                    )
                    rel = _relative(target)
                    if rel in worker["received_paths"]:
                        worker["revoked_historical_unrefunded"].append(
                            {
                                "path": rel,
                                "tokens": count_o200k_base_tokens(
                                    target.read_text(encoding="utf-8")
                                ),
                            }
                        )
                    else:
                        worker["revoked_unread_paths"].append(rel)
        elif action == "read" and agent_id in workers:
            rpath = step.get("path", "")
            worker = workers[agent_id]
            info = classify_recipient_read_path(
                rpath,
                primary_skill=worker["primary_skill"],
                profile=worker["profile"],
                professional_root=worker["host_prof_root"],
                source_kind=step.get("source_kind") or step.get("root") or step.get("scope"),
                from_package=bool(step.get("from_package") or step.get("from_package_path")),
                project_paths=worker["project_paths"],
            )
            rkind = info["kind"]
            canon_path = info.get("canonical_path")
            if rkind in {"project", "invalid_skill_path"} or not isinstance(canon_path, str):
                continue
            if canon_path in worker["unfulfilled_initial_refs"]:
                worker["unfulfilled_initial_refs"].discard(canon_path)
                continue
            if rkind == "entry_or_role":
                target = worker["prof_root"] / canon_path
                kind = "primary_skill" if canon_path == "SKILL.md" else "worker_prompt"
            elif rkind == "selector_or_index":
                target = worker["prof_root"] / canon_path
                kind = "layer3_selector" if info["subtype"] == "selector" else "reference_index"
            elif rkind == "layer3_body":
                l3_owner = str(info["owner"] or "")
                try:
                    target = _layer3_path(runtime_name, worker["primary_skill"], l3_owner, manifest)
                except ValueError:
                    continue
                kind = "layer3"
            elif rkind in {"primary_reference", "layer3_reference"}:
                try:
                    _, target = _runtime_reference_record_and_target(
                        worker["prof_root"], worker["primary_skill"], canon_path
                    )
                except ValueError:
                    continue
                if rkind == "layer3_reference":
                    kind = "layer3_reference"
                elif (
                    worker["primary_skill"] == "engineering-change-analysis"
                    and canon_path == MODE_REFERENCES.get(worker["mode"])
                ):
                    kind = "mode_reference"
                else:
                    kind = "targeted_reference"
            else:
                continue
            if not target.is_file():
                continue
            comp = _file_component(kind, target)
            if comp["path"] in worker["received_paths"]:
                worker["duplicate_asset_tokens"] += comp["tokens"]
            worker["components"].append(comp)
            worker["received_paths"].add(comp["path"])
            bucket = _received_context_bucket(kind)
            worker["buckets"][bucket] += comp["tokens"]
            if bucket == "body":
                worker["supplemental_body_tokens"] += comp["tokens"]
                supplemental_body_read_count += 1

    worker_summaries: list[dict[str, Any]] = []
    total_buckets = {
        "entry": 0,
        "selector": 0,
        "index": 0,
        "body": 0,
        "handoff": 0,
        "duplicates": 0,
    }
    total_duplicate_rule_tokens = 0
    total_duplicate_asset_tokens = 0
    grand_total_tokens = 0
    grand_sum_component_tokens = 0
    all_revoked_unrefunded: list[dict[str, Any]] = []

    for wkey in worker_order:
        w = workers[wkey]
        combined = "\n\n".join(c["_text"].rstrip() for c in w["components"])
        total_tok = count_o200k_base_tokens(combined)
        sum_comp_tok = sum(c["tokens"] for c in w["components"])
        seen_unique_paths: set[str] = set()
        unique_components: list[dict[str, Any]] = []
        for comp in w["components"]:
            if comp["path"] in seen_unique_paths:
                continue
            seen_unique_paths.add(comp["path"])
            unique_components.append(comp)
        dup_metrics = _duplicate_block_metrics(unique_components)
        dup_rule = dup_metrics["duplicate_rule_tokens"]
        dup_asset = w["duplicate_asset_tokens"]
        dup_total = dup_rule + dup_asset
        worker_buckets = {
            **w["buckets"],
            "duplicates": dup_total,
        }
        worker_summaries.append(
            {
                "worker_key": wkey,
                "agent_id": w["agent_id"],
                "dispatch_step": w["dispatch_step"],
                "profile": w["profile"],
                "primary_skill": w["primary_skill"],
                "total_tokens": total_tok,
                "sum_component_tokens": sum_comp_tok,
                "dispatch_tokens": w["dispatch_tokens"],
                "supplemental_body_tokens": w["supplemental_body_tokens"],
                "supplemental_handoff_tokens": w["supplemental_handoff_tokens"],
                "notify_count": w["notify_count"],
                "buckets": worker_buckets,
                "duplicate_rule_tokens": dup_rule,
                "duplicate_asset_tokens": dup_asset,
                "revoked_historical_unrefunded": list(
                    w["revoked_historical_unrefunded"]
                ),
                "revoked_unread_paths": list(w["revoked_unread_paths"]),
            }
        )
        for key in ("entry", "selector", "index", "body", "handoff"):
            total_buckets[key] += w["buckets"][key]
        total_buckets["duplicates"] += dup_total
        total_duplicate_rule_tokens += dup_rule
        total_duplicate_asset_tokens += dup_asset
        grand_total_tokens += total_tok
        grand_sum_component_tokens += sum_comp_tok
        all_revoked_unrefunded.extend(w["revoked_historical_unrefunded"])

    return {
        "contract": TRAJECTORY_RECEIVED_CONTEXT_CONTRACT,
        "case_id": case_id,
        "host": host,
        "runtime": runtime_name,
        "tokenizer": "o200k_base",
        "measurement_kind": "deterministic-rendered-estimate",
        "is_live_host_usage": False,
        "re_dispatched_for_counting": False,
        "required_materials_truncated": False,
        "revocation_refunds_historical_cost": False,
        "dispatch_count": dispatch_count,
        "same_worker_notify_count": same_worker_notify_count,
        "supplemental_body_read_count": supplemental_body_read_count,
        "total_tokens": grand_total_tokens,
        "sum_component_tokens": grand_sum_component_tokens,
        "dispatch_only_tokens": dispatch_only_tokens,
        "supplemental_delta_tokens": grand_total_tokens - dispatch_only_tokens,
        "buckets": total_buckets,
        "duplicate_rule_tokens": total_duplicate_rule_tokens,
        "duplicate_asset_tokens": total_duplicate_asset_tokens,
        "revoked_historical_unrefunded": all_revoked_unrefunded,
        "workers": worker_summaries,
        "limitations": list(TRAJECTORY_COST_LIMITATIONS),
    }


def _budget_class(step, case_kind, case_steps):
    role = step.get("profile")
    if role == "analysis-agent": return "analysis"
    if role == "review-agent": return "review"
    if role == "task-agent": return "analyzed_task" if step.get("brief") else "task"
    raise ValueError(f"unsupported dispatch profile {role!r}")


def _fixture_cases(document):
    cases = document.get("cases")
    if not isinstance(cases, list) or not cases:
        raise ValueError("non-empty behavior cases required")
    return [("behavior", case) for case in cases]


def _dispatch_metadata_errors(case_id, index, step, steps=None):
    try:
        validate_and_render_fixture_capsule(step)
    except (FixtureCapsuleError, TypeError) as exc:
        return [f"{case_id}: dispatch {index}: {exc}"]
    return []


def _discovery_metadata(
    runtime_name: str,
    errors: list[str],
) -> dict[str, Any]:
    root = DIST_SKILLS / runtime_name
    entries: list[dict[str, Any]] = []
    payloads: list[str] = []
    for skill_dir in sorted(
        path for path in root.iterdir() if path.is_dir() and not path.name.startswith(".")
    ):
        skill_file = skill_dir / "SKILL.md"
        try:
            metadata, _raw, _body = parse_frontmatter(skill_file)
        except ValidationProblem as exc:
            errors.append(str(exc).replace(str(ROOT) + "/", ""))
            continue
        name = metadata.get("name")
        description = metadata.get("description")
        if not isinstance(name, str) or not isinstance(description, str):
            errors.append(f"{_relative(skill_file)} lacks name/description discovery metadata")
            continue
        payload = f"name: {name}\ndescription: {description.strip()}"
        payloads.append(payload)
        entries.append(
            {
                "path": _relative(skill_file),
                "sha256": _sha256_text(payload),
                "tokens": count_o200k_base_tokens(payload),
            }
        )
    combined = "\n\n".join(payloads)
    return {
        "runtime": runtime_name,
        "skill_count": len(entries),
        "canonical_serialization": "name and description from each top-level SKILL.md",
        "tokens": count_o200k_base_tokens(combined),
        "sha256": _sha256_text(combined),
        "entries": entries,
        "accounting": "reported separately because host discovery injection is not observed",
    }


def _compact_component_catalog(
    contexts: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Deduplicate repeated host/profile/Skill component evidence in the report."""

    keys = sorted(
        {
            (
                component["kind"],
                component["path"],
                component["sha256"],
                component["tokens"],
            )
            for context in contexts
            for component in context.get("components", [])
        }
    )
    ids = {key: f"component-{index:04d}" for index, key in enumerate(keys, start=1)}
    catalog = [
        {
            "id": ids[key],
            "kind": key[0],
            "path": key[1],
            "sha256": key[2],
            "tokens": key[3],
        }
        for key in keys
    ]
    for context in contexts:
        context["component_ids"] = [
            ids[
                (
                    component["kind"],
                    component["path"],
                    component["sha256"],
                    component["tokens"],
                )
            ]
            for component in context.pop("components", [])
        ]
        context.pop("duplicate_blocks", None)
    return catalog


def _maximum_summary(
    maximum: dict[str, Any] | None,
    *,
    include_dispatch: bool,
) -> dict[str, Any] | None:
    """Expose Core-derived soft and hard margins for one maximum."""

    if maximum is None:
        return None
    observed = maximum["total_tokens"]
    result = {
        "tokens": observed,
        "soft_target": maximum["soft_target"],
        "hard_ceiling": maximum["hard_ceiling"],
        "soft_margin_tokens": maximum["soft_target"] - observed,
        "hard_margin_tokens": maximum["hard_ceiling"] - observed,
        "within_soft_target": maximum["within_soft_target"],
        "within_hard_ceiling": maximum["within_hard_ceiling"],
        "budget_signal": maximum["budget_signal"],
        "calibration_status": maximum["calibration_status"],
        "host": maximum["host"],
        "runtime": maximum["runtime"],
    }
    if include_dispatch:
        result.update(
            {
                "step": maximum["step"],
                "primary_skill": maximum["primary_skill"],
            }
        )
    return result


def _selector_authority() -> dict[str, Any]:
    """Load the single registry-owned selector authority projection."""

    return layer3_selector_authority(
        load_yaml_file(FOUNDATION_REGISTRY),
        load_yaml_file(PROFESSIONAL_REGISTRY),
        load_yaml_file(DOMAIN_REGISTRY),
        context="admissible context composition selector authority",
    )


def _normalized_signal(value: str) -> str:
    return " ".join(value.casefold().split())


def _activation_evidence(records: tuple[dict[str, Any], ...]) -> list[str] | None:
    """Choose one source-declared representative for a selector equivalence class."""

    negatives = {
        _normalized_signal(signal)
        for record in records
        for signal in record["nearest_negative_signals"]
    }
    evidence: list[str] = []
    normalized_evidence: set[str] = set()
    for record in records:
        for group in record["positive_signal_groups"]:
            selected = next(
                (
                    signal
                    for signal in group
                    if _normalized_signal(signal) not in negatives
                ),
                None,
            )
            if selected is None:
                return None
            normalized = _normalized_signal(selected)
            if normalized not in normalized_evidence:
                normalized_evidence.add(normalized)
                evidence.append(selected)
    return evidence


def _selection_kind(profile: str) -> str:
    return {
        "analysis-agent": "analysis-risk",
        "task-agent": "implementation-risk",
        "review-agent": "review-risk",
    }[profile]


def _admissible_selector_equivalence_classes(
    authority: dict[str, Any],
    projection: dict[str, Any],
    build_identity: str | None = None,
) -> tuple[list[dict[str, Any]], dict[str, int], list[str]]:
    """Sample canonical activations, preserving the old small-combination baseline.

    Pair/triple depth is an authoring sample, never a legal selection ceiling.
    Engineering witnesses cover larger selections without a candidate powerset.
    """

    if build_identity is None:
        runtime_manifest = json.loads(
            (
                DIST_SKILLS
                / RUNTIME_NAME
                / ".changeforge-build-manifest.json"
            ).read_text(encoding="utf-8")
        )
        full_digest = runtime_manifest.get("authoritative_build_inputs", {}).get(
            "sha256"
        )
        if (
            not isinstance(full_digest, str)
            or re.fullmatch(r"[0-9a-f]{64}", full_digest) is None
        ):
            raise ValueError("admissible selector build identity is missing")
        build_identity = runtime_asset_build_identity(full_digest)
    errors: list[str] = []
    selectors = projection["selectors"]
    classes_by_selected: dict[tuple[str, ...], dict[str, Any]] = {}
    positive_cases = 0
    nearest_negative_cases = 0
    nearest_negative_leaks = 0
    unauthorized_exact_rejections = 0
    duplicate_exact_rejections = 0

    empty_receipt = layer3_selector_runtime_selection_receipt(
        projection,
        evidence_signals=[],
        build_identity=build_identity,
    )
    classes_by_selected[tuple(empty_receipt["selected_layer3"])] = {
        "selected_layer3": list(empty_receipt["selected_layer3"]),
        "receipt": empty_receipt,
    }

    for record in selectors:
        evidence = _activation_evidence((record,))
        if evidence is None:
            errors.append(
                f"{projection['professional_skill']}:{projection['profile']}:"
                f"{record['selector_id']} has no positive representative outside "
                "its nearest-negative boundary"
            )
            continue
        positive_cases += 1
        receipt = layer3_selector_runtime_selection_receipt(
            projection,
            evidence_signals=evidence,
            build_identity=build_identity,
        )
        classes_by_selected.setdefault(
            tuple(receipt["selected_layer3"]),
            {
                "selected_layer3": list(receipt["selected_layer3"]),
                "receipt": receipt,
            },
        )
        negative_evidence = [*evidence, record["nearest_negative_signals"][0]]
        negative_receipt = layer3_selector_runtime_selection_receipt(
            projection,
            evidence_signals=negative_evidence,
            build_identity=build_identity,
        )
        nearest_negative_cases += 1
        if set(record["selectable_layer3"]) & set(
            negative_receipt["selected_layer3"]
        ):
            nearest_negative_leaks += 1

    for size in range(2, min(3, len(selectors)) + 1):
        for selected_records in combinations(selectors, size):
            evidence = _activation_evidence(selected_records)
            if evidence is None:
                continue
            try:
                receipt = layer3_selector_runtime_selection_receipt(
                    projection,
                    evidence_signals=evidence,
                    build_identity=build_identity,
                )
            except ValidationProblem as exc:
                errors.append(str(exc))
                continue
            # Preserve the historical small-selection sample population.
            # Larger selections are legal and tested by named engineering
            # witnesses below, not by synthetic unions of every candidate.
            if len(receipt["selected_layer3"]) > 3:
                continue
            classes_by_selected.setdefault(
                tuple(receipt["selected_layer3"]),
                {
                    "selected_layer3": list(receipt["selected_layer3"]),
                    "receipt": receipt,
                },
            )

    if (projection["professional_skill"] == "repository-tooling-change-builder"
            and projection["profile"] == "task-agent"):
        generator_constraints = {
            "build-tool-professional-usage", "filesystem-process-safety",
            "python-professional-usage", "targeted-validation-selection",
        }
        witness_records = [record for record in selectors
                           if set(record["selectable_layer3"]) <= generator_constraints]
        evidence = _activation_evidence(witness_records)
        if evidence is None:
            errors.append("generator constraints have incompatible activation evidence")
        else:
            receipt = layer3_selector_runtime_selection_receipt(
                projection, evidence_signals=evidence, build_identity=build_identity,
            )
            if set(receipt["selected_layer3"]) != generator_constraints:
                errors.append("generator selection lost a current engineering constraint")
            classes_by_selected.setdefault(tuple(receipt["selected_layer3"]), {
                "selected_layer3": list(receipt["selected_layer3"]), "receipt": receipt,
            })

    # Authorize this surface once, then apply the projector's same exact-list
    # validator to every class without copying its unchanged Reference payload.
    try:
        fixed_surface = layer3_selector_runtime_projection(
            authority,
            professional_skill=projection["professional_skill"],
            profile=projection["profile"],
            selection_owner=projection["selection_owner"],
            exact_layer3=[],
        )
    except ValidationProblem as exc:
        errors.append(str(exc))
        fixed_surface = None
    if fixed_surface is not None:
        for selected_class in classes_by_selected.values():
            try:
                layer3_selector_validate_exact_selection(
                    selected_class["selected_layer3"],
                    authorized_layer3=fixed_surface["authorized_layer3"],
                    domain_authorization=fixed_surface["domain_authorization"],
                    runtime_domains=authority["runtime_domains"],
                )
            except ValidationProblem as exc:
                errors.append(str(exc))

    replay_class = max(
        classes_by_selected.values(),
        key=lambda item: len(item["selected_layer3"]),
    )
    try:
        fixed = layer3_selector_runtime_projection(
            authority,
            professional_skill=projection["professional_skill"],
            profile=projection["profile"],
            selection_owner=projection["selection_owner"],
            exact_layer3=replay_class["selected_layer3"],
        )
        expected_fixed_owners = {
            projection["professional_skill"],
            *replay_class["selected_layer3"],
        }
        expected_fixed_records = [
            record
            for record in projection["reference_records"]
            if record["owner_skill"] in expected_fixed_owners
        ]
        if (
            fixed["selector_loaded"]
            or fixed["exact_layer3"] != replay_class["selected_layer3"]
            or not fixed["reference_selector_loaded"]
            or fixed["exact_references"] is not None
            or fixed["reference_records"] != expected_fixed_records
        ):
            errors.append(
                f"{projection['professional_skill']}:{projection['profile']} "
                "exact Layer 3 changed selector or unresolved Reference delivery"
            )
    except ValidationProblem as exc:
        errors.append(str(exc))
    replay_errors = layer3_selector_runtime_selection_receipt_errors(
        replay_class["receipt"],
        expected_owner=projection["selection_owner"],
        expected_profile=projection["profile"],
        expected_professional=projection["professional_skill"],
        expected_selection_kind=_selection_kind(projection["profile"]),
        expected_selected_layer3=replay_class["selected_layer3"],
        expected_build_identity=build_identity,
    )
    errors.extend(replay_errors)

    try:
        layer3_selector_runtime_projection(
            authority,
            professional_skill=projection["professional_skill"],
            profile=projection["profile"],
            selection_owner=projection["selection_owner"],
            exact_layer3=["admissible-context-invented-layer3"],
        )
    except ValidationProblem:
        unauthorized_exact_rejections += 1
    authorized = projection["authorized_layer3"]
    if authorized:
        try:
            layer3_selector_runtime_projection(
                authority,
                professional_skill=projection["professional_skill"],
                profile=projection["profile"],
                selection_owner=projection["selection_owner"],
                exact_layer3=[authorized[0], authorized[0]],
            )
        except ValidationProblem:
            duplicate_exact_rejections += 1


    return (
        sorted(
            classes_by_selected.values(),
            key=lambda item: (len(item["selected_layer3"]), item["selected_layer3"]),
        ),
        {
            "positive_selector_case_count": positive_cases,
            "nearest_negative_case_count": nearest_negative_cases,
            "nearest_negative_leak_count": nearest_negative_leaks,
            "unauthorized_exact_rejection_count": unauthorized_exact_rejections,
            "duplicate_exact_rejection_count": duplicate_exact_rejections,
            "receipt_replay_count": 1 if not replay_errors else 0,
        },
        errors,
    )


def _registry_rows_by_name(document: dict[str, Any], key: str) -> dict[str, dict[str, Any]]:
    return {
        row["name"]: row
        for row in document[key]
        if isinstance(row, dict) and isinstance(row.get("name"), str)
    }


def _eligible_reference_entries(
    row: dict[str, Any],
    profile: str,
) -> list[dict[str, Any]]:
    return [
        entry
        for entry in row.get("reference_index", [])
        if isinstance(entry, dict)
        and profile in entry.get("required_by", [])
    ]


def _reference_envelopes(
    rows: list[tuple[str, dict[str, Any]]],
    context_authority: dict[str, object],
) -> tuple[list[list[tuple[str, dict[str, Any]]]], int, int, int, int]:
    """Return maximal legal selected unions without deciding stage residency.

    A selected union may contain independent Reference decisions.  Only the
    v3 staged planner's reciprocal must-co-trigger components authorize shared
    residency.  This conflict frontier establishes union legality; it never
    preloads a resident set.  Memoized independent-set counting avoids
    enumerating or tokenizing dominated subsets.
    """

    non_index = [
        (owner, entry)
        for owner, entry in rows
        if entry.get("type") != "index"
    ]
    forbidden_indexes = len(rows) - len(non_index)
    conflict_pairs: set[tuple[int, int]] = set()
    for left, right in combinations(range(len(non_index)), 2):
        left_owner, left_entry = non_index[left]
        right_owner, right_entry = non_index[right]
        if left_owner != right_owner:
            continue
        decision = reference_context_admissibility_decisions(
            context_authority,
            references=[
                (left_owner, left_entry["path"]),
                (right_owner, right_entry["path"]),
            ],
            path="analyzed",
        )
        if decision["failure_id"] == "context-reference-conflict":
            conflict_pairs.add((left, right))

    full_mask = (1 << len(non_index)) - 1
    neighbors = [0] * len(non_index)
    for left, right in conflict_pairs:
        neighbors[left] |= 1 << right
        neighbors[right] |= 1 << left

    independent_count_cache: dict[int, int] = {}

    def independent_count(mask: int) -> int:
        cached = independent_count_cache.get(mask)
        if cached is not None:
            return cached
        if not mask:
            return 1
        vertex_bit = mask & -mask
        vertex = vertex_bit.bit_length() - 1
        without_vertex = mask & ~vertex_bit
        count = independent_count(without_vertex) + independent_count(
            without_vertex & ~neighbors[vertex]
        )
        independent_count_cache[mask] = count
        return count

    frontier = {full_mask}
    changed = True
    while changed:
        changed = False
        next_frontier: set[int] = set()
        for mask in frontier:
            conflict = next(
                (
                    (left, right)
                    for left, right in sorted(conflict_pairs)
                    if mask & (1 << left) and mask & (1 << right)
                ),
                None,
            )
            if conflict is None:
                next_frontier.add(mask)
                continue
            changed = True
            left, right = conflict
            next_frontier.add(mask & ~(1 << left))
            next_frontier.add(mask & ~(1 << right))
        frontier = next_frontier
    maximal_masks = sorted(
        (
            mask
            for mask in frontier
            if not any(mask != other and mask & other == mask for other in frontier)
        ),
        key=lambda mask: (
            -mask.bit_count(),
            tuple(
                (non_index[index][0], non_index[index][1]["path"])
                for index in range(len(non_index))
                if mask & (1 << index)
            ),
        ),
    )
    envelopes = [
        [
            non_index[index]
            for index in range(len(non_index))
            if mask & (1 << index)
        ]
        for mask in maximal_masks
    ] or [[]]
    legal_subset_count = independent_count(full_mask)
    return (
        envelopes,
        legal_subset_count - len(envelopes),
        forbidden_indexes,
        len(conflict_pairs),
        legal_subset_count,
    )


def _capsule_envelopes(cases):
    envelopes = {}
    for _, case in cases:
        for index, step in enumerate(case["steps"]):
            if step.get("action") != "dispatch": continue
            rendered = validate_and_render_fixture_capsule(
                step, professional_root=FIXTURE_HOST_SKILLS_ROOT / step["primary_skill"])
            kind = _budget_class(step, "", [])
            component = _component("dispatch_assignment", f"fixture:{case['id']}:{index}", rendered)
            if kind not in envelopes or component["tokens"] > envelopes[kind]["tokens"]:
                envelopes[kind] = component
    return envelopes


def _component_upper_bound(components: list[dict[str, Any]]) -> int:
    """Return a memoized component-token dominance score without re-tokenizing."""

    return sum(component["tokens"] for component in components) + max(
        0, len(components) - 1
    ) * CONTEXT_COMPONENT_SEPARATOR_TOKENS


def _token_distribution(values: list[int]) -> dict[str, int | None]:
    """Return deterministic nearest-rank distribution statistics."""

    ordered = sorted(values)
    if not ordered:
        return {
            "count": 0,
            "p50": None,
            "p90": None,
            "p95": None,
            "p99": None,
            "max": None,
        }

    def nearest_rank(percentile: int) -> int:
        index = max(0, ((percentile * len(ordered) + 99) // 100) - 1)
        return ordered[index]

    return {
        "count": len(ordered),
        "p50": nearest_rank(50),
        "p90": nearest_rank(90),
        "p95": nearest_rank(95),
        "p99": nearest_rank(99),
        "max": ordered[-1],
    }


def _unavailable_growth_distribution() -> dict[str, Any]:
    return {
        "status": "unavailable",
        "reason": "single-snapshot evaluation has no prior comparable valid-context population",
        "count": 0,
        "p50": None,
        "p90": None,
        "p95": None,
        "p99": None,
        "max": None,
    }


def _main_utility_selection_rows(
    main_contexts: list[dict[str, Any]],
    dispatch_measurements: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Project stable measured rows for classes outside the dominance mapping."""

    rows: list[dict[str, Any]] = []
    for measurement in [
        *main_contexts,
        *(
            item
            for item in dispatch_measurements
            if item.get("budget_class") == "utility"
        ),
    ]:
        budget_class = measurement.get("budget_class")
        if budget_class not in {"main", "utility"}:
            raise ValueError(
                "selection identity rows may contain only main or utility measurements"
            )
        components = measurement.get("components")
        if not isinstance(components, list) or not components:
            raise ValueError(
                f"{budget_class} selection identity requires measured components"
            )
        render_signature = [
            {
                key: component[key]
                for key in ("kind", "path", "sha256", "tokens")
            }
            for component in components
        ]
        candidate_identity = {
            "host": measurement.get("host"),
            "runtime": measurement.get("runtime"),
        }
        if budget_class == "utility":
            candidate_identity.update(
                {
                    "step": measurement.get("step"),
                    "role": measurement.get("role"),
                    "mode": measurement.get("mode"),
                    "primary_skill": measurement.get("primary_skill"),
                    "layer3_skills": measurement.get("layer3_skills", []),
                    "layer3_references": measurement.get(
                        "layer3_references", []
                    ),
                    "professional_references": measurement.get(
                        "professional_references", []
                    ),
                    "canonical_capsule_sha256": measurement.get(
                        "canonical_capsule_sha256"
                    ),
                }
            )
        tokens = measurement.get("total_tokens")
        if not isinstance(tokens, int) or isinstance(tokens, bool):
            raise ValueError(
                f"{budget_class} selection identity requires measured integer tokens"
            )
        rows.append(
            {
                "budget_class": budget_class,
                "candidate_identity": candidate_identity,
                "render_signature_sha256": _sha256_text(
                    _canonical_json_text(render_signature)
                ),
                "tokens": tokens,
            }
        )
    return sorted(rows, key=_canonical_json_text)


def _calibration_selection_identity(
    selected_valid_candidate_rows: Any,
    contract: dict[str, Any],
) -> str:
    """Fingerprint canonical measured valid-candidate rows without budget fields."""

    return _sha256_text(
        _canonical_json_text(
            {
                "tokenizer": contract["tokenizer"],
                "valid_candidate_measurements": selected_valid_candidate_rows,
            }
        )
    )


@lru_cache(maxsize=1)
def _known_frontier_tokenizer() -> bool:
    encoding = _o200k_base_encoding()
    pattern = getattr(encoding, "_pat_str", None)
    # Bind the optimization to the complete o200k_base pre-tokenization regex.
    return (
        getattr(encoding, "name", None) == "o200k_base"
        and isinstance(pattern, str)
        and _sha256_text(pattern)
        == "2d1b8dc11e89af71459b36004f698ab3693f59fd84f63e8ec2b49564ab857420"
    )


@lru_cache(maxsize=4096)
def _frontier_piece_tokens(text: str, separator: bool) -> int:
    return count_o200k_base_tokens(text.rstrip() + ("\n\n" if separator else ""))


def _render_signature_tokens(candidate: dict[str, Any]) -> int:
    """Count the exact rendered signature, reusing only proven token boundaries."""

    texts = [component["_text"] for component in candidate["components"]]
    # In this pattern punctuation may consume trailing newlines and slashes.
    # With an ASCII non-space, non-slash next, neither that suffix nor the
    # whitespace alternatives can cross the end of a double newline.
    if _known_frontier_tokenizer() and all(
        text and text[0].isascii() and not text[0].isspace() and text[0] != "/"
        for text in texts
    ):
        return sum(
            _frontier_piece_tokens(text, index < len(texts) - 1)
            for index, text in enumerate(texts)
        )
    return count_o200k_base_tokens("\n\n".join(text.rstrip() for text in texts))


FRONTIER_TOKEN_WORKERS = 4
FRONTIER_TOKEN_CHUNK_SIZE = 128


def _render_signature_token_chunk(
    candidates: list[dict[str, Any]],
) -> list[int]:
    return [_render_signature_tokens(candidate) for candidate in candidates]


def _ordered_frontier_keys(candidates_by_key):
    """Keep repr order without retaining millions of repeated union strings."""

    # The ten-field key has a seven-field prefix ending in the selected
    # Reference union. In repr the two tuples have a fixed delimiter, so
    # sorting the prefix then each stage suffix preserves the full-key order.
    if any(len(key) != 10 for key in candidates_by_key):
        yield from sorted(candidates_by_key, key=repr)
        return
    stages = defaultdict(list)
    for key in candidates_by_key:
        stages[key[:7]].append(key)
    for prefix in sorted(stages, key=repr):
        yield from sorted(stages[prefix], key=lambda key: repr(key[7:]))


def _measured_frontier_candidates(
    candidates_by_key: dict[tuple[Any, ...], dict[str, Any]],
    *,
    signature_tokens: dict[tuple[tuple[str, str], ...], int],
    executor: ThreadPoolExecutor,
):
    """Measure bounded chunks, then yield every candidate in canonical order."""

    ordered = _ordered_frontier_keys(candidates_by_key)
    batch_size = FRONTIER_TOKEN_WORKERS * FRONTIER_TOKEN_CHUNK_SIZE
    while keys := list(islice(ordered, batch_size)):
        batch = [(key, candidates_by_key[key]) for key in keys]
        pending: dict[tuple[tuple[str, str], ...], dict[str, Any]] = {}
        for _key, candidate in batch:
            signature = candidate["render_signature"]
            if signature not in signature_tokens:
                pending.setdefault(signature, candidate)
        measured: list[tuple[tuple[tuple[str, str], ...], int]] = []
        if not signature_tokens and pending:
            # Initialize the existing canonical encoder in the caller.
            signature = next(iter(pending))
            measured.append((signature, _render_signature_tokens(pending.pop(signature))))
        items = list(pending.items())
        chunks = [
            items[index : index + FRONTIER_TOKEN_CHUNK_SIZE]
            for index in range(0, len(items), FRONTIER_TOKEN_CHUNK_SIZE)
        ]
        # Each map submits at most one chunk per worker. Preserve input order
        # and publish cache entries only after every result in this batch succeeds.
        results = list(executor.map(
            _render_signature_token_chunk,
            [[candidate for _signature, candidate in chunk] for chunk in chunks],
        ))
        for chunk, tokens in zip(chunks, results):
            measured.extend(
                (signature, count)
                for (signature, _candidate), count in zip(chunk, tokens)
            )
        signature_tokens.update(measured)
        for key, candidate in batch:
            yield key, candidate, signature_tokens[candidate["render_signature"]]


def _active_reference_ids(candidate: dict[str, Any]) -> list[str]:
    """Return source-owned References resident in this measured candidate stage."""

    return sorted(
        f"{owner}/{path}"
        for owner, path in candidate["stage_loaded_references"]
    )


def _frontier_member_witness(member: str, maximum: tuple[int, str, str]) -> dict[str, Any]:
    tokens, key_digest, signature_digest = maximum
    return {
        "member": member,
        "maximum_tokens": tokens,
        "canonical_reduction_key_sha256": key_digest,
        "render_signature_sha256": signature_digest,
    }


def _dominance_frontier_consumer_boundary() -> dict[str, Any]:
    """Prove the eval projection is absent from runtime and build consumers."""

    checked_paths = (
        ROOT / "scripts" / "build.py",
        ROOT / "scripts" / "validation_utils.py",
        ROOT / "src" / "control-prompts" / "main-control-agent.md",
        ROOT
        / "src"
        / "control-skills"
        / "engineering-control-plane"
        / "references"
        / "professional-skill-router.md",
    )
    token = "dominance_frontier"
    runtime_consumers: list[str] = []
    build_consumers: list[str] = []
    checked_fingerprints: dict[str, str] = {}
    for path in checked_paths:
        text = path.read_text(encoding="utf-8")
        relative = _relative(path)
        checked_fingerprints[relative] = _sha256_text(text)
        if token not in text:
            continue
        if path.name == "build.py":
            build_consumers.append(relative)
        else:
            runtime_consumers.append(relative)
    return {
        "projection_only": not runtime_consumers and not build_consumers,
        "runtime_consumers": runtime_consumers,
        "build_consumers": build_consumers,
        "checked_path_fingerprints": checked_fingerprints,
    }


def _dominance_frontier_projection(
    *,
    canonical_candidates: dict[
        str,
        dict[tuple[Any, ...], dict[str, Any]],
    ],
    authority: dict[str, Any],
    control_projections: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Project complete source-derived budget dominance without runtime matching."""

    signature_tokens: dict[tuple[tuple[str, str], ...], int] = {}
    budget_rows: dict[str, dict[str, Any]] = {}
    mapping_hasher = hashlib.sha256()
    component_fingerprints: set[tuple[str, str, str]] = set()

    @lru_cache(maxsize=4096)
    def signature_digest(signature: tuple[tuple[str, str], ...]) -> str:
        return _sha256_text(_canonical_json_text(signature))

    with ThreadPoolExecutor(max_workers=FRONTIER_TOKEN_WORKERS) as executor:
        for budget_class in ADMISSIBLE_BUDGET_CLASSES:
            soft_target = CONTEXT_BUDGET_LIMITS[budget_class]["soft_target"]
            candidates_by_key = canonical_candidates[budget_class]
            signatures: set[tuple[tuple[str, str], ...]] = set()
            candidate_tokens: list[int] = []
            all_members = {
                "professional": set(),
                "layer3": set(),
                "active_reference": set(),
            }
            frontier_members = {
                "professional": set(),
                "layer3": set(),
                "active_reference": set(),
            }
            member_maxima: dict[str, dict[str, tuple[int, str, str]]] = {
                "professional": {},
                "layer3": {},
                "active_reference": {},
            }
            over_target_candidate_count = 0

            for equivalence_key, candidate, tokens in _measured_frontier_candidates(
                candidates_by_key,
                signature_tokens=signature_tokens,
                executor=executor,
            ):
                render_signature = candidate["render_signature"]
                signatures.add(render_signature)
                candidate_tokens.append(tokens)
                active_references = _active_reference_ids(candidate)
                members = {
                    "professional": [candidate["professional_skill"]],
                    "layer3": sorted(candidate["selected_layer3"]),
                    "active_reference": active_references,
                }
                over_target = tokens > soft_target
                over_target_candidate_count += int(over_target)
                # Outside the frontier only the token maximum is published.
                # Every row, including ties, still contributes to the mapping.
                equivalence_key_rank = (
                    _sha256_text(_canonical_json_text(equivalence_key)) if over_target else ""
                )
                render_signature_sha256 = signature_digest(render_signature)
                mapping_hasher.update(
                    (
                        _canonical_json_text(
                            {
                                "budget_class": budget_class,
                                "canonical_reduction_key": equivalence_key,
                                "render_signature_sha256": render_signature_sha256,
                                "tokens": tokens,
                            }
                        )
                        + "\n"
                    ).encode("utf-8")
                )
                component_fingerprints.update(
                    (component["kind"], component["path"], component["sha256"])
                    for component in candidate["components"]
                )
                for member_kind, values in members.items():
                    all_members[member_kind].update(values)
                    if over_target:
                        frontier_members[member_kind].update(values)
                    for member in values:
                        current = member_maxima[member_kind].get(member)
                        rank = (tokens, equivalence_key_rank)
                        if current is None or rank > (current[0], current[1]):
                            member_maxima[member_kind][member] = (
                                tokens,
                                equivalence_key_rank,
                                render_signature_sha256,
                            )

            outside_members = {
                member_kind: sorted(all_members[member_kind] - frontier_members[member_kind])
                for member_kind in all_members
            }
            budget_rows[budget_class] = {
                "soft_target": soft_target,
                "hard_ceiling": CONTEXT_BUDGET_LIMITS[budget_class]["hard_ceiling"],
                "candidate_count": len(candidates_by_key),
                "exact_render_signature_count": len(signatures),
                "token_distribution": _token_distribution(candidate_tokens),
                "growth_distribution": _unavailable_growth_distribution(),
                "over_target_candidate_count": over_target_candidate_count,
                "frontier_counts": {
                    member_kind: len(frontier_members[member_kind])
                    for member_kind in frontier_members
                },
                "frontier": {
                    member_kind: sorted(frontier_members[member_kind])
                    for member_kind in frontier_members
                },
                "frontier_witnesses": {
                    member_kind: [
                        _frontier_member_witness(member, member_maxima[member_kind][member])
                        for member in sorted(frontier_members[member_kind])
                    ]
                    for member_kind in frontier_members
                },
                "outside_counts": {
                    member_kind: len(outside_members[member_kind])
                    for member_kind in outside_members
                },
                "outside": {
                    member_kind: [
                        {
                            "member": member,
                            "maximum_tokens": member_maxima[member_kind][member][0],
                        }
                        for member in outside_members[member_kind]
                    ]
                    for member_kind in outside_members
                },
            }

    task_review_classes = ("task", "review")
    global_all: dict[str, set[str]] = {
        member_kind: set()
        for member_kind in ("professional", "layer3", "active_reference")
    }
    global_frontier: dict[str, set[str]] = {
        member_kind: set() for member_kind in global_all
    }
    for budget_class in task_review_classes:
        row = budget_rows[budget_class]
        for member_kind in global_all:
            global_frontier[member_kind].update(row["frontier"][member_kind])
            global_all[member_kind].update(row["frontier"][member_kind])
            global_all[member_kind].update(
                item["member"] for item in row["outside"][member_kind]
            )
    safe_complement = {
        member_kind: sorted(global_all[member_kind] - global_frontier[member_kind])
        for member_kind in global_all
    }

    component_mapping_text = "\n".join(
        _canonical_json_text(row) for row in sorted(component_fingerprints)
    )
    runtime_manifest_path = (
        DIST_SKILLS / RUNTIME_NAME / ".changeforge-build-manifest.json"
    )
    source_fingerprints = {
        "registries": {
            _relative(path): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in (
                PROFESSIONAL_REGISTRY,
                FOUNDATION_REGISTRY,
                DOMAIN_REGISTRY,
            )
        },
        "capsule_source": {
            "path": _relative(FIXTURES),
            "sha256": hashlib.sha256(FIXTURES.read_bytes()).hexdigest(),
        },
        "runtime_manifest": {
            "runtime": RUNTIME_NAME,
            "path": _relative(runtime_manifest_path),
            "sha256": hashlib.sha256(runtime_manifest_path.read_bytes()).hexdigest(),
        },
        "selector_authority_sha256": _sha256_text(_canonical_json_text(authority)),
        "control_projection_sha256": _sha256_text(
            _canonical_json_text(control_projections)
        ),
        "render_component_inventory": {
            "count": len(component_fingerprints),
            "mapping_sha256": _sha256_text(component_mapping_text),
        },
    }
    return {
        "contract": "changeforge.context-dominance-frontier/v1",
        "projection_scope": "eval-only canonical admissible compositions",
        "budget_classes": budget_rows,
        "global_task_review_union": {
            "frontier_counts": {
                member_kind: len(global_frontier[member_kind])
                for member_kind in global_frontier
            },
            "frontier": {
                member_kind: sorted(global_frontier[member_kind])
                for member_kind in global_frontier
            },
            "safe_complement_counts": {
                member_kind: len(safe_complement[member_kind])
                for member_kind in safe_complement
            },
            "safe_complement": safe_complement,
        },
        "source_fingerprints": source_fingerprints,
        "mapping_row_count": sum(
            len(candidates) for candidates in canonical_candidates.values()
        ),
        "mapping_digest": mapping_hasher.hexdigest(),
        "consumer_boundary": _dominance_frontier_consumer_boundary(),
        "completeness": {
            "numeric_cap": None,
            "truncation": False,
            "task_matcher": False,
            "index_or_catalog_preload": False,
            "canonical_representatives_exhausted": True,
        },
    }


def _maximum_candidates(candidates, maxima, budget_class):
    """Sort tied upper bounds only while their order can affect a witness."""

    by_bound = defaultdict(list)
    for key, candidate in candidates.items():
        by_bound[candidate["component_upper_bound"]].append(key)
    for bound in sorted(by_bound, reverse=True):
        keys = by_bound[bound]
        maximum = maxima[budget_class]
        if maximum is None or bound > maximum["tokens"]:
            keys.sort(key=repr)
        for key in keys:
            yield key, candidates[key]


def _direct_budget_assumption_prior_results(
    context_authority: dict[str, Any],
    selected_references: list[tuple[str, str]],
    *,
    professional: str,
    profile: str,
    task_id: str,
) -> list[dict[str, Any]] | None:
    """Build explicit per-predecessor budget assumptions for conservative direct envelopes.

    These synthetic entries are budget-envelope assumptions ONLY — never empirical
    proof that a live direct Task or Review satisfied its prerequisite decisions.
    """

    owners = context_authority.get("owners", {})
    selected_set = set(selected_references)
    seen: set[tuple[tuple[str, str], str]] = set()
    assumptions: list[dict[str, Any]] = []
    for owner, ref_path in selected_references:
        owner_proj = owners.get(owner)
        if not isinstance(owner_proj, dict):
            continue
        rule = owner_proj.get("declarations", {}).get(ref_path)
        if not isinstance(rule, dict):
            continue
        for sequence in rule.get("sequenced_after", []):
            pred_raw = sequence.get("reference", "")
            pred_owner, marker, pred_suffix = pred_raw.partition("/references/")
            if not marker or not pred_owner or not pred_suffix:
                continue
            pred_ref = (pred_owner, f"references/{pred_suffix}")
            if pred_ref in selected_set:
                continue
            req_output = str(sequence["required_output"])
            key = (pred_ref, req_output)
            if key in seen:
                continue
            seen.add(key)
            assumptions.append(
                {
                    "source_kind": "explicit-requirement",
                    "source": f"budget-assumption:{professional}:{profile}:{pred_owner}/{pred_suffix}",
                    "reference": pred_ref,
                    "required_output": req_output,
                    "output": f"budget-envelope-assumption:{req_output}",
                    "coverage_scope": f"budget-envelope:{professional}:{profile}",
                    "task_id": task_id,
                    "is_change_under_review": False,
                    "current": True,
                    "review_fresh": True,
                }
            )
    return assumptions or None


def _evaluate_admissible_context_compositions(
    *,
    cases: list[tuple[str, dict[str, Any]]],
    runtime_manifests: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Measure source-derived selector/reference composition equivalence classes."""

    errors: list[str] = []
    admissible_digest = runtime_manifests.get(RUNTIME_NAME, {}).get(
        "authoritative_build_inputs", {}
    ).get("sha256")
    if (
        not isinstance(admissible_digest, str)
        or re.fullmatch(r"[0-9a-f]{64}", admissible_digest) is None
    ):
        raise ValueError("admissible context Runtime build identity is missing")
    admissible_build_identity = runtime_asset_build_identity(admissible_digest)
    authority = _selector_authority()
    control_projections = layer3_selector_control_projections(authority)
    professional_document = load_yaml_file(PROFESSIONAL_REGISTRY)
    foundation_document = load_yaml_file(FOUNDATION_REGISTRY)
    domain_document = load_yaml_file(DOMAIN_REGISTRY)
    context_authority = reference_context_admissibility_authority(
        professional_document,
        foundation_document,
        domain_document,
        context="rendered context admissibility",
    )
    professional_rows = _registry_rows_by_name(
        professional_document,
        "professional_skills",
    )
    layer3_rows = {
        **_registry_rows_by_name(foundation_document, "foundation_skills"),
        **_registry_rows_by_name(domain_document, "domain_skills"),
    }
    domain_names = set(authority["runtime_domains"])
    capsule_envelopes = _capsule_envelopes(cases)
    component_cache: dict[tuple[str, Path], dict[str, Any]] = {}
    reference_binding_cache: dict[tuple[Any, ...], tuple[str, Path]] = {}

    @lru_cache(maxsize=4096)
    def signature_part(kind: str, digest: str) -> tuple[str, str]:
        return kind, digest

    def reference_target(
        runtime_name: str,
        primary: str,
        owner: str,
        entry: dict[str, Any],
    ) -> tuple[str, Path]:
        # Like the component cache, this belongs only to this fixed evaluation.
        # Bind the full source entry and Runtime identity before reusing success.
        key = (
            DIST_SKILLS / runtime_name,
            admissible_build_identity,
            primary,
            owner,
            _canonical_json_text(entry),
        )
        if key not in reference_binding_cache:
            reference_binding_cache[key] = (
                _runtime_reference_target_for_authoring_entry(
                    runtime_name, primary, owner, entry
                )
            )
        return reference_binding_cache[key]

    def file_component(kind: str, path: Path) -> dict[str, Any]:
        key = (kind, path)
        if key not in component_cache:
            component_cache[key] = _file_component(kind, path)
        return component_cache[key]

    def largest_prompt(professional: str, role: str) -> tuple[str, Path]:
        variants = []
        for host in HOST_PROMPT_ROOTS:
            path = _profile_path(host, professional, role)
            _validate_profile_digest(host, role, path, errors)
            variants.append((host, path))
        return max(
            variants,
            key=lambda item: (
                file_component("worker_prompt", item[1])["tokens"],
                file_component("worker_prompt", item[1])["sha256"],
                item[0],
            ),
        )

    inventory = {
        "professional_count": len(control_projections),
        "owner_surface_count": 0,
        "legal_selection_equivalence_class_count": 0,
        "positive_selector_case_count": 0,
        "nearest_negative_case_count": 0,
        "professional_reference_count": 0,
        "professional_reference_conflict_count": 0,
        "nested_reference_count": 0,
        "legal_nested_reference_combination_count": 0,
        "dominated_reference_subset_count": 0,
        "maximum_loaded_reference_count": 0,
        "maximum_selected_reference_count": 0,
        "four_plus_reference_measurement_count": 0,
        "stage_measurement_count": 0,
        "valid_carried_predecessor_count": 0,
        "required_output_receipt_count": 0,
        "required_output_receipt_failure_count": 0,
        "carrier_failure_count": 0,
        "dropped_reference_obligation_count": 0,
        "path_excluded_composition_count": 0,
        "path_exclusions": {},
        "layer3_cardinality_counts": {},
        "candidate_composition_count": 0,
        "canonical_representative_count": 0,
        "coverage_mapping_count": 0,
        "exact_measurement_count": 0,
        "upper_bound_dominated_count": 0,
        "host_variant_dominated_count": 0,
    }
    forbidden = {
        "unauthorized_exact_rejection_count": 0,
        "duplicate_exact_rejection_count": 0,
        "nearest_negative_leak_count": 0,
        "index_or_catalog_load_count": 0,
        "index_reference_forbidden_count": 0,
        "silent_truncation_count": 0,
        "reference_conflict_leak_count": 0,
    }
    required_coverage = {
        "analysis_foundation_domain": False,
        "analyzed_task_three_layer3": False,
        "review_domain_foundation": False,
        "nested_targeted_references": False,
        "direct_main_owner": False,
        "initial_analysis_main_owner": False,
        "analyzed_brief_owner": False,
    }
    professional_reference_ids: set[tuple[str, str, str]] = set()
    nested_reference_ids: set[tuple[str, str, str]] = set()
    maxima: dict[str, dict[str, Any] | None] = {
        budget_class: None for budget_class in ADMISSIBLE_BUDGET_CLASSES
    }
    canonical_candidates: dict[
        str,
        dict[tuple[Any, ...], dict[str, Any]],
    ] = {budget_class: {} for budget_class in ADMISSIBLE_BUDGET_CLASSES}
    receipt_replay_count = 0
    surface_count = 0

    for projection_document in control_projections.values():
        professional = projection_document["professional_skill"]
        professional_row = professional_rows[professional]
        variants = {role: largest_prompt(professional, role) for role in professional_row["role_support"]}
        for projection in projection_document["selection_surfaces"]:
            surface_count += 1
            profile = projection["profile"]
            owner = projection["selection_owner"]
            if profile == "analysis-agent" and owner == "main-control-agent":
                required_coverage["initial_analysis_main_owner"] = True
            if profile == "task-agent" and owner == "main-control-agent":
                required_coverage["direct_main_owner"] = True
            if owner == "engineering-brief":
                required_coverage["analyzed_brief_owner"] = True
            classes, selector_stats, selector_errors = (
                _admissible_selector_equivalence_classes(
                    authority,
                    projection,
                    admissible_build_identity,
                )
            )
            errors.extend(selector_errors)
            inventory["legal_selection_equivalence_class_count"] += len(classes)
            for key in (
                "positive_selector_case_count",
                "nearest_negative_case_count",
            ):
                inventory[key] += selector_stats[key]
            for key in (
                "unauthorized_exact_rejection_count",
                "duplicate_exact_rejection_count",
                "nearest_negative_leak_count",
            ):
                forbidden[key] += selector_stats[key]
            receipt_replay_count += selector_stats["receipt_replay_count"]

            (
                professional_envelopes,
                professional_dominated,
                forbidden_indexes,
                professional_conflicts,
                professional_subset_count,
            ) = _reference_envelopes(
                [
                    (professional, entry)
                    for entry in _eligible_reference_entries(
                        professional_row,
                        profile,
                    )
                ],
                context_authority,
            )
            forbidden["index_reference_forbidden_count"] += forbidden_indexes
            inventory["professional_reference_conflict_count"] += (
                professional_conflicts
            )
            for envelope in professional_envelopes:
                decision = reference_context_admissibility_decisions(
                    context_authority,
                    references=[
                        (reference_owner, entry["path"])
                        for reference_owner, entry in envelope
                    ],
                    path="analyzed",
                )
                if decision["failure_id"] == "context-reference-conflict":
                    forbidden["reference_conflict_leak_count"] += 1
            for envelope in professional_envelopes:
                for reference_owner, entry in envelope:
                    professional_reference_ids.add(
                        (reference_owner, profile, entry["path"])
                    )
            inventory["dominated_reference_subset_count"] += (
                professional_subset_count - len(professional_envelopes)
            )

            if profile == "analysis-agent":
                budget_class = "analysis"
            elif profile == "review-agent":
                budget_class = "review"
            elif owner == "engineering-brief":
                budget_class = "analyzed_task"
            else:
                budget_class = "task"
            capsule = capsule_envelopes.get(budget_class)
            if capsule is None:
                errors.append(
                    f"admissible composition lacks {budget_class} Capsule envelope"
                )
                continue

            for selected_class in classes:
                selected = selected_class["selected_layer3"]
                counts = inventory["layer3_cardinality_counts"]
                counts[str(len(selected))] = counts.get(str(len(selected)), 0) + 1
                foundations = [item for item in selected if item not in domain_names]
                domains = [item for item in selected if item in domain_names]
                if profile == "analysis-agent" and foundations and domains:
                    required_coverage["analysis_foundation_domain"] = True
                if (
                    profile == "task-agent"
                    and owner == "engineering-brief"
                    and len(selected) == 3
                ):
                    required_coverage["analyzed_task_three_layer3"] = True
                if profile == "review-agent" and foundations and domains:
                    required_coverage["review_domain_foundation"] = True

                nested_entries: list[tuple[str, dict[str, Any]]] = []
                for layer3_name in selected:
                    row = layer3_rows[layer3_name]
                    for entry in _eligible_reference_entries(row, profile):
                        if entry.get("type") == "index":
                            forbidden["index_reference_forbidden_count"] += 1
                            continue
                        nested_entries.append((layer3_name, entry))
                        nested_reference_ids.add(
                            (layer3_name, profile, entry["path"])
                        )
                        if entry.get("type") == "targeted":
                            required_coverage["nested_targeted_references"] = True
                (
                    nested_envelopes,
                    nested_dominated,
                    nested_forbidden_indexes,
                    nested_conflicts,
                    nested_subset_count,
                ) = _reference_envelopes(nested_entries, context_authority)
                forbidden["index_reference_forbidden_count"] += (
                    nested_forbidden_indexes
                )
                inventory["legal_nested_reference_combination_count"] += (
                    nested_subset_count
                )
                inventory["dominated_reference_subset_count"] += (
                    nested_dominated
                )
                inventory["professional_reference_conflict_count"] += (
                    nested_conflicts
                )

                for runtime_name, manifest in runtime_manifests.items():
                    primary_path = (
                        DIST_SKILLS / runtime_name / professional / "SKILL.md"
                    )
                    if not primary_path.is_file():
                        errors.append(
                            f"missing admissible Professional {_relative(primary_path)}"
                        )
                        continue
                    layer3_components: list[dict[str, Any]] = []
                    failed = False
                    for layer3_name in selected:
                        try:
                            layer3_path = _layer3_path(
                                runtime_name,
                                professional,
                                layer3_name,
                                manifest,
                            )
                        except ValueError as exc:
                            errors.append(str(exc))
                            failed = True
                            break
                        layer3_components.append(
                            file_component("layer3", layer3_path)
                        )
                    if failed:
                        continue
                    nested_component_rows: dict[
                        tuple[str, str], tuple[str, dict[str, Any]]
                    ] = {}
                    for layer3_name, entry in nested_entries:
                        logical_id = f"{layer3_name}/{entry['path']}"
                        try:
                            _runtime_path, nested_path = (
                                reference_target(
                                runtime_name,
                                professional,
                                layer3_name,
                                entry,
                                )
                            )
                        except ValueError as exc:
                            errors.append(str(exc))
                            failed = True
                            break
                        if nested_path.name in {"index.md", "catalog.md"}:
                            forbidden["index_or_catalog_load_count"] += 1
                        nested_component_rows[(layer3_name, entry["path"])] = (
                            logical_id,
                            file_component("layer3_reference", nested_path),
                        )
                    if failed:
                        continue
                    nested_component_envelopes = [
                        [
                            nested_component_rows[(reference_owner, entry["path"])]
                            for reference_owner, entry in envelope
                        ]
                        for envelope in nested_envelopes
                    ]

                    for host, profile_path in (variants[profile],):
                        for professional_envelope in professional_envelopes:
                            for nested_envelope, nested_source_envelope in zip(
                                nested_component_envelopes,
                                nested_envelopes,
                                strict=True,
                            ):
                                selected_references = [
                                    (reference_owner, entry["path"])
                                    for reference_owner, entry in professional_envelope
                                ] + [
                                    (reference_owner, entry["path"])
                                    for reference_owner, entry in nested_source_envelope
                                ]
                                composition_path = (
                                    "analyzed"
                                    if owner == "engineering-brief"
                                    or budget_class == "analysis"
                                    else "direct"
                                )
                                reachability = (
                                    reference_context_admissibility_decisions(
                                        context_authority,
                                        references=selected_references,
                                        path=composition_path,
                                    )
                                )
                                if not reachability["reachable"]:
                                    inventory["path_excluded_composition_count"] += 1
                                    failure_id = reachability["failure_id"]
                                    path_exclusions = inventory["path_exclusions"]
                                    path_exclusions[failure_id] = (
                                        path_exclusions.get(failure_id, 0) + 1
                                    )
                                    if (
                                        composition_path == "direct"
                                        and professional == "backend-change-builder"
                                        and {
                                            "domain-object-identification",
                                            "filesystem-process-safety",
                                        }
                                        <= set(selected)
                                    ):
                                        required_coverage[
                                            "direct_false_worst_excluded"
                                        ] = True
                                    continue
                                carrier_fields = (
                                    context_authority["carrier_fields"][profile][
                                        "engineering-brief"
                                    ]
                                    if profile in {"task-agent", "review-agent"}
                                    and owner == "engineering-brief"
                                    else []
                                )
                                budget_task_id = (
                                    f"budget-envelope:{professional}:{profile}:{owner}"
                                )
                                direct_prior_results = (
                                    _direct_budget_assumption_prior_results(
                                        context_authority,
                                        selected_references,
                                        professional=professional,
                                        profile=profile,
                                        task_id=budget_task_id,
                                    )
                                    if owner == "main-control-agent"
                                    and profile in {"task-agent", "review-agent"}
                                    else None
                                )
                                staged_plan = reference_context_staged_plan(
                                    context_authority,
                                    references=selected_references,
                                    path=composition_path,
                                    profile=profile,
                                    selection_owner=owner,
                                    available_carrier_fields=carrier_fields,
                                    receipt_replayed=True,
                                    brief_current=owner == "engineering-brief",
                                    review_fresh=True,
                                    task_id=budget_task_id,
                                    brief_task_id=(
                                        budget_task_id
                                        if owner == "engineering-brief"
                                        else None
                                    ),
                                    target_scope=(
                                        f"budget-envelope:{professional}:{profile}"
                                        if owner == "main-control-agent"
                                        and profile in {"task-agent", "review-agent"}
                                        else None
                                    ),
                                    prior_results=direct_prior_results,
                                )
                                if not staged_plan["reachable"]:
                                    inventory["carrier_failure_count"] += 1
                                    errors.append(
                                        "admissible composition rejected a current "
                                        f"carrier for {professional}:{profile}:{owner}: "
                                        f"{staged_plan['failure_id']}"
                                    )
                                    continue
                                selected_union = {
                                    tuple(reference)
                                    for reference in staged_plan["selected_union"]
                                }
                                loaded_union = {
                                    tuple(reference)
                                    for reference in staged_plan["loaded_union"]
                                }
                                carried_union = {
                                    tuple(reference)
                                    for reference in staged_plan[
                                        "carried_predecessors"
                                    ]
                                }
                                receipt_rows = staged_plan[
                                    "required_output_receipts"
                                ]
                                receipt_union = {
                                    tuple(receipt["reference"])
                                    for receipt in receipt_rows
                                }
                                receipts_complete = all(
                                    isinstance(receipt.get("required_outputs"), list)
                                    and bool(receipt["required_outputs"])
                                    for receipt in receipt_rows
                                )
                                if selected_union != loaded_union:
                                    inventory[
                                        "dropped_reference_obligation_count"
                                    ] += 1
                                    errors.append(
                                        "admissible staged composition dropped a "
                                        f"Reference obligation for {professional}:"
                                        f"{profile}:{owner}"
                                    )
                                    continue
                                if (
                                    receipt_union != selected_union
                                    or not receipts_complete
                                ):
                                    inventory[
                                        "required_output_receipt_failure_count"
                                    ] += 1
                                    errors.append(
                                        "admissible staged composition dropped a "
                                        f"required-output receipt for {professional}:"
                                        f"{profile}:{owner}"
                                    )
                                    continue
                                inventory["maximum_selected_reference_count"] = max(
                                    inventory["maximum_selected_reference_count"],
                                    len(selected_union),
                                )
                                inventory["valid_carried_predecessor_count"] += len(
                                    carried_union
                                )
                                inventory["required_output_receipt_count"] += len(
                                    receipt_rows
                                )

                                professional_component_rows: dict[
                                    tuple[str, str], dict[str, Any]
                                ] = {}
                                reference_failed = False
                                for reference_owner, entry in professional_envelope:
                                    try:
                                        _runtime_path, reference_path = (
                                            reference_target(
                                            runtime_name,
                                            professional,
                                            reference_owner,
                                            entry,
                                            )
                                        )
                                    except ValueError as exc:
                                        errors.append(str(exc))
                                        reference_failed = True
                                        break
                                    professional_component_rows[
                                        (reference_owner, entry["path"])
                                    ] = file_component(
                                        "targeted_reference",
                                        reference_path,
                                    )
                                if reference_failed:
                                    continue
                                # Equality and receipt completeness have already
                                # been checked. Share the immutable union across
                                # stages and materialize lists only for reports.
                                ordered_union = tuple(sorted(selected_union))
                                for stage in staged_plan["stages"]:
                                    loaded_references = {
                                        tuple(reference)
                                        for reference in stage["loaded_references"]
                                    }
                                    carried_predecessors = {
                                        tuple(reference)
                                        for reference in stage[
                                            "carried_predecessors"
                                        ]
                                    }
                                    components = [
                                        file_component(
                                            "worker_prompt",
                                            profile_path,
                                        ),
                                        file_component("primary_skill", primary_path),
                                    ]
                                    loaded_paths: list[str] = [
                                        component["path"] for component in components
                                    ]
                                    for reference, component in (
                                        professional_component_rows.items()
                                    ):
                                        if reference not in loaded_references:
                                            continue
                                        components.append(component)
                                        loaded_paths.append(component["path"])
                                    components.extend(layer3_components)
                                    loaded_paths.extend(
                                        item["path"] for item in layer3_components
                                    )
                                    loaded_nested_logical_ids: list[str] = []
                                    for reference, (
                                        logical_id,
                                        component,
                                    ) in nested_component_rows.items():
                                        if reference not in loaded_references:
                                            continue
                                        components.append(component)
                                        loaded_paths.append(component["path"])
                                        loaded_nested_logical_ids.append(logical_id)
                                    components.append(capsule)
                                    loaded_paths.append(capsule["path"])
                                    inventory["candidate_composition_count"] += len(
                                        HOST_PROMPT_ROOTS
                                    )
                                    inventory["host_variant_dominated_count"] += (
                                        len(HOST_PROMPT_ROOTS) - 1
                                    )
                                    inventory["stage_measurement_count"] += 1
                                    component_score = sum(
                                        component["tokens"]
                                        for component in components
                                    )
                                    ordered_loaded = tuple(sorted(loaded_references))
                                    ordered_carried = tuple(sorted(carried_predecessors))
                                    equivalence_key = (
                                        professional,
                                        profile,
                                        owner,
                                        len(selected),
                                        len(foundations),
                                        len(domains),
                                        ordered_union,
                                        stage["stage"],
                                        ordered_loaded,
                                        ordered_carried,
                                    )
                                    render_signature = tuple(
                                        signature_part(component["kind"], component["sha256"])
                                        for component in components
                                    )
                                    candidate = {
                                        "component_score": component_score,
                                        "component_upper_bound": _component_upper_bound(
                                            components
                                        ),
                                        "render_signature": render_signature,
                                        "host": host,
                                        "runtime": runtime_name,
                                        "profile": profile,
                                        "selection_owner": owner,
                                        "professional_skill": professional,
                                        "selected_layer3": selected,
                                        "selected_layer3_references": sorted(
                                            loaded_nested_logical_ids
                                        ),
                                        "selected_reference_union": ordered_union,
                                        "loaded_reference_union": ordered_union,
                                        "stage": stage["stage"],
                                        "stage_loaded_references": ordered_loaded,
                                        "stage_carried_predecessors": ordered_carried,
                                        "stage_required_output_receipts": stage[
                                            "required_output_receipts"
                                        ],
                                        "carrier_validated": staged_plan[
                                            "carrier_validated"
                                        ],
                                        "foundation": foundations,
                                        "domain": domains,
                                        "loaded_paths": loaded_paths,
                                        "components": components,
                                    }
                                    loaded_reference_count = len(loaded_references)
                                    inventory[
                                        "maximum_loaded_reference_count"
                                    ] = max(
                                        inventory[
                                            "maximum_loaded_reference_count"
                                        ],
                                        loaded_reference_count,
                                    )
                                    if loaded_reference_count >= 4:
                                        inventory[
                                            "four_plus_reference_measurement_count"
                                        ] += 1
                                    current = canonical_candidates[
                                        budget_class
                                    ].get(equivalence_key)
                                    candidate_rank = (
                                        component_score,
                                        candidate["component_upper_bound"],
                                        render_signature,
                                    )
                                    current_rank = (
                                        (
                                            current["component_score"],
                                            current["component_upper_bound"],
                                            current["render_signature"],
                                        )
                                        if current is not None
                                        else None
                                    )
                                    if (
                                        current_rank is None
                                        or candidate_rank > current_rank
                                    ):
                                        canonical_candidates[budget_class][
                                            equivalence_key
                                        ] = candidate
                                    inventory[
                                        "upper_bound_dominated_count"
                                    ] += int(current is not None)

    dominance_frontier = _dominance_frontier_projection(
        canonical_candidates=canonical_candidates,
        authority=authority,
        control_projections=control_projections,
    )
    consumer_boundary = dominance_frontier["consumer_boundary"]
    if not consumer_boundary["projection_only"]:
        errors.append(
            "dominance frontier must remain eval-only; runtime/build consumer found"
        )
    exact_measurement_cache: dict[
        tuple[str, tuple[tuple[str, str], ...]],
        dict[str, Any],
    ] = {}
    for budget_class, candidates_by_class in canonical_candidates.items():
        for equivalence_key, candidate in _maximum_candidates(
            candidates_by_class, maxima, budget_class
        ):
            maximum = maxima[budget_class]
            if (
                maximum is not None
                and candidate["component_upper_bound"] <= maximum["tokens"]
            ):
                inventory["upper_bound_dominated_count"] += 1
                continue
            cache_key = (budget_class, candidate["render_signature"])
            measurement = exact_measurement_cache.get(cache_key)
            if measurement is None:
                measurement = _measure_context(
                    candidate["components"],
                    budget_class=budget_class,
                )
                exact_measurement_cache[cache_key] = measurement
                inventory["exact_measurement_count"] += 1
            result = {
                "tokens": measurement["total_tokens"],
                "sum_component_tokens": measurement["sum_component_tokens"],
                "component_upper_bound_tokens": candidate[
                    "component_upper_bound"
                ],
                "soft_target": measurement["soft_target"],
                "hard_ceiling": measurement["hard_ceiling"],
                "within_soft_target": measurement["within_soft_target"],
                "within_hard_ceiling": measurement["within_hard_ceiling"],
                "soft_margin_tokens": measurement["soft_margin_tokens"],
                "hard_margin_tokens": measurement["hard_margin_tokens"],
                "budget_signal": measurement["budget_signal"],
                "within_duplicate_budget": measurement[
                    "within_duplicate_budget"
                ],
                "route_obligations_preserved": True,
                "host": candidate["host"],
                "runtime": candidate["runtime"],
                "profile": candidate["profile"],
                "selection_owner": candidate["selection_owner"],
                "professional_skill": candidate["professional_skill"],
                "selected_layer3": candidate["selected_layer3"],
                "selected_layer3_references": candidate[
                    "selected_layer3_references"
                ],
                "selected_reference_union": list(map(list, candidate["selected_reference_union"])),
                "loaded_reference_union": list(map(list, candidate["loaded_reference_union"])),
                "stage": candidate["stage"],
                "stage_loaded_references": list(map(list, candidate["stage_loaded_references"])),
                "stage_carried_predecessors": list(map(list, candidate["stage_carried_predecessors"])),
                "stage_required_output_receipts": candidate[
                    "stage_required_output_receipts"
                ],
                "carrier_validated": candidate["carrier_validated"],
                "foundation": candidate["foundation"],
                "domain": candidate["domain"],
                "loaded_paths": candidate["loaded_paths"],
                "canonical_reduction_key": [
                    str(value) for value in equivalence_key
                ],
            }
            if maximum is None or result["tokens"] > maximum["tokens"]:
                maxima[budget_class] = result

    inventory["owner_surface_count"] = surface_count
    inventory["canonical_representative_count"] = sum(
        len(candidates) for candidates in canonical_candidates.values()
    )
    inventory["coverage_mapping_count"] = inventory[
        "candidate_composition_count"
    ]
    inventory["professional_reference_count"] = len(professional_reference_ids)
    inventory["nested_reference_count"] = len(nested_reference_ids)
    for name, covered in required_coverage.items():
        if not covered:
            errors.append(f"admissible composition coverage missing {name}")
    if forbidden["nearest_negative_leak_count"]:
        errors.append("admissible composition nearest-negative selection leaked")
    if forbidden["index_or_catalog_load_count"]:
        errors.append("admissible composition loaded an index or catalog")
    if forbidden["reference_conflict_leak_count"]:
        errors.append("admissible composition loaded conflicting References")
    for budget_class in ADMISSIBLE_BUDGET_CLASSES:
        maximum = maxima[budget_class]
        if maximum is None:
            errors.append(f"admissible composition lacks {budget_class} measurement")
            continue
        if not maximum["within_duplicate_budget"]:
            errors.append(
                f"admissible composition {budget_class} duplicate budget failed"
            )

    return {
        "contract": ADMISSIBLE_COMPOSITION_CONTRACT,
        "parallel_catalog": False,
        "source_scope": {
            "registries": [
                _relative(PROFESSIONAL_REGISTRY),
                _relative(FOUNDATION_REGISTRY),
                _relative(DOMAIN_REGISTRY),
            ],
            "selector_authority": (
                "scripts/validation_utils.py::layer3_selector_authority"
            ),
            "selector_consumer": (
                "scripts/validation_utils.py::"
                "layer3_selector_runtime_selection_receipt"
            ),
            "build_projection": "dist/*/.changeforge-build-manifest.json",
            "capsule_source": _relative(FIXTURES),
            "reference_reduction": (
                "every registry role-compatible non-index subset maps to a "
                "maximal legal selected union; independent References remain "
                "singleton resident stages and only reciprocal must-co-trigger "
                "components share residency"
            ),
            "canonical_reduction": (
                "professional/profile/owner, Layer 3 cardinality, "
                "Foundation/Domain shape, Professional Reference envelope, and "
                "nested Reference shape; each stratum retains the highest "
                "source-component token score"
            ),
        },
        "selector_authority_inventory": authority["inventory"],
        "inventory": inventory,
        "required_coverage": required_coverage,
        "max_by_budget_class": maxima,
        "dominance_frontier": dominance_frontier,
        "obligation_preservation": {
            "professional_preserved": all(
                maximum is not None and bool(maximum["professional_skill"])
                for maximum in maxima.values()
            ),
            "domain_authorization_preserved": all(
                maximum is not None
                and set(maximum["domain"])
                <= set(
                    authority["runtime_professionals"][
                        maximum["professional_skill"]
                    ]["domain_authorization"]
                )
                for maximum in maxima.values()
            ),
            "review_selection_independent": all(
                surface["selection_basis"] == "review-risk"
                for document in control_projections.values()
                for surface in document["selection_surfaces"]
                if surface["profile"] == "review-agent"
            ),
            "receipts_replayed": receipt_replay_count == surface_count,
            "route_once_input_only": True,
            "routing_classification_calls": 0,
            "staged_reference_obligations_preserved": (
                inventory["dropped_reference_obligation_count"] == 0
                and inventory["required_output_receipt_failure_count"] == 0
                and inventory["carrier_failure_count"] == 0
            ),
        },
        "forbidden_combinations": forbidden,
        "proof_limits": [
            "Historical 0..3 activation samples plus named engineering witnesses do not exhaust all legal Layer 3 subsets.",
            "Authoring render budgets are not live Host capacity; stage reads do not unload prior context.",
            "Selector equivalence classes use declarative positive and nearest-negative signals; the evaluator does not classify task prose.",
            "Reference subset coverage is a conservative role-compatible upper envelope; registry indexes and catalogs are forbidden and mode contracts remain isolated.",
            "Capsule contribution uses the largest validated checked-in fixture Capsule per budget class, not arbitrary future user prose.",
            "Every sampled legal render candidate maps to one source-derived reduction stratum; exact tokenization is memoized by ordered component fingerprint and applied to the highest component-token representative of every stratum.",
            "Sequenced Reference stages are source-owned; only canonically replayed engineering-brief Task/Review carriers may replace a predecessor body, while other owner surfaces conservatively co-load.",
            "Direct Task/Review prerequisite entries in budget envelopes are conservative budget assumptions, not empirical proof that a live task satisfied its prerequisite decisions.",
            "Reported maxima are exact for the deterministic canonical representatives; the full inventory count and dominance mapping remain available separately.",
        ],
        "errors": errors,
    }


def _budget_governance_report(
    *,
    mode: str,
    main_contexts: list[dict[str, Any]],
    dispatch_measurements: list[dict[str, Any]],
    admissible_context_compositions: dict[str, Any],
) -> dict[str, Any]:
    if mode not in {"calibration", "conformance"}:
        raise ValueError("rendered context mode must be calibration or conformance")

    populations: dict[str, dict[str, int | None]] = {
        "main": _token_distribution(
            [measurement["total_tokens"] for measurement in main_contexts]
        ),
        "utility": _token_distribution(
            [
                measurement["total_tokens"]
                for measurement in dispatch_measurements
                if measurement["budget_class"] == "utility"
            ]
        ),
    }
    dominance_rows = admissible_context_compositions["dominance_frontier"][
        "budget_classes"
    ]
    for budget_class in ADMISSIBLE_BUDGET_CLASSES:
        populations[budget_class] = dominance_rows[budget_class][
            "token_distribution"
        ]

    maxima: dict[str, dict[str, Any] | None] = {
        "main": max(
            main_contexts,
            key=lambda measurement: measurement["total_tokens"],
            default=None,
        ),
        "utility": max(
            (
                measurement
                for measurement in dispatch_measurements
                if measurement["budget_class"] == "utility"
            ),
            key=lambda measurement: measurement["total_tokens"],
            default=None,
        ),
        **admissible_context_compositions["max_by_budget_class"],
    }
    advisories: list[dict[str, Any]] = []
    hard_overages: list[dict[str, Any]] = []
    for budget_class in CONTEXT_BUDGET_LIMITS:
        maximum = maxima.get(budget_class)
        if maximum is None:
            continue
        tokens = maximum.get("total_tokens", maximum.get("tokens"))
        if not isinstance(tokens, int):
            continue
        limit = CONTEXT_BUDGET_LIMITS[budget_class]
        if tokens > limit["soft_target"]:
            advisories.append(
                {
                    "budget_class": budget_class,
                    "tokens": tokens,
                    "soft_target": limit["soft_target"],
                    "overage_tokens": tokens - limit["soft_target"],
                }
            )
        if tokens > limit["hard_ceiling"]:
            hard_overages.append(
                {
                    "budget_class": budget_class,
                    "tokens": tokens,
                    "hard_ceiling": limit["hard_ceiling"],
                    "overage_tokens": tokens - limit["hard_ceiling"],
                }
            )

    distributions = {
        budget_class: populations[budget_class]
        for budget_class in CONTEXT_BUDGET_LIMITS
    }
    dominance_frontier = admissible_context_compositions["dominance_frontier"]
    main_utility_rows = _main_utility_selection_rows(
        main_contexts,
        dispatch_measurements,
    )
    population_identity = {
        "admissible_composition_candidates": {
            "budget_classes": list(ADMISSIBLE_BUDGET_CLASSES),
            "mapping_row_count": dominance_frontier["mapping_row_count"],
            "mapping_digest": dominance_frontier["mapping_digest"],
        },
        "main_and_utility_candidates": main_utility_rows,
    }
    selection_count = sum(
        int(distribution["count"] or 0) for distribution in distributions.values()
    )
    bound_selection_count = (
        dominance_frontier["mapping_row_count"] + len(main_utility_rows)
    )
    if bound_selection_count != selection_count:
        raise ValueError(
            "selection identity coverage does not match measured valid-candidate count: "
            f"bound={bound_selection_count}, measured={selection_count}"
        )
    return {
        "mode": mode,
        "source": "src/control-model/core-contracts.json#/context_budget_contract",
        "policy_status": CONTEXT_BUDGET_MODEL["policy_status"],
        "soft_targets": {
            key: value["soft_target"]
            for key, value in CONTEXT_BUDGET_LIMITS.items()
        },
        "hard_ceilings": {
            key: value["hard_ceiling"]
            for key, value in CONTEXT_BUDGET_LIMITS.items()
        },
        "selection_contract": {
            "otherwise_valid_candidates_only": True,
            "budget_applied_to_candidate_selection": False,
            "budget_applied_to_frontier": False,
            "soft_target_applied_to_exit": False,
            "hard_ceiling_applied_to_exit": mode == "conformance",
            "selection_count": selection_count,
            "selection_identity_sha256": _calibration_selection_identity(
                population_identity,
                CONTEXT_BUDGET_MODEL,
            ),
            "identity_excludes_budget_fields": ["soft_target", "hard_ceiling"],
        },
        "distributions": distributions,
        "growth_distributions": {
            budget_class: _unavailable_growth_distribution()
            for budget_class in CONTEXT_BUDGET_LIMITS
        },
        "growth_advisories": advisories,
        "hard_ceiling_overages": hard_overages,
        "conformance_failures": hard_overages if mode == "conformance" else [],
        "duplicate_rule_token_ratio_max": DUPLICATE_TOKEN_RATIO_MAX,
    }


def evaluate(mode: str = "conformance") -> dict[str, Any]:
    errors: list[str] = []
    try:
        document = json.loads(FIXTURES.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read trajectory fixture {FIXTURES}: {exc}") from exc
    if not isinstance(document, dict):
        raise ValueError("trajectory fixture root must be a mapping")
    if document.get("schema_version") != FIXTURE_SCHEMA_VERSION:
        raise ValueError(
            f"trajectory fixture schema_version must be {FIXTURE_SCHEMA_VERSION}"
        )
    cases = _fixture_cases(document)
    expected_case_ids = {str(case.get("id") or "") for _group, case in cases}
    lightweight = json.loads(LIGHTWEIGHT_REPORT.read_text())
    if lightweight.get("status") != "pass" or lightweight.get("errors") != [] or {
        row["id"] for row in lightweight.get("cases", [])
    } != expected_case_ids:
        raise ValueError("current passing lightweight cases are required")
    runtime_manifest = _load_runtime_manifest(errors)
    if runtime_manifest is None:
        raise ValueError("the Runtime build manifest is required")

    prompt_tokens = count_o200k_base_tokens(CONTROL_PROMPT.read_text(encoding="utf-8"))
    main_contexts: list[dict[str, Any]] = []
    for host in HOST_PROMPT_ROOTS:
        profile_path = _profile_path(host, "engineering-control-plane", "main-control-agent")
        if not profile_path.is_file():
            errors.append(f"missing role prompt {_relative(profile_path)}")
            continue
        for runtime_name in (RUNTIME_NAME,):
            _validate_profile_digest(
                host,
                "main-control-agent",
                profile_path,
                errors,
            )
            control_skill = DIST_SKILLS / runtime_name / "engineering-control-plane" / "SKILL.md"
            if not control_skill.is_file():
                errors.append(f"missing built Control Skill {_relative(control_skill)}")
                continue
            measurement = _measure_context(
                [
                    _file_component("control_prompt", profile_path),
                    _file_component("control_skill", control_skill),
                ],
                budget_class="main",
            )
            measurement.update(
                {
                    "host": host,
                    "runtime": runtime_name,
                    "control_prompt_tokens": prompt_tokens,
                    "control_prompt_accounting": (
                        "counted once from the built control prompt"
                    ),
                }
            )
            if not measurement["within_duplicate_budget"]:
                errors.append(
                    f"main:{host}:{runtime_name} duplicate ratio "
                    f"{measurement['duplicate_rule_token_ratio']:.3f} exceeds "
                    f"{DUPLICATE_TOKEN_RATIO_MAX:.2f}"
                )
            main_contexts.append(measurement)

    case_results: list[dict[str, Any]] = []
    fixture_layer3_reference_ids: list[str] = []
    dispatch_count = 0
    measurement_count = 0
    for fixture_group, case in cases:
        case_id = str(case.get("id") or "")
        if not case_id:
            errors.append(f"{fixture_group} fixture has no id")
            continue
        steps = case.get("steps")
        if not isinstance(steps, list):
            errors.append(f"{case_id}: steps must be a list")
            continue
        dispatch_results: list[dict[str, Any]] = []
        for index, raw_step in enumerate(steps):
            if not isinstance(raw_step, dict) or raw_step.get("action") != "dispatch":
                continue
            dispatch_count += 1
            step_errors = _dispatch_metadata_errors(
                case_id, index, raw_step, steps
            )
            step_errors.extend(
                _layer3_reference_registry_errors(
                    case_id, index, raw_step
                )
            )
            errors.extend(step_errors)
            if step_errors:
                continue
            role = str(raw_step.get("profile"))
            primary = str(raw_step.get("primary_skill") or "")
            resolved_handoff, canonical_capsule = resolve_fixture_capsule_contract(
                raw_step, professional_root=FIXTURE_HOST_SKILLS_ROOT / primary
            )
            layer3_unresolved = bool(resolved_handoff["layer3_unresolved"])
            layer3 = list(resolved_handoff["selected_layer3"])
            layer3_references = resolved_handoff["layer3_references"]
            if "utility_capsule" in raw_step:
                layer3_references = []
            fixture_layer3_reference_ids.extend(
                str(logical_id) for logical_id in (layer3_references or [])
            )
            references = resolved_handoff["professional_references"]
            unresolved_owners = list(resolved_handoff["unresolved_reference_owners"])
            resolved_mode = resolved_handoff["mode"]
            mode_unresolved = bool(resolved_handoff["mode_unresolved"])
            reference_selection_complete = bool(
                resolved_handoff["reference_selection_complete"]
            )
            if layer3_unresolved:
                errors.append(
                    f"{case_id}: dispatch step {index}: Layer 3 selection remains unresolved; "
                    "selector-index context is incomplete"
                )
            if unresolved_owners:
                errors.append(
                    f"{case_id}: dispatch step {index}: Reference body selection remains unresolved "
                    f"for {', '.join(unresolved_owners)}; owner-index context is incomplete")
            budget_class = _budget_class(
                raw_step,
                str(case.get("kind") or ""),
                steps,
            )
            for host in HOST_PROMPT_ROOTS:
                profile_path = _profile_path(host, primary, role)
                if not profile_path.is_file():
                    errors.append(f"missing role prompt {_relative(profile_path)}")
                    continue
                for runtime_name in (RUNTIME_NAME,):
                    _validate_profile_digest(
                        host,
                        role,
                        profile_path,
                        errors,
                    )
                    components = [_file_component("worker_prompt", profile_path)]
                    manifest = runtime_manifest
                    if primary:
                        primary_path = DIST_SKILLS / runtime_name / primary / "SKILL.md"
                        if not primary_path.is_file():
                            errors.append(f"missing primary Skill {_relative(primary_path)}")
                            continue
                        components.append(_file_component("primary_skill", primary_path))
                        if layer3_unresolved:
                            selector_path = (
                                primary_path.parent
                                / "references/runtime/selector.json"
                            )
                            if (
                                selector_path.is_symlink()
                                or not selector_path.is_file()
                            ):
                                errors.append(
                                    f"{case_id}: dispatch step {index}: missing or symlinked "
                                    f"Layer 3 selector {_relative(selector_path)}"
                                )
                                continue
                            components.append(
                                _file_component("layer3_selector", selector_path)
                            )
                        reference_failed = False
                        for owner in unresolved_owners:
                            try:
                                _runtime_reference_partition(primary_path.parent, primary, owner)
                            except ValueError as exc:
                                errors.append(f"{case_id}: dispatch step {index}: {exc}")
                                reference_failed = True
                                break
                            components.append(_file_component("reference_index",
                                primary_path.parent / "references/runtime/reference-records" / f"{owner}.json"))
                        if reference_failed:
                            continue
                        for reference in references or []:
                            try:
                                record, reference_path = (
                                    _runtime_reference_record_and_target(
                                        DIST_SKILLS / runtime_name / primary,
                                        primary,
                                        reference,
                                    )
                                )
                            except ValueError as exc:
                                errors.append(f"{case_id}: dispatch step {index}: {exc}")
                                reference_failed = True
                                break
                            if (
                                record.get("type") == "index"
                                or role not in record.get("required_by", [])
                            ):
                                errors.append(
                                    f"{case_id}: dispatch step {index}: Reference {reference!r} "
                                    f"is index or unauthorized for {role}"
                                )
                                reference_failed = True
                                break
                            if not reference_path.is_file():
                                errors.append(
                                    f"{case_id}: dispatch step {index} missing reference "
                                    f"{_relative(reference_path)}"
                                )
                                reference_failed = True
                                break
                            reference_kind = (
                                "mode_reference"
                                if primary == "engineering-change-analysis"
                                and reference == MODE_REFERENCES.get(resolved_mode)
                                else "targeted_reference"
                            )
                            components.append(_file_component(reference_kind, reference_path))
                        if reference_failed:
                            continue
                        layer3_failed = False
                        for name in layer3:
                            try:
                                layer3_path = _layer3_path(
                                    runtime_name, primary, str(name), manifest
                                )
                            except ValueError as exc:
                                errors.append(f"{case_id}: dispatch step {index}: {exc}")
                                layer3_failed = True
                                break
                            if not layer3_path.is_file():
                                errors.append(
                                    f"{case_id}: dispatch step {index} missing Layer 3 artifact "
                                    f"{_relative(layer3_path)}"
                                )
                                layer3_failed = True
                                break
                            components.append(_file_component("layer3", layer3_path))
                        if layer3_failed:
                            continue
                        layer3_reference_failed = False
                        for record_path in layer3_references or []:
                            try:
                                record, nested_path = (
                                    _runtime_reference_record_and_target(
                                    DIST_SKILLS / runtime_name / primary,
                                    primary,
                                    str(record_path),
                                    )
                                )
                            except ValueError as exc:
                                errors.append(f"{case_id}: dispatch step {index}: {exc}")
                                layer3_reference_failed = True
                                break
                            if (
                                record.get("type") == "index"
                                or role not in record.get("required_by", [])
                            ):
                                errors.append(
                                    f"{case_id}: dispatch step {index}: Layer 3 Reference "
                                    f"{record_path!r} is index or unauthorized for {role}"
                                )
                                layer3_reference_failed = True
                                break
                            if not nested_path.is_file() or _uses_symlink(
                                nested_path, DIST_SKILLS / runtime_name
                            ):
                                errors.append(
                                    f"{case_id}: dispatch step {index} missing or symlinked "
                                    f"Layer 3 Reference {_relative(nested_path)}"
                                )
                                layer3_reference_failed = True
                                break
                            components.append(
                                _file_component("layer3_reference", nested_path)
                            )
                        if layer3_reference_failed:
                            continue
                    components.append(
                        _component(
                            "dispatch_capsule",
                            f"fixture:{case_id}:step:{index}:canonical-capsule",
                            canonical_capsule,
                        )
                    )
                    measurement = _measure_context(
                        components,
                        budget_class=budget_class,
                    )
                    measurement.update(
                        {
                            "host": host,
                            "runtime": runtime_name,
                            "step": index,
                            "role": role,
                            "mode": resolved_mode,
                            "mode_unresolved": mode_unresolved,
                            "primary_skill": primary or None,
                            "layer3_unresolved": layer3_unresolved,
                            "layer3_skills": None if layer3_unresolved else [str(item) for item in layer3],
                            "layer3_references": layer3_references,
                            "loaded_layer3_reference_count": len(layer3_references or []),
                            "loaded_layer3_reference_logical_ids": [
                                str(item) for item in layer3_references or []
                            ],
                            "professional_references": references,
                            "unresolved_reference_owners": unresolved_owners,
                            "reference_selection_complete": reference_selection_complete,
                            "canonical_capsule_tokens": count_o200k_base_tokens(
                                canonical_capsule
                            ),
                        }
                    )
                    if not measurement["within_duplicate_budget"]:
                        errors.append(
                            f"{case_id}:step:{index}:{host}:{runtime_name} duplicate ratio "
                            f"{measurement['duplicate_rule_token_ratio']:.3f} exceeds "
                            f"{DUPLICATE_TOKEN_RATIO_MAX:.2f}"
                        )
                    dispatch_results.append(measurement)
                    measurement_count += 1
        case_results.append(
            {
                "id": case_id,
                "fixture_group": fixture_group,
                "dispatch_count": sum(
                    isinstance(step, dict) and step.get("action") == "dispatch"
                    for step in steps
                ),
                "measurements": dispatch_results,
            }
        )

    discovery = _discovery_metadata(RUNTIME_NAME, errors)
    all_dispatch_measurements = [
        item
        for case in case_results
        for item in case["measurements"]
    ]
    max_by_class: dict[str, dict[str, Any] | None] = {}
    for budget_class in ("analysis", "task", "analyzed_task", "review", "utility"):
        candidates = [
            item for item in all_dispatch_measurements if item["budget_class"] == budget_class
        ]
        maximum = max(candidates, key=lambda item: item["total_tokens"], default=None)
        max_by_class[budget_class] = _maximum_summary(
            maximum,
            include_dispatch=True,
        )
    max_main = max(main_contexts, key=lambda item: item["total_tokens"], default=None)
    duplicate_candidates = [*main_contexts, *all_dispatch_measurements]
    max_duplicate = max(
        duplicate_candidates,
        key=lambda item: item["duplicate_rule_token_ratio"],
        default=None,
    )
    duplicate_block_examples = (
        list(max_duplicate.get("duplicate_blocks", []))[:10]
        if max_duplicate
        else []
    )
    admissible_context_compositions = _evaluate_admissible_context_compositions(
        cases=cases,
        runtime_manifests={RUNTIME_NAME: runtime_manifest},
    )
    errors.extend(admissible_context_compositions["errors"])
    trajectory_focus_cases = (
        ("same_worker_supplemental_revoke", "same-worker-midtask-references-and-revoke-preserve"),
        ("same_worker_supplemental_prereq_review", "same-worker-integration-prereq-and-reapprove-same-name"),
        ("unchanged_reuse_resume", "branch-fix-post-resume-evidence-change"),
        ("unchanged_reuse_and_new_independent_task", "branch-fix-companion-append-and-same-path-contract-change"),
        ("narrowed_replacement_independent_task", "branch-fix-docs-only-remaining-after-narrowing"),
    )
    cases_by_id = {
        str(case.get("id") or ""): case
        for _group, case in cases
        if isinstance(case, dict) and case.get("id")
    }
    trajectory_received_context: dict[str, Any] = {
        "contract": TRAJECTORY_RECEIVED_CONTEXT_CONTRACT,
        "tokenizer": "o200k_base",
        "measurement_kind": "deterministic-rendered-estimate",
        "is_live_host_usage": False,
        "re_dispatched_for_counting": False,
        "required_materials_truncated": False,
        "revocation_refunds_historical_cost": False,
        "limitations": list(TRAJECTORY_COST_LIMITATIONS),
        "scenarios": {},
    }
    for scenario_key, target_case_id in trajectory_focus_cases:
        target_case = cases_by_id.get(target_case_id)
        if target_case is None:
            continue
        try:
            trajectory_received_context["scenarios"][scenario_key] = (
                measure_trajectory_received_context(
                    target_case,
                    host="codex",
                    runtime_name=RUNTIME_NAME,
                    runtime_manifest=runtime_manifest,
                )
            )
        except ValueError as exc:
            errors.append(
                f"trajectory received context {target_case_id}: {exc}"
            )
    budget_governance = _budget_governance_report(
        mode=mode,
        main_contexts=main_contexts,
        dispatch_measurements=all_dispatch_measurements,
        admissible_context_compositions=admissible_context_compositions,
    )
    component_catalog = _compact_component_catalog(duplicate_candidates)
    errors.extend(
        f"{item['budget_class']} context maximum {item['tokens']} exceeds Core hard ceiling {item['hard_ceiling']}"
        for item in budget_governance["conformance_failures"]
    )
    return {
        "schema_version": 2,
        "status": "pass" if not errors else "fail",
        "evidence_scope": "deterministic-rendered-artifacts",
        "assignment_host": {
            "scope": "simulated-installed-host",
            "skills_root": str(FIXTURE_HOST_SKILLS_ROOT),
            "source_skills_root": "dist/universal/skills/recommended",
            "mapping": "same Primary and verbatim Professional-relative path",
        },
        "compiled_layer3_format": COMPILED_LAYER3_FORMAT,
        "tokenizer": "o200k_base",
        "limitations": list(LIMITATIONS),
        "runtime": RUNTIME_NAME,
        "hosts": list(HOST_PROMPT_ROOTS),
        "budget_governance": budget_governance,
        "fixture_count": len(case_results),
        "fixture_schema_version": document.get("schema_version"),
        "dispatch_count": dispatch_count,
        "measurement_count": measurement_count,
        "main_contexts": main_contexts,
        "discovery_metadata": discovery,
        "component_catalog": component_catalog,
        "cases": case_results,
        "trajectory_received_context": trajectory_received_context,
        "admissible_context_compositions": admissible_context_compositions,
        "aggregate": {
            "max_main": (
                _maximum_summary(max_main, include_dispatch=False)
            ),
            "max_by_budget_class": max_by_class,
            "max_duplicate_rule_token_ratio": (
                max_duplicate["duplicate_rule_token_ratio"] if max_duplicate else None
            ),
            "duplicate_rule_token_ratio_margin": (
                round(
                    DUPLICATE_TOKEN_RATIO_MAX
                    - max_duplicate["duplicate_rule_token_ratio"],
                    6,
                )
                if max_duplicate
                else None
            ),
            "max_discovery_metadata_tokens": max(
                (discovery["tokens"],), default=None
            ),
            "loaded_layer3_reference_count": len(fixture_layer3_reference_ids),
            "measured_layer3_reference_component_count": sum(
                item.get("loaded_layer3_reference_count", 0)
                for item in all_dispatch_measurements
            ),
            "loaded_layer3_reference_logical_ids": sorted(
                set(fixture_layer3_reference_ids)
            ),
            "duplicate_block_examples_from_max_ratio_context": duplicate_block_examples,
        },
        "errors": errors,
    }


def _write_reports(report, *, release_projection=False, reports_dir=None):
    reports_dir = REPORT_JSON.parent if reports_dir is None else reports_dir
    out_json, out_md = report_output_paths(reports_dir, REPORT_JSON.name, REPORT_MD.name)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, indent=2) + "\n")
    if release_projection:
        out_md.write_text("# Rendered Instruction Context\n\nStatus: " + report["status"] + "\n\n" +
                          "\n".join("- " + item for item in report["limitations"]) + "\n")


def _args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("conformance", "calibration"), default="conformance")
    parser.add_argument("--release-projection", action="store_true")
    parser.add_argument("--reports-dir", type=Path, default=REPORT_JSON.parent)
    return parser.parse_args(argv)


def main(argv=None):
    args = _args(argv)
    with _subject_configuration(ROOT, FIXTURES, args.reports_dir / LIGHTWEIGHT_REPORT.name):
        try:
            report = evaluate(args.mode)
        except (ValueError, OSError) as exc:
            print(f"eval-rendered-context-budget: ERROR: {exc}", file=sys.stderr)
            return 1
    _write_reports(report, release_projection=args.release_projection, reports_dir=args.reports_dir)
    for error in report["errors"]:
        print(f"eval-rendered-context-budget: ERROR: {error}", file=sys.stderr)
    print(f"eval-rendered-context-budget: {report['dispatch_count']} dispatches, {len(report['hosts'])} hosts: {report['status']}")
    return int(bool(report["errors"]))


if __name__ == "__main__":
    raise SystemExit(main())
