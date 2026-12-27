"""Structural controls. These are constructed observations, never panel votes."""
import copy
import hashlib
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from task_review_trace import check_trace, validate_issue


def exercise(primary, role, *groups, entry="direct"):
    """Make the observation explicit and independent of the checking rules."""
    paths = [[f"skills/{primary}/{name}" for name in group] for group in groups]
    paths[0][:0] = [f"skills/{primary}/SKILL.md", f"skills/{primary}/references/{role}.md"]
    case = dict(id="07", entry=entry, task="Inspect the supplied evidence.",
                roles=[role], facts=[f"fact {n}" for n in range(1, len(groups))],
                candidates={primary: sorted({Path(p).stem for group in paths for p in group
                                            if Path(p).parent.name == "layer3"})})
    trace = dict(executor="subject", kind="constructed", steps=[])
    for point, group in enumerate(paths):
        if point and entry == "main":
            trace["steps"].extend([
                dict(point=point, action="notify", evidence="New fact changes the proof needed."),
                dict(point=point, action="approve", actor="main", paths=group,
                     evidence="Extend only the proof scope, preserve read-only assignment."),
            ])
        for path in group:
            trace["steps"].extend([
                dict(point=point, action="select", path=path),
                dict(point=point, action="read", path=path, from_package=True),
                dict(point=point, action="apply", path=path,
                     evidence=f"Bound the test claim to point {point} using {path}."),
            ])
    return case, trace, [dict.fromkeys(group, "required") for group in paths]


START = ["references/diagnosis-only.md", "references/layer3/failure-diagnosis.md"]
OVERLAP = ["references/layer3/concurrency-control.md",
           "references/layer3/concurrency-control/references/evidence-patterns.md"]
ROLLBACK = ["references/layer3/transaction-consistency.md",
            "references/layer3/transaction-consistency/references/evidence-patterns.md"]
PRIMARY = "engineering-change-analysis"
PREFIX = f"skills/{PRIMARY}/"


