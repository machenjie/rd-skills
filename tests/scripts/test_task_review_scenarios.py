"""Structural expectations for the adjacent task fixtures. No ballots or Host claims."""

import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from task_review_trace import check_trace


SCENARIOS = ROOT / "evals/agent-behavior/task-review"
ANALYSIS = "engineering-change-analysis"
QUALITY = "quality-test-gate"
OVERLAP = "concurrency-control"
ATOMICITY = "transaction-consistency"
MODE = "references/diagnosis-only.md"
FAILURE = "references/layer3/failure-diagnosis.md"
FRESHNESS = "references/layer3/failure-diagnosis/references/evidence-freshness.md"
SELECTOR = "references/runtime/selector.json"
SHARD = "references/runtime/selectors/failure-diagnosis-analysis.json"
COMPLETE = "references/runtime/selectors/complete.json"
GATES = "references/test-output-and-gates.md"


def fixture(case_id):
    case = json.loads((SCENARIOS / f"{case_id}.json").read_text())
    trace = json.loads((SCENARIOS / f"{case_id}.trace.json").read_text())
    return case, trace


def obligations(primary, *paths, excluded=()):
    prefix = f"skills/{primary}/"
    return {
        **{prefix + p: "required" for p in paths},
        **{prefix + p: "excluded" for p in excluded},
    }


def index(owner):
    return f"references/runtime/reference-records/{owner}.json"


def mechanism(owner):
    return (f"references/layer3/{owner}.md",
            f"references/layer3/{owner}/references/evidence-patterns.md")


