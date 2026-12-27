#!/usr/bin/env python3
"""Offline, single-entry task review using the independent panel's evidence rules."""

from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import sys
from pathlib import Path

import expert_panel_attestation as panel
import expert_panel_review as review
from expert_panel_manifest import parse_json_object_bytes
from task_review_scope import binding, plan, required_tags, unbound_changes
from task_review_trace import check_trace, validate_issue
from validation_utils import CORE_CONTRACTS, ValidationProblem, behavior_eval_authority

ROOT = Path(__file__).resolve().parents[1]
CASES = Path("evals/agent-behavior/task-review")
CHOICES = {"required", "optional", "excluded"}
RESULTS = {"ok", "rule", "delivery", "execution", "fixture", "insufficient"}
digest = panel.canonical_json_sha256


def _path(path: Path, *, exists=True) -> Path:
    return review._canonical_artifact_path(
        path.as_posix(), validation_root=ROOT, label=str(path), must_exist=exists
    )


def _read(path: Path) -> dict:
    return parse_json_object_bytes(_path(path).read_bytes(), label=str(path))


def _record(path: Path, value: dict, *, create: bool) -> None:
    """Permit an identical rerun, never overwrite a stale or altered record."""
    target = _path(path, exists=False)
    if create and not target.exists():
        review._write_json(target, value, validation_root=ROOT, create_only=True)
    elif digest(_read(path)) != digest(value):
        raise ValueError(f"stale or modified {path}")


def _git(*args: str) -> str:
    return subprocess.check_output(
        ["git", *args], cwd=ROOT, text=True, timeout=30, stdin=subprocess.DEVNULL,
    ).strip()


def _commit(name: str) -> str:
    return _git("rev-parse", "--verify", "--end-of-options", f"{name}^{{commit}}")


def _case(number: str) -> dict:
    if not re.fullmatch(r"[0-9]{2}", number):
        raise ValueError("use a neutral two-digit case id")
    case = _read(CASES / f"{number}.json")
    if case["id"] != number or case["entry"] not in {"direct", "main", "return"}:
        raise ValueError("case scope mismatch")
    facts = review._string_list(case["facts"], label="facts")
    if len(facts) != len(set(facts)):
        raise ValueError("duplicate fact does not open a new point")
    visible = "\n".join([panel._text(case["task"], "task"), *facts]).casefold()
    names = set(review._string_list(case["roles"], label="roles", allow_empty=False))
    if not isinstance(case["candidates"], dict):
        raise ValueError("candidate scope must be grouped by Primary")
    for primary, owners in case["candidates"].items():
        names.add(primary)
        names.update(review._string_list(owners, label=primary))
    for field in ("sources", "trace_sources", "open"):
        review._string_list(case.get(field, []), label=field)
    if any(name.casefold() in visible for name in names) or re.search(
        r"(?:references/|expected_behavior|add_layer3_skills|supplied_bodies)", visible
    ):
        raise ValueError("answer leakage in visible facts")
    return case


def _packet(case: dict, run: str, base: str, head: str) -> dict:
    # Trace corrections can reuse requirements. A changed task, selector, owner,
    # delivery or scope cannot. The original commit pair remains audit metadata.
    if not all(re.fullmatch("[a-f0-9]{40}|[a-f0-9]{64}", rev) for rev in (base, head)):
        raise ValueError("invalid packet revision")
    task = {k: v for k, v in case.items() if k != "trace_sources"}
    tags = required_tags(ROOT, case)
    review._expertise_tags(tags, label="required tags", allow_architecture=False)
    return {
        "schema": 1, "run": run, "base": base, "head": head, "case": case["id"],
        "task_sha256": digest(task), "materials": binding(ROOT, case), "tags": tags,
    }


def _points(folder: Path, case: dict, *, create: bool) -> None:
    contract = behavior_eval_authority(CORE_CONTRACTS)["agent_visible_contract"]
    opaque = f"opaque-{case['id']:0>3}"
    if not re.fullmatch(contract["opaque_id_pattern"], opaque):
        raise ValueError("invalid visible task id")
    for i in range(len(case["facts"]) + 1):
        # Only this projection goes to the isolated reviewer before discovery.
        _record(folder / f"point-{i}.json", {
            "id": opaque, "entry": case["entry"], "point": i,
            "task": case["task"], "facts": case["facts"][:i],
        }, create=create)


