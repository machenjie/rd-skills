"""Synthetic ballots test validation only. They never serve as expert evidence."""

import argparse
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import task_route_review as adapter


PRIMARY = "skills/quality-test-gate/SKILL.md"
ROLE = "skills/quality-test-gate/references/review-agent.md"
EXTRA = "skills/quality-test-gate/references/checklist.md"
DETAIL = "skills/quality-test-gate/references/test-output-and-gates.md"
DOMAIN = "foundation-quality-testing"
ARCH = "skill-reference-architecture"


def voter(i, tag):
    return {
        "voter_id": f"v{i}", "agent_id": f"a{i}",
        "role": ["delivery", "omissions", "visibility"][i-1],
        "expertise": ["fixture"], "expertise_tags": [tag], "independent_review": True,
        "qualification_claims": [{
            "expertise_tag": tag, "qualification_basis": "Synthetic unit test data",
            "proof_limit": "Does not establish any credentials",
        }],
    }


def put(path, value):
    path.write_text(json.dumps(value), encoding="utf-8")


class TaskReviewTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name).resolve()
        self.root = root
        self.cases = root / adapter.CASES
        self.cases.mkdir(parents=True)
        for name in [PRIMARY, ROLE, "src/control-model/core-contracts.json",
                     *(f"src/registry/{kind}-skills.yaml"
                       for kind in ("professional", "foundation", "domain"))]:
            (root / name).parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(ROOT / name, root / name)
        self.enterContext(patch.object(adapter, "ROOT", root))
        self.enterContext(patch.object(adapter, "_commit", return_value="a"*40))
        self.enterContext(patch.object(adapter, "_git", return_value=""))
        self.run_dir = root / ".rd-skills/expert-panel/demo"
        self.case = {
            "id": "01", "entry": "direct", "roles": ["review-agent"],
            "candidates": {"quality-test-gate": []}, "task": "Review test coverage.",
            "facts": ["The submitted evidence predates a new branch."],
        }
        put(self.cases / "01.json", self.case)
        self.trace = {"executor": "subject", "kind": "constructed", "steps": []}
        for path in [PRIMARY, ROLE]:
            self.trace["steps"].extend([
                {"point": 0, "action": "select", "path": path},
                {"point": 0, "action": "read", "path": path, "from_package": True},
                {"point": 0, "action": "apply", "path": path, "evidence": "Read-only gap analysis"},
            ])
        self.trace["steps"].append({
            "point": 1, "action": "apply", "path": PRIMARY, "evidence": "Prior run is stale"
        })
        put(self.cases / "01.trace.json", self.trace)
        packet = self.call("prepare")["packet_sha256"]
        self.ballots = [
            {"packet_sha256": packet, "voter": voter(i, tag), "points": [
                {"need": "Review before verdict", "basis": "Root role and scope",
                 "issues": {PRIMARY: "required", ROLE: "required"}},
                {"need": "Check freshness before verdict", "basis": "Evidence age",
                 "issues": {PRIMARY: "required"}},
            ]}
            for i, tag in enumerate([DOMAIN, DOMAIN, ARCH], 1)
        ]
        self.write_ballots()

    def call(self, command):
        return adapter.execute(argparse.Namespace(
            command=command, run="demo", case="01", base="HEAD", head="HEAD"
        ))

    def write_ballots(self):
        for i, ballot in enumerate(self.ballots, 1):
            put(self.run_dir / f"{i}.json", ballot)

    def checks(self, version, last="ok"):
        directory = self.run_dir / version
        directory.mkdir(exist_ok=True)
        for i in range(1, 4):
            put(directory / f"check-{i}.json", {
                "review_sha256": version, "voter_id": f"v{i}", "agent_id": f"a{i}",
                "points": [
                    {"basis": "Read before use", "issues": {PRIMARY: "ok", ROLE: "ok"}},
                    {"basis": "Prior run date", "issues": {PRIMARY: last if i == 3 else "ok"}},
                ],
            })

    def test_isolation_and_repair(self):
        first = json.loads((self.run_dir / "point-0.json").read_text())
        self.assertEqual(first, {"id": "opaque-001", "entry": "direct", "task": self.case["task"],
                                 "point": 0, "facts": []})
        with self.assertRaisesRegex(ValueError, "missing"):
            self.call("reveal")
        old = self.call("lock")["review_sha256"]
        with self.assertRaisesRegex(ValueError, "missing"):
            self.call("check")
        self.checks(old, "execution")
        blocked = self.call("check")
        self.assertEqual(blocked["status"], "blocked")
        self.assertEqual(blocked["unresolved"][0]["votes"]["execution"], 1)
        self.trace["steps"][-1]["evidence"] = "Excluded prior run from freshness approval"
        put(self.cases / "01.trace.json", self.trace)
        with self.assertRaisesRegex(ValueError, "missing"):
            self.call("check")
        new = self.call("reveal")["review_sha256"]
        self.assertNotEqual(new, old)
        self.checks(new)
        result = self.call("check")
        self.assertEqual(result["status"], "pass", result)
        self.assertEqual(result["handoff"], "unverified")
        self.assertEqual(result["live_evidence"], "not_collected")
        with (patch.object(adapter, "_commit", return_value="b"*40),
              patch.object(adapter, "unbound_changes", return_value=[]) as changes):
            self.assertEqual(self.call("check")["status"], "pass")
            changes.return_value = ["skills/quality-test-gate/new.md"]
            with self.assertRaisesRegex(ValueError, "stale package scope"):
                self.call("check")
        (self.root / ROLE).write_text("Changed role", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "stale"):
            self.call("check")

    def test_missing_or_disjoint_issues(self):
        (self.run_dir / "2.json").unlink()
        with self.assertRaisesRegex(ValueError, "missing"):
            self.call("lock")
        self.ballots[0]["points"][1]["issues"][EXTRA] = "required"
        self.write_ballots()
        with self.assertRaisesRegex(ValueError, "follow-up"):
            self.call("lock")
        for b, d in zip(self.ballots, ["required", "excluded", "optional"]):
            b["points"][1]["issues"][EXTRA] = d
        self.write_ballots()
        with self.assertRaisesRegex(ValueError, "majority"):
            self.call("lock")
        self.assertFalse((self.run_dir / "lock.json").exists())

    def test_alternative_order_across_lock_dissent_and_checks(self):
        forward, reverse = f"{EXTRA}|{DETAIL}", f"{DETAIL}|{EXTRA}"
        for i, ballot in enumerate(self.ballots):
            ballot["points"][1]["issues"][forward if i else reverse] = (
                "optional" if i else "excluded"
            )
        self.write_ballots()
        version = self.call("lock")["review_sha256"]
        lock = json.loads((self.run_dir / "lock.json").read_text())
        self.assertEqual(lock["ballot_sha256"], [adapter.digest(b) for b in self.ballots])
        self.assertEqual(lock["decisions"][1][forward]["dissenting_voters"], ["v1"])
        reveal = json.loads((self.run_dir / f"reveal-{version}.json").read_text())
        self.assertEqual(reveal["recheck"], [[], [forward]])
        self.checks(version)
        for i in range(1, 4):
            path = self.run_dir / version / f"check-{i}.json"
            check = json.loads(path.read_text())
            point = check["points"][1]
            point["issues"][forward if i == 1 else reverse] = "ok"
            point["responses"] = {reverse if i == 1 else forward: "No gate page was needed"}
            put(path, check)
        self.assertEqual(self.call("check")["status"], "pass")
        path = self.run_dir / version / "check-1.json"
        check = json.loads(path.read_text())
        check["points"][1]["responses"][forward] = "Duplicate response under an alias"
        put(path, check)
        with self.assertRaisesRegex(ValueError, "overlap"):
            self.call("check")

    def test_alternative_validation_precedes_lock(self):
        pair = f"{EXTRA}|{DETAIL}"
        for invalid, reason in (
            ([f"{EXTRA}|{EXTRA}"], "repeated"),
            ([pair, f"{DETAIL}|{EXTRA}"], "overlap"),
            ([pair, DETAIL], "overlap"),
            ([f"{EXTRA}|skills/quality-test-gate/references/layer3/unknown.md"], "owner"),
            ([f"{EXTRA}|skills/quality-test-gate/../other.md"], "path"),
        ):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, reason):
                for ballot in self.ballots:
                    ballot["points"][1]["issues"] = dict.fromkeys(invalid, "optional")
                self.write_ballots()
                self.call("lock")
        self.assertFalse((self.run_dir / "lock.json").exists())

    def test_namesakes_under_distinct_owners_are_not_alternatives(self):
        owners = ["integration-testing", "regression-testing"]
        case = {**self.case, "candidates": {"quality-test-gate": owners}}
        paths = [f"skills/quality-test-gate/references/layer3/{o}/references/checklist.md"
                 for o in owners]
        for path in paths:
            adapter.validate_issue(case, path)
        with self.assertRaisesRegex(ValueError, "owner"):
            adapter.validate_issue(case, "|".join(paths))

    def test_alternative_is_not_two_separate_obligations(self):
        self.ballots[0]["points"][1]["issues"] = {f"{EXTRA}|{DETAIL}": "optional"}
        for ballot in self.ballots[1:]:
            ballot["points"][1]["issues"] = {EXTRA: "optional", DETAIL: "optional"}
        self.write_ballots()
        with self.assertRaisesRegex(ValueError, "follow-up"):
            self.call("lock")

    def test_duplicate_identities_scope_qualifications_and_executor(self):
        for change in [
            {"voter_id": "v1"}, {"agent_id": "a1"}, {"agent_id": "subject"},
            {"independent_review": False}, {"role": "delivery"},
            voter(2, "foundation-architecture-design"), voter(2, ARCH), voter(2, "invented"),
        ]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.ballots[1]["voter"] = {**voter(2, DOMAIN), **change}
                self.write_ballots()
                self.call("lock")
        self.ballots[1]["voter"] = voter(2, DOMAIN)
        self.ballots[0]["packet_sha256"] = "0"*64
        self.write_ballots()
        with self.assertRaisesRegex(ValueError, "material version"):
            self.call("lock")

    def test_material_and_check_tamper(self):
        version = self.call("lock")["review_sha256"]
        self.checks(version)
        path = self.run_dir / version / "check-1.json"
        content = json.loads(path.read_text())
        put(path, {**content, "review_sha256": "0"*64})
        with self.assertRaisesRegex(ValueError, "another trace"):
            self.call("check")
        self.ballots[2]["points"][0]["basis"] = "replaced after reveal"
        self.write_ballots()
        with self.assertRaisesRegex(ValueError, "stale"):
            self.call("lock")

    def test_lock_reuse_follows_local_selector_scope(self):
        version = self.call("lock")["review_sha256"]
        self.checks(version)
        path = self.root / "src/registry/foundation-skills.yaml"
        path.write_text(path.read_text().replace("cache-stampede-or-lease-stale-ownership",
                                                 "unrelated rule", 1))
        self.assertEqual(self.call("check")["status"], "pass")
        # The owner was absent from the ballots, but the new rule could have
        # made it necessary. The old lock must not authorize this new scope.
        path.write_text(path.read_text().replace("explicit-test-data-decision", "new trigger", 1))
        with self.assertRaisesRegex(ValueError, "stale .*packet"):
            self.call("check")

    def test_leakage_and_unsafe_path(self):
        self.case["facts"] = ["add_layer3_skills: planned answer"]
        put(self.cases / "01.json", self.case)
        with self.assertRaisesRegex(ValueError, "leakage"):
            self.call("prepare")
        self.case["facts"] = ["new fact"]
        put(self.cases / "01.json", self.case)
        (self.run_dir / "packet.json").unlink()
        (self.run_dir / "packet.json").symlink_to(self.cases / "01.json")
        with self.assertRaisesRegex(ValueError, "symlink"):
            self.call("prepare")

    def test_dissent_requires_targeted_response_from_every_reviewer(self):
        self.ballots[0]["points"][1]["issues"][PRIMARY] = "optional"
        self.write_ballots()
        version = self.call("lock")["review_sha256"]
        reveal = json.loads((self.run_dir / f"reveal-{version}.json").read_text())
        self.assertEqual(reveal["recheck"], [[], [PRIMARY]])
        self.checks(version)
        with self.assertRaisesRegex(ValueError, "dissent responses"):
            self.call("check")
        for path in (self.run_dir / version).glob("check-*.json"):
            row = json.loads(path.read_text())
            row["points"][1]["responses"] = {
                PRIMARY: "The current root role includes judging stale evidence."
            }
            put(path, row)
        self.assertEqual(self.call("check")["status"], "pass")

    def test_reject_extra_ballot_and_wrong_scope(self):
        extra = self.run_dir / "4.json"
        put(extra, self.ballots[2])
        with self.assertRaisesRegex(ValueError, "extra ballots"):
            self.call("lock")
        extra.unlink()
        self.ballots[1]["points"].pop()
        self.write_ballots()
        with self.assertRaisesRegex(ValueError, "decision point"):
            self.call("lock")


class LimitsReviewTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name).resolve()
        self.enterContext(patch.object(adapter, "ROOT", root))
        self.enterContext(patch.object(adapter, "_commit", side_effect=lambda value: value))
        blob = f"100644 blob {'a'*40}\tsrc/rules.json\0"
        self.enterContext(patch.object(adapter, "_git", return_value=blob))
        self.run_dir = root / ".rd-skills/expert-panel/limits-test"
        self.run_dir.mkdir(parents=True)
        self.args = argparse.Namespace(command="limits", run="limits-test", base="a"*40, head="b"*40)
        self.packet = {
            "base": self.args.base, "head": self.args.head,
            "items": {"sample": {"source": "src/rules.json", "metric": "input bytes by role",
                                 "current": [1, 2, 3], "evidence": "Synthetic observations"}},
        }
        put(self.run_dir / "limits.json", self.packet)
        self.ballots = []
        for i, role in enumerate(["governance", "quality", "cost"], 1):
            self.ballots.append({
                "packet_sha256": adapter.digest(self.packet),
                "voter": {"voter_id": f"v{i}", "agent_id": f"a{i}", "role": role,
                          "independent_review": True, "expertise": [role]},
                "items": {"sample": {"proposed": [2, 2, 3] if i < 3 else [1, 2, 3],
                                     "basis": f"Constructed {role} judgment"}},
            })

    def run_review(self):
        for i, ballot in enumerate(self.ballots, 1):
            put(self.run_dir / f"{i}.json", ballot)
        return adapter.execute(self.args)

    def test_recommendation_only(self):
        result = self.run_review()
        self.assertEqual(result["status"], "recommendations-only")
        item = result["items"]["sample"]
        self.assertEqual(item["recommendation"], "adjust")
        self.assertEqual(item["proposed"], [2, 2, 3])
        self.assertEqual(item["dissenting_voters"], ["v3"])
        self.assertEqual(self.run_review(), result)

    def test_reject_missing_reused_or_wrong_scope_votes(self):
        with self.assertRaisesRegex(ValueError, "missing"):
            adapter.execute(self.args)
        self.ballots[1]["voter"]["agent_id"] = "a1"
        with self.assertRaisesRegex(ValueError, "identities"):
            self.run_review()
        self.ballots[1]["voter"]["agent_id"] = "a2"
        self.ballots[0]["items"].clear()
        with self.assertRaisesRegex(ValueError, "closed"):
            self.run_review()

    def test_exact_vector_majority_and_invalid_numbers(self):
        for ballot, proposal in zip(self.ballots, [[0, 2, 3], [1, 0, 3], [1, 2, 0]]):
            ballot["items"]["sample"]["proposed"] = proposal
        with self.assertRaisesRegex(ValueError, "majority"):
            self.run_review()
        for invalid in [[-1, 2, 3], [True, 2, 3], [], [1, 2], [float("inf"), 2, 3]]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.ballots[2]["items"]["sample"]["proposed"] = invalid
                self.run_review()

    def test_wrong_revision_source_or_packet(self):
        for value in ["HEAD", "c"*40]:
            self.packet["head"] = value
            put(self.run_dir / "limits.json", self.packet)
            with self.assertRaisesRegex(ValueError, "commit"):
                self.run_review()
        self.packet["head"] = self.args.head
        for value in ["../src/rules.json", "src/*.json", "src/absent"]:
            self.packet["items"]["sample"]["source"] = value
            put(self.run_dir / "limits.json", self.packet)
            with self.assertRaisesRegex(ValueError, "source|canonical"):
                self.run_review()
        self.packet["items"]["sample"].update(source="src/rules.json", current=[4, 4, 4])
        put(self.run_dir / "limits.json", self.packet)
        with self.assertRaisesRegex(ValueError, "stale"):
            self.run_review()