class TaskReviewScenarios(unittest.TestCase):
    def test_main_diagnosis_expands_by_observation_and_reuses_transaction_guidance(self):
        patterns = "references/layer3/failure-diagnosis/references/benchmarks-and-patterns.md"
        checklist = "references/layer3/failure-diagnosis/references/checklist.md"
        comparison = "references/layer3/transaction-consistency/references/benchmarks-and-patterns.md"
        scope = [
            obligations(ANALYSIS, "SKILL.md", "references/analysis-agent.md", MODE, FAILURE,
                        FRESHNESS, patterns, excluded=(SELECTOR, SHARD, COMPLETE, checklist)),
            obligations(ANALYSIS, *mechanism(OVERLAP)),
            obligations(ANALYSIS, comparison, *mechanism(ATOMICITY)),
            obligations(ANALYSIS, FRESHNESS, *mechanism(ATOMICITY), FAILURE, MODE, excluded=(checklist,)),
        ]
        case, trace = fixture("01")
        self.assertEqual("main", case["entry"])
        self.assertEqual([], check_trace(ROOT, case, trace, scope))
        first = [step["path"] for step in trace["steps"]
                 if step["point"] == 0 and step["action"] == "apply"]
        prefix = f"skills/{ANALYSIS}/"
        self.assertLess(first.index(prefix + patterns), first.index(prefix + FAILURE))
        second = [step["path"] for step in trace["steps"]
                  if step["point"] == 2 and step["action"] == "apply"]
        self.assertLess(second.index(prefix + comparison), second.index(prefix + mechanism(ATOMICITY)[0]))
        for path in (*mechanism(ATOMICITY), FRESHNESS):
            self.assertEqual(["reuse", "apply"], [step["action"] for step in trace["steps"]
                             if step["point"] == 3 and step.get("path") == prefix + path])
        # Approval of the owner and proof map alone cannot authorize comparison.
        approval = next(step for step in trace["steps"]
                        if step["point"] == 2 and step["action"] == "approve")
        approval["paths"].remove(prefix + comparison)
        self.assertIn("unapproved", check_trace(ROOT, case, trace, scope)[0])

    def test_direct_known_overlap_and_later_serial_rollback(self):
        common = ("SKILL.md", "references/analysis-agent.md", index(ANALYSIS),
                  MODE, FAILURE, index("failure-diagnosis"), FRESHNESS,
                  "references/layer3/failure-diagnosis/references/benchmarks-and-patterns.md")
        for case_id, scope in (
            ("02", [obligations(ANALYSIS, *common, COMPLETE, index(OVERLAP), *mechanism(OVERLAP),
                                "references/evidence-patterns.md",
                                "references/layer3/failure-diagnosis/references/checklist.md",
                                excluded=(SELECTOR, SHARD, *mechanism(ATOMICITY)))]),
            ("03", [obligations(ANALYSIS, *common, SELECTOR, SHARD, excluded=(COMPLETE,)),
                    obligations(ANALYSIS, COMPLETE, index(ATOMICITY), *mechanism(ATOMICITY),
                                excluded=mechanism(OVERLAP))]),
        ):
            with self.subTest(case_id=case_id):
                case, trace = fixture(case_id)
                self.assertEqual("direct", case["entry"])
                self.assertEqual([], check_trace(ROOT, case, trace, scope))
                # One open owner cannot borrow an earlier index, even with the full body.
                owner = OVERLAP if case_id == "02" else ATOMICITY
                trace["steps"] = [step for step in trace["steps"]
                                  if not step["path"].endswith(index(owner))]
                self.assertIn(index(owner), check_trace(ROOT, case, trace, scope)[0])
                # The open dependent choice still needs the lookup even if
                # reviewers did not independently mandate the index itself.
                scope[-1][f"skills/{ANALYSIS}/{index(owner)}"] = "optional"
                self.assertIn("late owner", check_trace(ROOT, case, trace, scope)[0])

    def test_return_only_reports_both_deferred_choices_without_claiming_delivery(self):
        case, trace = fixture("04")
        patterns = "references/layer3/failure-diagnosis/references/benchmarks-and-patterns.md"
        scope = [
            obligations(ANALYSIS, "SKILL.md", "references/analysis-agent.md", MODE, FAILURE,
                        patterns, FRESHNESS, excluded=(SELECTOR, SHARD, COMPLETE)),
            obligations(ANALYSIS, *mechanism(OVERLAP)),
        ]
        self.assertEqual("return", case["entry"])
        self.assertEqual([], check_trace(ROOT, case, trace, scope))
        applied = [step["path"] for step in trace["steps"] if step["action"] == "apply"]
        prefix = f"skills/{ANALYSIS}/"
        self.assertLess(applied.index(prefix + patterns), applied.index(prefix + FAILURE))
        deferred = trace["steps"].pop()
        self.assertEqual("return", deferred["action"])
        self.assertEqual(set(scope[1]), set(deferred["paths"]))
        self.assertTrue(check_trace(ROOT, case, trace, scope))

    def test_save_and_coverage_review_share_artifacts_but_have_distinct_readers(self):
        change, task = fixture("07")
        review, audit = fixture("08")
        self.assertEqual(change["artifact"], review["artifact"])
        artifact = change["artifact"]
        self.assertEqual(artifact["files"], ["notes.py", "test_notes.py"])
        self.assertNotEqual(artifact["seed_sha256"], artifact["after_sha256"])
        for digest in (artifact["seed_sha256"], artifact["after_sha256"]):
            self.assertRegex(digest, r"^[0-9a-f]{64}$")
        self.assertNotEqual(task["executor"], audit["executor"])
        for case, trace, role in ((change, task, "task-agent"), (review, audit, "review-agent")):
            self.assertEqual(case["entry"], "direct")
            self.assertEqual(case["roles"], [role])
            self.assertEqual(trace["kind"], "self-report")
            held = {}
            for step in trace["steps"]:
                path = step["path"]
                if step["action"] in {"read", "reuse"}:
                    self.assertNotIn("from_package", step)
                    self.assertRegex(step["sha256"], r"^[0-9a-f]{64}$")
                    if step["action"] == "reuse":
                        self.assertEqual(held[step.get("from_path", path)], step["sha256"])
                    held[path] = step["sha256"]
                elif step["action"] == "apply":
                    self.assertIn(path, held)
            self.assertTrue(any(p.endswith(f"/references/{role}.md") for p in held))

    def test_coverage_review_reuses_index_for_provenance_but_local_run_skips_gate(self):
        root = ("SKILL.md", SELECTOR, index(QUALITY))
        review = [obligations(QUALITY, *root, "references/review-agent.md", excluded=(GATES,)),
                  obligations(QUALITY, GATES)]
        run = [obligations(QUALITY, *root, "references/task-agent.md", excluded=(GATES,))]
        case, trace = fixture("05")
        self.assertIn("ai-code-review-refactor", case["candidates"])
        self.assertEqual([], check_trace(ROOT, case, trace, review))
        local, command = fixture("06")
        self.assertEqual([], check_trace(ROOT, local, command, run))
        # Moving the same valid body to an unrelated proof run is overloading.
        command["steps"].extend(dict(step, point=0) for step in trace["steps"] if step["point"] == 1)
        self.assertIn("excluded", check_trace(ROOT, local, command, run)[0])