def _reviewers(ballots: list[dict], packet: dict, executor: str) -> list[dict]:
    for ballot in ballots:
        panel._closed(ballot, {"packet_sha256", "voter", "points"}, "ballot")
        if ballot["packet_sha256"] != digest(packet):
            raise ValueError("wrong run, task, entry or material version")
    voters = [b["voter"] for b in ballots]
    panel._validate_reviewer_pool(voters, professional=True)
    if {v["role"] for v in voters} != {"delivery", "omissions", "visibility"}:
        raise ValueError("need three independent review perspectives")
    for voter in voters:
        review._expertise_tags(voter["expertise_tags"], label="voter", allow_architecture=True)
        _, kind = panel._validate_pro_reviewer(voter, "voter", packet["tags"])
        if (kind == "architecture") != (voter["role"] == "visibility"):
            raise ValueError("need two qualified domain voters and one architecture voter")
        if executor in {voter["agent_id"], voter["voter_id"]}:
            raise ValueError("executor cannot vote")
    return voters


def _dissent(point: dict) -> set[str]:
    return {key for key, vote in point.items() if vote["dissenting_voters"]}


def _by_obligation(case: dict, raw: dict) -> dict:
    """Align only permutations of a declared choice. Leave original votes intact."""
    if not isinstance(raw, dict):
        raise ValueError("expected an obligation map")
    aligned, seen = {}, set()
    for key, value in raw.items():
        paths = validate_issue(case, key)
        if not seen.isdisjoint(paths):
            raise ValueError(f"overlapping obligations for {key}")
        seen.update(paths)
        aligned["|".join(paths)] = value
    return aligned


def _aggregate(case: dict, voters: list[dict], ballots: list[dict], *, locked=None) -> list[dict]:
    """Align by fact boundary and owner-qualified obligation, never total score."""
    choices = CHOICES if locked is None else RESULTS
    fields = {"basis", "issues"} | ({"need"} if locked is None else set())
    count = len(case["facts"]) + 1
    for ballot in ballots:
        if not isinstance(ballot["points"], list) or len(ballot["points"]) != count:
            raise ValueError("missing or extra decision point")
    decisions = []
    for i in range(count):
        disputed = set() if locked is None else _dissent(locked[i])
        keys = set() if locked is None else set(locked[i])
        rows = []
        for ballot in ballots:
            row = ballot["points"][i]
            if locked is not None and isinstance(row, dict) and "responses" in row:
                panel._closed(row, fields | {"responses"}, "check point")
            else:
                panel._closed(row, fields, "point")
            answers = _by_obligation(case, row.get("responses", {}))
            for issue, response in panel._closed(answers, disputed, "dissent responses").items():
                panel._text(response, issue)
            for key in fields - {"issues"}:
                panel._text(row[key], key)
            issues = _by_obligation(case, row["issues"])
            if not issues:
                raise ValueError(f"empty point {i}")
            rows.append(issues)
            if locked is None:
                keys.update(issues)
        for voter, issues in zip(voters, rows, strict=True):
            missing = keys.symmetric_difference(issues)
            if missing:
                raise ValueError(f"point {i}, {voter['voter_id']} requires follow-up on {sorted(missing)}")
            if not set(issues.values()) <= choices:
                raise ValueError("unknown disposition")
        decision = {}
        for key in sorted(keys):
            votes = [
                {"voter_id": voter["voter_id"], "disposition": issues[key]}
                for voter, issues in zip(voters, rows, strict=True)
            ]
            decision[key] = panel._majority(votes, choices)
        decisions.append(decision)
    return decisions


def _reveal(case: dict, trace: dict, lock: dict) -> dict:
    oracle = CASES / f"{case['id']}.oracle.json"
    result = {"lock_sha256": digest(lock), "trace": trace}
    disputed = [sorted(_dissent(point)) for point in lock["decisions"]]
    if any(disputed):
        result["recheck"] = disputed
    if _path(oracle, exists=False).exists():
        result["oracle"] = _read(oracle)
    ids = case.get("trace_sources", [])
    if ids:
        suite = _read(Path("evals/agent-light-trajectories/cases.yaml"))
        sources = [v for v in suite["cases"] + suite["negative_cases"] if v["id"] in ids]
        if {s["id"] for s in sources} != set(ids) or len(sources) != len(ids):
            raise ValueError("unknown or ambiguous trajectory")
        result["trajectories"] = sources
    return result


