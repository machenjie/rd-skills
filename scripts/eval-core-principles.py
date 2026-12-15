#!/usr/bin/env python3
"""Execute and evaluate the Core Principles outcome graph from the Core Model."""

from __future__ import annotations

import argparse
import ctypes
import errno
import hashlib
import json
import math
import ntpath
import os
import secrets
import signal
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path, PurePosixPath
from typing import Any

from impact_graph import (
    ImpactGraphError,
    require_clean_selected_head,
    select as select_impact,
)

from validation_utils import (
    AFFECTED_CONTEXT_ENV,
    AFFECTED_SOURCE_REPOSITORY_ENV,
    CANONICAL_CORE_PRINCIPLE_IDENTITIES,
    PRINCIPLE_PREDICATE_OPERATORS,
    ValidationProblem,
    parse_affected_professionalism_context,
    resolve_json_pointer,
    validate_core_contracts,
    validate_expert_panel_release_manifest,
    validate_principle_acceptance_contract,
)


ROOT = Path(__file__).resolve().parents[1]
CANONICAL_CONTRACT_SOURCE = "src/control-model/core-contracts.json"
JSON_REPORT = "reports/core-principles-outcomes.json"
MARKDOWN_REPORT = "reports/core-principles-outcomes.md"
REPORT_SCHEMA_VERSION = 4
MAX_SAVED_REPORT_SCHEMA_ERRORS = 64
MAX_SAVED_REPORT_COLLECTION_ITEMS = 10_000
TIMEOUT_DESCENDANT_DISCOVERY_SECONDS = 0.20
TIMEOUT_TERMINATE_GRACE_SECONDS = 0.25
TIMEOUT_FINAL_WAIT_SECONDS = 0.75
TIMEOUT_TREE_RECHECK_SECONDS = 0.20
TIMEOUT_POLL_SECONDS = 0.02
DARWIN_PROC_ALL_PIDS = 1
DARWIN_PROC_PPID_ONLY = 6
DARWIN_PROC_PIDTBSDINFO = 3
DARWIN_PROC_PIDTBSDINFO_SIZE = 136
DARWIN_PROC_ZOMBIE_STATUS = 5
DARWIN_PID_LIST_ATTEMPTS = 3
DARWIN_PID_LIST_SLACK_BYTES = 4096
PRODUCER_FAILURE_REASON_CODES = {
    "dependency-not-pass",
    "duplicate-argv",
    "process-exit-nonzero",
    "process-start-failed",
    "process-timeout",
    "process-tree-cleanup-failed",
    "report-not-json-object",
    "report-not-refreshed",
    "release-report-not-refreshed",
    "release-report-not-text",
    "source-tree-mutated",
}
PROFESSIONALISM_PRODUCER_ID = "validate-professionalism-regression"
PROFESSIONALISM_PRODUCER_ARGV = [
    "python3",
    "scripts/validate-professionalism-regression.py",
    "--strict",
    "--report-only",
]
PROFESSIONALISM_DECLARED_TIMEOUT_SECONDS = 1200
PROFESSIONALISM_TIMEOUT_SECONDS = 3600
FORMAL_EVIDENCE_ROOT = ".rd-skills/formal-release"
PANEL_RUN_ROOT = ".rd-skills/expert-panel"
FORMAL_PRODUCER_REPORTS_DIRECTORY = "producer-reports"
FORMAL_HEAD_COMMIT_ENV = "CHANGEFORGE_FORMAL_HEAD_COMMIT"
PROFESSIONALISM_JSON_REPORT = "reports/professionalism-regression-report.json"
PROFESSIONALISM_MARKDOWN_REPORT = "reports/professionalism-regression-report.md"
FORMAL_EVIDENCE_FILENAMES = frozenset(
    {
        "professionalism-regression-report.json",
        "professionalism-regression-report.md",
        "core-principles-outcomes.json",
        "core-principles-outcomes.md",
    }
)
FORMAL_REPORT_DIRECTORY_CONSUMER_IDS = frozenset(
    {"validate-docs-consistency"}
)
UNCOVERED_MANDATORY_RELEASE_GATES = [
    "examples-validation",
    "showcase-freshness",
    "marketplace-catalog-freshness",
    "marketplace-index-validation",
    "productization-assets-validation",
    "open-source-readiness",
    "unit-tests",
    "codegen-benchmark-validation",
    "codegen-benchmark-sample-run",
    "quickstart-dry-runs",
]
EVIDENCE_LIMITATIONS = [
    "Evidence is limited to static contracts, deterministic fixtures, code-generation definitions and harness or negative-control checks, builds, and simulated installation.",
    "This evaluation does not prove real-host Profile startup, wall-clock performance, production accuracy, or the installed user experience.",
    "The formal Core Principles sub-gate is not the repository formal release gate and does not cover every mandatory release gate listed below.",
    "Local Core evidence does not provide hosted CI, remote workflow execution, remote artifact upload, remote tag or object binding, or remote branch or check-state evidence; none is a required, pending, or mandatory local gate.",
]
EXCLUDED_TREE_PREFIXES = (
    ".git/",
    ".mypy_cache/",
    ".pytest_cache/",
    ".ruff_cache/",
    ".venv/",
    f"{FORMAL_EVIDENCE_ROOT}/",
    f"{PANEL_RUN_ROOT}/",
    "dist/",
    "evals/agent-behavior/outputs/",
    "evals/pressure/outputs/",
    "node_modules/",
    "reports/",
)
EXCLUDED_TREE_PARTS = {"__pycache__"}
def _canonical_json(value: object) -> bytes:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")


def _producer_timeout_seconds(producer: dict[str, Any]) -> int:
    """Return the one harness-owned extended subprocess failure ceiling."""

    if (
        producer.get("id") == PROFESSIONALISM_PRODUCER_ID
        and producer.get("argv") == PROFESSIONALISM_PRODUCER_ARGV
        and producer.get("timeout_seconds")
        == PROFESSIONALISM_DECLARED_TIMEOUT_SECONDS
    ):
        return PROFESSIONALISM_TIMEOUT_SECONDS
    return producer["timeout_seconds"]


