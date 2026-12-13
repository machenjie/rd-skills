#!/usr/bin/env python3
"""Uninstall rd-skills-managed Skills."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from changeforge_install import (
    add_agent_argument,
    project_owners,
    project_operation,
    leave_shared_project,
    changed_artifacts,
    apply_project_changes,
    SCOPES,
    InstallError,
    classify_installed_manifest,
    cleanup_legacy_residue,
    read_manifest,
    retired_profile_files,
    retired_profile_changes,
    remove_installed,
    resolve_targets,
    validate_managed_artifact_paths,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Uninstall rd-skills-managed artifacts.")
    add_agent_argument(parser)
    parser.add_argument("--scope", choices=SCOPES, required=True)
    parser.add_argument("--target", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    try:
        with project_operation(args.agent, args.scope, args.target, args.dry_run):
            return _uninstall(args)
    except (InstallError, OSError) as exc:
        print(f"uninstall: ERROR: {exc}", file=sys.stderr)
        return 1


def preview_last_shared_project_removal(agent: str, target: Path) -> None:
    """Check the final removal after the other selected owner has left."""
    args = argparse.Namespace(agent=agent, scope="project", target=target, dry_run=True)
    _uninstall(args, remove_shared_peer=True)


def _uninstall(args: argparse.Namespace, *, remove_shared_peer: bool = False) -> int:
    if args.agent == "openai-api":
        print("uninstall: openai-api uses build output only")
        return 0
    targets = resolve_targets(args.agent, args.scope, args.target)
    manifest = read_manifest(targets.skills)
    owners = project_owners(manifest, args.agent, args.scope, args.target)
    if remove_shared_peer:
        manifest = owners.get(args.agent)
    elif set(owners) - {args.agent}:
        leave_shared_project(args.agent, owners, targets, args.dry_run)
        return 0
    if manifest is None:
        skills: set[str] = set()
        profiles: set[str] = set()
    else:
        classified = classify_installed_manifest(
            manifest,
            agent=args.agent,
            scope=args.scope,
            targets=targets,
        )
        skills = set(classified.skill_names)
        profiles = retired_profile_files(targets, manifest)
    validate_managed_artifact_paths(targets, skills, profiles)
    legacy = cleanup_legacy_residue(args.agent, args.scope, args.target, targets.skills, args.dry_run)
    if args.dry_run:
        print(f"uninstall: dry run; would remove {len(skills)} Skill(s) and {len(legacy) + len(profiles)} legacy artifact(s)")
        return 0
    if manifest and (args.agent == "antigravity" or (args.agent == "codex" and args.scope == "project")):
        files = changed_artifacts(targets.skills, skills, None)
        files.update(retired_profile_changes(targets, profiles))
        apply_project_changes(targets, files, None)
    else:
        remove_installed(targets, skills, profiles, False)
    print(f"uninstall: removed {len(skills)} Skill(s)")
    if legacy or profiles:
        print(f"uninstall: removed {len(legacy) + len(profiles)} legacy artifact(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
