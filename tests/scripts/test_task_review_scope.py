"""Task material currentness on temporary copies of shipped sources and projections."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from task_review_scope import TRAJECTORIES, affected, binding, required_tags, unbound_changes


ANALYSIS = "engineering-change-analysis"
ROUTER = "src/control-skills/engineering-control-plane/references/professional-skill-router.md"
DIAGNOSIS = {
    "id": "01", "task": "Investigate the intermittent write.", "facts": ["Two writers overlap."],
    "entry": "main", "roles": ["analysis-agent"],
    "candidates": {ANALYSIS: ["failure-diagnosis", "concurrency-control", "transaction-consistency"]},
    "trace_sources": ["diagnosis-concurrency-tx-midtask-notify"],
}
DIRECT = dict(DIAGNOSIS, id="02", entry="direct", trace_sources=[])
REVIEW = {
    "id": "03", "task": "Review test freshness.", "facts": [], "entry": "direct",
    "roles": ["review-agent"], "candidates": {"quality-test-gate": []},
}


class TaskReviewScopeTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        paths = {TRAJECTORIES, *binding(ROOT, DIAGNOSIS), *binding(ROOT, REVIEW)}
        for path in paths - {"@case"}:
            (self.root / path).parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(ROOT / path, self.root / path)

    def git(self, *args):
        return subprocess.check_output(
            ["git", "-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid",
             "-c", "commit.gpgsign=false", *args], cwd=self.root, text=True,
        ).strip()

    def commit(self):
        self.git("add", ".")
        self.git("commit", "-qm", "fixture")
        return self.git("rev-parse", "HEAD")

    def test_only_top_router_change_reopens_coordinated_entry(self):
        self.git("init", "-q")
        base = self.commit()
        cases = [DIAGNOSIS, DIRECT, dict(DIAGNOSIS, id="04", entry="return")]
        before = [binding(self.root, case) for case in cases]
        with (self.root / ROUTER).open("a") as stream:
            stream.write("\nChange only the initial assignment.\n")
        head = self.commit()
        self.assertEqual(affected(self.root, base, head, cases), {"01": [ROUTER], "04": [ROUTER]})
        self.assertEqual([old != binding(self.root, c) for old, c in zip(before, cases)],
                         [True, False, True])
        (self.root / "README.md").write_text("Unrelated documentation")
        self.assertEqual(affected(self.root, head, self.commit(), cases), {})
        self.assertEqual(binding(self.root, DIRECT), before[1])

    def test_trajectory_only_changes_reuse_judgment(self):
        self.git("init", "-q")
        base = self.commit()
        before = binding(self.root, DIAGNOSIS)
        path = self.root / TRAJECTORIES
        doc = json.loads(path.read_bytes())
        doc["cases"][0]["steps"].clear()
        path.write_text(json.dumps(doc))
        neighbor = self.commit()
        self.assertEqual(affected(self.root, base, neighbor, [DIAGNOSIS]), {})
        row = next(r for r in doc["cases"] if r["id"] in DIAGNOSIS["trace_sources"])
        row["steps"].clear()
        path.write_text(json.dumps(doc))
        self.assertEqual(affected(self.root, neighbor, self.commit(), [DIAGNOSIS, DIRECT]),
                         {"01": [TRAJECTORIES]})
        self.assertEqual(binding(self.root, DIAGNOSIS), before)
        self.assertNotEqual(binding(self.root, dict(DIAGNOSIS, facts=[])), before)

    def test_negative_trace_is_planned_without_reopening_requirement_judgment(self):
        self.git("init", "-q")
        base = self.commit()
        path = self.root / TRAJECTORIES
        doc = json.loads(path.read_bytes())
        row = doc["negative_cases"][0]
        case = dict(DIAGNOSIS, id="04", trace_sources=[row["id"]])
        row["steps"].clear()
        path.write_text(json.dumps(doc))
        head = self.commit()
        self.assertEqual(affected(self.root, base, head, [case, DIAGNOSIS]), {"04": [TRAJECTORIES]})
        self.assertEqual(unbound_changes(self.root, base, head, case), [])

    def test_unindexed_owner_addition_or_deletion_blocks_reuse(self):
        self.git("init", "-q")
        base = self.commit()
        before = binding(self.root, DIAGNOSIS)
        relative = f"skills/{ANALYSIS}/references/unknown.md"
        extra = self.root / relative
        extra.write_text("A previously unseen reference.")
        added = self.commit()
        self.assertEqual(binding(self.root, DIAGNOSIS), before)
        self.assertEqual(unbound_changes(self.root, base, added, DIAGNOSIS), [relative])
        self.assertEqual(unbound_changes(self.root, base, added, REVIEW), [])
        self.assertEqual(unbound_changes(self.root, added, added, DIAGNOSIS), [])
        extra.unlink()
        deleted = self.commit()
        self.assertEqual(unbound_changes(self.root, added, deleted, DIAGNOSIS), [relative])

    def test_source_role_handoff_missed_candidate_and_each_projection_are_material(self):
        before = binding(self.root, DIAGNOSIS)
        refs = f"skills/{ANALYSIS}/references"
        for path in (
            "src/control-prompts/main-control-agent.md",
            "src/control-prompts/analysis-agent.md",
            "src/control-skills/engineering-control-plane/references/implementation-handoff-template.md",
            "skills/engineering-control-plane/references/professional-skill-router.md",
            f"{refs}/runtime/selectors/complete.json",
            f"{refs}/runtime/selectors/failure-diagnosis-analysis.json",
            f"{refs}/runtime/reference-records/transaction-consistency.json",
            f"{refs}/layer3/concurrency-control/references/evidence-patterns.md",
            f"{refs}/layer3/transaction-consistency/references/evidence-patterns.md",
            "src/foundation/capabilities/transaction-consistency/references/evidence-patterns.md",
        ):
            with self.subTest(path=path):
                file = self.root / path
                data = file.read_bytes()
                file.write_bytes(data + b"\n")
                changed = binding(self.root, DIAGNOSIS)
                self.assertEqual([k for k, v in changed.items() if v != before.get(k)], [path])
                file.write_bytes(data)
        self.assertIn("specialty-transaction-consistency", required_tags(self.root, DIAGNOSIS))
        self.assertEqual(required_tags(self.root, REVIEW), ["foundation-quality-testing"])
        with self.assertRaises(ValueError):
            required_tags(self.root, dict(DIAGNOSIS, candidates={ANALYSIS: ["unknown"]}))

    def test_direct_discovery_and_review_target(self):
        original = binding(self.root, REVIEW)
        path = self.root / f"skills/{ANALYSIS}/SKILL.md"
        path.write_text(path.read_text() + "\nUnseen body")
        self.assertEqual(binding(self.root, REVIEW), original)
        path.write_text(path.read_text().replace("description:", "description: Review"))
        self.assertNotEqual(binding(self.root, REVIEW), original)

    def test_review_target_change_does_not_reopen_diagnosis_but_projection_change_does(self):
        self.git("init", "-q")
        base = self.commit()
        source = "scripts/validation_utils.py"
        path = self.root / source
        before = binding(self.root, DIAGNOSIS)
        path.write_text(path.read_text().replace("_classify_review_target(", "_changed_classifier("))
        updated = self.commit()
        self.assertEqual(affected(self.root, base, updated, [DIAGNOSIS, REVIEW]), {"03": [source]})
        self.assertEqual(binding(self.root, DIAGNOSIS), before)
        path.write_text(path.read_text().replace("layer3_selector_ai_projection(", "_changed_projection("))
        self.assertEqual(affected(self.root, updated, self.commit(), [DIAGNOSIS, REVIEW]),
                         {"01": [source], "03": [source]})

    def test_unsafe_sources_and_ambiguous_commits_fail_closed(self):
        with self.assertRaises(ValueError):
            binding(self.root, dict(DIAGNOSIS, sources=["src/../README.md"]))
        with self.assertRaises(ValueError):
            affected(self.root, "HEAD~1", "HEAD", [DIAGNOSIS])