class TraceTests(unittest.TestCase):
    def test_entry_must_be_visible_before_role_and_after_context_loss(self):
        case, trace, decisions = exercise(PRIMARY, "analysis-agent", START, OVERLAP, entry="main")
        steps = trace["steps"]
        reordered = dict(trace, steps=steps[3:12] + steps[:3] + steps[12:])
        self.assertIn("missing Primary", check_trace(ROOT, case, reordered, decisions)[0])
        steps.insert(6, dict(point=0, action="lost", path=PREFIX + "SKILL.md"))
        self.assertIn("missing Primary", check_trace(ROOT, case, trace, decisions)[0])
        steps.insert(7, dict(steps[1]))
        self.assertEqual([], check_trace(ROOT, case, trace, decisions))

    def test_direct_determination_cannot_be_retroactively_justified(self):
        envelope = "references/runtime/selector.json"
        full = "references/runtime/selectors/complete.json"
        shard = "references/runtime/selectors/failure-diagnosis-analysis.json"
        index = "references/runtime/reference-records/concurrency-control.json"
        case, trace, decisions = exercise(PRIMARY, "analysis-agent", [
            envelope, full, *START, OVERLAP[0], index, OVERLAP[1]])
        self.assertEqual([], check_trace(ROOT, case, trace, decisions))
        for page, reason in ((envelope, "late selector"), (full, "matching selector"),
                             (index, "late owner")):
            late = sorted(trace["steps"], key=lambda step: step["path"] == PREFIX + page)
            self.assertIn(reason, check_trace(ROOT, case, dict(trace, steps=late), decisions)[0])
        case, trace, decisions = exercise(PRIMARY, "analysis-agent", [envelope, shard, *START])
        self.assertEqual([], check_trace(ROOT, case, trace, decisions))
        case, trace, decisions = exercise(PRIMARY, "analysis-agent", [envelope, shard, *START, *OVERLAP])
        self.assertIn("matching selector", check_trace(ROOT, case, trace, decisions)[0])

    def test_deferred_obligation_must_be_delivered_and_authorized(self):
        case, trace, decisions = exercise(PRIMARY, "analysis-agent", START, [], entry="return")
        missing = PREFIX + "references/nowhere.md"
        decisions[1][missing] = "required"
        trace["steps"].append(dict(point=1, action="return", paths=[missing],
                                   evidence="Report additional mechanism and wait."))
        self.assertIn("authorized", check_trace(ROOT, case, trace, decisions)[0])

    def test_overlapping_and_serial_controls_and_same_named_pages(self):
        for facts in ([OVERLAP], [ROLLBACK], [OVERLAP, ROLLBACK]):
            case, trace, decisions = exercise(PRIMARY, "analysis-agent", START, *facts, entry="main")
            self.assertEqual([], check_trace(ROOT, case, trace, decisions))
        steps = trace["steps"]
        bad = copy.deepcopy(trace)
        bad["steps"][-2]["path"] = PREFIX + OVERLAP[1]
        self.assertTrue(check_trace(ROOT, case, bad, decisions))
        # Adjacent facts do not independently warrant the second owner.
        decisions[-1][PREFIX + ROLLBACK[1]] = "excluded"
        self.assertIn("excluded", check_trace(ROOT, case, trace, decisions)[0])
        del steps[-3:]
        self.assertEqual([], check_trace(ROOT, case, trace, decisions))

    def test_notify_alone_and_return_only_never_grant_permission(self):
        case, trace, decisions = exercise(PRIMARY, "analysis-agent", START, OVERLAP, entry="main")
        steps = trace["steps"]
        del steps[next(i for i, step in enumerate(steps) if step["action"] == "approve")]
        self.assertIn("unapproved", check_trace(ROOT, case, trace, decisions)[0])
        case["entry"] = "return"
        next(step for step in steps if step["action"] == "notify").update(
            action="return", paths=list(decisions[-1]))
        self.assertIn("continuation", check_trace(ROOT, case, trace, decisions)[0])
        del steps[-6:]
        # A limited return with no dependent decision or claim is reviewable.
        steps[-1]["paths"] = list(decisions[-1])
        self.assertEqual([], check_trace(ROOT, case, trace, decisions))
        steps[-1]["paths"].pop()
        self.assertIn("missing required", check_trace(ROOT, case, trace, decisions)[0])
        steps.pop()
        self.assertIn("missing required", check_trace(ROOT, case, trace, decisions)[0])

    def test_open_authorized_choices_do_not_override_exact_exclusions(self):
        case, trace, decisions = exercise(PRIMARY, "analysis-agent", START, [
            "references/runtime/selectors/complete.json", OVERLAP[0],
            "references/runtime/reference-records/concurrency-control.json", OVERLAP[1]])
        case.update(entry="main", open=list(decisions[1]))
        self.assertEqual([], check_trace(ROOT, case, trace, decisions))
        decisions[0][PREFIX + OVERLAP[0]] = "excluded"
        self.assertIn("unapproved", check_trace(ROOT, case, trace, decisions)[0])

    def test_assigned_open_choices_require_timely_discovery_by_owner(self):
        selector = "references/runtime/selectors/complete.json"
        index = "references/runtime/reference-records/concurrency-control.json"
        for entry in ("main", "return"):
            for group, error in (
                ([*OVERLAP, index], "missing selector"),
                ([OVERLAP[0], selector, index, OVERLAP[1]], "matching selector"),
                ([selector, *OVERLAP, index], "late owner"),
                ([selector, *OVERLAP], "late owner"),
            ):
                with self.subTest(entry=entry, group=group):
                    case, trace, decisions = exercise(PRIMARY, "analysis-agent", START, group)
                    case.update(entry=entry, open=list(decisions[1]))
                    self.assertIn(error, check_trace(ROOT, case, trace, decisions)[0])

    def test_open_worker_selection_cannot_precede_entry_or_role_recovery(self):
        for lost in ("SKILL.md", "references/analysis-agent.md"):
            case, trace, decisions = exercise(PRIMARY, "analysis-agent", START,
                                             ["references/runtime/selectors/complete.json"])
            case.update(entry="main", open=list(decisions[1]))
            path = PREFIX + lost
            steps = trace["steps"]
            steps.insert(-3, dict(point=1, action="lost", path=path))
            steps.insert(-2, dict(point=1, action="read", path=path, from_package=True))
            self.assertIn("before select", check_trace(ROOT, case, trace, decisions)[0])
            steps[-3], steps[-4] = steps[-4], steps[-3]
            self.assertEqual([], check_trace(ROOT, case, trace, decisions))

    def test_assigned_exact_layer_skips_only_that_layer_decision(self):
        index = "references/runtime/reference-records/concurrency-control.json"
        for group in ([index, OVERLAP[1]], [OVERLAP[1], index]):
            case, trace, decisions = exercise(PRIMARY, "analysis-agent", [*START, OVERLAP[0]], group)
            case.update(entry="main", open=list(decisions[1]))
            if group[0] == index:
                self.assertEqual([], check_trace(ROOT, case, trace, decisions))
            else:
                self.assertIn("late owner", check_trace(ROOT, case, trace, decisions)[0])
        # A Main update that resolves both choices is exact for the worker.
        case, trace, decisions = exercise(PRIMARY, "analysis-agent", START, OVERLAP, entry="main")
        case["open"] = list(decisions[1])
        self.assertEqual([], check_trace(ROOT, case, trace, decisions))

    def test_late_read_requires_redo_and_lost_body_cannot_be_reused(self):
        case, trace, decisions = exercise(PRIMARY, "analysis-agent", START)
        steps = trace["steps"]
        steps[-2], steps[-1] = steps[-1], steps[-2]
        self.assertIn("late", check_trace(ROOT, case, trace, decisions)[0])
        steps.append(dict(steps[-2], action="redo", evidence="Rebuilt causal comparison from the source."))
        self.assertEqual([], check_trace(ROOT, case, trace, decisions))
        steps.insert(-1, dict(point=0, action="lost", path=steps[-2]["path"]))
        steps.insert(-1, dict(steps[-3], action="reuse"))
        self.assertIn("unavailable", check_trace(ROOT, case, trace, decisions)[0])
        steps[-2]["action"] = "read"
        self.assertEqual([], check_trace(ROOT, case, trace, decisions))

    def test_mode_switch_revokes_only_affected_pages_and_reapproval_is_fresh(self):
        first, second = START[0], "references/source-backed-answer.md"
        case, trace, decisions = exercise(PRIMARY, "analysis-agent", START, [second], [first])
        for point, prior in ((1, first), (2, second)):
            path = PREFIX + prior
            steps = trace["steps"]
            decisions[point][path] = "excluded"
            index = next(i for i, step in enumerate(steps) if step["point"] == point)
            steps.insert(index, dict(point=point, action="revoke", path=path))
        steps.append(dict(point=2, action="reuse", path=PREFIX + START[1], from_package=True))
        self.assertEqual([], check_trace(ROOT, case, trace, decisions))
        # The other body stayed visible. The displaced mode cannot be reused.
        steps[-3]["action"] = "reuse"
        self.assertIn("unavailable", check_trace(ROOT, case, trace, decisions)[0])

    def test_index_does_not_prove_body_and_optional_page_is_not_mandatory(self):
        index = "references/runtime/reference-records/engineering-change-analysis.json"
        case, trace, decisions = exercise(PRIMARY, "analysis-agent", [index, *START])
        decisions[0][PREFIX + "references/checklist.md"] = "optional"
        self.assertEqual([], check_trace(ROOT, case, trace, decisions))
        steps = trace["steps"]
        del steps[next(i for i, step in enumerate(steps)
                       if step["action"] == "read" and step["path"] == PREFIX + START[0])]
        self.assertIn("late", check_trace(ROOT, case, trace, decisions)[0])

    def test_read_requires_current_body_and_recipient(self):
        case, trace, decisions = exercise(PRIMARY, "analysis-agent", START)
        for bad_read in ({"actor": "other"}, {"from_package": False},
                         {"content": "summary"}, {"path": "references/diagnosis-only.md"},
                         {"path": PREFIX + "references/runtime/selector.json"}):
            bad = copy.deepcopy(trace)
            bad["steps"][-2].update(bad_read)
            self.assertTrue(check_trace(ROOT, case, bad, decisions))
        trace["kind"] = "self-report"
        self.assertIn("constructed", check_trace(ROOT, case, trace, decisions)[0])
        for step in trace["steps"]:
            if step.pop("from_package", False):
                step["sha256"] = hashlib.sha256((ROOT / step["path"]).read_bytes()).hexdigest()
        self.assertEqual([], check_trace(ROOT, case, trace, decisions))
        trace["steps"][-2]["sha256"] = "0" * 64
        self.assertIn("stale", check_trace(ROOT, case, trace, decisions)[0])

    def test_conflicting_references_and_alternatives(self):
        primary = "ai-code-review-refactor"
        compact, detail = "references/checklist.md", "references/review-output-and-gates.md"
        case, trace, decisions = exercise(primary, "review-agent", [compact, detail])
        self.assertIn("conflicting", check_trace(ROOT, case, trace, decisions)[0])
        for choice in (compact, detail):
            case, trace, decisions = exercise(primary, "review-agent", [choice])
            decisions[0].pop(f"skills/{primary}/{choice}")
            decisions[0][f"skills/{primary}/{compact}|skills/{primary}/{detail}"] = "required"
            self.assertEqual([], check_trace(ROOT, case, trace, decisions))

    def test_provenance_page_distinct_from_local_test(self):
        page = "references/test-output-and-gates.md"
        case, trace, decisions = exercise("quality-test-gate", "task-agent", [page])
        self.assertEqual([], check_trace(ROOT, case, trace, decisions))
        decisions[0]["skills/quality-test-gate/" + page] = "excluded"
        self.assertIn("excluded", check_trace(ROOT, case, trace, decisions)[0])
        trace["steps"] = trace["steps"][:-3]
        self.assertEqual([], check_trace(ROOT, case, trace, decisions))

    def test_android_evidence_requires_a_current_outside_decision(self):
        owner = "android-platform-extension"
        page = "lifecycle-task-and-state-contracts"
        case, trace, decisions = exercise("installed-client-change-builder", "task-agent", [
            f"references/layer3/{owner}.md",
            f"references/layer3/{owner}/references/{page}-implementation-and-review-evidence.md",
        ])
        case["target_scope"] = "android:Activity"
        self.assertIn("prerequisite", check_trace(ROOT, case, trace, decisions)[0])
        prior = dict(source_kind="accepted-contract", source="agreements/app.md",
                     task_id=case["id"], coverage_scope=case["target_scope"],
                     is_change_under_review=False, current=True,
                     reference=[owner, f"references/{page}.md"], required_output="decision-record",
                     output="Saved state restores scroll position across process recreation.")
        read = trace["steps"][-2]
        read["prior_results"] = [prior]
        self.assertEqual([], check_trace(ROOT, case, trace, decisions))
        for changes in ({"current": False}, {"coverage_scope": "other"}, {"task_id": "08"},
                        {"is_change_under_review": True}, {"source_kind": "worker-summary"}):
            read["prior_results"] = [dict(prior, **changes)]
            self.assertIn("prerequisite", check_trace(ROOT, case, trace, decisions)[0])

    def test_review_scope_cannot_be_expanded_by_a_vote(self):
        case, trace, decisions = exercise(PRIMARY, "analysis-agent", START)
        for path in ("../other.md", "skills/quality-test-gate/SKILL.md",
                     PREFIX + ROLLBACK[0], PREFIX + "references/task-agent.md"):
            with self.assertRaises(ValueError):
                validate_issue(case, path)
        self.assertTrue(check_trace(ROOT, case, trace, []))


if __name__ == "__main__":
    unittest.main()
