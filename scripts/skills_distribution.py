"""Publish only the current universal Runtime as CLI-discoverable Skill folders."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from package import BUILT_SKILLS_ROOT, ROOT, RUNTIME_PROFILE, PackageError, validate_runtime_source
from validation_utils import SOURCE_SKILL_INVENTORY


SOURCE = BUILT_SKILLS_ROOT / RUNTIME_PROFILE
OUTPUT = ROOT / "skills"
NAMES = set(SOURCE_SKILL_INVENTORY["control"]) | set(SOURCE_SKILL_INVENTORY["professional"])


def _files(root: Path) -> set[Path]:
    if root.is_symlink() or not root.is_dir():
        raise ValueError(f"{root}: expected a regular directory")
    result = set()
    for path in root.rglob("*"):
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            raise ValueError(f"{path}: links and special files are forbidden")
        if path.is_file():
            result.add(path.relative_to(root))
    return result


def _source_files() -> set[Path]:
    try:
        validate_runtime_source(SOURCE)
    except PackageError as exc:
        raise ValueError(str(exc)) from exc
    files = _files(SOURCE)
    if {p for p in files if p.name == "SKILL.md"} != {Path(n) / "SKILL.md" for n in NAMES}:
        raise ValueError("unexpected Skill entrypoints in universal Runtime")
    return files - {Path(".changeforge-build-manifest.json")}


def _compare(destination: Path, expected: set[Path]) -> None:
    if _files(destination) != expected or {p.name for p in destination.iterdir()} != NAMES:
        raise ValueError("skills/ inventory differs from the build, run scripts/sync-skills.py")
    for rel in sorted(expected):
        if (destination / rel).read_bytes() != (SOURCE / rel).read_bytes():
            raise ValueError(f"skills/{rel} is stale, run scripts/sync-skills.py")


def check_distribution() -> None:
    _compare(OUTPUT, _source_files())


def publish_distribution() -> None:
    expected = _source_files()
    if OUTPUT.is_symlink() or OUTPUT.exists():
        _files(OUTPUT)
        if any(child.name not in NAMES or not child.is_dir() for child in OUTPUT.iterdir()):
            raise ValueError("unexpected entries in skills/, move them aside before regenerating")
    # Validate a complete candidate before replacing the tracked projection.
    with tempfile.TemporaryDirectory(dir=OUTPUT.parent) as temporary:
        candidate = Path(temporary) / "new"
        for name in sorted(NAMES):
            shutil.copytree(SOURCE / name, candidate / name)
        _compare(candidate, expected)
        previous = Path(temporary) / "previous"
        if OUTPUT.exists():
            OUTPUT.rename(previous)
        try:
            candidate.rename(OUTPUT)
        except OSError:
            if previous.exists():
                previous.rename(OUTPUT)
            raise