def _compare(folder: Path, case: dict, voters: list[dict], lock: dict, reveal: dict) -> dict:
    version = digest(reveal)
    checks = []
    _ballot_files(folder / version, "check-")
    for i, voter in enumerate(voters, 1):
        ballot = _read(folder / version / f"check-{i}.json")
        panel._closed(ballot, {"review_sha256", "agent_id", "voter_id", "points"}, "check")
        if ballot["review_sha256"] != version or any(
            ballot[k] != voter[k] for k in ("agent_id", "voter_id")
        ):
            raise ValueError("check belongs to another trace, lock or reviewer")
        checks.append(ballot)
    findings = _aggregate(case, voters, checks, locked=lock["decisions"])
    expected = [
        {key: row["winning_disposition"] for key, row in point.items()}
        for point in lock["decisions"]
    ]
    errors = check_trace(ROOT, case, reveal["trace"], expected)
    # A supported minority finding also needs resolution. Retain the category
    # and the original observation for focused re-review on a corrected trace.
    unresolved = [
        {"point": i, "issue": key, "votes": vote["vote_counts"]}
        for i, point in enumerate(findings) for key, vote in point.items()
        if vote["vote_counts"]["ok"] != 3
    ]
    pending = []
    if not errors:
        pending = [p for step in reveal["trace"]["steps"] if step["action"] == "return"
                   for p in step["paths"]]
    result = {
        "pending_paths": pending,
        "dependent_work": "paused" if pending else "unverified" if errors or unresolved else "checked",
        "review_sha256": version, "check_sha256": [digest(c) for c in checks],
        "findings": findings, "unresolved": unresolved, "errors": errors,
        "status": "blocked" if errors or unresolved else "pass",
        "kind": reveal["trace"]["kind"], "live_evidence": "not_collected",
    }
    _record(folder / version / "decision.json", result, create=True)
    return result


def _ballot_files(folder: Path, prefix: str) -> None:
    directory = _path(folder, exists=False)
    pattern = f"{prefix}*.json" if prefix else "[0-9]*.json"
    names = {p.name for p in directory.glob(pattern)}
    expected = {f"{prefix}{n}.json" for n in range(1, 4)}
    if names != expected:
        raise ValueError(f"missing or extra ballots in {folder}: {sorted(names ^ expected)}")


def _numbers(values: object) -> tuple:
    if not isinstance(values, list) or not values or any(
        type(n) not in (int, float) or n < 0 or (type(n) is float and not math.isfinite(n))
        for n in values
    ):
        raise ValueError("expected a nonempty vector of finite nonnegative numbers")
    return tuple(values)


def _limits(args: argparse.Namespace) -> dict:
    """Verify proposed changes only. Enforced values stay with their source owners."""
    folder = Path(panel.ephemeral_review_root(args.run))
    packet = _read(folder / "limits.json")
    panel._closed(packet, {"base", "head", "items"}, "limits")
    for key in ("base", "head"):
        rev = packet[key]
        if (not re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", rev)
                or rev != getattr(args, key) or _commit(rev) != rev):
            raise ValueError(f"wrong limits {key} commit")
    items = packet["items"]
    if not isinstance(items, dict) or not items:
        raise ValueError("no limits reviewed")
    for name, item in items.items():
        panel._slug(name, "limit")
        panel._closed(item, {"source", "metric", "current", "evidence"}, name)
        panel._text(item["metric"], "metric")
        panel._text(item["evidence"], "evidence")
        _numbers(item["current"])
        source = panel._text(item["source"], "source")
        review._canonical_artifact_path(source, validation_root=ROOT, label=name, must_exist=False)
        blob = _git("ls-tree", "-z", packet["base"], "--", f":(literal){source}")
        if not blob.startswith(("100644 blob ", "100755 blob ")) or blob.partition("\t")[2] != source + "\0":
            raise ValueError(f"{name} requires a tracked source file at base")

    version = digest(packet)
    try:
        _ballot_files(folder, "")
    except ValueError as exc:
        raise ValueError(f"packet_sha256={version}, {exc}") from exc
    ballots = [_read(folder / f"{i}.json") for i in range(1, 4)]
    voters = panel._validate_reviewer_pool([b["voter"] for b in ballots], professional=False)
    if {v["role"] for v in voters.values()} != {"governance", "quality", "cost"}:
        raise ValueError("limits require governance, quality and cost reviewers")
    for ballot in ballots:
        panel._closed(ballot, {"packet_sha256", "voter", "items"}, "limits ballot")
        if ballot["packet_sha256"] != version:
            raise ValueError("stale limits ballot")
        panel._closed(ballot["items"], set(items), "reviewed limits")
    decisions = {}
    for name, item in items.items():
        proposals = {}
        votes = []
        for voter_id, ballot in zip(voters, ballots, strict=True):
            row = panel._closed(ballot["items"][name], {"proposed", "basis"}, name)
            panel._text(row["basis"], "basis")
            vector = _numbers(row["proposed"])
            if len(vector) != len(item["current"]):
                raise ValueError(f"wrong proposal length for {name}")
            votes.append({"voter_id": voter_id, "disposition": vector})
            proposals[voter_id] = row
        # A coordinate-wise majority could invent a vector that nobody endorsed.
        majority = panel._majority(votes, {v["disposition"] for v in votes})
        winner = list(majority["winning_disposition"])
        decisions[name] = {
            **item, "recommendation": "keep" if winner == item["current"] else "adjust",
            "proposed": winner, "proposals": proposals,
            "supporting_voters": majority["supporting_voters"],
            "dissenting_voters": majority["dissenting_voters"],
        }
    path = folder / "limits-decision.json"
    result = {
        "status": "recommendations-only", "base": packet["base"], "head": packet["head"],
        "packet_sha256": version, "ballot_sha256": [digest(b) for b in ballots],
        "reviewers": voters, "items": decisions, "handoff": "unverified",
    }
    _record(path, result, create=True)
    return {**result, "decision": str(path)}