def _sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _relative(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


class _InputTreeError(ValueError):
    """The current tree cannot supply a trustworthy digest."""


def _panel_run_directories(root: Path) -> list[tuple[int, int]]:
    identities = []
    panel = root / PANEL_RUN_ROOT
    for directory in (panel.parent, panel):
        try:
            info = directory.lstat()
        except FileNotFoundError:
            break
        if not stat.S_ISDIR(info.st_mode):
            raise _InputTreeError(f"{directory.name} must be a real directory")
        identities.append((info.st_dev, info.st_ino))
    return identities


def input_tree_digest(root: Path) -> dict[str, object]:
    """Digest the input tree while excluding declared generated outputs."""

    def fail_walk(error: OSError) -> None:
        raise error

    try:
        before = _panel_run_directories(root)
        files = []
        excluded = {prefix.rstrip("/") for prefix in EXCLUDED_TREE_PREFIXES}
        for parent, directories, names in os.walk(root, onerror=fail_walk):
            base = Path(parent)
            prefix = "" if base == root else _relative(base, root) + "/"
            directories[:] = [
                name for name in directories
                if name not in EXCLUDED_TREE_PARTS and prefix + name not in excluded
            ]
            for name in names:
                relative = prefix + name
                if name == ".DS_Store" or name in EXCLUDED_TREE_PARTS or relative in excluded:
                    continue
                if (base / name).is_file():
                    files.append(relative)
        digest = hashlib.sha256()
        for relative in sorted(files):
            digest.update(relative.encode("utf-8"))
            digest.update(b"\0")
            digest.update(hashlib.sha256((root / relative).read_bytes()).digest())
            digest.update(b"\0")
        if before != _panel_run_directories(root):
            raise _InputTreeError("panel run directory changed during tree digest")
        return {"sha256": digest.hexdigest(), "file_count": len(files)}
    except OSError as exc:
        raise _InputTreeError("cannot read the complete input tree") from exc


def _file_snapshot(path: Path) -> dict[str, object]:
    if not path.is_file():
        return {"exists": False, "mtime_ns": None, "size": None}
    stat = path.stat()
    return {
        "exists": True,
        "mtime_ns": stat.st_mtime_ns,
        "size": stat.st_size,
    }


def _fresh_report(before: dict[str, object], after: dict[str, object]) -> bool:
    if after["exists"] is not True:
        return False
    if before["exists"] is not True:
        return True
    return (
        before["mtime_ns"] != after["mtime_ns"]
        or before["size"] != after["size"]
    )


def _canonical_formal_professionalism_producer(
    producer: dict[str, Any],
) -> bool:
    return (
        producer.get("id") == PROFESSIONALISM_PRODUCER_ID
        and producer.get("argv") == PROFESSIONALISM_PRODUCER_ARGV
        and producer.get("reports") == [PROFESSIONALISM_JSON_REPORT]
        and producer.get("release_reports") == [PROFESSIONALISM_MARKDOWN_REPORT]
    )


def _canonical_formal_evidence_enabled(
    contract: dict[str, Any], *, release_projection: bool
) -> bool:
    if not release_projection:
        return False
    acceptance = contract.get("principle_acceptance_contract")
    if not isinstance(acceptance, dict):
        return False
    producers = acceptance.get("producers")
    return isinstance(producers, list) and any(
        isinstance(producer, dict)
        and _canonical_formal_professionalism_producer(producer)
        for producer in producers
    )


def _git_head_with_clean_tracked_tree(
    root: Path, *, expected_head: str | None = None
) -> str:
    environment = {**os.environ, "GIT_OPTIONAL_LOCKS": "0", "LC_ALL": "C"}
    head = subprocess.run(
        ["git", "rev-parse", "--verify", "HEAD^{commit}"],
        cwd=root,
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=environment,
    )
    current = head.stdout.strip()
    dirty = subprocess.run(
        ["git", "status", "--porcelain=v1", "--untracked-files=no"],
        cwd=root,
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=environment,
    )
    if (
        head.returncode != 0
        or len(current) not in {40, 64}
        or any(character not in "0123456789abcdef" for character in current)
        or (expected_head is not None and current != expected_head)
        or dirty.returncode != 0
        or dirty.stdout
    ):
        raise ValueError(
            "formal release requires the captured HEAD and a clean tracked tree"
        )
    if expected_head is None:
        panel = subprocess.run(
            ["git", "ls-files", "-z", "--", PANEL_RUN_ROOT],
            cwd=root, capture_output=True, env=environment,
        )
        if panel.returncode or panel.stdout:
            raise ValueError(f"cannot exclude tracked inputs under {PANEL_RUN_ROOT}")
    return current


def _formal_reports_directory(root: Path, head_commit: str) -> Path:
    if (
        len(head_commit) not in {40, 64}
        or any(character not in "0123456789abcdef" for character in head_commit)
    ):
        raise ValueError("formal evidence HEAD is not a Git commit")
    return root / FORMAL_EVIDENCE_ROOT / head_commit / "reports"


def _formal_producer_reports_directory(root: Path, head_commit: str) -> Path:
    _formal_reports_directory(root, head_commit)
    return (
        root
        / FORMAL_EVIDENCE_ROOT
        / head_commit
        / FORMAL_PRODUCER_REPORTS_DIRECTORY
    )


def _safe_directory_fd(
    trusted_root: Path,
    directory: Path,
    *,
    create: bool,
) -> int:
    root = trusted_root.absolute()
    try:
        relative = directory.absolute().relative_to(root)
    except ValueError as exc:
        raise ValueError("formal evidence directory escapes its trusted root") from exc
    if not relative.parts or any(
        part in {"", ".", ".."} or "/" in part for part in relative.parts
    ):
        raise ValueError("formal evidence directory is not contained")
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
    flags |= getattr(os, "O_NOFOLLOW", 0)
    flags |= getattr(os, "O_CLOEXEC", 0)
    descriptor: int | None = None
    try:
        descriptor = os.open(root, flags)
        for part in relative.parts:
            try:
                next_descriptor = os.open(part, flags, dir_fd=descriptor)
            except FileNotFoundError:
                if not create:
                    raise
                try:
                    os.mkdir(part, mode=0o755, dir_fd=descriptor)
                    os.fsync(descriptor)
                except FileExistsError:
                    pass
                next_descriptor = os.open(part, flags, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = next_descriptor
        return descriptor
    except OSError as exc:
        if descriptor is not None:
            os.close(descriptor)
        raise ValueError(
            "formal evidence must use a safe directory without symlinks"
        ) from exc


def _atomic_write(
    path: Path,
    content: str,
    *,
    trusted_root: Path | None = None,
) -> None:
    if trusted_root is None:
        path.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary_name = tempfile.mkstemp(
            dir=path.parent, prefix=f".{path.name}.", suffix=".tmp"
        )
        temporary = Path(temporary_name)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            try:
                temporary.unlink()
            except FileNotFoundError:
                pass
        return

    directory_fd = _safe_directory_fd(trusted_root, path.parent, create=True)
    name = path.name
    temporary_name: str | None = None
    file_fd: int | None = None
    try:
        try:
            current = os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
        except FileNotFoundError:
            current = None
        if current is not None and (
            not stat.S_ISREG(current.st_mode) or current.st_nlink != 1
        ):
            raise ValueError(
                "formal evidence destination must be a single-link regular file"
            )
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
        flags |= getattr(os, "O_NOFOLLOW", 0)
        flags |= getattr(os, "O_CLOEXEC", 0)
        for _attempt in range(16):
            candidate = f".{name}.{secrets.token_hex(12)}.tmp"
            try:
                file_fd = os.open(
                    candidate, flags, 0o644, dir_fd=directory_fd
                )
                temporary_name = candidate
                break
            except FileExistsError:
                continue
        if file_fd is None or temporary_name is None:
            raise ValueError("formal evidence temporary file could not be reserved")
        opened = os.fstat(file_fd)
        if not stat.S_ISREG(opened.st_mode) or opened.st_nlink != 1:
            raise ValueError(
                "formal evidence temporary must be a single-link regular file"
            )
        raw = content.encode("utf-8")
        offset = 0
        while offset < len(raw):
            written = os.write(file_fd, raw[offset:])
            if written <= 0:  # pragma: no cover - os.write raises.
                raise OSError("short formal evidence write")
            offset += written
        os.fsync(file_fd)
        temporary_identity = (opened.st_dev, opened.st_ino)
        os.close(file_fd)
        file_fd = None
        os.replace(
            temporary_name,
            name,
            src_dir_fd=directory_fd,
            dst_dir_fd=directory_fd,
        )
        temporary_name = None
        stored = os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
        if (
            not stat.S_ISREG(stored.st_mode)
            or stored.st_nlink != 1
            or (stored.st_dev, stored.st_ino) != temporary_identity
        ):
            raise ValueError("formal evidence publish identity changed")
        os.fsync(directory_fd)
    except OSError as exc:
        raise ValueError("formal evidence safe atomic publish failed") from exc
    finally:
        if file_fd is not None:
            os.close(file_fd)
        if temporary_name is not None:
            try:
                current = os.stat(
                    temporary_name,
                    dir_fd=directory_fd,
                    follow_symlinks=False,
                )
                if stat.S_ISREG(current.st_mode):
                    os.unlink(temporary_name, dir_fd=directory_fd)
            except OSError:
                pass
        os.close(directory_fd)


def _formal_scene_entries(
    root: Path,
    head_commit: str,
    *,
    create: bool,
) -> set[str]:
    reports = _formal_reports_directory(root, head_commit)
    descriptor = _safe_directory_fd(root, reports, create=create)
    try:
        names = set(os.listdir(descriptor))
        for name in names:
            metadata = os.stat(
                name, dir_fd=descriptor, follow_symlinks=False
            )
            if not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1:
                raise ValueError(
                    "formal evidence scene contains a non-regular artifact"
                )
        return names
    except OSError as exc:
        raise ValueError("formal evidence scene cannot be inspected safely") from exc
    finally:
        os.close(descriptor)


def _prepare_formal_evidence_scene(root: Path, head_commit: str) -> None:
    names = _formal_scene_entries(root, head_commit, create=True)
    unexpected = names - FORMAL_EVIDENCE_FILENAMES
    if unexpected:
        raise ValueError(
            "unexpected formal evidence residue: " + ", ".join(sorted(unexpected))
        )


def _prepare_formal_producer_reports_directory(
    root: Path, head_commit: str, *, create: bool
) -> Path:
    directory = _formal_producer_reports_directory(root, head_commit)
    descriptor = _safe_directory_fd(root, directory, create=create)
    try:
        for name in os.listdir(descriptor):
            metadata = os.stat(
                name, dir_fd=descriptor, follow_symlinks=False
            )
            if not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1:
                raise ValueError(
                    "formal producer reports contain a non-regular artifact"
                )
    except OSError as exc:
        raise ValueError(
            "formal producer reports cannot be inspected safely"
        ) from exc
    finally:
        os.close(descriptor)
    return directory


def _formal_report_path_overrides(
    root: Path,
    head_commit: str,
    producers: list[dict[str, Any]],
    *,
    create: bool = True,
) -> tuple[Path, dict[str, Path]]:
    staging = _prepare_formal_producer_reports_directory(root, head_commit, create=create)
    overrides: dict[str, Path] = {}
    for producer in producers:
        for logical_path in [
            *producer["reports"],
            *producer["release_reports"],
        ]:
            relative = PurePosixPath(logical_path).relative_to("reports")
            overrides[logical_path] = staging.joinpath(*relative.parts)
    final_reports = _formal_reports_directory(root, head_commit)
    overrides[PROFESSIONALISM_JSON_REPORT] = (
        final_reports / Path(PROFESSIONALISM_JSON_REPORT).name
    )
    overrides[PROFESSIONALISM_MARKDOWN_REPORT] = (
        final_reports / Path(PROFESSIONALISM_MARKDOWN_REPORT).name
    )
    return staging, overrides


def _validate_complete_formal_evidence_scene(
    root: Path, head_commit: str
) -> None:
    names = _formal_scene_entries(root, head_commit, create=False)
    if names != FORMAL_EVIDENCE_FILENAMES:
        raise ValueError(
            "formal evidence scene does not contain exactly four canonical files"
        )


def _json_value_type(value: object) -> str:
    """Return the closed JSON type name used in predicate evidence."""

    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    return "unsupported"


def _actual_metadata(value: object) -> dict[str, object]:
    """Close actual predicate evidence without persisting the resolved value."""

    result: dict[str, object] = {"type": _json_value_type(value)}
    if isinstance(value, (str, list, dict)):
        result["length"] = len(value)
    return result


def _darwin_libproc() -> Any | None:
    try:
        libproc = ctypes.CDLL("/usr/lib/libproc.dylib", use_errno=True)
        libproc.proc_listpids.argtypes = [
            ctypes.c_uint32,
            ctypes.c_uint32,
            ctypes.c_void_p,
            ctypes.c_int,
        ]
        libproc.proc_listpids.restype = ctypes.c_int
        libproc.proc_pidinfo.argtypes = [
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_uint64,
            ctypes.c_void_p,
            ctypes.c_int,
        ]
        libproc.proc_pidinfo.restype = ctypes.c_int
    except (AttributeError, OSError):
        return None
    return libproc


def _darwin_list_pids(
    libproc: Any,
    selector: int,
    selector_value: int,
) -> set[int] | None:
    """List Darwin PIDs with bounded growth and no silent full-buffer truncation."""

    ctypes.set_errno(0)
    required_bytes = libproc.proc_listpids(selector, selector_value, None, 0)
    if required_bytes < 0:
        return None
    if required_bytes == 0:
        return set() if ctypes.get_errno() in (0, errno.ESRCH) else None
    pid_size = ctypes.sizeof(ctypes.c_int)
    capacity_bytes = max(
        required_bytes * 2,
        required_bytes + DARWIN_PID_LIST_SLACK_BYTES,
        DARWIN_PID_LIST_SLACK_BYTES,
    )
    capacity_bytes -= capacity_bytes % pid_size
    for _attempt in range(DARWIN_PID_LIST_ATTEMPTS):
        pid_buffer = (ctypes.c_int * (capacity_bytes // pid_size))()
        ctypes.set_errno(0)
        returned_bytes = libproc.proc_listpids(
            selector,
            selector_value,
            pid_buffer,
            ctypes.sizeof(pid_buffer),
        )
        if returned_bytes < 0 or returned_bytes > ctypes.sizeof(pid_buffer):
            return None
        if returned_bytes == 0:
            return set() if ctypes.get_errno() in (0, errno.ESRCH) else None
        if returned_bytes % pid_size != 0:
            return None
        if returned_bytes < ctypes.sizeof(pid_buffer):
            return {
                pid
                for pid in pid_buffer[: returned_bytes // pid_size]
                if pid > 0
            }
        capacity_bytes *= 2
    return None


def _darwin_process_info(
    libproc: Any,
    pid: int,
) -> tuple[bool, tuple[int, str] | None]:
    """Return strict Darwin process info; `None` means a verified exit race."""

    info = ctypes.create_string_buffer(DARWIN_PROC_PIDTBSDINFO_SIZE)
    ctypes.set_errno(0)
    try:
        info_bytes = libproc.proc_pidinfo(
            pid,
            DARWIN_PROC_PIDTBSDINFO,
            0,
            info,
            DARWIN_PROC_PIDTBSDINFO_SIZE,
        )
    except (AttributeError, OSError):
        return False, None
    if info_bytes == 0:
        inspection_errno = ctypes.get_errno()
        if inspection_errno == errno.ESRCH:
            return True, None
        if inspection_errno in (errno.EACCES, errno.EPERM):
            return False, None
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True, None
        except PermissionError:
            return False, None
        except OSError:
            return False, None
        return False, None
    if info_bytes != DARWIN_PROC_PIDTBSDINFO_SIZE:
        return False, None
    status = int.from_bytes(info.raw[4:8], sys.byteorder)
    parent_pid = int.from_bytes(info.raw[16:20], sys.byteorder)
    state = "Z" if status == DARWIN_PROC_ZOMBIE_STATUS else str(status)
    return True, (parent_pid, state)


def _darwin_descendant_snapshot(
    parent_pid: int,
) -> tuple[dict[int, tuple[int, str]], bool]:
    """Return every discovered Darwin descendant plus traversal completeness."""

    libproc = _darwin_libproc()
    if libproc is None:
        return {}, False
    snapshot: dict[int, tuple[int, str]] = {parent_pid: (0, "?")}
    owner_edges: dict[int, int] = {}
    pending = [parent_pid]
    inspected: set[int] = set()
    complete = True
    while pending:
        owner_pid = pending.pop()
        if owner_pid in inspected:
            continue
        inspected.add(owner_pid)
        inspection_ok, process_info = _darwin_process_info(libproc, owner_pid)
        if not inspection_ok or process_info is None:
            complete = False
            continue
        if owner_pid == parent_pid:
            snapshot[owner_pid] = process_info
        else:
            snapshot[owner_pid] = (owner_edges[owner_pid], process_info[1])
        children = _darwin_list_pids(
            libproc,
            DARWIN_PROC_PPID_ONLY,
            owner_pid,
        )
        if children is None:
            complete = False
            continue
        for child_pid in children:
            if child_pid in inspected or child_pid in owner_edges:
                continue
            owner_edges[child_pid] = owner_pid
            snapshot[child_pid] = (owner_pid, "?")
            pending.append(child_pid)
    return snapshot, complete


def _darwin_process_snapshot(
    parent_pid: int | None = None,
) -> dict[int, tuple[int, str]] | None:
    """Read Darwin process data without depending on a permitted `ps`."""

    if parent_pid is not None:
        snapshot, complete = _darwin_descendant_snapshot(parent_pid)
        return snapshot if complete else None
    libproc = _darwin_libproc()
    if libproc is None:
        return None
    pids = _darwin_list_pids(libproc, DARWIN_PROC_ALL_PIDS, 0)
    if pids is None or not pids:
        return None

    snapshot: dict[int, tuple[int, str]] = {}
    for pid in pids:
        inspection_ok, process_info = _darwin_process_info(libproc, pid)
        if not inspection_ok:
            return None
        if process_info is None:
            continue
        snapshot[pid] = process_info
    return snapshot


def _ps_process_snapshot() -> dict[int, tuple[int, str]] | None:
    """Read a bounded POSIX PID/PPID/state snapshot from `ps`."""

    try:
        completed = subprocess.run(
            ["ps", "-axo", "pid=,ppid=,stat="],
            check=False,
            capture_output=True,
            text=True,
            timeout=TIMEOUT_FINAL_WAIT_SECONDS,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if completed.returncode != 0:
        return None
    snapshot: dict[int, tuple[int, str]] = {}
    try:
        for line in completed.stdout.splitlines():
            fields = line.split(None, 2)
            if len(fields) != 3:
                continue
            pid, parent_pid = int(fields[0]), int(fields[1])
            snapshot[pid] = (parent_pid, fields[2])
    except ValueError:
        return None
    return snapshot


def _posix_process_snapshot(
    parent_pid: int | None = None,
) -> dict[int, tuple[int, str]] | None:
    """Return a POSIX process snapshot, or None when inspection is unavailable."""

    if sys.platform == "darwin":
        return _darwin_process_snapshot(parent_pid)
    return _ps_process_snapshot()


def _posix_descendant_snapshot(
    parent_pid: int,
) -> tuple[dict[int, tuple[int, str]], bool]:
    """Return a partial descendant snapshot and explicit inspection completeness."""

    if sys.platform == "darwin":
        return _darwin_descendant_snapshot(parent_pid)
    snapshot = _ps_process_snapshot()
    if snapshot is None:
        return {}, False
    return snapshot, parent_pid in snapshot


def _known_posix_process_snapshot(
    pids: set[int],
) -> dict[int, tuple[int, str]] | None:
    """Inspect only known Darwin descendants; other POSIX hosts retain `ps`."""

    if sys.platform != "darwin":
        return _ps_process_snapshot()
    libproc = _darwin_libproc()
    if libproc is None:
        return None
    snapshot: dict[int, tuple[int, str]] = {}
    for pid in pids:
        inspection_ok, process_info = _darwin_process_info(libproc, pid)
        if not inspection_ok:
            return None
        if process_info is not None:
            snapshot[pid] = process_info
    return snapshot


def _surviving_posix_pids(
    pids: set[int],
    snapshot: dict[int, tuple[int, str]],
) -> set[int]:
    """Find live descendants and fail closed when a live PID evades inspection."""

    survivors: set[int] = set()
    for pid in pids:
        if pid in snapshot:
            if not snapshot[pid][1].startswith("Z"):
                survivors.add(pid)
            continue
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            continue
        except PermissionError:
            survivors.add(pid)
        except OSError:
            survivors.add(pid)
        else:
            survivors.add(pid)
    return survivors


def _recursive_descendants(
    parent_pid: int,
    snapshot: dict[int, tuple[int, str]],
) -> set[int]:
    """Resolve every descendant from one stable process-table snapshot."""

    children: dict[int, set[int]] = {}
    for pid, (owner_pid, _state) in snapshot.items():
        children.setdefault(owner_pid, set()).add(pid)
    descendants: set[int] = set()
    pending = list(children.get(parent_pid, ()))
    while pending:
        pid = pending.pop()
        if pid in descendants:
            continue
        descendants.add(pid)
        pending.extend(children.get(pid, ()))
    return descendants


def _signal_pids(pids: set[int], signal_number: int) -> None:
    for pid in sorted(pids, reverse=True):
        try:
            os.kill(pid, signal_number)
        except (ProcessLookupError, PermissionError):
            continue


def _kill_posix_group(process: subprocess.Popen[bytes], signal_number: int) -> None:
    try:
        os.killpg(process.pid, signal_number)
    except (ProcessLookupError, PermissionError):
        if process.poll() is None:
            try:
                os.kill(process.pid, signal_number)
            except (ProcessLookupError, PermissionError):
                pass


def _terminate_posix_process_tree(process: subprocess.Popen[bytes]) -> bool:
    """Terminate the producer and descendants, including children in new sessions."""

    inspection_ok = True
    complete_discovery = False
    descendants: set[int] = set()
    discovery_deadline = time.monotonic() + TIMEOUT_DESCENDANT_DISCOVERY_SECONDS
    while process.poll() is None and time.monotonic() < discovery_deadline:
        snapshot, snapshot_complete = _posix_descendant_snapshot(process.pid)
        descendants.update(_recursive_descendants(process.pid, snapshot))
        if not snapshot_complete or process.pid not in snapshot:
            inspection_ok = False
            break
        complete_discovery = True
        time.sleep(TIMEOUT_POLL_SECONDS)

    if not complete_discovery:
        inspection_ok = False
    if process.poll() is not None:
        inspection_ok = False
    _signal_pids(descendants, signal.SIGTERM)
    _kill_posix_group(process, signal.SIGTERM)
    terminate_deadline = time.monotonic() + TIMEOUT_TERMINATE_GRACE_SECONDS
    while process.poll() is None and time.monotonic() < terminate_deadline:
        known_snapshot = _known_posix_process_snapshot(descendants)
        if known_snapshot is None:
            inspection_ok = False
            break
        _signal_pids(
            _surviving_posix_pids(descendants, known_snapshot),
            signal.SIGTERM,
        )
        time.sleep(TIMEOUT_POLL_SECONDS)

    _signal_pids(descendants, signal.SIGKILL)
    _kill_posix_group(process, signal.SIGKILL)
    if process.poll() is None:
        try:
            process.kill()
        except OSError:
            pass
    try:
        process.wait(timeout=TIMEOUT_FINAL_WAIT_SECONDS)
    except subprocess.TimeoutExpired:
        return False

    final_snapshot = _known_posix_process_snapshot(descendants)
    if final_snapshot is None:
        return False
    survivors = _surviving_posix_pids(descendants, final_snapshot)
    if survivors:
        _signal_pids(survivors, signal.SIGKILL)
        time.sleep(TIMEOUT_POLL_SECONDS)
        final_snapshot = _known_posix_process_snapshot(survivors)
        if final_snapshot is None:
            return False
        survivors = _surviving_posix_pids(survivors, final_snapshot)
    return inspection_ok and not survivors


def _terminate_windows_process_tree(process: subprocess.Popen[bytes]) -> bool:
    """Use taskkill's recursive contract, with a bounded direct-process fallback."""

    taskkill_ok = False
    try:
        completed = subprocess.run(
            ["taskkill", "/PID", str(process.pid), "/T", "/F"],
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=TIMEOUT_FINAL_WAIT_SECONDS,
        )
        taskkill_ok = completed.returncode == 0
    except (OSError, subprocess.SubprocessError):
        taskkill_ok = False
    if process.poll() is None:
        try:
            process.kill()
        except OSError:
            pass
    try:
        process.wait(timeout=TIMEOUT_FINAL_WAIT_SECONDS)
    except subprocess.TimeoutExpired:
        return False
    return taskkill_ok and process.poll() is not None


def _terminate_process_tree(
    process: subprocess.Popen[bytes],
    *,
    platform_name: str | None = None,
) -> bool:
    """Dispatch to a testable, fail-closed platform process-tree cleanup."""

    platform = os.name if platform_name is None else platform_name
    if platform == "nt":
        return _terminate_windows_process_tree(process)
    if platform == "posix":
        return _terminate_posix_process_tree(process)
    try:
        process.kill()
        process.wait(timeout=TIMEOUT_FINAL_WAIT_SECONDS)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return False


def _producer_result_without_execution(
    producer: dict[str, Any],
    *,
    status: str,
    reason: str,
) -> dict[str, object]:
    return {
        "id": producer["id"],
        "argv": producer["argv"],
        "depends_on": producer["depends_on"],
        "timeout_seconds": _producer_timeout_seconds(producer),
        "status": status,
        "exit_code": None,
        "timed_out": False,
        "reports": [],
        "release_reports": [],
        "failure_reason_codes": [reason],
        "source_unchanged": True,
    }


def _topological_producers(producers: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = {row["id"]: row for row in producers}
    order: list[dict[str, Any]] = []
    visited: set[str] = set()

    def visit(producer_id: str) -> None:
        if producer_id in visited:
            return
        for dependency in rows[producer_id]["depends_on"]:
            visit(dependency)
        visited.add(producer_id)
        order.append(rows[producer_id])

    for producer in producers:
        visit(producer["id"])
    return order


def _print_producer_nonpass(producer: dict[str, object]) -> None:
    if producer["status"] == "pass":
        return
    diagnostic = {
        "id": producer["id"],
        "status": producer["status"],
        "exit_code": producer["exit_code"],
        "timed_out": producer["timed_out"],
        "failure_reason_codes": producer["failure_reason_codes"],
        "depends_on": producer["depends_on"],
    }
    print(
        "eval-core-principles: producer_nonpass="
        + json.dumps(diagnostic, separators=(",", ":")),
        file=sys.stderr,
        flush=True,
    )


def _run_producers(
    root: Path,
    producers: list[dict[str, Any]],
    initial_tree: dict[str, object],
    *,
    release_projection: bool = False,
    producer_environment: dict[str, str] | None = None,
    report_path_overrides: dict[str, Path] | None = None,
    reports_directory_override: Path | None = None,
) -> tuple[list[dict[str, object]], dict[str, dict[str, object]], dict[str, object]]:
    results: list[dict[str, object]] = []
    by_id: dict[str, dict[str, object]] = {}
    current_tree = initial_tree
    executed_argv: set[tuple[str, ...]] = set()
    for producer in _topological_producers(producers):
        producer_id = producer["id"]
        dependencies = [by_id[item] for item in producer["depends_on"]]
        if any(item["status"] != "pass" for item in dependencies):
            result = _producer_result_without_execution(
                producer, status="not_run", reason="dependency-not-pass"
            )
            results.append(result)
            by_id[producer_id] = result
            _print_producer_nonpass(result)
            continue

        canonical_argv = tuple(producer["argv"])
        if canonical_argv in executed_argv:
            result = _producer_result_without_execution(
                producer, status="fail", reason="duplicate-argv"
            )
            results.append(result)
            by_id[producer_id] = result
            _print_producer_nonpass(result)
            continue
        executed_argv.add(canonical_argv)
        timeout_seconds = _producer_timeout_seconds(producer)
        report_before = {
            path: _file_snapshot(
                (report_path_overrides or {}).get(path, root / path)
            )
            for path in producer["reports"]
        }
        release_before = {
            path: _file_snapshot(
                (report_path_overrides or {}).get(path, root / path)
            )
            for path in producer["release_reports"]
        }
        command = [sys.executable, *producer["argv"][1:]]
        if (
            release_projection
            and reports_directory_override is not None
            and (
                producer["reports"]
                or producer["release_reports"]
                or producer_id in FORMAL_REPORT_DIRECTORY_CONSUMER_IDS
            )
        ):
            command.extend(
                ["--reports-dir", str(reports_directory_override)]
            )
        if (
            release_projection
            and report_path_overrides
            and _canonical_formal_professionalism_producer(producer)
        ):
            command.extend(
                [
                    "--output-dir",
                    str(report_path_overrides[PROFESSIONALISM_JSON_REPORT].parent),
                ]
            )
        if release_projection and producer["release_reports"]:
            command.append("--release-projection")
        exit_code: int | None = None
        timed_out = False
        process_started = False
        failure_reason_codes: list[str] = []
        with tempfile.TemporaryFile(mode="w+b") as stdout_stream, tempfile.TemporaryFile(
            mode="w+b"
        ) as stderr_stream:
            try:
                process = subprocess.Popen(
                    command,
                    cwd=root,
                    stdout=stdout_stream,
                    stderr=stderr_stream,
                    env={
                        **os.environ,
                        "PYTHONDONTWRITEBYTECODE": "1",
                        **(producer_environment or {}),
                    },
                    start_new_session=os.name == "posix",
                    creationflags=(
                        subprocess.CREATE_NEW_PROCESS_GROUP
                        if os.name == "nt"
                        else 0
                    ),
                )
                process_started = True
                try:
                    exit_code = process.wait(timeout=timeout_seconds)
                except subprocess.TimeoutExpired:
                    timed_out = True
                    failure_reason_codes.append("process-timeout")
                    if not _terminate_process_tree(process):
                        failure_reason_codes.append(
                            "process-tree-cleanup-failed"
                        )
            except OSError:
                failure_reason_codes.append("process-start-failed")
        if process_started and not timed_out and exit_code != 0:
            failure_reason_codes.append("process-exit-nonzero")
        report_results: list[dict[str, object]] = []
        for report in producer["reports"]:
            path = (report_path_overrides or {}).get(report, root / report)
            after = _file_snapshot(path)
            fresh = _fresh_report(report_before[report], after)
            payload: object | None = None
            json_object = False
            if after["exists"]:
                try:
                    payload = json.loads(path.read_text(encoding="utf-8"))
                    json_object = isinstance(payload, dict)
                except (OSError, UnicodeError, json.JSONDecodeError):
                    payload = None
            if not fresh:
                failure_reason_codes.append("report-not-refreshed")
            if not json_object:
                failure_reason_codes.append("report-not-json-object")
            report_results.append(
                {
                    "path": report,
                    "fresh": fresh,
                    "json_object": json_object,
                }
            )
        release_report_results: list[dict[str, object]] = []
        if release_projection:
            for report in producer["release_reports"]:
                path = (report_path_overrides or {}).get(report, root / report)
                after = _file_snapshot(path)
                fresh = _fresh_report(release_before[report], after)
                text_report = False
                if after["exists"]:
                    try:
                        text_report = bool(path.read_text(encoding="utf-8").strip())
                    except (OSError, UnicodeError):
                        text_report = False
                if not fresh:
                    failure_reason_codes.append("release-report-not-refreshed")
                if not text_report:
                    failure_reason_codes.append("release-report-not-text")
                release_report_results.append(
                    {
                        "path": report,
                        "fresh": fresh,
                        "text_report": text_report,
                    }
                )
        if release_projection:
            next_tree = input_tree_digest(root)
            if timed_out:
                time.sleep(TIMEOUT_TREE_RECHECK_SECONDS)
                settled_tree = input_tree_digest(root)
                source_unchanged = (
                    current_tree == next_tree == settled_tree
                )
                next_tree = settled_tree
            else:
                source_unchanged = current_tree == next_tree
        else:
            next_tree = current_tree
            source_unchanged = True
        if not source_unchanged:
            failure_reason_codes.append("source-tree-mutated")
        failure_reason_codes = list(dict.fromkeys(failure_reason_codes))
        status = "timeout" if timed_out else "pass" if not failure_reason_codes else "fail"
        result = {
            "id": producer_id,
            "argv": producer["argv"],
            "depends_on": producer["depends_on"],
            "timeout_seconds": timeout_seconds,
            "status": status,
            "exit_code": exit_code,
            "timed_out": timed_out,
            "reports": report_results,
            "release_reports": release_report_results,
            "failure_reason_codes": failure_reason_codes,
            "source_unchanged": source_unchanged,
        }
        results.append(result)
        by_id[producer_id] = result
        current_tree = next_tree
        _print_producer_nonpass(result)
    return results, by_id, current_tree


def _record_deferred_source_mutation(
    producers: list[dict[str, object]],
) -> None:
    """Fail every attempted ordinary producer after one final tree comparison."""

    for producer in producers:
        if producer["status"] == "not_run":
            continue
        producer["source_unchanged"] = False
        failure_reason_codes = producer["failure_reason_codes"]
        assert isinstance(failure_reason_codes, list)
        if "source-tree-mutated" not in failure_reason_codes:
            failure_reason_codes.append("source-tree-mutated")
        if producer["status"] == "pass":
            producer["status"] = "fail"
        _print_producer_nonpass(producer)


def evaluate_operator(actual: object, operator: str, expected: object) -> bool:
    """Evaluate one closed predicate operator."""

    if operator == "equals":
        return actual == expected and type(actual) is type(expected)
    if operator == "not_equals":
        return not (actual == expected and type(actual) is type(expected))
    if operator in {"greater_than_or_equal", "less_than_or_equal"}:
        if (
            isinstance(actual, bool)
            or isinstance(expected, bool)
            or not isinstance(actual, (int, float))
            or not isinstance(expected, (int, float))
        ):
            return False
        return actual >= expected if operator == "greater_than_or_equal" else actual <= expected
    if operator in {"contains", "not_contains"}:
        try:
            contained = expected in actual  # type: ignore[operator]
        except (TypeError, ValueError):
            return False
        return contained if operator == "contains" else not contained
    if operator not in PRINCIPLE_PREDICATE_OPERATORS:
        raise ValueError(f"unsupported predicate operator {operator!r}")
    return False


def _expected_value(
    predicate: dict[str, Any],
    authorities: dict[str, object],
) -> tuple[object, dict[str, str] | None]:
    if "expected" in predicate:
        return predicate["expected"], None
    provenance = predicate["expected_from"]
    authority_id = provenance["authority"]
    return (
        resolve_json_pointer(authorities[authority_id], provenance["pointer"]),
        {"authority": authority_id, "pointer": provenance["pointer"]},
    )


def _evaluate_outcomes(
    root: Path,
    outcomes: list[dict[str, Any]],
    producer_results: dict[str, dict[str, object]],
    authority_values: dict[str, object],
    *,
    report_path_overrides: dict[str, Path] | None = None,
    formal_evidence_head_commit: str | None = None,
) -> tuple[list[dict[str, object]], dict[str, dict[str, object]]]:
    results: list[dict[str, object]] = []
    by_id: dict[str, dict[str, object]] = {}
    report_cache: dict[str, object] = {}
    for outcome in outcomes:
        producer = producer_results[outcome["producer"]]
        predicate_results: list[dict[str, object]] = []
        for predicate in outcome["predicates"]:
            source = predicate["source"]
            if source == "process":
                document: object = {
                    "exit_code": producer["exit_code"],
                    "status": producer["status"],
                }
            else:
                if source not in report_cache:
                    try:
                        path = (
                            root / source if report_path_overrides is None
                            else report_path_overrides[source]
                        )
                        report_cache[source] = json.loads(path.read_text(encoding="utf-8"))
                    except (KeyError, OSError, UnicodeError, json.JSONDecodeError):
                        report_cache[source] = None
                document = report_cache[source]
            expected, expected_from = _expected_value(predicate, authority_values)
            resolution_status = "resolved"
            actual_metadata: dict[str, object] | None
            try:
                actual = resolve_json_pointer(document, predicate["pointer"])
                passed = evaluate_operator(actual, predicate["operator"], expected)
                if (
                    passed and formal_evidence_head_commit is not None
                    and outcome["id"] == "professionalism-formal-release-ready"
                    and source == PROFESSIONALISM_JSON_REPORT
                    and predicate["pointer"] == (
                        "/expert_panel_release_manifest/verification_toolchain/head_commit_matches_current"
                    )
                ):
                    passed = not validate_expert_panel_release_manifest(
                        document["expert_panel_release_manifest"],
                        require_current=True,
                        expected_head_commit=formal_evidence_head_commit,
                    )
                actual_metadata = _actual_metadata(actual)
            except (TypeError, ValueError):
                actual_metadata = None
                passed = False
                resolution_status = "pointer-error"
            result: dict[str, object] = {
                "source": source,
                "pointer": predicate["pointer"],
                "operator": predicate["operator"],
                "expected": expected,
                "actual_metadata": actual_metadata,
                "resolution_status": resolution_status,
                "status": "pass" if passed else "fail",
            }
            if expected_from is not None:
                result["expected_from"] = expected_from
            predicate_results.append(result)
        if producer["status"] == "not_run":
            status = "not_run"
        elif producer["status"] != "pass":
            status = "fail"
        else:
            status = "pass" if all(item["status"] == "pass" for item in predicate_results) else "fail"
        result = {
            "id": outcome["id"],
            "producer": outcome["producer"],
            "dimensions": outcome["dimensions"],
            "capabilities": outcome["capabilities"],
            "status": status,
            "predicates": predicate_results,
        }
        results.append(result)
        by_id[outcome["id"]] = result
    return results, by_id


def _authoring_status(outcome_ids: list[str], outcomes: dict[str, dict[str, object]]) -> str:
    statuses = [outcomes[outcome_id]["status"] for outcome_id in outcome_ids]
    if all(status == "pass" for status in statuses):
        return "pass"
    if any(status == "fail" for status in statuses):
        return "fail"
    return "not_run"


def _principle_results(
    principles: list[dict[str, Any]],
    outcomes: dict[str, dict[str, object]],
) -> list[dict[str, object]]:
    results: list[dict[str, object]] = []
    for principle in principles:
        authoring_ids = principle["required_outcomes"]["authoring"]
        formal_ids = principle["required_outcomes"]["formal_release"]
        authoring = _authoring_status(authoring_ids, outcomes)
        formal_all = [*authoring_ids, *formal_ids]
        formal = (
            "pass"
            if authoring == "pass" and all(outcomes[item]["status"] == "pass" for item in formal_all)
            else "blocked"
        )
        status = "pass" if formal == "pass" else "partial" if authoring == "pass" else "fail"
        results.append(
            {
                "id": principle["id"],
                "name": principle["name"],
                "required_dimensions": principle["required_dimensions"],
                "required_outcomes": principle["required_outcomes"],
                "authoring_status": authoring,
                "formal_release_status": formal,
                "status": status,
            }
        )
    return results


def _authority_results(
    contract: dict[str, Any],
    producer_results: dict[str, dict[str, object]],
    outcome_results: dict[str, dict[str, object]],
) -> list[dict[str, object]]:
    acceptance = contract["principle_acceptance_contract"]
    consumers: dict[str, list[str]] = {row["id"]: [] for row in acceptance["authorities"]}
    producer_outcomes: dict[str, list[str]] = {}
    for outcome in acceptance["outcomes"]:
        producer_outcomes.setdefault(outcome["producer"], []).append(outcome["id"])
    for producer in acceptance["producers"]:
        for authority_id in producer["authority_inputs"]:
            consumers[authority_id].append(producer["id"])
    results: list[dict[str, object]] = []
    for authority in acceptance["authorities"]:
        results.append(
            {
                "id": authority["id"],
                "source": "src/control-model/core-contracts.json",
                "pointer": authority["pointer"],
                "consumer_results": [
                    {
                        "producer": producer_id,
                        "producer_status": producer_results[producer_id]["status"],
                        "outcomes": [
                            {
                                "id": outcome_id,
                                "status": outcome_results[outcome_id]["status"],
                            }
                            for outcome_id in producer_outcomes.get(producer_id, [])
                        ],
                    }
                    for producer_id in consumers[authority["id"]]
                ],
            }
        )
    return results


def _invalid_report(
    root: Path,
    contract_sha256: str | None,
    errors: list[str],
    *,
    release_projection: bool = False,
) -> dict[str, object]:
    tree = input_tree_digest(root)
    return {
        "schema_version": REPORT_SCHEMA_VERSION,
        "kind": "changeforge.core_principles_outcomes",
        "contract_source": CANONICAL_CONTRACT_SOURCE,
        "contract_sha256": contract_sha256,
        "release_projection": release_projection,
        "input_tree": {"pre": tree, "post": tree, "unchanged": True},
        "principles_status": "fail",
        "authoring_principles_status": "fail",
        "formal_principles_status": "blocked",
        "limitations": EVIDENCE_LIMITATIONS,
        "uncovered_mandatory_release_gates": UNCOVERED_MANDATORY_RELEASE_GATES,
        "contract_errors": errors,
        "command_execution_count": 0,
        "producers": [],
        "outcomes": [],
        "authorities": [],
        "principles": [],
    }


def evaluate(
    root: Path,
    contract: dict[str, Any],
    *,
    contract_sha256: str | None = None,
    release_projection: bool = False,
    formal_evidence_head_commit: str | None = None,
) -> dict[str, object]:
    """Run one complete outcome evaluation and return the deterministic report."""

    errors = validate_principle_acceptance_contract(contract, root)
    if errors:
        return _invalid_report(
            root,
            contract_sha256,
            errors,
            release_projection=release_projection,
        )
    acceptance = contract["principle_acceptance_contract"]
    report_path_overrides: dict[str, Path] | None = None
    reports_directory_override: Path | None = None
    producer_environment: dict[str, str] | None = None
    if formal_evidence_head_commit is not None:
        reports_directory_override, report_path_overrides = (
            _formal_report_path_overrides(
                root,
                formal_evidence_head_commit,
                acceptance["producers"],
            )
        )
        producer_environment = {
            FORMAL_HEAD_COMMIT_ENV: formal_evidence_head_commit
        }
    pre_tree = input_tree_digest(root)
    producers, producers_by_id, producer_post_tree = _run_producers(
        root,
        acceptance["producers"],
        pre_tree,
        release_projection=release_projection,
        producer_environment=producer_environment,
        report_path_overrides=report_path_overrides,
        reports_directory_override=reports_directory_override,
    )
    post_tree = (
        producer_post_tree
        if release_projection
        else input_tree_digest(root)
    )
    if not release_projection and pre_tree != post_tree:
        _record_deferred_source_mutation(producers)
    authority_values = {
        authority["id"]: resolve_json_pointer(contract, authority["pointer"])
        for authority in acceptance["authorities"]
    }
    outcomes, outcomes_by_id = _evaluate_outcomes(
        root,
        acceptance["outcomes"],
        producers_by_id,
        authority_values,
        report_path_overrides=report_path_overrides,
        formal_evidence_head_commit=formal_evidence_head_commit,
    )
    if formal_evidence_head_commit is not None:
        _git_head_with_clean_tracked_tree(
            root, expected_head=formal_evidence_head_commit
        )
    principles = _principle_results(contract["core_principles"], outcomes_by_id)
    authoring = "pass" if all(item["authoring_status"] == "pass" for item in principles) else "fail"
    formal = (
        "pass"
        if authoring == "pass" and all(item["formal_release_status"] == "pass" for item in principles)
        else "blocked"
    )
    status = "pass" if formal == "pass" else "partial" if authoring == "pass" else "fail"
    return {
        "schema_version": REPORT_SCHEMA_VERSION,
        "kind": "changeforge.core_principles_outcomes",
        "contract_source": CANONICAL_CONTRACT_SOURCE,
        "contract_sha256": contract_sha256,
        "release_projection": release_projection,
        "input_tree": {
            "pre": pre_tree,
            "post": post_tree,
            "unchanged": pre_tree == post_tree,
        },
        "principles_status": status,
        "authoring_principles_status": authoring,
        "formal_principles_status": formal,
        "limitations": EVIDENCE_LIMITATIONS,
        "uncovered_mandatory_release_gates": UNCOVERED_MANDATORY_RELEASE_GATES,
        "contract_errors": [],
        "command_execution_count": sum(item["status"] != "not_run" for item in producers),
        "producers": producers,
        "outcomes": outcomes,
        "authorities": _authority_results(
            contract, producers_by_id, outcomes_by_id
        ),
        "principles": principles,
    }


def evaluate_affected(
    root: Path,
    contract: dict[str, Any],
    producer_ids: list[str],
    affected_context: dict[str, Any] | None = None,
    *,
    source_repository: Path | None = None,
) -> dict[str, object]:
    """Execute one selected canonical producer closure without writing a report."""

    validated_context: dict[str, Any] | None = None
    if affected_context is not None:
        try:
            validated_context = parse_affected_professionalism_context(
                json.dumps(
                    affected_context,
                    sort_keys=True,
                    separators=(",", ":"),
                )
            )
        except ValidationProblem as exc:
            raise ImpactGraphError(
                "invalid-impact-selection",
                f"affected producer context is invalid: {exc}",
            ) from exc
    acceptance = contract["principle_acceptance_contract"]
    rows = {row["id"]: row for row in acceptance["producers"]}
    if len(producer_ids) != len(set(producer_ids)):
        raise ImpactGraphError(
            "invalid-impact-selection", "selected producer IDs are duplicated"
        )
    unknown = sorted(set(producer_ids) - set(rows))
    if unknown:
        raise ImpactGraphError(
            "invalid-impact-selection", f"selected producers are unknown: {unknown}"
        )
    selected_set = set(producer_ids)
    for producer_id in producer_ids:
        missing = sorted(set(rows[producer_id]["depends_on"]) - selected_set)
        if missing:
            raise ImpactGraphError(
                "invalid-impact-selection",
                f"producer {producer_id!r} lacks dependency closure {missing}",
            )
    selected = [
        producer for producer in acceptance["producers"]
        if producer["id"] in selected_set
    ]
    pre_tree = input_tree_digest(root)
    producers, producers_by_id, _producer_post_tree = _run_producers(
        root,
        selected,
        pre_tree,
        producer_environment=(
            {
                # Only the fixed stale-attestation reader consumes this path;
                # source inspection and execution stay in the selected archive.
                AFFECTED_SOURCE_REPOSITORY_ENV: str(source_repository.resolve())
                if source_repository is not None else "",
                AFFECTED_CONTEXT_ENV: json.dumps(
                    validated_context,
                    sort_keys=True,
                    separators=(",", ":"),
                )
            }
            if validated_context is not None
            else None
        ),
    )
    post_tree = input_tree_digest(root)
    if pre_tree != post_tree:
        _record_deferred_source_mutation(producers)
    authoring_outcome_ids = {
        outcome_id
        for principle in contract["core_principles"]
        for outcome_id in principle["required_outcomes"]["authoring"]
    }
    selected_outcomes = [
        outcome for outcome in acceptance["outcomes"]
        if outcome["producer"] in selected_set
        and outcome["id"] in authoring_outcome_ids
        and not (
            validated_context is not None
            and outcome["producer"] == PROFESSIONALISM_PRODUCER_ID
            and validated_context["professionalism"]["scope"] != "none"
        )
    ]
    authority_values = {
        authority["id"]: resolve_json_pointer(contract, authority["pointer"])
        for authority in acceptance["authorities"]
    }
    outcomes, _outcomes_by_id = _evaluate_outcomes(
        root,
        selected_outcomes,
        producers_by_id,
        authority_values,
    ) if selected_outcomes else ([], {})
    status = (
        "pass"
        if all(item["status"] == "pass" for item in producers)
        and all(item["status"] == "pass" for item in outcomes)
        else "fail"
    )
    return {
        "schema_version": 1,
        "kind": "changeforge.affected_core_principles",
        "status": status,
        "execution_mode": "isolated-selected-commit-archive",
        "input_tree": {
            "pre": pre_tree,
            "post": post_tree,
            "unchanged": pre_tree == post_tree,
        },
        "command_execution_count": sum(
            item["status"] != "not_run" for item in producers
        ),
        "producers": producers,
        "outcomes": outcomes,
    }


def _extract_tracked_archive(archive: object, destination: Path) -> None:
    """Extract regular tracked files without accepting link or traversal entries."""

    with tarfile.open(fileobj=archive, mode="r:") as tracked:
        resolved_destination = destination.resolve(strict=False)
        validated: list[tuple[tarfile.TarInfo, Path]] = []
        for member in tracked.getmembers():
            name = member.name
            components = name.split("/")
            windows_drive, _windows_tail = ntpath.splitdrive(name)
            relative = PurePosixPath(name)
            if (
                not name
                or "\\" in name
                or windows_drive
                or relative.is_absolute()
                or any(component in {"", ".", ".."} for component in components)
            ):
                raise ImpactGraphError(
                    "unsafe-archive-entry", "selected commit contains an unsafe path"
                )
            if not member.isdir() and not member.isfile():
                raise ImpactGraphError(
                    "unsafe-archive-entry",
                    "selected commit contains an unsupported non-file entry",
                )
            target = destination.joinpath(*components)
            resolved_target = target.resolve(strict=False)
            try:
                common = Path(
                    os.path.commonpath((resolved_destination, resolved_target))
                )
            except ValueError as exc:
                raise ImpactGraphError(
                    "unsafe-archive-entry",
                    "selected commit target is outside the extraction root",
                ) from exc
            if common != resolved_destination or resolved_target == resolved_destination:
                raise ImpactGraphError(
                    "unsafe-archive-entry",
                    "selected commit target is outside the extraction root",
                )
            validated.append((member, target))

        destination.mkdir()
        for member, target in validated:
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            source = tracked.extractfile(member)
            if source is None:
                raise ImpactGraphError(
                    "isolation-archive-failed", "could not read a tracked file"
                )
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as output:
                shutil.copyfileobj(source, output)
            target.chmod(member.mode & 0o777)


def run_affected_isolated(
    root: Path,
    contract: dict[str, Any],
    producer_ids: list[str],
    head_sha: str,
    affected_context: dict[str, Any] | None = None,
) -> dict[str, object]:
    """Run affected producers from the selected tracked commit in a disposable tree."""
    require_clean_selected_head(root, head_sha)
    git_environment = {
        **os.environ,
        "GIT_OPTIONAL_LOCKS": "0",
        "LC_ALL": "C",
    }
    with tempfile.TemporaryDirectory(prefix="changeforge-affected-") as temporary:
        isolated_root = Path(temporary) / "repository"
        with tempfile.TemporaryFile(mode="w+b") as archive:
            archived = subprocess.run(
                ["git", "archive", "--format=tar", head_sha],
                cwd=root,
                check=False,
                stdout=archive,
                stderr=subprocess.PIPE,
                env=git_environment,
            )
            if archived.returncode != 0:
                raise ImpactGraphError(
                    "isolation-archive-failed",
                    "Git could not archive the selected tracked commit",
                )
            archive.seek(0)
            try:
                _extract_tracked_archive(archive, isolated_root)
            except (OSError, tarfile.TarError) as exc:
                raise ImpactGraphError(
                    "isolation-archive-failed",
                    "could not extract the selected tracked commit",
                ) from exc
        return evaluate_affected(
            isolated_root,
            contract,
            producer_ids,
            affected_context=affected_context,
            source_repository=root,
        )


def _affected_professionalism_context(
    selection: dict[str, Any],
) -> dict[str, Any]:
    professionalism = selection.get("professionalism")
    if not isinstance(professionalism, dict):
        raise ImpactGraphError(
            "invalid-impact-selection",
            "affected selection lacks Professionalism scope",
        )
    return {
        "schema_version": 1,
        "mode": "affected",
        "base_sha": selection["base_sha"],
        "head_sha": selection["head_sha"],
        "professionalism": professionalism,
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Core Principles Outcomes",
        "",
        "This report evaluates the Core Principles sub-gates. It is not a repository formal release decision.",
        "",
        f"- Core Principles aggregate: `{report['principles_status']}`",
        f"- Core Principles authoring sub-gate: `{report['authoring_principles_status']}`",
        f"- Core Principles formal sub-gate: `{report['formal_principles_status']}`",
        f"- Input tree: `{report['input_tree']['post']['sha256']}`",
        "",
        "| Principle | Authoring sub-gate | Formal sub-gate | Outcome |",
        "| --- | --- | --- | --- |",
    ]
    for principle in report["principles"]:
        lines.append(
            f"| {principle['name']} | `{principle['authoring_status']}` | "
            f"`{principle['formal_release_status']}` | `{principle['status']}` |"
        )
    if report["contract_errors"]:
        lines.extend(["", "## Contract Errors", ""])
        lines.extend(f"- {error}" for error in report["contract_errors"])
    lines.extend(["", "## Evidence Limitations", ""])
    lines.extend(f"- {item}" for item in report["limitations"])
    lines.extend(["", "## Mandatory Repository Release Gates Not Covered", ""])
    lines.extend(
        f"- `{item}`" for item in report["uncovered_mandatory_release_gates"]
    )
    return "\n".join(lines) + "\n"


def write_reports(
    root: Path,
    report: dict[str, Any],
    *,
    release_projection: bool = False,
    formal_evidence_head_commit: str | None = None,
) -> None:
    output_report = report
    if formal_evidence_head_commit is not None:
        output_directory = _formal_reports_directory(
            root, formal_evidence_head_commit
        )
        json_path = output_directory / Path(JSON_REPORT).name
        markdown_path = output_directory / Path(MARKDOWN_REPORT).name
        output_report = {
            **report,
            "formal_evidence_head_commit": formal_evidence_head_commit,
        }
    else:
        json_path = root / JSON_REPORT
        markdown_path = root / MARKDOWN_REPORT
    _atomic_write(
        json_path,
        json.dumps(output_report, indent=2, ensure_ascii=False, sort_keys=True)
        + "\n",
        trusted_root=(
            root if formal_evidence_head_commit is not None else None
        ),
    )
    if release_projection:
        _atomic_write(
            markdown_path,
            render_markdown(output_report),
            trusted_root=(
                root if formal_evidence_head_commit is not None else None
            ),
        )


def _saved_report_schema_errors(report: object) -> list[str]:
    """Validate every persisted collection before semantic report validation."""

    errors: list[str] = []

    def add(message: str) -> None:
        if len(errors) < MAX_SAVED_REPORT_SCHEMA_ERRORS:
            errors.append(message)

    def closed_object(
        value: object,
        fields: set[str],
        context: str,
    ) -> dict[str, object] | None:
        if type(value) is not dict:
            add(f"{context} must be an object")
            return None
        assert isinstance(value, dict)
        if set(value) != fields:
            add(f"{context} fields do not match the closed schema")
            return None
        return value

    def closed_list(value: object, context: str) -> list[object] | None:
        if type(value) is not list:
            add(f"{context} must be a list")
            return None
        assert isinstance(value, list)
        if len(value) > MAX_SAVED_REPORT_COLLECTION_ITEMS:
            add(f"{context} exceeds the closed collection limit")
            return None
        return value

    def string(value: object, context: str, *, nonempty: bool = True) -> bool:
        if type(value) is not str or (nonempty and not value):
            add(f"{context} must be {'a non-empty' if nonempty else 'a'} string")
            return False
        return True

    def report_path(
        value: object,
        context: str,
        *,
        suffix: str = ".json",
    ) -> bool:
        if not string(value, context):
            return False
        assert isinstance(value, str)
        path = PurePosixPath(value)
        if (
            path.is_absolute()
            or not path.parts
            or path.parts[0] != "reports"
            or path.suffix != suffix
            or ".." in path.parts
        ):
            add(f"{context} must be a safe reports/*{suffix} path")
            return False
        return True

    def boolean(value: object, context: str) -> bool:
        if type(value) is not bool:
            add(f"{context} must be a boolean")
            return False
        return True

    def integer(
        value: object,
        context: str,
        *,
        nullable: bool = False,
        nonnegative: bool = False,
    ) -> bool:
        if nullable and value is None:
            return True
        if type(value) is not int or (nonnegative and value < 0):
            qualifier = "a non-negative integer" if nonnegative else "an integer"
            if nullable:
                qualifier += " or null"
            add(f"{context} must be {qualifier}")
            return False
        return True

    def sha256(value: object, context: str, *, nullable: bool = False) -> bool:
        if nullable and value is None:
            return True
        if (
            type(value) is not str
            or len(value) != 64
            or any(char not in "0123456789abcdef" for char in value)
        ):
            add(
                f"{context} must be lowercase SHA-256"
                + (" or null" if nullable else "")
            )
            return False
        return True

    def closed_value(
        value: object,
        allowed: set[str],
        context: str,
    ) -> bool:
        if type(value) is not str or value not in allowed:
            add(f"{context} is not in its closed value set")
            return False
        return True

    def string_list(value: object, context: str) -> bool:
        items = closed_list(value, context)
        if items is None:
            return False
        valid = True
        for index, item in enumerate(items):
            if len(errors) >= MAX_SAVED_REPORT_SCHEMA_ERRORS:
                break
            valid = string(item, f"{context}[{index}]") and valid
        return valid

    def json_value(value: object, context: str) -> bool:
        pending = [value]
        visited = 0
        while pending:
            current = pending.pop()
            visited += 1
            if visited > MAX_SAVED_REPORT_COLLECTION_ITEMS:
                add(f"{context} exceeds the closed JSON value limit")
                return False
            if current is None or type(current) in {str, bool, int}:
                continue
            if type(current) is float:
                if not math.isfinite(current):
                    add(f"{context} must contain only finite JSON numbers")
                    return False
                continue
            if type(current) is list:
                pending.extend(current)
                continue
            if type(current) is dict:
                if any(type(key) is not str for key in current):
                    add(f"{context} JSON object keys must be strings")
                    return False
                pending.extend(current.values())
                continue
            add(f"{context} must be a closed JSON value")
            return False
        return True

    top_fields = {
        "schema_version",
        "kind",
        "contract_source",
        "contract_sha256",
        "release_projection",
        "input_tree",
        "principles_status",
        "authoring_principles_status",
        "formal_principles_status",
        "limitations",
        "uncovered_mandatory_release_gates",
        "contract_errors",
        "command_execution_count",
        "producers",
        "outcomes",
        "authorities",
        "principles",
    }
    if (
        type(report) is dict
        and "formal_evidence_head_commit" in report
    ):
        top_fields.add("formal_evidence_head_commit")
    top = closed_object(report, top_fields, "core principles report")
    if top is None:
        return errors

    integer(top["schema_version"], "core principles report.schema_version")
    string(top["kind"], "core principles report.kind")
    string(top["contract_source"], "core principles report.contract_source")
    sha256(
        top["contract_sha256"],
        "core principles report.contract_sha256",
        nullable=True,
    )
    boolean(
        top["release_projection"],
        "core principles report.release_projection",
    )
    if "formal_evidence_head_commit" in top:
        formal_head = top["formal_evidence_head_commit"]
        if (
            top["release_projection"] is not True
            or type(formal_head) is not str
            or len(formal_head) not in {40, 64}
            or any(
                character not in "0123456789abcdef"
                for character in formal_head
            )
        ):
            add(
                "core principles report.formal_evidence_head_commit must be "
                "a formal-release Git commit"
            )
    closed_value(
        top["principles_status"],
        {"pass", "partial", "fail"},
        "core principles report.principles_status",
    )
    closed_value(
        top["authoring_principles_status"],
        {"pass", "fail"},
        "core principles report.authoring_principles_status",
    )
    closed_value(
        top["formal_principles_status"],
        {"pass", "blocked"},
        "core principles report.formal_principles_status",
    )
    string_list(top["limitations"], "core principles report.limitations")
    string_list(
        top["uncovered_mandatory_release_gates"],
        "core principles report.uncovered_mandatory_release_gates",
    )
    string_list(
        top["contract_errors"], "core principles report.contract_errors"
    )
    integer(
        top["command_execution_count"],
        "core principles report.command_execution_count",
        nonnegative=True,
    )

    input_tree = closed_object(
        top["input_tree"],
        {"pre", "post", "unchanged"},
        "core principles report.input_tree",
    )
    if input_tree is not None:
        boolean(
            input_tree["unchanged"],
            "core principles report.input_tree.unchanged",
        )
        for stage in ("pre", "post"):
            digest = closed_object(
                input_tree[stage],
                {"sha256", "file_count"},
                f"core principles report.input_tree.{stage}",
            )
            if digest is None:
                continue
            sha256(
                digest["sha256"],
                f"core principles report.input_tree.{stage}.sha256",
            )
            integer(
                digest["file_count"],
                f"core principles report.input_tree.{stage}.file_count",
                nonnegative=True,
            )

    producer_fields = {
        "id",
        "argv",
        "depends_on",
        "timeout_seconds",
        "status",
        "exit_code",
        "timed_out",
        "reports",
        "release_reports",
        "failure_reason_codes",
        "source_unchanged",
    }
    artifact_fields = {"path", "fresh", "json_object"}
    release_artifact_fields = {"path", "fresh", "text_report"}
    producers = closed_list(top["producers"], "core principles report.producers")
    if producers is not None:
        for index, value in enumerate(producers):
            if len(errors) >= MAX_SAVED_REPORT_SCHEMA_ERRORS:
                break
            context = f"core principles report.producers[{index}]"
            producer = closed_object(value, producer_fields, context)
            if producer is None:
                continue
            string(producer["id"], f"{context}.id")
            string_list(producer["argv"], f"{context}.argv")
            string_list(producer["depends_on"], f"{context}.depends_on")
            integer(
                producer["timeout_seconds"],
                f"{context}.timeout_seconds",
                nonnegative=True,
            )
            closed_value(
                producer["status"],
                {"pass", "fail", "timeout", "not_run"},
                f"{context}.status",
            )
            integer(
                producer["exit_code"], f"{context}.exit_code", nullable=True
            )
            boolean(producer["timed_out"], f"{context}.timed_out")
            string_list(
                producer["failure_reason_codes"],
                f"{context}.failure_reason_codes",
            )
            boolean(
                producer["source_unchanged"], f"{context}.source_unchanged"
            )
            artifacts = closed_list(producer["reports"], f"{context}.reports")
            if artifacts is None:
                continue
            for artifact_index, artifact_value in enumerate(artifacts):
                artifact_context = f"{context}.reports[{artifact_index}]"
                artifact = closed_object(
                    artifact_value, artifact_fields, artifact_context
                )
                if artifact is None:
                    continue
                report_path(artifact["path"], f"{artifact_context}.path")
                boolean(artifact["fresh"], f"{artifact_context}.fresh")
                boolean(
                    artifact["json_object"],
                    f"{artifact_context}.json_object",
                )
            release_artifacts = closed_list(
                producer["release_reports"], f"{context}.release_reports"
            )
            if release_artifacts is None:
                continue
            for artifact_index, artifact_value in enumerate(release_artifacts):
                artifact_context = (
                    f"{context}.release_reports[{artifact_index}]"
                )
                artifact = closed_object(
                    artifact_value,
                    release_artifact_fields,
                    artifact_context,
                )
                if artifact is None:
                    continue
                report_path(
                    artifact["path"],
                    f"{artifact_context}.path",
                    suffix=".md",
                )
                boolean(artifact["fresh"], f"{artifact_context}.fresh")
                boolean(
                    artifact["text_report"],
                    f"{artifact_context}.text_report",
                )

    outcome_fields = {
        "id",
        "producer",
        "dimensions",
        "capabilities",
        "status",
        "predicates",
    }
    predicate_fields = {
        "source",
        "pointer",
        "operator",
        "expected",
        "actual_metadata",
        "resolution_status",
        "status",
    }
    outcomes = closed_list(top["outcomes"], "core principles report.outcomes")
    if outcomes is not None:
        for index, value in enumerate(outcomes):
            if len(errors) >= MAX_SAVED_REPORT_SCHEMA_ERRORS:
                break
            context = f"core principles report.outcomes[{index}]"
            outcome = closed_object(value, outcome_fields, context)
            if outcome is None:
                continue
            string(outcome["id"], f"{context}.id")
            string(outcome["producer"], f"{context}.producer")
            string_list(outcome["dimensions"], f"{context}.dimensions")
            string_list(outcome["capabilities"], f"{context}.capabilities")
            closed_value(
                outcome["status"],
                {"pass", "fail", "not_run"},
                f"{context}.status",
            )
            predicates = closed_list(
                outcome["predicates"], f"{context}.predicates"
            )
            if predicates is None:
                continue
            for predicate_index, predicate_value in enumerate(predicates):
                predicate_context = (
                    f"{context}.predicates[{predicate_index}]"
                )
                if type(predicate_value) is not dict:
                    add(f"{predicate_context} must be an object")
                    continue
                predicate_keys = set(predicate_value)
                if predicate_keys != predicate_fields and predicate_keys != {
                    *predicate_fields,
                    "expected_from",
                }:
                    add(
                        f"{predicate_context} fields do not match the closed schema"
                    )
                    continue
                predicate = predicate_value
                string(predicate["source"], f"{predicate_context}.source")
                string(predicate["pointer"], f"{predicate_context}.pointer")
                closed_value(
                    predicate["operator"],
                    PRINCIPLE_PREDICATE_OPERATORS,
                    f"{predicate_context}.operator",
                )
                json_value(
                    predicate["expected"], f"{predicate_context}.expected"
                )
                closed_value(
                    predicate["resolution_status"],
                    {"resolved", "pointer-error"},
                    f"{predicate_context}.resolution_status",
                )
                closed_value(
                    predicate["status"],
                    {"pass", "fail"},
                    f"{predicate_context}.status",
                )
                if "expected_from" in predicate:
                    provenance = closed_object(
                        predicate["expected_from"],
                        {"authority", "pointer"},
                        f"{predicate_context}.expected_from",
                    )
                    if provenance is not None:
                        string(
                            provenance["authority"],
                            f"{predicate_context}.expected_from.authority",
                        )
                        string(
                            provenance["pointer"],
                            f"{predicate_context}.expected_from.pointer",
                        )
                metadata_value = predicate["actual_metadata"]
                if predicate["resolution_status"] == "pointer-error":
                    if metadata_value is not None:
                        add(
                            f"{predicate_context}.actual_metadata must be null "
                            "for pointer-error"
                        )
                    continue
                if type(metadata_value) is not dict:
                    add(
                        f"{predicate_context}.actual_metadata must be an object "
                        "for resolved predicates"
                    )
                    continue
                actual_type = metadata_value.get("type")
                metadata_fields = {"type"}
                if type(actual_type) is str and actual_type in {
                    "string",
                    "array",
                    "object",
                }:
                    metadata_fields.add("length")
                metadata = closed_object(
                    metadata_value,
                    metadata_fields,
                    f"{predicate_context}.actual_metadata",
                )
                if metadata is None:
                    continue
                closed_value(
                    metadata["type"],
                    {
                        "null",
                        "boolean",
                        "integer",
                        "number",
                        "string",
                        "array",
                        "object",
                    },
                    f"{predicate_context}.actual_metadata.type",
                )
                if "length" in metadata:
                    integer(
                        metadata["length"],
                        f"{predicate_context}.actual_metadata.length",
                        nonnegative=True,
                    )

    authority_fields = {
        "id",
        "source",
        "pointer",
        "consumer_results",
    }
    consumer_fields = {"producer", "producer_status", "outcomes"}
    consumer_outcome_fields = {"id", "status"}
    authorities = closed_list(
        top["authorities"], "core principles report.authorities"
    )
    if authorities is not None:
        for index, value in enumerate(authorities):
            if len(errors) >= MAX_SAVED_REPORT_SCHEMA_ERRORS:
                break
            context = f"core principles report.authorities[{index}]"
            authority = closed_object(value, authority_fields, context)
            if authority is None:
                continue
            string(authority["id"], f"{context}.id")
            string(authority["source"], f"{context}.source")
            string(authority["pointer"], f"{context}.pointer")
            consumers = closed_list(
                authority["consumer_results"], f"{context}.consumer_results"
            )
            if consumers is None:
                continue
            for consumer_index, consumer_value in enumerate(consumers):
                consumer_context = (
                    f"{context}.consumer_results[{consumer_index}]"
                )
                consumer = closed_object(
                    consumer_value, consumer_fields, consumer_context
                )
                if consumer is None:
                    continue
                string(consumer["producer"], f"{consumer_context}.producer")
                closed_value(
                    consumer["producer_status"],
                    {"pass", "fail", "timeout", "not_run"},
                    f"{consumer_context}.producer_status",
                )
                consumer_outcomes = closed_list(
                    consumer["outcomes"], f"{consumer_context}.outcomes"
                )
                if consumer_outcomes is None:
                    continue
                for outcome_index, outcome_value in enumerate(consumer_outcomes):
                    consumer_outcome_context = (
                        f"{consumer_context}.outcomes[{outcome_index}]"
                    )
                    consumer_outcome = closed_object(
                        outcome_value,
                        consumer_outcome_fields,
                        consumer_outcome_context,
                    )
                    if consumer_outcome is None:
                        continue
                    string(
                        consumer_outcome["id"],
                        f"{consumer_outcome_context}.id",
                    )
                    closed_value(
                        consumer_outcome["status"],
                        {"pass", "fail", "not_run"},
                        f"{consumer_outcome_context}.status",
                    )

    principle_fields = {
        "id",
        "name",
        "required_dimensions",
        "required_outcomes",
        "authoring_status",
        "formal_release_status",
        "status",
    }
    principles = closed_list(
        top["principles"], "core principles report.principles"
    )
    if principles is not None:
        for index, value in enumerate(principles):
            if len(errors) >= MAX_SAVED_REPORT_SCHEMA_ERRORS:
                break
            context = f"core principles report.principles[{index}]"
            principle = closed_object(value, principle_fields, context)
            if principle is None:
                continue
            string(principle["id"], f"{context}.id")
            string(principle["name"], f"{context}.name")
            string_list(
                principle["required_dimensions"],
                f"{context}.required_dimensions",
            )
            required_outcomes = closed_object(
                principle["required_outcomes"],
                {"authoring", "formal_release"},
                f"{context}.required_outcomes",
            )
            if required_outcomes is not None:
                string_list(
                    required_outcomes["authoring"],
                    f"{context}.required_outcomes.authoring",
                )
                string_list(
                    required_outcomes["formal_release"],
                    f"{context}.required_outcomes.formal_release",
                )
            closed_value(
                principle["authoring_status"],
                {"pass", "fail", "not_run"},
                f"{context}.authoring_status",
            )
            closed_value(
                principle["formal_release_status"],
                {"pass", "blocked"},
                f"{context}.formal_release_status",
            )
            closed_value(
                principle["status"],
                {"pass", "partial", "fail"},
                f"{context}.status",
            )
    return errors


def validate_saved_report(root: Path, report: object) -> list[str]:
    """Validate a saved execution record and formal currentness when requested."""

    schema_errors = _saved_report_schema_errors(report)
    if schema_errors:
        return schema_errors
    assert isinstance(report, dict)
    errors: list[str] = []
    if report["schema_version"] != REPORT_SCHEMA_VERSION or report["kind"] != "changeforge.core_principles_outcomes":
        errors.append("core principles report schema identity is invalid")
    if report["limitations"] != EVIDENCE_LIMITATIONS:
        errors.append("core principles report evidence limitations are incomplete")
    if report["uncovered_mandatory_release_gates"] != UNCOVERED_MANDATORY_RELEASE_GATES:
        errors.append("core principles report uncovered release gates are incomplete")
    contract_source = report["contract_source"]
    contract_path = root / CANONICAL_CONTRACT_SOURCE
    if contract_source != CANONICAL_CONTRACT_SOURCE:
        errors.append(
            "core principles report contract source must be the canonical "
            f"{CANONICAL_CONTRACT_SOURCE}"
        )
    if not contract_path.is_file():
        errors.append("core principles report canonical contract source is missing")
        contract: object = None
    else:
        contract_bytes = contract_path.read_bytes()
        if report["contract_sha256"] != _sha256_bytes(contract_bytes):
            errors.append("core principles report contract hash is stale")
        try:
            contract = json.loads(contract_bytes)
        except json.JSONDecodeError:
            contract = None
            errors.append("core principles report contract source is malformed")
    input_tree = report["input_tree"]
    if not isinstance(input_tree, dict) or set(input_tree) != {"pre", "post", "unchanged"}:
        errors.append("core principles report input tree schema is invalid")
    else:
        if input_tree["pre"] != input_tree["post"] or input_tree["unchanged"] is not True:
            errors.append("core principles report records an input tree mutation")
        if report["release_projection"]:
            try:
                if input_tree["post"] != input_tree_digest(root):
                    errors.append("core principles report input tree digest is stale")
            except _InputTreeError as exc:
                return [str(exc)]
    if isinstance(contract, dict) and validate_principle_acceptance_contract(contract, root):
        errors.append("core principles report references an invalid outcome contract")
        return errors[:MAX_SAVED_REPORT_SCHEMA_ERRORS]
    overrides = None
    head = report.get("formal_evidence_head_commit")
    if head is None and isinstance(contract, dict) and _canonical_formal_evidence_enabled(
        contract, release_projection=report["release_projection"]
    ):
        return ["formal report requires the captured HEAD"]
    if head is not None:
        if not isinstance(contract, dict):
            return ["formal report requires a valid outcome contract"]
        try:
            if _git_head_with_clean_tracked_tree(root) != head:
                return ["formal report HEAD differs from the current commit"]
            _validate_complete_formal_evidence_scene(root, head)
            _, overrides = _formal_report_path_overrides(
                root, head, contract["principle_acceptance_contract"]["producers"], create=False
            )
        except (OSError, ValueError) as exc:
            return [str(exc)]

    def artifact_exists(path: str) -> bool:
        if overrides is None:
            return (root / path).is_file()
        return path in overrides and overrides[path].is_file()

    principles = report["principles"] if isinstance(report["principles"], list) else []
    authoring = "pass" if principles and all(item.get("authoring_status") == "pass" for item in principles if isinstance(item, dict)) and len(principles) == 15 else "fail"
    formal = "pass" if authoring == "pass" and all(item.get("formal_release_status") == "pass" for item in principles if isinstance(item, dict)) and len(principles) == 15 else "blocked"
    status = "pass" if formal == "pass" else "partial" if authoring == "pass" else "fail"
    if (
        report["authoring_principles_status"] != authoring
        or report["formal_principles_status"] != formal
        or report["principles_status"] != status
    ):
        errors.append("core principles report aggregate statuses are inconsistent")
    for producer in report["producers"] if isinstance(report["producers"], list) else []:
        if not isinstance(producer, dict):
            errors.append("core principles report producer entry is invalid")
            continue
        producer_fields = {
            "id",
            "argv",
            "depends_on",
            "timeout_seconds",
            "status",
            "exit_code",
            "timed_out",
            "reports",
            "release_reports",
            "failure_reason_codes",
            "source_unchanged",
        }
        if set(producer) != producer_fields:
            errors.append(
                f"core principles producer evidence schema is invalid: {producer.get('id')}"
            )
        for artifact in producer.get("reports", []):
            if not isinstance(artifact, dict):
                errors.append("core principles report artifact entry is invalid")
                continue
            if set(artifact) != {"path", "fresh", "json_object"}:
                errors.append("core principles report artifact schema is invalid")
                continue
            path = artifact.get("path")
            if not isinstance(path, str) or not artifact_exists(path):
                errors.append(f"core principles producer report is missing: {path!r}")
            if producer.get("status") == "pass" and (
                artifact.get("fresh") is not True
                or artifact.get("json_object") is not True
            ):
                errors.append(
                    f"passing core principles producer report was not fresh JSON: {path}"
                )
        for artifact in producer.get("release_reports", []):
            if not isinstance(artifact, dict):
                errors.append("core principles release report entry is invalid")
                continue
            if set(artifact) != {"path", "fresh", "text_report"}:
                errors.append("core principles release report schema is invalid")
                continue
            path = artifact.get("path")
            if not isinstance(path, str) or not artifact_exists(path):
                errors.append(
                    f"core principles release report is missing: {path!r}"
                )
            if producer.get("status") == "pass" and (
                artifact.get("fresh") is not True
                or artifact.get("text_report") is not True
            ):
                errors.append(
                    "passing core principles release report was not fresh text: "
                    f"{path}"
                )
    if isinstance(contract, dict):
        if report["contract_errors"]:
            errors.append("core principles report preserves stale contract errors")
        acceptance = contract.get("principle_acceptance_contract", {})
        declared_producers = acceptance.get("producers", [])
        saved_producers = report["producers"] if isinstance(report["producers"], list) else []
        producer_by_id = {
            item.get("id"): item for item in saved_producers if isinstance(item, dict)
        }
        if [item.get("id") for item in saved_producers if isinstance(item, dict)] != [
            item.get("id") for item in _topological_producers(declared_producers)
        ]:
            errors.append("core principles report producer order or identity is stale")
        for declared in declared_producers:
            saved = producer_by_id.get(declared.get("id"))
            if not isinstance(saved, dict):
                continue
            if saved.get("argv") != declared.get("argv") or saved.get(
                "depends_on"
            ) != declared.get("depends_on") or saved.get(
                "timeout_seconds"
            ) != _producer_timeout_seconds(declared):
                errors.append(
                    f"core principles producer contract is stale: {declared.get('id')}"
                )
            producer_status = saved.get("status")
            if producer_status not in {"pass", "fail", "timeout", "not_run"}:
                errors.append(
                    f"core principles producer status is invalid: {declared.get('id')}"
                )
            failure_reason_codes = saved.get("failure_reason_codes")
            if (
                not isinstance(failure_reason_codes, list)
                or len(failure_reason_codes) != len(set(failure_reason_codes))
                or any(
                    reason not in PRODUCER_FAILURE_REASON_CODES
                    for reason in failure_reason_codes
                )
            ):
                errors.append(
                    f"core principles producer failure reasons are invalid: {declared.get('id')}"
                )
                failure_reason_codes = []
            if producer_status == "pass" and (
                saved.get("exit_code") != 0
                or saved.get("timed_out") is not False
                or saved.get("source_unchanged") is not True
                or failure_reason_codes
            ):
                errors.append(
                    f"passing core principles producer evidence is inconsistent: {declared.get('id')}"
                )
            if producer_status == "timeout" and (
                saved.get("exit_code") is not None
                or saved.get("timed_out") is not True
                or "process-timeout" not in failure_reason_codes
            ):
                errors.append(
                    f"timed-out core principles producer evidence is inconsistent: {declared.get('id')}"
                )
            if producer_status == "not_run" and (
                saved.get("exit_code") is not None
                or saved.get("timed_out") is not False
                or failure_reason_codes != ["dependency-not-pass"]
            ):
                errors.append(
                    f"not-run core principles producer evidence is inconsistent: {declared.get('id')}"
                )
            artifact_paths = [
                artifact.get("path")
                for artifact in saved.get("reports", [])
                if isinstance(artifact, dict)
            ]
            expected_artifact_paths = (
                [] if producer_status == "not_run" else declared.get("reports")
            )
            if artifact_paths != expected_artifact_paths:
                errors.append(
                    f"core principles producer report list is stale: {declared.get('id')}"
                )
            release_artifact_paths = [
                artifact.get("path")
                for artifact in saved.get("release_reports", [])
                if isinstance(artifact, dict)
            ]
            expected_release_artifact_paths = (
                declared.get("release_reports")
                if report["release_projection"] and producer_status != "not_run"
                else []
            )
            if release_artifact_paths != expected_release_artifact_paths:
                errors.append(
                    "core principles producer release report list is stale: "
                    f"{declared.get('id')}"
                )
        if report["command_execution_count"] != sum(
            item.get("status") != "not_run"
            for item in saved_producers
            if isinstance(item, dict)
        ):
            errors.append("core principles command execution count is inconsistent")
        authority_values = {
            authority["id"]: resolve_json_pointer(contract, authority["pointer"])
            for authority in acceptance.get("authorities", [])
        }
        if len(producer_by_id) == len(declared_producers):
            expected_outcomes, outcome_by_id = _evaluate_outcomes(
                root,
                acceptance.get("outcomes", []),
                producer_by_id,
                authority_values,
                report_path_overrides=overrides,
                formal_evidence_head_commit=head,
            )
            if report["outcomes"] != expected_outcomes:
                errors.append("core principles report outcome predicates are stale or inconsistent")
            expected_principles = _principle_results(
                contract.get("core_principles", []), outcome_by_id
            )
            if report["principles"] != expected_principles:
                errors.append("core principles report principle statuses are stale or inconsistent")
            expected_authorities = _authority_results(
                contract, producer_by_id, outcome_by_id
            )
            if report["authorities"] != expected_authorities:
                errors.append("core principles authority consumers are stale or inconsistent")
    return errors[:MAX_SAVED_REPORT_SCHEMA_ERRORS]


def _args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--gate",
        choices=("authoring", "formal-release", "affected"),
        default="authoring",
    )
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--base")
    parser.add_argument("--head")
    parser.add_argument(
        "--explain",
        action="store_true",
        help="print the affected selection without executing producers",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _args(sys.argv[1:] if argv is None else argv)
    root = args.root.resolve()
    contract_path = root / CANONICAL_CONTRACT_SOURCE
    if args.gate == "affected":
        try:
            contract = json.loads(contract_path.read_text(encoding="utf-8"))
            errors = validate_core_contracts(contract, root)
            if errors:
                raise ImpactGraphError("invalid-impact-graph", "; ".join(errors))
            selection = select_impact(root, contract, args.base, args.head)
            if args.explain:
                print(json.dumps(selection, indent=2, sort_keys=True))
                return 0
            affected = run_affected_isolated(
                root,
                contract,
                selection["selected_producer_ids"],
                selection["head_sha"],
                affected_context=_affected_professionalism_context(selection),
            )
            print(
                json.dumps(
                    {
                        "selection": selection,
                        "execution": affected,
                    },
                    sort_keys=True,
                )
            )
            return 0 if affected["status"] == "pass" else 1
        except (
            ImpactGraphError,
            OSError,
            UnicodeError,
            json.JSONDecodeError,
            ValueError,
        ) as exc:
            reason = (
                exc.reason if isinstance(exc, ImpactGraphError)
                else "invalid-impact-graph"
            )
            print(
                "eval-core-principles: affected selection failed: "
                + json.dumps(
                    {"reason": reason, "detail": str(exc)}, sort_keys=True
                ),
                file=sys.stderr,
            )
            return 2
    if args.explain:
        print(
            "eval-core-principles: --explain requires --gate affected",
            file=sys.stderr,
        )
        return 2
    formal_evidence_enabled = args.gate == "formal-release"
    formal_evidence_head_commit: str | None = None
    formal_scene_ready = False
    try:
        if formal_evidence_enabled:
            formal_evidence_head_commit = _git_head_with_clean_tracked_tree(root)
            _prepare_formal_evidence_scene(
                root, formal_evidence_head_commit
            )
            formal_scene_ready = True
        contract_bytes = contract_path.read_bytes()
        contract = json.loads(contract_bytes)
        if not isinstance(contract, dict):
            raise ValueError("Core Model root must be an object")
        contract_sha256 = _sha256_bytes(contract_bytes)
        if formal_evidence_enabled and not _canonical_formal_evidence_enabled(
            contract, release_projection=True
        ):
            raise ValueError(
                "formal release contract lacks the canonical professionalism producer"
            )
        report = evaluate(
            root,
            contract,
            contract_sha256=contract_sha256,
            release_projection=args.gate == "formal-release",
            formal_evidence_head_commit=formal_evidence_head_commit,
        )
    except _InputTreeError as exc:
        print(f"eval-core-principles: {exc}", file=sys.stderr)
        return 1
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        if formal_evidence_enabled and not formal_scene_ready:
            print("eval-core-principles: formal evidence capture failed before execution", file=sys.stderr)
            return 1
        try:
            report = _invalid_report(root, None, [str(exc)], release_projection=formal_evidence_enabled)
        except _InputTreeError as tree_error:
            print(f"eval-core-principles: {tree_error}", file=sys.stderr)
            return 1
    try:
        write_reports(
            root,
            report,
            release_projection=args.gate == "formal-release",
            formal_evidence_head_commit=formal_evidence_head_commit,
        )
    except (OSError, ValueError) as exc:
        print(
            f"eval-core-principles: formal evidence publish failed: {exc}",
            file=sys.stderr,
        )
        return 1
    selected_gate_status = (
        report["authoring_principles_status"]
        if args.gate == "authoring"
        else report["formal_principles_status"]
    )
    if formal_evidence_head_commit is not None:
        try:
            _git_head_with_clean_tracked_tree(
                root, expected_head=formal_evidence_head_commit
            )
            if selected_gate_status == "pass":
                _validate_complete_formal_evidence_scene(
                    root, formal_evidence_head_commit
                )
        except ValueError as exc:
            print(
                f"eval-core-principles: formal evidence finalization failed: {exc}",
                file=sys.stderr,
            )
            return 1
    print(
        "eval-core-principles: "
        f"authoring_principles={report['authoring_principles_status']}; "
        f"formal_principles={report['formal_principles_status']}; "
        f"selected_gate={args.gate}:{selected_gate_status}; "
        f"commands={report['command_execution_count']}"
    )
    if report["contract_errors"]:
        for error in report["contract_errors"][:10]:
            print(f"eval-core-principles: ERROR: {error}", file=sys.stderr)
    return 0 if selected_gate_status == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
