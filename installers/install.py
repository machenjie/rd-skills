#!/usr/bin/env python3
"""Install built hookless rd-skills Skills."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from changeforge_install import (
    add_agent_argument,
    project_owners,
    project_operation,
    SHARED_PROJECT_AGENTS,
    shared_install,
    changed_artifacts,
    apply_project_changes,
    SCOPES,
    InstallError,
    backup_existing,
    cleanup_legacy_residue,
    classify_installed_manifest,
    find_unmanaged_conflicts,
    list_skill_dirs,
    retired_profile_files,
    retired_profile_changes,
    legacy_residue_paths,
    make_manifest,
    managed_skill_names,
    read_manifest,
    replace_skills,
    resolve_source_profile_dir,
    resolve_targets,
    validate_built_source,
    validate_install_path_separation,
    validate_managed_artifact_paths,
    validate_openai_bundles,
    write_json,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Install built hookless rd-skills artifacts.")
    add_agent_argument(parser)
    parser.add_argument("--scope", choices=SCOPES)
    parser.add_argument("--target", type=Path, help="Project root, or explicit user/admin Skill directory.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--backup", action="store_true")
    args = parser.parse_args()

    try:
        with project_operation(args.agent, args.scope, args.target, args.dry_run):
            return _install(args)
    except (InstallError, OSError) as exc:
        print(f"install: ERROR: {exc}", file=sys.stderr)
        return 1


def preview_shared_project_reinstall(agent: str, target: Path) -> None:
    """Check a project reinstall whose two known owners will both be removed."""
    args = argparse.Namespace(agent=agent, scope="project", target=target, dry_run=True, force=False, backup=False)
    _install(args, replace_shared_project=True)


def _install(args: argparse.Namespace, *, replace_shared_project: bool = False) -> int:
    scope = args.scope or ("project" if args.agent == "openai-api" else None)
    if scope is None:
        raise InstallError("--scope is required for runtime installs")
    source = resolve_source_profile_dir(args.agent, scope)
    if args.agent == "openai-api":
        count = validate_openai_bundles(source)
        print(f"install: {count} runtime zip(s) are available in {source}")
        return 0
    targets = resolve_targets(args.agent, scope, args.target)
    validate_install_path_separation(source, targets)
    validate_built_source(source)
    skill_names = {path.name for path in list_skill_dirs(source)}
    old = read_manifest(targets.skills)
    owners = project_owners(old, args.agent, scope, args.target)
    if replace_shared_project and owners:
        # The shared manifest already proves that both owners claim the same Skills.
        old_skills = managed_skill_names(next(iter(owners.values())))
        old_profiles = retired_profile_files(targets, owners.get(args.agent))
    elif set(owners) - {args.agent}:
        shared_install(args.agent, owners, targets, source,
                       backup=args.backup, dry_run=args.dry_run)
        return 0
    elif old is None:
        old_skills: set[str] = set()
        old_profiles: set[str] = set()
    else:
        classified = classify_installed_manifest(
            old,
            agent=args.agent,
            scope=scope,
            targets=targets,
        )
        old_skills = set(classified.skill_names)
        old_profiles = retired_profile_files(targets, old)
    validate_managed_artifact_paths(
        targets,
        skill_names | old_skills,
        old_profiles,
    )
    conflicts = find_unmanaged_conflicts(targets.skills, skill_names, old_skills)
    if conflicts and not args.force:
        raise InstallError(
            "target contains unmanaged rd-skills-named artifacts: "
            + ", ".join(sorted(set(conflicts)))
        )
    legacy_paths = legacy_residue_paths(args.agent, scope, args.target, targets.skills)
    backup = backup_existing(
        targets,
        skill_names | old_skills,
        old_profiles,
        "install",
        args.dry_run,
        legacy_paths,
    ) if args.backup else None
    removed = cleanup_legacy_residue(args.agent, scope, args.target, targets.skills, args.dry_run)
    manifest = make_manifest(
        agent=args.agent,
        scope=scope,
        targets=targets,
        source_dir=source,
        backup_path=backup,
    )
    if args.dry_run:
        print(f"install: dry run; would install {len(skill_names)} Skill(s) to {targets.skills}")
        print(f"install: dry run; would remove {len(removed) + len(old_profiles)} legacy artifact(s)")
        return 0
    if old_profiles or args.agent == "antigravity" or (args.agent in SHARED_PROJECT_AGENTS and scope == "project"):
        files = changed_artifacts(targets.skills, skill_names | old_skills, source)
        files.update(retired_profile_changes(targets, old_profiles))
        apply_project_changes(targets, files, manifest)
    else:
        replace_skills(source, targets.skills, skill_names | old_skills, False)
        write_json(targets.skills / ".changeforge-install-manifest.json", manifest)
    print(f"install: installed {len(skill_names)} Skill(s)")
    if removed or old_profiles:
        print(f"install: removed {len(removed) + len(old_profiles)} legacy artifact(s)")
    if backup is not None:
        print(f"install: backup written to {backup}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
