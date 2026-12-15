#!/usr/bin/env python3
"""Run executable rd-skills code generation benchmark checks."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

from codegen_benchmark_manifest import EXPECTED_BENCHMARKS
from validation_utils import CONTEXT_BUDGET_MODEL, _json_object_without_duplicate_keys, relpath


ROOT = Path(__file__).resolve().parents[1]
CODEGEN_DIR = ROOT / "evals" / "codegen"
ASSERTION_RUNNER = ROOT / "scripts" / "run-codegen-assertion.py"
EVIDENCE_EXCLUDED_TOP_LEVEL = {
    ".agents",
    ".codex",
    ".git",
    ".changeforge",
    "__pycache__",
}
EVIDENCE_EXCLUDED_FILES = {"final.md", ".changeforge-install-manifest.json"}
SUBPROCESS_TIMEOUT_SECONDS = 120
CANDIDATE_EXECUTION_GATE = "CHANGEFORGE_RUN_CODEGEN_CANDIDATE"
SAFE_HARNESS_ENV_KEYS = {
    "PATH",
    "LANG",
    "LC_ALL",
    "LC_CTYPE",
    "TERM",
    "SSL_CERT_FILE",
    "SSL_CERT_DIR",
    "SYSTEMROOT",
    "WINDIR",
}


def _expected_case_dirs() -> list[tuple[str, str, Path]]:
    cases: list[tuple[str, str, Path]] = []
    for category, case_ids in EXPECTED_BENCHMARKS.items():
        for case_id in case_ids:
            cases.append((category, case_id, CODEGEN_DIR / category / case_id))
    return cases


def _section(text: str, heading: str) -> str:
    lines = text.splitlines()
    start: int | None = None
    level: int | None = None
    pattern = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
    for index, line in enumerate(lines):
        match = pattern.match(line)
        if not match:
            continue
        if match.group(2).strip().casefold() == heading.casefold():
            start = index + 1
            level = len(match.group(1))
            break
    if start is None or level is None:
        return ""
    out: list[str] = []
    for line in lines[start:]:
        match = pattern.match(line)
        if match and len(match.group(1)) <= level:
            break
        out.append(line)
    return "\n".join(out)


def _expected_commands_from_readme(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    section = _section(text, "Expected Commands")
    return [match.strip() for match in re.findall(r"`([^`]+)`", section)]


def _expected_commands_from_script(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    commands: list[str] = []
    for line in text.splitlines():
        match = re.match(r"\s*#\s*expected-command:\s*(.+?)\s*$", line)
        if match:
            commands.append(match.group(1).strip())
    return commands


def _validate_scripts(case_dir: Path) -> list[str]:
    errors: list[str] = []
    required_scripts = (
        case_dir / "starter-repo" / "setup.sh",
        case_dir / "test-suite" / "run.sh",
        case_dir / "security-checks" / "run.sh",
    )
    for path in required_scripts:
        if not path.is_file():
            errors.append(f"{relpath(ROOT, path)}: missing required script")
        elif not path.read_text(encoding="utf-8").strip():
            errors.append(f"{relpath(ROOT, path)}: script must not be empty")

    test_readme = case_dir / "test-suite" / "README.md"
    test_run = case_dir / "test-suite" / "run.sh"
    if test_readme.is_file() and test_run.is_file():
        readme_commands = _expected_commands_from_readme(test_readme)
        script_commands = _expected_commands_from_script(test_run)
        if not readme_commands:
            errors.append(f"{relpath(ROOT, test_readme)}: Expected Commands must declare run.sh")
        elif readme_commands != script_commands:
            errors.append(
                f"{relpath(ROOT, test_readme)}: Expected Commands {readme_commands!r} "
                f"do not match {relpath(ROOT, test_run)} metadata {script_commands!r}"
            )
    return errors


def _real_assertion_files(case_dir: Path) -> list[Path]:
    roots = (
        case_dir / "test-suite" / "tests",
        case_dir / "security-checks" / "security_tests",
    )
    files: list[Path] = []
    for root in roots:
        if root.is_dir():
            files.extend(path for path in root.rglob("test_*.py") if path.is_file())
    return sorted(files)


def _run_assertion_files(
    category: str,
    case_id: str,
    case_dir: Path,
    candidate_dir: Path,
) -> list[str]:
    """Execute real assertion files against a generated candidate."""
    errors: list[str] = []
    assertion_files = _real_assertion_files(case_dir)
    with tempfile.TemporaryDirectory(prefix="changeforge-codegen-evidence-") as temporary:
        temporary_root = Path(temporary)
        evidence_root = temporary_root / "candidate"
        _copy_candidate_evidence(candidate_dir, evidence_root)
        assertion_home = temporary_root / "home"
        assertion_home.mkdir()
        env = {
            key: value
            for key, value in os.environ.items()
            if key in {"PATH", "LANG", "LC_ALL", "SYSTEMROOT", "WINDIR"}
        }
        env["CHANGEFORGE_CODEGEN_CANDIDATE_DIR"] = str(evidence_root)
        env["HOME"] = str(assertion_home)
        env["TMPDIR"] = str(temporary_root)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        python_path = str(evidence_root)
        env["PYTHONPATH"] = python_path
        assertion_root = temporary_root / "assertions"
        assertion_root.mkdir()
        for index, assertion_file in enumerate(assertion_files, start=1):
            assertion_copy = assertion_root / f"{index:03d}-{assertion_file.name}"
            shutil.copy2(assertion_file, assertion_copy)
            returncode, output = _run_bounded_command(
                [
                    sys.executable,
                    str(ASSERTION_RUNNER),
                    str(assertion_copy),
                ],
                cwd=evidence_root,
                env=env,
            )
            if returncode != 0:
                errors.append(
                    f"{category}/{case_id}: assertion {_display_path(assertion_file)} "
                    f"exited {returncode}\n{output.rstrip()}"
                )
    return errors


def _copy_candidate_evidence(source: Path, destination: Path) -> None:
    """Copy product evidence without host control artifacts or symlink targets."""
    destination.mkdir(parents=True, exist_ok=True)
    for path in sorted(source.rglob("*")):
        relative = path.relative_to(source)
        if not relative.parts:
            continue
        if relative.parts[0] in EVIDENCE_EXCLUDED_TOP_LEVEL:
            continue
        if path.name in EVIDENCE_EXCLUDED_FILES or path.is_symlink():
            continue
        target = destination / relative
        if path.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        elif path.is_file():
            if path.stat().st_nlink > 1:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)


def _display_path(path: Path) -> str:
    """Return a repository-relative path when possible, otherwise a local path."""
    try:
        return relpath(ROOT, path)
    except ValueError:
        return str(path)


def _bash_script_path(path: Path) -> str:
    resolved = path.resolve()
    if os.name == "nt":
        posix = resolved.as_posix()
        match = re.match(r"^([A-Za-z]):/(.*)$", posix)
        if match:
            bash_path = (shutil.which("bash") or "").replace("\\", "/").casefold()
            if "windowsapps/bash.exe" in bash_path or "system32/bash.exe" in bash_path:
                return f"/mnt/{match.group(1).lower()}/{match.group(2)}"
            return f"/{match.group(1).lower()}/{match.group(2)}"
        return posix
    return str(resolved)


def _run_script(
    label: str,
    script: Path,
    cwd: Path,
    env_overrides: dict[str, str],
) -> tuple[bool, str, int]:
    with tempfile.TemporaryDirectory(prefix="changeforge-codegen-harness-") as temporary:
        env = {
            key: value
            for key, value in os.environ.items()
            if key in SAFE_HARNESS_ENV_KEYS
        }
        env.update(env_overrides)
        env["HOME"] = temporary
        env["TMPDIR"] = temporary
        env["TMP"] = temporary
        env["TEMP"] = temporary
        returncode, output = _run_bounded_command(
            ["bash", _bash_script_path(script)],
            cwd=cwd,
            env=env,
        )
    if returncode == 0:
        return True, output, returncode
    return False, f"{label} exited {returncode}\n{output}", returncode


def _run_bounded_command(
    command: list[str],
    *,
    cwd: Path,
    env: dict[str, str],
) -> tuple[int, str]:
    process = subprocess.Popen(
        command,
        cwd=cwd,
        env=env,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        start_new_session=os.name != "nt",
    )
    try:
        output, _stderr = process.communicate(timeout=SUBPROCESS_TIMEOUT_SECONDS)
        return process.returncode, output
    except subprocess.TimeoutExpired:
        if os.name != "nt":
            os.killpg(process.pid, signal.SIGKILL)
        else:
            process.kill()
        output, _stderr = process.communicate()
        return 124, f"timed out after {SUBPROCESS_TIMEOUT_SECONDS}s\n{output}"


def _write_stage_artifact(stage_log_dir: Path | None, stage: str, text: str) -> None:
    if stage_log_dir is None:
        return
    stage_log_dir.mkdir(parents=True, exist_ok=True)
    (stage_log_dir / f"{stage}.log").write_text(text, encoding="utf-8")


def _required_candidate_file_errors(starter_dir: Path, candidate_dir: Path) -> list[str]:
    errors: list[str] = []
    for rel in ("README.md",):
        starter_file = starter_dir / rel
        if starter_file.is_file() and not (candidate_dir / rel).is_file():
            errors.append(f"candidate lacks required starter file {rel}")
    return errors


def _run_case(
    category: str,
    case_id: str,
    case_dir: Path,
    candidate_dir: Path | None,
    stage_log_dir: Path | None = None,
) -> list[str]:
    stage_records: list[dict[str, object]] = []

    def record(stage: str, passed: bool, output: str, returncode: int | None = None) -> None:
        stage_records.append(
            {
                "case": f"{category}/{case_id}",
                "stage": stage,
                "passed": passed,
                "returncode": returncode,
            }
        )
        _write_stage_artifact(stage_log_dir, stage, output)

    errors = _validate_scripts(case_dir)
    if errors:
        record("setup", False, "\n".join(errors))
        return errors

    starter_dir = case_dir / "starter-repo"
    implementation_dir = candidate_dir or starter_dir
    if not implementation_dir.is_dir():
        return [
            f"{category}/{case_id}: implementation directory {implementation_dir} is missing"
        ]

    # Candidate content is untrusted benchmark output. Never execute a candidate-
    # supplied setup or test script; only the checked-in harness and assertions run.
    setup_script = starter_dir / "setup.sh"
    if not setup_script.is_file():
        message = f"{category}/{case_id}: starter-repo/setup.sh is missing"
        record("setup", False, message)
        if stage_log_dir is not None:
            (stage_log_dir / "stage-results.json").write_text(
                json.dumps(stage_records, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
        return [message]
    if candidate_dir and not _real_assertion_files(case_dir):
        message = (
            f"{category}/{case_id}: candidate evaluation requires real assertion "
            "files under test-suite/tests or security-checks/security_tests"
        )
        record("assertion-files", False, message)
        if stage_log_dir is not None:
            (stage_log_dir / "stage-results.json").write_text(
                json.dumps(stage_records, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
        return [message]
    if candidate_dir:
        required_file_errors = _required_candidate_file_errors(starter_dir, implementation_dir)
        if required_file_errors:
            record("setup", False, "\n".join(required_file_errors))
            if stage_log_dir is not None:
                (stage_log_dir / "stage-results.json").write_text(
                    json.dumps(stage_records, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8",
                )
            return [f"{category}/{case_id}: {error}" for error in required_file_errors]

    steps = (
        ("setup", setup_script),
        ("test-suite", case_dir / "test-suite" / "run.sh"),
        ("security-checks", case_dir / "security-checks" / "run.sh"),
    )
    env_overrides = {
        "CHANGEFORGE_CODEGEN_CASE_DIR": str(case_dir),
        "CHANGEFORGE_CODEGEN_ROOT": str(ROOT),
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    if candidate_dir:
        env_overrides["CHANGEFORGE_CODEGEN_EVALUATE"] = "1"
        env_overrides["CHANGEFORGE_CODEGEN_CANDIDATE_DIR"] = str(implementation_dir)
    else:
        env_overrides["CHANGEFORGE_CODEGEN_SMOKE"] = "1"

    for label, script in steps:
        ok, output, returncode = _run_script(label, script, implementation_dir, env_overrides)
        record(label, ok, output, returncode)
        if not ok:
            errors.append(f"{category}/{case_id}: {output.rstrip()}")
    if candidate_dir:
        assertion_errors = _run_assertion_files(category, case_id, case_dir, implementation_dir)
        record("assertion-files", not assertion_errors, "\n".join(assertion_errors))
        errors.extend(assertion_errors)
    elif _real_assertion_files(case_dir):
        negative_control = _run_assertion_files(category, case_id, case_dir, starter_dir)
        passed = bool(negative_control)
        output = (
            "starter negative control rejected by executable assertions"
            if passed
            else "starter negative control unexpectedly passed every executable assertion"
        )
        record("assertion-negative-control", passed, output)
        if not passed:
            errors.append(f"{category}/{case_id}: {output}")
    if stage_log_dir is not None:
        (stage_log_dir / "stage-results.json").write_text(
            json.dumps(stage_records, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    return errors


def _select_cases(args: argparse.Namespace) -> list[tuple[str, str, Path]]:
    cases = _expected_case_dirs()
    if args.category:
        cases = [case for case in cases if case[0] == args.category]
    if args.benchmark:
        requested = set(args.benchmark)
        cases = [
            case
            for case in cases
            if case[1] in requested or f"{case[0]}/{case[1]}" in requested
        ]
    if args.limit is not None and not args.category and not args.benchmark:
        cases = [case for case in cases if _real_assertion_files(case[2])]
    if args.limit is not None:
        cases = cases[: args.limit]
    return cases


def _candidate_dirs(
    args: argparse.Namespace,
    cases: list[tuple[str, str, Path]],
) -> dict[tuple[str, str], Path]:
    if args.candidate_dir and args.candidate_root:
        raise ValueError("--candidate-dir and --candidate-root are mutually exclusive")
    if args.candidate_dir:
        if len(cases) != 1:
            raise ValueError("--candidate-dir requires exactly one selected benchmark")
        category, case_id, _case_dir = cases[0]
        return {(category, case_id): args.candidate_dir.resolve()}
    if args.candidate_root:
        root = args.candidate_root.resolve()
        return {
            (category, case_id): root / category / case_id
            for category, case_id, _case_dir in cases
        }
    return {}


TRIAL_BINDINGS = ("task", "model", "settings", "repo", "tools", "grader")
TRIAL_ISSUES = (
    "functional", "unsupported_behavior", "lost_obligation", "module_language",
    "boundary", "stale_context", "weakened_checks", "false_rejection", "readability",
)


def summarize_trials(rows: object) -> dict:
    """Describe one matched population of caller-provided counts, without certifying it."""
    gate = CONTEXT_BUDGET_MODEL["quality_cost_gate"]
    missing = gate["not_collected_value"]
    dynamic = CONTEXT_BUDGET_MODEL["context_taxonomy"]["runtime_dynamic_context"]["classes"]
    metrics = [*gate["cost_metrics"], *dynamic]
    identifiers = (*TRIAL_BINDINGS, "pair", "run", "arm", "skills")
    allowed = {*identifiers, *metrics, "first", "final"}
    arms = {"baseline": {}, "candidate": {}}
    runs, bindings = set(), set()
    revisions = {}
    if not isinstance(rows, list) or not rows:
        raise ValueError("expected a non-empty JSON array of trial records")
    for row in rows:
        if not isinstance(row, dict) or row.keys() - allowed:
            raise ValueError("expected trial fields only")
        for key in identifiers:
            value = row.get(key)
            if value == missing or not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_./-]{0,127}", value):
                raise ValueError(f"missing or invalid trial identifier for {key}")
        arm, pair = row["arm"], row["pair"]
        if arm not in arms or pair in arms[arm] or row["run"] in runs:
            raise ValueError("each pair needs one unique run per baseline and candidate arm")
        if revisions.setdefault(arm, row["skills"]) != row["skills"]:
            raise ValueError("Skill revision changed within an arm")
        for metric in metrics:
            count = row.get(metric, missing)
            if count != missing and (type(count) is not int or count < 0):
                raise ValueError(f"{metric} must be a nonnegative count or {missing}")
        for phase in ("first", "final"):
            issues = row.get(phase, missing)
            if issues != missing and (
                not isinstance(issues, list) or any(item not in TRIAL_ISSUES for item in issues)
                or len(set(issues)) != len(issues)
            ):
                raise ValueError(f"{phase} needs distinct issue categories or {missing}")
        bindings.add(tuple(row[key] for key in TRIAL_BINDINGS))
        runs.add(row["run"])
        arms[arm][pair] = row
    if len(bindings) != 1 or len(set(revisions.values())) != 2:
        raise ValueError("hold task, model, settings, repo, tools and grader fixed across two distinct Skill revisions")
    if arms["baseline"].keys() != arms["candidate"].keys() or len(arms["baseline"]) < 2:
        raise ValueError("at least two complete matched pairs are required")

    def arm_summary(records):
        summary = {}
        for phase in ("first", "final"):
            observations = [row.get(phase, missing) for row in records]
            summary[phase] = missing if missing in observations else {
                "trials_with_issues": sum(bool(issues) for issues in observations),
                "trials_by_issue": {
                    issue: sum(issue in issues for issues in observations) for issue in TRIAL_ISSUES
                },
            }
        totals = {}
        for metric in metrics:
            counts = [row.get(metric, missing) for row in records]
            totals[metric] = missing if missing in counts else sum(counts)
        return {**summary, "declared_totals": totals}

    return {
        "matched_pairs": len(arms["baseline"]),
        "live_evidence_status": missing,
        "verdict": gate["missing_evidence_verdict"],
        "arms": {arm: arm_summary(pairs.values()) for arm, pairs in arms.items()},
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--category", choices=sorted(EXPECTED_BENCHMARKS))
    parser.add_argument(
        "--benchmark",
        action="append",
        help="Benchmark id or category/id. May be provided more than once.",
    )
    parser.add_argument("--limit", type=int, help="Run only the first N selected benchmarks.")
    parser.add_argument(
        "--candidate-dir",
        type=Path,
        help="Evaluate one selected benchmark against this implementation directory.",
    )
    parser.add_argument(
        "--candidate-root",
        type=Path,
        help="Evaluate selected benchmarks against <root>/<category>/<benchmark> directories.",
    )
    parser.add_argument("--list", action="store_true", help="List selected benchmarks and exit.")
    parser.add_argument("--summarize-trials", type=Path, metavar="FILE",
                        help="Summarize matched aggregate-only trial records without executing candidates.")
    parser.add_argument(
        "--stage-log-dir",
        type=Path,
        help="Write machine-readable per-stage logs for one selected benchmark.",
    )
    args = parser.parse_args(argv)
    if args.summarize_trials is not None:
        if any(value is not None and value is not False for key, value in vars(args).items()
               if key != "summarize_trials"):
            parser.error("--summarize-trials must be used alone")
        try:
            rows = json.loads(args.summarize_trials.read_text(encoding="utf-8"),
                              object_pairs_hook=_json_object_without_duplicate_keys)
        except (OSError, ValueError, RecursionError):
            parser.error("cannot read trial JSON with unique keys")
        try:
            print(json.dumps(summarize_trials(rows), indent=2, sort_keys=True))
        except ValueError as exc:
            parser.error(str(exc))
        return 0

    cases = _select_cases(args)
    try:
        candidates = _candidate_dirs(args, cases)
    except ValueError as exc:
        parser.error(str(exc))
    if args.list:
        for category, case_id, _case_dir in cases:
            print(f"{category}/{case_id}")
        return 0
    if candidates and os.environ.get(CANDIDATE_EXECUTION_GATE) != "1":
        parser.error(
            "candidate evaluation executes candidate code; run it only in a "
            "disposable sandbox with no credentials and set "
            f"{CANDIDATE_EXECUTION_GATE}=1"
        )
    if not cases:
        print("run-codegen-benchmarks: no benchmarks selected.", file=sys.stderr)
        return 1

    errors: list[str] = []
    for category, case_id, case_dir in cases:
        stage_log_dir = None
        if args.stage_log_dir:
            stage_log_dir = args.stage_log_dir / f"{category}__{case_id}"
        errors.extend(
            _run_case(
                category,
                case_id,
                case_dir,
                candidates.get((category, case_id)),
                stage_log_dir=stage_log_dir,
            )
        )

    if errors:
        for message in errors:
            print(f"run-codegen-benchmarks: ERROR: {message}", file=sys.stderr)
        return 1
    verb = (
        "evaluated"
        if candidates
        else "executed harness and assertion negative-control checks for"
    )
    print(f"run-codegen-benchmarks: {verb} {len(cases)} benchmark(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