def execute(args: argparse.Namespace) -> dict:
    if args.command == "limits":
        return _limits(args)
    current = _commit("HEAD")
    if args.command in {"prepare", "plan"}:
        base, head = _commit(args.base), _commit(args.head)
        if head != current:
            raise ValueError("head must match current checkout")
        if args.command == "plan":
            cases = [_case(path.stem) for path in sorted((ROOT / CASES).glob("[0-9][0-9].json"))]
            if not cases:
                raise ValueError("no task review fixtures")
            return {"base": base, "head": head, **plan(ROOT, base, head, cases)}
    folder = Path(panel.ephemeral_review_root(args.run))
    if args.command == "prepare":
        case = _case(args.case)
    else:
        saved = _read(folder / "packet.json")
        base, head = saved["base"], saved["head"]
        case = _case(saved["case"])
    packet = _packet(case, args.run, base, head)
    if current != head and (unknown := unbound_changes(ROOT, head, current, case)):
        raise ValueError(f"stale package scope: {unknown}")
    preparing = args.command == "prepare"
    _record(folder / "packet.json", packet, create=preparing)
    _points(folder, case, create=preparing)
    summary = {
        "evidence": str(folder), "run": args.run, "case": case["id"], "base": base, "head": head,
        "checked_head": current, "dirty": bool(_git("status", "--porcelain")),
        "packet_sha256": digest(packet), "handoff": "unverified",
    }
    if preparing:
        return {**summary, "status": "awaiting independent judgments"}

    _ballot_files(folder, "")
    ballots = [_read(folder / f"{i}.json") for i in range(1, 4)]
    trace = _read(CASES / f"{case['id']}.trace.json")
    voters = _reviewers(ballots, packet, panel._text(trace["executor"], "executor"))
    lock = {
        "packet_sha256": digest(packet), "ballot_sha256": [digest(b) for b in ballots],
        "decisions": _aggregate(case, voters, ballots),
    }
    _record(folder / "lock.json", lock, create=args.command == "lock")
    reveal = _reveal(case, trace, lock)
    version = digest(reveal)
    _record(folder / f"reveal-{version}.json", reveal, create=args.command != "check")
    if args.command != "check":
        return {**summary, "review_sha256": version, "status": "awaiting trace checks"}
    return {**summary, "decision": str(folder / version / "decision.json"),
            **_compare(folder, case, voters, lock, reveal)}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("plan", "prepare", "lock", "reveal", "check", "limits"):
        command = commands.add_parser(name)
        if name != "plan":
            command.add_argument("--run", required=True)
        if name in {"plan", "prepare", "limits"}:
            command.add_argument("--base", required=True)
            command.add_argument("--head", required=True)
        if name == "prepare":
            command.add_argument("--case", required=True)
    try:
        result = execute(parser.parse_args(argv))
    except (ValueError, ValidationProblem, KeyError, TypeError, OSError, subprocess.SubprocessError) as exc:
        print(f"task review unverified: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(result.get("status") == "blocked")


if __name__ == "__main__":
    sys.exit(main())
