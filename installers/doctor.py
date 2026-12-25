#!/usr/bin/env python3
"""Inspect a hookless rd-skills installation."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from changeforge_install import (
    add_agent_argument,
    project_owners,
    project_operation,
    RUNTIME_SKILL_COUNT,
    SCOPES,
    InstallError,
    classify_installed_manifest,
    control_skill_artifact_issues,
    legacy_residue_paths,
    product_next_step_lines,
    read_manifest,
    resolve_source_profile_dir,
    resolve_targets,
    source_version,
    validated_built_core_model,
    validate_role_prompts,
    validate_managed_artifact_paths,
    validate_openai_bundles,
    validate_runtime_asset_bundles,
)


def _print_success(
    agent: str,
    next_step: tuple[str, ...] | None = None,
) -> None:
    if agent == "openai-api":
        print("✓ rd-skills package found")
        print("✓ expected package contents found")
        print("✓ package healthy")
    else:
        print("✓ rd-skills installed")
        print("✓ expected configuration found")
        print("✓ installation healthy")
    print()
    if agent == "openai-api":
        print(
            "Doctor verifies package artifacts. It does not prove a real host "
            "loaded rd-skills."
        )
    else:
        print(
            "Doctor verifies installation artifacts. It does not prove your AI "
            "coding tool loaded rd-skills."
        )
    print()
    print("Next:")
    for line in next_step or product_next_step_lines(agent):
        print(line)


def main() -> int:
    parser = argparse.ArgumentParser(description="Check rd-skills installation health.")
    add_agent_argument(parser)
    parser.add_argument("--scope", choices=SCOPES, required=True)
    parser.add_argument("--target", type=Path)
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Show inventory and source binding details.",
    )
    args = parser.parse_args()
    try:
        with project_operation(args.agent, args.scope, args.target, False):
            return _doctor(args)
    except (InstallError, OSError) as exc:
        print(f"doctor: ERROR: {exc}", file=sys.stderr)
        return 1


def _doctor(args: argparse.Namespace) -> int:
    next_step = product_next_step_lines(args.agent)
    if args.agent == "openai-api":
        source = resolve_source_profile_dir(args.agent, args.scope)
        validate_openai_bundles(source)
        if args.verbose:
            print(f"doctor: source binding package_root={source}")
        _print_success(args.agent, next_step)
        return 0
    targets = resolve_targets(args.agent, args.scope, args.target)
    manifest = read_manifest(targets.skills)
    owners = project_owners(manifest, args.agent, args.scope, args.target)
    if owners:
        manifest = owners.get(args.agent)
    issues: list[str] = []
    if manifest is None:
        if owners:
            issues.append(
                f"{args.agent} is not registered as an owner in {targets.skills} "
                f"(installed owners: {', '.join(sorted(owners))})"
            )
        else:
            issues.append(f"missing install manifest in {targets.skills}")
    else:
        classified = classify_installed_manifest(
            manifest,
            agent=args.agent,
            scope=args.scope,
            targets=targets,
        )
        installed_skills = set(classified.skill_names)
        installed_files = set(classified.profile_files)
        validate_managed_artifact_paths(
            targets,
            installed_skills,
            installed_files,
        )
        if classified.migration_required:
            print("doctor: issues")
            print(
                f"- migration required: installed legacy {classified.profile} "
                "profile must be upgraded to the single runtime"
            )
            return 1
        validate_role_prompts(targets.skills)
        validate_runtime_asset_bundles(targets.skills, manifest)
        if manifest.get("source_version") != source_version():
            issues.append("installed source version differs from current source")
        expected_core_model = validated_built_core_model(
            args.agent, args.scope
        )
        if manifest.get("core_model") != expected_core_model:
            issues.append(
                "installed core model digest does not match the validated build"
            )
        issues.extend(
            control_skill_artifact_issues(
                targets.skills,
                resolve_source_profile_dir(args.agent, args.scope),
            )
        )
        if len(installed_skills) != RUNTIME_SKILL_COUNT:
            issues.append(
                f"installed manifest must contain {RUNTIME_SKILL_COUNT} Skills, "
                f"found {len(installed_skills)}"
            )
        for name in sorted(installed_skills):
            if not (targets.skills / name / "SKILL.md").is_file():
                issues.append(f"missing installed Skill {name}")
    for path in legacy_residue_paths(args.agent, args.scope, args.target, targets.skills):
        issues.append(f"legacy pre-hookless residue remains: {path}")
    if issues:
        print("doctor: issues")
        for issue in issues:
            print(f"- {issue}")
        return 1
    if args.verbose:
        print(
            "doctor: installed inventory "
            f"Skills={len(installed_skills)}"
        )
        core_model = manifest.get("core_model") if manifest is not None else None
        core_digest = (
            core_model.get("sha256", "missing")
            if isinstance(core_model, dict)
            else "missing"
        )
        print(
            "doctor: source binding "
            f"source_version={manifest.get('source_version') if manifest else 'missing'} "
            f"core_model_sha256={core_digest}"
        )
        print("doctor: installed role prompts match current sources")
    _print_success(args.agent, next_step)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
