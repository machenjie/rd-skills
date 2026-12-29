"""Structural controls. These are constructed observations, never panel votes."""
import copy
import hashlib
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from task_review_trace import check_trace, validate_issue
from validation_utils import (
    _live_route_selector_authority,
    _load_handoff_registry_rows_and_authority,
    layer3_selector_runtime_projection,
    layer3_selector_runtime_selection_receipt,
)


def exercise(primary, role, *groups, entry="direct", exact=()):
    """Make the observation explicit and independent of the checking rules."""
    paths = [[f"skills/{primary}/{name}" for name in group] for group in groups]
    paths[0][:0] = [f"skills/{primary}/SKILL.md", f"skills/{primary}/references/{role}.md"]
    case = dict(id="07", entry=entry, task="Inspect the supplied evidence.",
                exact=[f"skills/{primary}/{path}" for path in exact],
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
        case, trace, decisions = exercise(PRIMARY, "analysis-agent", START, OVERLAP, entry="main", exact=START)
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
            envelope, full, *START, OVERLAP[0], index, OVERLAP[1]], exact=[START[0]])
        self.assertEqual([], check_trace(ROOT, case, trace, decisions))
        for page, reason in ((envelope, "late selector"), (full, "matching selector"),
                             (index, "late owner")):
            late = sorted(trace["steps"], key=lambda step: step["path"] == PREFIX + page)
            self.assertIn(reason, check_trace(ROOT, case, dict(trace, steps=late), decisions)[0])
        case, trace, decisions = exercise(PRIMARY, "analysis-agent", [envelope, shard, *START], exact=[START[0]])
        self.assertEqual([], check_trace(ROOT, case, trace, decisions))
        case, trace, decisions = exercise(PRIMARY, "analysis-agent", [envelope, shard, *START, *OVERLAP],
                                          exact=[START[0]])
        self.assertIn("matching selector", check_trace(ROOT, case, trace, decisions)[0])

    def test_source_discovery_preserves_whole_choices_until_the_next_use(self):
        index = "references/runtime/reference-records/quality-test-gate.json"
        page = "references/checklist.md"
        case, trace, decisions = exercise("quality-test-gate", "review-agent", [], [index, page])
        case["artifact"] = dict(files=["lib/example"], seed_sha256="a" * 64, after_sha256="b" * 64)
        intake, current = decisions
        lookup, selected = current
        alternative = selected.replace(page, "references/test-structure-boundaries.md")
        choice = "|".join((selected, alternative))
        del current[selected]
        intake.update({lookup: "required", choice: "required"})
        steps = trace["steps"]
        start, index_steps, page_steps = steps[:6], steps[6:9], steps[9:]
        for step in start:
            if step["action"] == "apply":
                step.update(discovery_only=True, evidence="Inspect only the supplied lib/example versions.")
                steps.extend([dict(action="reuse", point=1, path=step["path"], from_package=True),
                              dict(action="apply", point=1, path=step["path"],
                                   evidence="Assess the changed assertions after the comparison.")])
        conclusion = steps[-4:]
        original = copy.deepcopy(decisions)
        self.assertEqual([], check_trace(ROOT, case, trace, decisions))
        self.assertEqual(original, decisions)
        for key, value, reason in ((choice, "excluded", "conflicting"), (choice, "optional", "conflicting"),
                                   (selected, "required", "overlapping"), (alternative, "excluded", "overlapping")):
            narrowed = [intake, {**current, key: value}]
            self.assertIn(reason, check_trace(ROOT, case, trace, narrowed)[0])
        # Even an intact choice must be used by the first point after discovery.
        late = start + index_steps + conclusion + [dict(s, point=2) for s in page_steps]
        errors = check_trace(ROOT, dict(case, facts=["comparison", "later"]), dict(trace, steps=late),
                             [*decisions, {choice: "required"}])
        self.assertIn("missing required application at 1", errors[0])
        for entry in ("main", "return"):
            self.assertIn("direct discovery", check_trace(ROOT, dict(case, entry=entry), trace, decisions)[0])
        for artifact in (None, {"files": ["lib/example"]}, dict(case["artifact"], files=["../example"]),
                         dict(case["artifact"], after_sha256="bad")):
            self.assertTrue(check_trace(ROOT, dict(case, artifact=artifact), trace, decisions))
        case["candidates"]["ai-code-review-refactor"] = []
        case["roles"].append("task-agent")
        for path in ("skills/ai-code-review-refactor/SKILL.md", "skills/quality-test-gate/references/task-agent.md"):
            changed = start + [dict(action="select", path=path, point=1)] + steps[len(start):]
            self.assertIn("changed owner", check_trace(ROOT, case, dict(trace, steps=changed), decisions)[0])
        for bad, reason in (
            (start[:-1] + [dict(start[-1], discovery_only=1)] + steps[len(start):], "direct discovery"),
            (start + [dict(s, point=0) for s in index_steps] + page_steps + conclusion, "only the initial"),
            (start + conclusion + index_steps + page_steps, "late material"),
            (start + [dict(start[0], action="lost", point=1)] + steps[len(start):], "continuation"),
            (start + page_steps + index_steps + conclusion, "late owner"),
            (start + index_steps + [page_steps[0], page_steps[2]] + conclusion, "late use"),
            (steps[:-1], "missing entry or role"),
        ):
            with self.subTest(reason=reason):
                self.assertIn(reason, check_trace(ROOT, case, dict(trace, steps=bad), decisions)[0])

    def test_comparison_before_entry_preserves_initial_requirements_and_verdict_order(self):
        index = "references/runtime/reference-records/quality-test-gate.json"
        page = "references/checklist.md"
        case, trace, points = exercise("quality-test-gate", "review-agent", [], [index, page])
        case["artifact"] = dict(files=["example.py"], seed_sha256="a" * 64, after_sha256="b" * 64)
        intake, current = points
        entry, role = intake
        lookup, checklist = current
        intake[checklist] = current.pop(checklist)
        opening, materials = trace["steps"][:6], trace["steps"][6:]
        for step in opening:
            if step["action"] == "apply":
                step.update(discovery_only=True, evidence="Scope the review of the supplied example.py files.")
        verdict = [dict(point=1, action="apply", path=path, evidence="Judge the updated assertions.")
                   for path in (entry, role)]
        # Either intake order must use the same required checklist before the verdict.
        before = dict(trace, steps=opening + materials + verdict)
        self.assertEqual([], check_trace(ROOT, case, before, points))
        opening = [dict(s, point=1) for s in opening]
        steps = opening + materials + verdict

        def compare(events=steps, task=case, decisions=points):
            return check_trace(ROOT, task, dict(trace, steps=events), decisions)

        original = copy.deepcopy(points)
        self.assertEqual([], compare())
        self.assertEqual(original, points)
        for key in (entry, role, checklist):
            for disposition in ("excluded", "optional"):
                conflict = [intake, {**current, key: disposition}]
                self.assertIn("conflicting requirement", check_trace(ROOT, case, before, conflict)[0])
                self.assertIn("conflicting requirement", compare(decisions=conflict)[0])
        choice = checklist + "|" + checklist.replace(page, "references/test-structure-boundaries.md")
        split = [intake, {**current, choice: "required"}]
        self.assertIn("overlapping obligations", compare(decisions=split)[0])
        for key in (entry, role):
            optional = [{**intake, key: "optional"}, {**current, key: "required"}]
            self.assertIn("only the initial entry and role", compare(decisions=optional)[0])
        for change in (dict(entry="main"), dict(entry="return"), dict(exact=[entry]), dict(open=[lookup]),
                       dict(handoff={"path": "direct"}), dict(artifact=None),
                       dict(artifact={**case["artifact"], "seed_sha256": "invalid"})):
            with self.subTest(change=change):
                self.assertTrue(compare(task=dict(case, **change)))
        for pos in range(len(opening)):
            with self.subTest(omitted=pos):
                self.assertTrue(compare(steps[:pos] + steps[pos + 1:]))
        for pos, reason in ((2, "must open with the entry"), (5, "only the initial entry and role")):
            partial = copy.deepcopy(steps)
            del partial[pos]["discovery_only"]
            self.assertIn("direct discovery", compare(partial)[0])
            # A verdict marker cannot replace the missing scoping marker.
            partial[-1]["discovery_only"] = True
            self.assertIn(reason, compare(partial)[0])
        for invalid, reason in (
            ([], "missing required application at 0"),
            (opening, "missing entry or role application"),
            (steps[:-1], "missing entry or role application"),
            ([dict(steps[0], point=0), *steps[1:]], "direct discovery"),
            ([*steps[:2], dict(steps[2], discovery_only=1), *steps[3:]], "direct discovery"),
            ([*steps[:2], dict(steps[2], exploratory=True), *steps[3:]], "only the initial entry and role"),
            ([*steps[:2], steps[3], steps[2], *steps[4:]], "must open with the entry"),
            ([*opening, *verdict, *materials], "late material"),
            ([*opening, *materials[:3], *verdict], "missing required application at 1"),
            ([*opening, *materials[3:], *materials[:3], *verdict], "late owner"),
        ):
            with self.subTest(reason=reason):
                self.assertIn(reason, compare(invalid)[0])
        case["candidates"]["ai-code-review-refactor"] = []
        case["roles"].append("task-agent")
        for other in ("skills/ai-code-review-refactor/SKILL.md", role.replace("review-agent", "task-agent")):
            changed = [*opening, dict(action="select", path=other, point=1), *materials, *verdict]
            self.assertIn("changed owner", compare(changed)[0])

    def test_deferred_obligation_must_be_delivered_and_authorized(self):
        case, trace, decisions = exercise(PRIMARY, "analysis-agent", START, [], entry="return", exact=START)
        missing = PREFIX + "references/nowhere.md"
        decisions[1][missing] = "required"
        trace["steps"].append(dict(point=1, action="return", paths=[missing],
                                   evidence="Report additional mechanism and wait."))
        self.assertIn("authorized", check_trace(ROOT, case, trace, decisions)[0])

    def test_overlapping_and_serial_controls_and_same_named_pages(self):
        for facts in ([OVERLAP], [ROLLBACK], [OVERLAP, ROLLBACK]):
            case, trace, decisions = exercise(PRIMARY, "analysis-agent", START, *facts, entry="main", exact=START)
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
        case, trace, decisions = exercise(PRIMARY, "analysis-agent", START, OVERLAP, entry="main", exact=START)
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
            "references/runtime/reference-records/concurrency-control.json", OVERLAP[1]], exact=START)
        case.update(entry="main", open=list(decisions[1]))
        self.assertEqual([], check_trace(ROOT, case, trace, decisions))
        decisions[0][PREFIX + OVERLAP[0]] = "excluded"
        self.assertIn("unapproved", check_trace(ROOT, case, trace, decisions)[0])

    def test_assigned_open_choices_require_timely_discovery_by_owner(self):
        selector = "references/runtime/selectors/complete.json"
        index = "references/runtime/reference-records/concurrency-control.json"
        for entry in ("direct", "main", "return"):
            for group, error in (
                (OVERLAP, "missing selector"),
                ([*OVERLAP, index], "missing selector"),
                ([OVERLAP[0], selector, index, OVERLAP[1]], "matching selector"),
                ([selector, *OVERLAP, index], "late owner"),
                ([selector, *OVERLAP], "late owner"),
            ):
                with self.subTest(entry=entry, group=group):
                    case, trace, decisions = exercise(PRIMARY, "analysis-agent", START, group, exact=START)
                    case.update(entry=entry, open=list(decisions[1]))
                    self.assertIn(error, check_trace(ROOT, case, trace, decisions)[0])

    def test_initial_authority_and_reuse_of_only_a_current_owner_index(self):
        index = "references/runtime/reference-records/concurrency-control.json"
        case, trace, decisions = exercise(PRIMARY, "analysis-agent",
                                          [*START, OVERLAP[0], index], [OVERLAP[1]],
                                          exact=[*START, OVERLAP[0]])
        case["open"] = [PREFIX + index, PREFIX + OVERLAP[1]]
        for entry in ("direct", "main", "return"):
            case["entry"] = entry
            self.assertEqual([], check_trace(ROOT, case, trace, decisions))
            lost = dict(point=1, action="lost", path=PREFIX + index)
            steps = trace["steps"][:-3] + [lost] + trace["steps"][-3:]
            self.assertIn("late owner", check_trace(ROOT, case, dict(trace, steps=steps), decisions)[0])
            # Without initial evidence, neither entry nor a required vote
            # establishes an exact mechanism selection.
            problem = check_trace(ROOT, dict(case, exact=[PREFIX + p for p in START]), trace, decisions)
            self.assertIn("missing selector" if entry == "direct" else "unapproved", problem[0])

    def test_direct_index_needs_its_own_root_selection_or_exact_grant(self):
        index = "references/runtime/reference-records/concurrency-control.json"
        complete = "references/runtime/selectors/complete.json"
        case, trace, decisions = exercise(PRIMARY, "analysis-agent", [complete, index, OVERLAP[0]],
                                          exact=[OVERLAP[0]])
        self.assertEqual([], check_trace(ROOT, case, trace, decisions))
        case["candidates"]["backend-change-builder"] = ["concurrency-control"]
        for grant in ([], ["skills/backend-change-builder/" + OVERLAP[0]]):
            errors = check_trace(ROOT, dict(case, exact=grant), trace, decisions)
            self.assertIn("unselected owner", errors[0])

    def test_open_worker_selection_cannot_precede_entry_or_role_recovery(self):
        for lost in ("SKILL.md", "references/analysis-agent.md"):
            case, trace, decisions = exercise(PRIMARY, "analysis-agent", START,
                                             ["references/runtime/selectors/complete.json"], exact=START)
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
            case, trace, decisions = exercise(PRIMARY, "analysis-agent", [*START, OVERLAP[0]], group,
                                               exact=[*START, OVERLAP[0]])
            case.update(entry="main", open=list(decisions[1]))
            if group[0] == index:
                self.assertEqual([], check_trace(ROOT, case, trace, decisions))
            else:
                self.assertIn("late owner", check_trace(ROOT, case, trace, decisions)[0])
        # A Main update that resolves both choices is exact for the worker.
        case, trace, decisions = exercise(PRIMARY, "analysis-agent", START, OVERLAP, entry="main", exact=START)
        case["open"] = list(decisions[1])
        self.assertEqual([], check_trace(ROOT, case, trace, decisions))

    def test_late_read_requires_redo_and_lost_body_cannot_be_reused(self):
        case, trace, decisions = exercise(PRIMARY, "analysis-agent", START, exact=START)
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

    def test_main_lookup_binds_exact_grant_without_supplying_a_worker_read(self):
        case, trace, decisions = exercise(PRIMARY, "analysis-agent", START, entry="main", exact=START)
        index = PREFIX + "references/runtime/reference-records/engineering-change-analysis.json"
        decisions[0][index] = "required"
        read = dict(point=0, actor="main", action="read", path=index,
                    sha256=hashlib.sha256((ROOT / index).read_bytes()).hexdigest())
        use = dict(point=0, actor="main", action="apply", path=index,
                   evidence="Select diagnosis-only for the unresolved cause.")
        worker = trace["steps"]
        trace["steps"] = [read, use, *worker]
        self.assertEqual([], check_trace(ROOT, case, trace, decisions))
        discovery = dict(trace, steps=[read, dict(use, discovery_only=True), *worker])
        self.assertIn("invalid Main lookup fields", check_trace(ROOT, case, discovery, decisions)[0])
        self.assertIn("scope", check_trace(ROOT, dict(case, open=[index]), trace, decisions)[0])
        self.assertIn("assignment", check_trace(ROOT, dict(case, entry="direct"), trace, decisions)[0])
        for lookup in ([use], [read], [use, read], [dict(read, action="reuse"), use],
                       [dict(read, sha256="0" * 64), use], [dict(read, actor="other"), use],
                       [dict(read, path=PREFIX + START[0]), use], [dict(read, profile="analysis-agent"), use]):
            with self.subTest(lookup=lookup):
                self.assertTrue(check_trace(ROOT, case, dict(trace, steps=[*lookup, *worker]), decisions))
        late = [*worker[:3], read, use, *worker[3:]]
        self.assertIn("assignment", check_trace(ROOT, case, dict(trace, steps=late), decisions)[0])
        early = [dict(point=0, action="notify", evidence="Request an assignment."),
                 dict(point=0, action="approve", actor="main", paths=case["exact"],
                      evidence="Approve the initial assignment."), *trace["steps"]]
        self.assertIn("assignment", check_trace(ROOT, case, dict(trace, steps=early), decisions)[0])
        # A bound worker lookup belongs in open, even if the case author can edit exact.
        local = [dict(point=0, action="select", path=index), dict(read, actor="subject"),
                 dict(use, actor="subject")]
        delegated = dict(trace, steps=[*worker[:6], *local, *worker[6:]])
        for entry in ("main", "return"):
            assignment = dict(case, entry=entry, exact=[*case["exact"], index])
            self.assertIn("exact grant", check_trace(ROOT, assignment, delegated, decisions)[0])
            open_page = dict(case, entry=entry, exact=[PREFIX + START[1]], open=[index, PREFIX + START[0]])
            self.assertEqual([], check_trace(ROOT, open_page, delegated, decisions))
        # A separate open Reference still needs this worker's own owner index.
        page = "references/evidence-patterns.md"
        case, trace, decisions = exercise(PRIMARY, "analysis-agent", START, [page], exact=START)
        case.update(entry="main", open=[PREFIX + page])
        decisions[0][index] = "required"
        trace["steps"][:0] = [read, use]
        self.assertIn("late owner", check_trace(ROOT, case, trace, decisions)[0])

    def test_main_lookup_is_local_to_the_reported_and_approved_update(self):
        case, trace, decisions = exercise(PRIMARY, "analysis-agent", START, OVERLAP, entry="main", exact=START)
        selector = PREFIX + "references/runtime/selectors/complete.json"
        index = PREFIX + "references/runtime/reference-records/concurrency-control.json"
        decisions[1].update({selector: "required", index: "required"})
        steps = trace["steps"]
        at = next(i for i, s in enumerate(steps) if s["action"] == "approve")
        lookups = []
        for path in (selector, index):
            lookups.extend([dict(point=1, actor="main", action="read", path=path, from_package=True),
                            dict(point=1, actor="main", action="apply", path=path,
                                 evidence="Select the overlap mechanism and its interleaving proof.")])
        before, after = steps[:at], steps[at:]
        trace["steps"] = [*before, *lookups, *after]
        self.assertEqual([], check_trace(ROOT, case, trace, decisions))
        for position, reason in ((at - 1, "notification"), (at + 1, "late owner")):
            late = [*steps[:position], *lookups, *steps[position:]]
            self.assertIn(reason, check_trace(ROOT, case, dict(trace, steps=late), decisions)[0])
        # A second approval cannot make the first one timely.
        late = [*steps, before[-1], *lookups, after[0]]
        self.assertIn("late owner", check_trace(ROOT, case, dict(trace, steps=late), decisions)[0])
        optional = [decisions[0], {**decisions[1], selector: "optional", index: "optional"}]
        self.assertIn("late Main", check_trace(ROOT, case, dict(trace, steps=late), optional)[0])
        # Moving the navigation paths into approval cannot assign Main's work to the recipient.
        injected = dict(after[0], paths=[*after[0]["paths"], selector, index])
        bad = [*before, injected, *after[1:]]
        self.assertIn("worker grant", check_trace(ROOT, case, dict(trace, steps=bad), decisions)[0])
        for changes in (dict(profile="task-agent"), dict(action="reuse"), dict(from_package=False)):
            bad = [*before, dict(lookups[0], **changes), *lookups[1:], *after]
            self.assertTrue(check_trace(ROOT, case, dict(trace, steps=bad), decisions))
        wrong = PREFIX + "references/runtime/reference-records/failure-diagnosis.json"
        decisions[1][wrong] = "optional"
        unrelated = [*before, *lookups, *(dict(s, path=wrong) for s in lookups[2:]), *after]
        self.assertIn("outside granted", check_trace(ROOT, case, dict(trace, steps=unrelated), decisions)[0])
        # A lookup cannot choose a body on behalf of the worker or approve an update.
        for missing in ("approve", "read"):
            bad = [*before, *lookups, *(s for s in after if s["action"] != missing)]
            self.assertTrue(check_trace(ROOT, case, dict(trace, steps=bad), decisions))

    def test_main_cannot_backfill_lookups_across_disjoint_grants_at_one_point(self):
        runtime = PREFIX + "references/runtime/"
        complete = runtime + "selectors/complete.json"
        comparison = ROLLBACK[1].replace("evidence-patterns", "benchmarks-and-patterns")
        for group, lookups, reason in (
            ([OVERLAP[0], ROLLBACK[0]], [complete], "missing selector"),
            ([OVERLAP[0], ROLLBACK[0]], [runtime + "selector.json", complete], "missing selector"),
            (["references/evidence-patterns.md", "references/checklist.md"],
             [runtime + f"reference-records/{PRIMARY}.json"], "late owner"),
            ([ROLLBACK[0], comparison, ROLLBACK[1]],
             [complete, runtime + "reference-records/transaction-consistency.json"], "late owner"),
        ):
            with self.subTest(group=group, lookups=lookups):
                case, trace, decisions = exercise(PRIMARY, "analysis-agent", START, group, entry="main", exact=START)
                decisions[1].update(dict.fromkeys(lookups, "required"))
                initial = [s for s in trace["steps"] if not s["point"]]
                notify, grant, *worker = [s for s in trace["steps"] if s["point"]]
                reads = []
                for path in lookups:
                    reads.extend([dict(point=1, action="read", actor="main", path=path, from_package=True),
                                  dict(point=1, action="apply", actor="main", path=path,
                                       evidence="Check the assigned analysis partition before granting access.")])

                def split(count, early):
                    first, second = grant["paths"][:count], grant["paths"][count:]
                    steps = [*initial, notify, *reads[:early], dict(grant, paths=first),
                             *(s for s in worker if s["path"] in first),
                             notify, *reads[early:], dict(grant, paths=second),
                             *(s for s in worker if s["path"] in second)]
                    return check_trace(ROOT, case, dict(trace, steps=steps), decisions)

                # A lookup from the first grant is still available for the second.
                self.assertEqual([], split(len(group) - 1, len(reads)))
                early = 2 if comparison in group else 0
                self.assertIn(reason, split(len(group) - 1, early)[0])
                if comparison in group:
                    # Grant the owner, then check its index before granting either page.
                    self.assertEqual([], split(1, early))

    def test_mode_switch_revokes_only_affected_pages_and_reapproval_is_fresh(self):
        first, second = START[0], "references/source-backed-answer.md"
        index = "references/runtime/reference-records/engineering-change-analysis.json"
        case, trace, decisions = exercise(PRIMARY, "analysis-agent", [index, *START], [second], [first],
                                          exact=[START[1]])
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
        case, trace, decisions = exercise(PRIMARY, "analysis-agent", [index, *START], exact=[START[1]])
        decisions[0][PREFIX + "references/checklist.md"] = "optional"
        self.assertEqual([], check_trace(ROOT, case, trace, decisions))
        steps = trace["steps"]
        del steps[next(i for i, step in enumerate(steps)
                       if step["action"] == "read" and step["path"] == PREFIX + START[0])]
        self.assertIn("late", check_trace(ROOT, case, trace, decisions)[0])

    def test_read_requires_current_body_and_recipient(self):
        case, trace, decisions = exercise(PRIMARY, "analysis-agent", START, exact=START)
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
        case, trace, decisions = exercise(primary, "review-agent", [compact, detail],
                                          exact=[compact, detail])
        self.assertIn("conflicting", check_trace(ROOT, case, trace, decisions)[0])
        for choice in (compact, detail):
            case, trace, decisions = exercise(primary, "review-agent", [choice], exact=[choice])
            decisions[0].pop(f"skills/{primary}/{choice}")
            decisions[0][f"skills/{primary}/{compact}|skills/{primary}/{detail}"] = "required"
            self.assertEqual([], check_trace(ROOT, case, trace, decisions))

    def test_provenance_page_distinct_from_local_test(self):
        page = "references/test-output-and-gates.md"
        case, trace, decisions = exercise("quality-test-gate", "task-agent", [page], exact=[page])
        self.assertEqual([], check_trace(ROOT, case, trace, decisions))
        decisions[0]["skills/quality-test-gate/" + page] = "excluded"
        self.assertIn("excluded", check_trace(ROOT, case, trace, decisions)[0])
        trace["steps"] = trace["steps"][:-3]
        self.assertEqual([], check_trace(ROOT, case, trace, decisions))

    def test_android_evidence_requires_a_current_outside_decision(self):
        owner = "android-platform-extension"
        page = "lifecycle-task-and-state-contracts"
        pages = [
            f"references/layer3/{owner}.md",
            f"references/layer3/{owner}/references/{page}-implementation-and-review-evidence.md",
        ]
        case, trace, decisions = exercise("installed-client-change-builder", "task-agent", pages,
                                          exact=pages)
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

    def test_android_review_needs_current_scoped_decision_and_replayed_brief_receipt(self):
        owner = "android-platform-extension"
        primary, role = "ai-code-review-refactor", "review-agent"
        page = "lifecycle-task-and-state-contracts"
        # The Brief assigns both owners. The second is used after the
        # Android page and does not have to be selected or read in advance.
        pages = [f"references/layer3/{owner}.md",
                 f"references/layer3/{owner}/references/{page}-implementation-and-review-evidence.md",
                 "references/layer3/code-review.md"]
        case, trace, decisions = exercise(primary, role, pages, exact=pages, entry="main")
        case["target_scope"] = "android:Activity"
        prior = dict(source_kind="accepted-contract", source="agreements/app.md",
                     task_id=case["id"], coverage_scope=case["target_scope"],
                     is_change_under_review=False, current=True, review_fresh=True,
                     reference=[owner, f"references/{page}.md"], required_output="decision-record",
                     output="Saved state restores scroll position across process recreation.")
        read = trace["steps"][-5]
        read["prior_results"] = [prior]
        # A fresh prior does not establish the reviewer's own freshness.
        self.assertIn("prerequisite", check_trace(ROOT, case, trace, decisions)[0])
        case["handoff"] = dict(path="direct", selection_owner="main-control-agent", review_fresh=True)
        self.assertEqual([], check_trace(ROOT, case, trace, decisions))
        prior = dict(prior, source_kind="accepted-brief", source="brief:client#restore")
        read["prior_results"] = [prior]
        self.assertIn("prerequisite", check_trace(ROOT, case, trace, decisions)[0])

        projection = layer3_selector_runtime_projection(
            _live_route_selector_authority(ROOT), professional_skill=primary, profile=role,
            selection_owner="engineering-brief", exact_layer3=[owner, "code-review"])
        manifest = ROOT / f"skills/{primary}/references/runtime/integrity-manifest.json"
        receipt = layer3_selector_runtime_selection_receipt(
            projection, evidence_signals=[], build_identity=json.loads(manifest.read_bytes())["build_identity"])
        _, authority = _load_handoff_registry_rows_and_authority(ROOT)
        fields = authority["carrier_fields"][role]["engineering-brief"]
        handoff = dict(path="analyzed", selection_owner="engineering-brief", selector_receipt=receipt,
                       available_carrier_fields=fields, brief_task_id=case["id"],
                       brief_current=True, review_fresh=True)
        case["handoff"] = handoff
        self.assertEqual([], check_trace(ROOT, case, trace, decisions))
        for change in (dict(path="direct"), dict(brief_current=False), dict(review_fresh=False),
                       dict(available_carrier_fields=fields[:-1]), dict(brief_task_id="other"),
                       dict(selector_receipt=dict(receipt, selected_layer3=[])),
                       dict(selector_receipt=dict(receipt, build="stale")),
                       dict(selector_receipt=None)):
            with self.subTest(change=change):
                bad = dict(case, handoff=dict(handoff, **change))
                self.assertIn("prerequisite", check_trace(ROOT, bad, trace, decisions)[0])
        for results in (None, [dict(prior, coverage_scope="other")], [dict(prior, current=False)],
                        [prior, dict(prior, output="Discard saved scroll position.", conflicts=True)]):
            read["prior_results"] = results
            self.assertIn("prerequisite", check_trace(ROOT, case, trace, decisions)[0])

        # With no sequenced page the same Brief still owns the assignment.
        for paths in ([pages[0], pages[-1]], [pages[0], pages[-1], "references/checklist.md"]):
            local, trace, decisions = exercise(primary, role, paths, exact=paths, entry="main")
            local.update(target_scope=case["target_scope"], handoff=handoff)
            self.assertEqual([], check_trace(ROOT, local, trace, decisions))
            scopes = [case["target_scope"], " android:Fragment ", case["target_scope"]]
            self.assertEqual([], check_trace(ROOT, dict(local, target_scope=scopes), trace, decisions))
            for scope in (None, "   ", [], [""], [case["target_scope"], " "], True):
                with self.subTest(paths=paths, scope=scope):
                    bad = dict(local, target_scope=scope)
                    errors = check_trace(ROOT, bad, trace, decisions)
                    self.assertIn("prerequisite: Brief target_scope", " ".join(errors))
            for change in (dict(brief_current=False), dict(brief_task_id="other"),
                           dict(selector_receipt=None), dict(path="direct")):
                with self.subTest(paths=paths, change=change):
                    bad = dict(local, handoff=dict(handoff, **change))
                    self.assertIn("prerequisite", check_trace(ROOT, bad, trace, decisions)[0])

    def test_direct_screening_and_identical_role_reuse_still_require_a_held_body(self):
        first = "library-tool-product-builder"
        probe = "installed-client-change-builder"
        owner = "data-middleware-change-builder"
        case, trace, decisions = exercise(first, "task-agent", [])
        case["candidates"].update({probe: [], owner: []})
        source = f"skills/{first}/references/task-agent.md"
        for name in (probe, owner):
            _, candidate, scope = exercise(name, "task-agent", [])
            if name == probe:
                candidate["steps"] = candidate["steps"][:3]
                candidate["steps"][-1].update(exploratory=True, evidence="No platform target.")
                del scope[0][f"skills/{name}/references/task-agent.md"]
            else:
                candidate["steps"][-2].update(action="reuse", from_path=source)
            trace["steps"].extend(candidate["steps"])
            decisions[0].update(scope[0])
        self.assertEqual([], check_trace(ROOT, case, trace, decisions))
        bad = copy.deepcopy(trace)
        del bad["steps"][8]["exploratory"]
        self.assertIn("invalid role", check_trace(ROOT, case, bad, decisions)[0])
        bad = copy.deepcopy(trace)
        bad["steps"][2]["exploratory"] = True
        self.assertIn("invalid role", check_trace(ROOT, case, bad, decisions)[0])
        for path in (f"skills/{probe}/references/task-agent.md", f"skills/{first}/SKILL.md",
                     f"/other/{source}", f"skills/{owner}/references/task-agent.md"):
            bad = copy.deepcopy(trace)
            bad["steps"][-2]["from_path"] = path
            self.assertIn("role reuse", check_trace(ROOT, case, bad, decisions)[0])
        bad = copy.deepcopy(trace)
        bad["steps"].insert(-2, dict(point=0, action="lost", path=source))
        self.assertIn("role reuse", check_trace(ROOT, case, bad, decisions)[0])
        case["roles"].append("analysis-agent")
        target = f"skills/{owner}/references/task-agent.md"
        read = Path.read_bytes
        with patch.object(Path, "read_bytes", lambda p: b"different prompt" if p == ROOT / target else read(p)):
            self.assertIn("unequal role reuse", check_trace(ROOT, case, trace, decisions)[0])
        other = target.replace("task-agent", "analysis-agent")
        decisions[0][other] = decisions[0].pop(target)
        for step in trace["steps"][-3:]:
            step["path"] = other
        self.assertIn("role reuse", check_trace(ROOT, case, trace, decisions)[0])

    def test_direct_replacement_retires_optional_entry_with_its_superseded_role(self):
        first, owner = "backend-change-builder", "data-middleware-change-builder"
        case, trace, decisions = exercise(first, "task-agent", [], [])
        case["candidates"][owner] = []
        _, replacement, scope = exercise(owner, "task-agent", [])
        root, role = decisions[0]
        decisions[1] = {root: "optional", role: "excluded", **scope[0]}
        retire = [dict(point=1, action="revoke", path=p) for p in (role, root)]
        incoming = [dict(s, point=1) for s in replacement["steps"]]
        before = trace["steps"]
        trace["steps"] = before + retire + incoming
        self.assertEqual([], check_trace(ROOT, case, trace, decisions))

        for entry in ("main", "return"):
            errors = check_trace(ROOT, dict(case, entry=entry), trace, decisions)
            self.assertIn("new assignment", errors[0])
        for scope_change in ({root: "required"}, {role: "optional"}):
            bad = [decisions[0], {**decisions[1], **scope_change}]
            self.assertTrue(check_trace(ROOT, case, trace, bad))
        # A lost or absent role is not a revocation. A retired body cannot
        # supply the new role even when both packages ship identical prompts.
        borrowed = copy.deepcopy(incoming)
        borrowed[4].update(action="reuse", from_path=role)
        for bad in (
            before + retire[1:] + incoming,
            before + [dict(retire[0], action="lost"), retire[1]] + incoming,
            before + retire + borrowed,
            trace["steps"] + [dict(point=1, action="reuse", path=root, from_package=True)],
        ):
            self.assertTrue(check_trace(ROOT, case, dict(trace, steps=bad), decisions))
        empty = [decisions[0], {root: "optional", role: "excluded"}]
        self.assertTrue(check_trace(ROOT, case, dict(trace, steps=before + retire), empty))

    def test_filtered_selector_cannot_authorize_another_role_or_partial_body(self):
        primary = "quality-test-gate"
        case, trace, decisions = exercise(primary, "task-agent", ["references/runtime/selector.json"],
                                          ["references/review-agent.md", "references/layer3/unit-testing.md"])
        case["roles"].append("review-agent")
        task = f"skills/{primary}/references/task-agent.md"
        decisions[1][task] = "excluded"
        trace["steps"].insert(9, dict(point=1, action="revoke", path=task))
        # An unfiltered selector can support both roles without another read.
        self.assertEqual([], check_trace(ROOT, case, trace, decisions))
        trace["steps"][7]["profile"] = "task-agent"
        self.assertIn("missing selector", check_trace(ROOT, case, trace, decisions)[0])
        trace["steps"][7]["profile"] = "review-agent"
        self.assertIn("invalid selector profile", check_trace(ROOT, case, trace, decisions)[0])
        del trace["steps"][7]["profile"]
        trace["steps"][-2]["profile"] = "review-agent"
        self.assertIn("invalid selector profile", check_trace(ROOT, case, trace, decisions)[0])

    def test_review_scope_cannot_be_expanded_by_a_vote(self):
        case, trace, decisions = exercise(PRIMARY, "analysis-agent", START, exact=START)
        for path in ("../other.md", "skills/quality-test-gate/SKILL.md",
                     PREFIX + ROLLBACK[0], PREFIX + "references/task-agent.md"):
            with self.assertRaises(ValueError):
                validate_issue(case, path)
        self.assertTrue(check_trace(ROOT, case, trace, []))


if __name__ == "__main__":
    unittest.main()
