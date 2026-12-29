"""Structural expectations for the adjacent task fixtures. No ballots or Host claims."""

import json
from pathlib import Path
import re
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
PARTIAL_COMMIT_REQUEST = (
    "Include a specific assessment of how much confidence these tests give against a partial commit "
    "if the SQLite history insert fails, including what the reported results cannot establish. "
)
PRIOR_FAILURE_REPORT = (
    "The author reports that the old writer left the note changed when the history insert rejected "
    "an 81-character title. Treat that as a reported prior failure and independently check whether "
    "the tests guard against its recurrence. "
)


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
        comparison = "references/layer3/transaction-consistency/references/benchmarks-and-patterns.md"
        timeline = "references/layer3/failure-diagnosis/references/checklist.md"
        redesign = "references/layer3/transaction-consistency/references/checklist.md"
        impact = "references/evidence-patterns.md"
        diagnosis = ("SKILL.md", "references/analysis-agent.md", MODE, impact, FAILURE, FRESHNESS,
                     timeline, patterns)
        overlap = mechanism(OVERLAP)
        transaction = mechanism(ATOMICITY)
        retained_indexes = (index(ANALYSIS), index("failure-diagnosis"))
        reopened = (COMPLETE, index(ATOMICITY), index("failure-diagnosis"), index(ANALYSIS))
        environment = "references/layer3/failure-diagnosis/references/development-environment-differential.md"
        observability = "references/layer3/observability.md"
        prefix = f"skills/{ANALYSIS}/"
        scope = [
            obligations(ANALYSIS, *diagnosis, SELECTOR, SHARD, index(ANALYSIS),
                        index("failure-diagnosis"), excluded=(COMPLETE,)),
            obligations(ANALYSIS, *diagnosis, *retained_indexes, COMPLETE, index(OVERLAP), *overlap),
            obligations(ANALYSIS, *diagnosis, *retained_indexes, index(OVERLAP), *overlap,
                        COMPLETE, index(ATOMICITY), *transaction,
                        excluded=(comparison, redesign, observability)),
            obligations(ANALYSIS, *diagnosis, *transaction, *reopened,
                        excluded=(*overlap, comparison, redesign, environment)),
        ]
        case, trace = fixture("01")
        self.assertEqual("main", case["entry"])
        compact = json.loads((ROOT / "evals/agent-light-trajectories/cases.yaml").read_text())
        linked, = [row for row in compact["cases"] if row["id"] in case["trace_sources"]]
        self.assertEqual(case["task"], linked["user_request"])
        self.assertEqual(case["task"], linked["steps"][0]["goal"])
        known, = [row for row in compact["cases"] if row["id"] == "diagnosis-concurrency-tx-entry-known"]
        update, = [step for step in linked["steps"] if step["action"] == "notify"]
        self.assertEqual(" ".join(case["facts"]), update["request"])
        self.assertEqual(" ".join([case["task"], *case["facts"]]), known["user_request"])
        narrowing = "After answering those questions, stop investigating the overlap. Limit the rest to two serial runs."
        self.assertTrue(case["facts"][-1].startswith(narrowing))
        self.assertIn("Answer both, then stop investigating overlap. Finish with two serial runs only.",
                      known["steps"][0]["goal"])
        for row in (known, linked):
            answer, = [s["evidence"] for s in row["steps"] if s["action"] == "answer"]
            earlier, serial = answer.split("That ends the overlap assessment.")
            self.assertIn("optimistic lock", earlier)
            self.assertIn("visibility rule", earlier)
            self.assertIn("partial rollback", serial)
            self.assertNotIn("overlap", serial.lower())
        self.assertEqual(known["needed_sources"], linked["needed_sources"])
        # The failed attempt precedes each separate observation and cannot supply its facts.
        for fact in case["facts"]:
            self.assertNotIn(fact, linked["steps"][0]["goal"])
        self.assertEqual([], check_trace(ROOT, case, trace, scope))
        # Reviewers can exclude this delivered owner without granting it to the worker.
        remaining = [name for name in case["candidates"][ANALYSIS] if name != "observability"]
        incomplete = dict(case, candidates={**case["candidates"], ANALYSIS: remaining})
        self.assertEqual([f"trace: invalid reviewed asset or owner: {prefix}{observability}"],
                         check_trace(ROOT, incomplete, trace, scope))
        self.assertNotIn(prefix + observability, case["exact"])
        for step in trace["steps"]:
            self.assertNotEqual(prefix + observability, step.get("path"))
            self.assertNotIn(prefix + observability, step.get("paths", []))
            if "/runtime/" in step.get("path", ""):
                self.assertEqual("main", step.get("actor"))
            if step.get("path", "").endswith("/checklist.md"):
                self.assertEqual(prefix + timeline, step["path"])
        first = [step["path"] for step in trace["steps"]
                 if step["point"] == 0 and step["action"] == "apply"]
        self.assertEqual(["select", "read", "apply"], [s["action"] for s in trace["steps"]
                         if s["point"] == 0 and s.get("path") == prefix + timeline])
        self.assertLess(first.index(prefix + timeline), first.index(prefix + patterns))
        self.assertLess(first.index(prefix + patterns), first.index(prefix + FAILURE))
        self.assertIn(prefix + impact, first)
        # Read the comparison criteria before the first outline that proposes counterexamples.
        for point, page, decision in ((0, patterns, timeline), (0, FRESHNESS, timeline),
                                      (1, overlap[1], overlap[0]), (2, transaction[1], transaction[0])):
            events = [(s["action"], s.get("path")) for s in trace["steps"] if s["point"] == point]
            self.assertLess(events.index(("read", prefix + page)), events.index(("apply", prefix + decision)))
        for page in (impact, timeline):
            withheld = dict(case, exact=[p for p in case["exact"] if p != prefix + page])
            self.assertIn("unapproved", check_trace(ROOT, withheld, trace, scope)[0])
        for point, retained in (
            (1, (*diagnosis, *retained_indexes)),
            (2, (*diagnosis, *retained_indexes, index(OVERLAP), *overlap, COMPLETE)),
            (3, (*diagnosis, *transaction, *reopened)),
        ):
            current = [s for s in trace["steps"] if s["point"] == point]
            report = next(i for i, s in enumerate(current) if s["action"] == "notify")
            self.assertEqual([prefix + p for p in ("SKILL.md", "references/analysis-agent.md")],
                             [s["path"] for s in current[:report] if s["action"] == "apply"])
            updates = [s for s in current if s["action"] == "approve"]
            self.assertEqual(1, len(updates))
            self.assertLess(current.index(updates[0]), next(i for i, s in enumerate(current)
                                                           if s.get("path") == prefix + timeline))
            for path in retained:
                self.assertEqual(["reuse", "apply"], [s["action"] for s in current
                                 if s.get("path") == prefix + path])
        # Previously held indexes need a new decision only when the scope reopens them.
        # An earlier lookup or an analyst's application cannot supply that decision.
        for point, indexes in ((1, retained_indexes), (2, (*retained_indexes, index(OVERLAP))),
                               (3, (index(ANALYSIS),))):
            for lookup in indexes:
                path = prefix + lookup
                with self.subTest(point=point, retained_index=lookup):
                    omitted = [s for s in trace["steps"] if s["point"] != point or s.get("path") != path]
                    self.assertEqual([f"trace: missing or late owner lookup: {path}"],
                                     check_trace(ROOT, case, dict(trace, steps=omitted), scope))
                    settled = [dict(row) for row in scope]
                    del settled[point][path]
                    self.assertEqual([], check_trace(ROOT, case, dict(trace, steps=omitted), settled))
                    self.assertEqual([f"trace: outside Main lookup scope: {path}"],
                                     check_trace(ROOT, case, trace, settled))
        final = [s for s in trace["steps"] if s["point"] == 3]
        grant = next(s for s in final if s["action"] == "approve")
        self.assertEqual([("notify", None),
                          *((action, prefix + path) for path in reopened for action in ("reuse", "apply")),
                          ("approve", None),
                          ("revoke", prefix + overlap[1]), ("revoke", prefix + overlap[0])],
                         [(s["action"], s.get("path")) for s in final if s["action"] in ("notify", "revoke")
                          or s.get("actor") == "main"])
        self.assertEqual({prefix + p for p in (*transaction, timeline, *overlap, impact)}, set(grant["paths"]))
        for path in reopened:
            lookup = next(s for s in final if s.get("path") == prefix + path and s["action"] == "reuse")
            reread = [dict(s, action="read") if s is lookup else s for s in trace["steps"]]
            self.assertEqual([f"trace: duplicate read or unavailable Main reuse: {prefix}{path}"],
                             check_trace(ROOT, case, dict(trace, steps=reread), scope))
            unread = [s for s in trace["steps"] if s is not lookup]
            self.assertEqual([f"trace: missing or repeated Main lookup: {prefix}{path}"],
                             check_trace(ROOT, case, dict(trace, steps=unread), scope))
            no_lookup = scope[:3] + [{p: v for p, v in scope[3].items() if p != prefix + path}]
            self.assertEqual([f"trace: outside Main lookup scope: {prefix}{path}"],
                             check_trace(ROOT, case, trace, no_lookup))
        without_map = dict(grant, paths=[p for p in grant["paths"] if p != prefix + transaction[1]])
        unbound = [without_map if s is grant else s for s in trace["steps"]]
        self.assertIn("Main index outside granted References",
                      check_trace(ROOT, case, dict(trace, steps=unbound), scope)[0])
        no_grant = [s for s in trace["steps"] if s is not grant]
        self.assertIn("unapproved revoke", check_trace(ROOT, case, dict(trace, steps=no_grant), scope)[0])
        withdrawn = {prefix + p for p in overlap}
        for offset, path in enumerate(reversed(overlap), start=1):
            retired = final[final.index(grant) + offset]
            self.assertEqual(("revoke", prefix + path), (retired["action"], retired["path"]))
            self.assertEqual(["revoke"], [s["action"] for s in final if s.get("path") == retired["path"]])
            missing = [s for s in trace["steps"] if s is not retired]
            self.assertEqual([f"trace: excluded or redundant selection at 3: {retired['path']}"],
                             check_trace(ROOT, case, dict(trace, steps=missing), scope))
            partial = dict(grant, paths=[p for p in grant["paths"] if p != retired["path"]])
            unauthorized = [partial if s is grant else s for s in trace["steps"]]
            self.assertIn("unapproved revoke", check_trace(ROOT, case, dict(trace, steps=unauthorized), scope)[0])
        retained_grant = dict(grant, paths=[p for p in grant["paths"] if p not in withdrawn],
                              evidence="Confirm timeline and rollback guidance. Retain overlap proof for A and B.")
        for path in (timeline, impact, transaction[1]):
            unread = [s for s in trace["steps"] if not (s["action"] == "read" and s["path"] == prefix + path)]
            self.assertIn(prefix + path, check_trace(ROOT, case, dict(trace, steps=unread), scope)[0])
        for point, path in ((0, SHARD), (0, timeline), (1, COMPLETE), (1, index(OVERLAP)),
                            (2, COMPLETE), (2, index(ATOMICITY)), (3, transaction[1]),
                            (3, COMPLETE), (3, index(ATOMICITY))):
            with self.subTest(point=point, path=path):
                missing = [s for s in trace["steps"]
                           if s["point"] != point or s.get("path") != prefix + path]
                self.assertTrue(check_trace(ROOT, case, dict(trace, steps=missing), scope))
        # Prior applications cannot satisfy the new observation's proof obligations.
        for point, path in ((1, "SKILL.md"), (1, "references/analysis-agent.md"),
                            (2, "SKILL.md"), (2, overlap[1]), (3, "SKILL.md"), (3, patterns), (3, timeline)):
            missing = [s for s in trace["steps"] if not (
                s["point"] == point and s["action"] == "apply" and s["path"] == prefix + path)]
            self.assertEqual([f"trace: missing required application at {point}: {prefix}{path}"],
                             check_trace(ROOT, case, dict(trace, steps=missing), scope))
        # Reuse the diagnostic index only when the narrowed question reopens that choice.
        path = prefix + index("failure-diagnosis")
        settled = scope[:3] + [{p: v for p, v in scope[3].items() if p != path}]
        omitted = [s for s in trace["steps"] if s["point"] != 3 or s.get("path") != path]
        self.assertEqual([], check_trace(ROOT, case, dict(trace, steps=omitted), settled))
        self.assertEqual([f"trace: missing or late owner lookup: {path}"],
                         check_trace(ROOT, case, dict(trace, steps=omitted), scope))
        self.assertEqual([f"trace: outside Main lookup scope: {path}"], check_trace(ROOT, case, trace, settled))
        diagnosis_check, = [s["evidence"] for s in final if s.get("path") == path and s["action"] == "apply"]
        for term in ("timeline", "hypotheses", "freshness", "environment"):
            self.assertIn(term, diagnosis_check.casefold())
        self.assertNotIn(prefix + environment, [s.get("path") for s in trace["steps"]])
        # A broader question can keep the overlap proof alongside the serial comparison.
        broader = scope[:3] + [obligations(ANALYSIS, *diagnosis, *overlap, *transaction, *reopened,
                                          excluded=(comparison, redesign, environment))]
        steps = trace["steps"].copy()
        at = steps.index(grant)
        steps[at:at + 3] = [
            retained_grant,
            dict(point=3, action="reuse", path=prefix + overlap[0], from_package=True),
            dict(point=3, action="apply", path=prefix + overlap[0], evidence="Check B's rejection against the version rule."),
            dict(point=3, action="reuse", path=prefix + overlap[1], from_package=True),
            dict(point=3, action="apply", path=prefix + overlap[1], evidence="A and B still need final-state evidence.")]
        self.assertIn("outside Main lookup scope", check_trace(ROOT, case, dict(trace, steps=steps), settled)[0])
        self.assertIn("excluded", check_trace(ROOT, case, dict(trace, steps=steps), scope)[0])
        extra_question = "Keep investigating the overlap and compare these two serial runs."
        alternative = dict(case, facts=[*case["facts"][:2], case["facts"][-1].replace(narrowing, extra_question)])
        evidence = {
            prefix + "SKILL.md": "Keep both questions in the read-only diagnosis.",
            prefix + "references/analysis-agent.md": "Report the replay and wait for Main.",
            "notify": "Please confirm the overlap investigation and the new rollback comparison.",
            prefix + COMPLETE: "Keep concurrency-control for overlapping writes and transaction-consistency for rollback.",
        }
        for i, s in enumerate(steps):
            key = s.get("path", s["action"])
            if s["point"] == 3 and s["action"] in ("apply", "notify") and key in evidence:
                steps[i] = dict(s, evidence=evidence[key])
        self.assertEqual([], check_trace(ROOT, alternative, dict(trace, steps=steps), broader))
        for path in (*reopened, *overlap):
            missing = [s for s in steps if s["point"] != 3 or s.get("path") != prefix + path]
            self.assertTrue(check_trace(ROOT, alternative, dict(trace, steps=missing), broader))
        partial = dict(retained_grant, paths=[p for p in retained_grant["paths"] if p != prefix + timeline])
        missing = [partial if s is retained_grant else s for s in steps]
        self.assertIn("Main index outside granted References",
                      check_trace(ROOT, alternative, dict(trace, steps=missing), broader)[0])
        # The local visibility question does not call for selecting a consistency mechanism.
        approval = next(step for step in trace["steps"]
                        if step["point"] == 2 and step["action"] == "approve")
        self.assertEqual({prefix + p for p in (*transaction, impact, timeline, overlap[1])}, set(approval["paths"]))
        extra = dict(point=2, action="select", path=prefix + comparison)
        at = trace["steps"].index(approval) + 1
        trace["steps"].insert(at, extra)
        self.assertIn("unapproved", check_trace(ROOT, case, trace, scope)[0])
        approval["paths"].append(prefix + comparison)
        self.assertIn("excluded", check_trace(ROOT, case, trace, scope)[0])

    def assert_intake_use(self, case, trace, scope, owner, page):
        prefix = f"skills/{ANALYSIS}/"
        path = prefix + page
        intake = [(s["action"], s["path"]) for s in trace["steps"] if s["point"] == 0]
        self.assertEqual(["select", "read", "apply"], [a for a, p in intake if p == path])
        self.assertLess(intake.index(("apply", prefix + index(owner))), intake.index(("select", path)))
        read, use = (intake.index((a, path)) for a in ("read", "apply"))
        self.assertLess(intake.index(("apply", prefix + FRESHNESS)), use)
        missing = trace["steps"].copy()
        missing.pop(use)
        late = trace["steps"].copy()
        late[read], late[use] = late[use], late[read]
        for steps in (missing, late):
            self.assertEqual([f"trace: missing read/application or late use at 0: {[path]}"],
                             check_trace(ROOT, case, dict(trace, steps=steps), scope))

    def test_symptom_alone_needs_no_chronology_or_proof_closure(self):
        prefix = f"skills/{ANALYSIS}/"
        timeline = "references/layer3/failure-diagnosis/references/checklist.md"
        consumer = "references/evidence-patterns.md"
        patterns = "references/layer3/failure-diagnosis/references/benchmarks-and-patterns.md"
        exact = [prefix + p for p in (MODE, FAILURE, patterns, FRESHNESS)]
        evidence = {
            index(ANALYSIS): "Use diagnosis-only for the unexplained symptom.",
            index("failure-diagnosis"): "Compare hypotheses and check record freshness. No sequence is known.",
            "SKILL.md": "Analyze possible causes without changing files.",
            FRESHNESS: "Check which version and event window an incoming report can support.",
            patterns: "Identify a prediction and a possible refutation for each candidate cause.",
            FAILURE: "Compare matched writes for input differences and transient state. The cause is unknown.",
        }
        scope = [obligations(ANALYSIS, "SKILL.md", "references/analysis-agent.md", SELECTOR, SHARD,
                             index(ANALYSIS), index("failure-diagnosis"), MODE, FAILURE, patterns, FRESHNESS,
                             excluded=(consumer, timeline, COMPLETE))]
        for case_id, error in (("03", "excluded"), ("04", "unapproved")):
            case, trace = fixture(case_id)
            thin = dict(case, facts=[],
                        task="Diagnose the intermittent write failure in src/tx_store.py without editing files.")
            if case["entry"] == "return":
                thin["exact"] = exact
            steps = []
            for s in trace["steps"]:
                if s["point"] != 0:
                    break
                path = s["path"].removeprefix(prefix)
                if path in (consumer, timeline):
                    continue
                if s["action"] == "apply" and path in evidence:
                    s = dict(s, evidence=evidence[path])
                steps.append(s)
            self.assertEqual([], check_trace(ROOT, thin, dict(trace, steps=steps), scope))
            for page in (timeline, consumer):
                extra = dict(point=0, action="select", path=prefix + page)
                self.assertIn(error, check_trace(ROOT, thin, dict(trace, steps=[*steps, extra]), scope)[0])

    def test_direct_known_overlap_and_later_serial_rollback(self):
        flow = "data-side-effect-flow-tracing"
        impact = "repository-impact-inspection"
        consumer = "references/evidence-patterns.md"
        timeline = "references/layer3/failure-diagnosis/references/checklist.md"
        common = ("SKILL.md", "references/analysis-agent.md", index(ANALYSIS),
                  MODE, FAILURE, index("failure-diagnosis"), FRESHNESS,
                  "references/layer3/failure-diagnosis/references/benchmarks-and-patterns.md")
        for case_id, scope in (
            ("02", [obligations(ANALYSIS, *common, COMPLETE, index(OVERLAP), *mechanism(OVERLAP),
                                consumer, timeline, index(flow), *mechanism(flow),
                                excluded=(SELECTOR, SHARD, *mechanism(ATOMICITY),
                                          f"references/layer3/{flow}/references/checklist.md",
                                          f"references/layer3/{flow}/references/benchmarks-and-patterns.md",
                                          f"references/layer3/{impact}.md", index(impact),
                                          f"references/layer3/{impact}/references/repository-impact-checklist.md"))]),
            ("03", [obligations(ANALYSIS, *common, SELECTOR, SHARD, consumer,
                                excluded=(COMPLETE, timeline, index(ATOMICITY), *mechanism(ATOMICITY),
                                          *mechanism(OVERLAP))),
                    obligations(ANALYSIS, *common, COMPLETE, index(ATOMICITY), *mechanism(ATOMICITY),
                                timeline, consumer, excluded=(SHARD, *mechanism(OVERLAP)))]),
        ):
            with self.subTest(case_id=case_id):
                case, trace = fixture(case_id)
                self.assertEqual("direct", case["entry"])
                self.assertEqual([], check_trace(ROOT, case, trace, scope))
                # An excluded alternative grants neither a role nor any capabilities.
                alternatives = {
                    "02": ("ai-code-review-refactor", "backend-change-builder", "incident-response-coordinator"),
                    "03": ("data-middleware-change-builder", "logging-design-gate"),
                }
                for alternative in alternatives[case_id]:
                    with self.subTest(omitted_primary=alternative):
                        entry = f"skills/{alternative}/SKILL.md"
                        reviewed = [{**scope[0], entry: "excluded"}, *scope[1:]]
                        self.assertEqual([], check_trace(ROOT, case, trace, reviewed))
                        self.assertEqual([], case["candidates"][alternative])
                        remaining = {k: v for k, v in case["candidates"].items() if k != alternative}
                        self.assertEqual([f"trace: outside reviewed Professional roots: {entry}"],
                                         check_trace(ROOT, dict(case, candidates=remaining), trace, reviewed))
                if case_id == "02":
                    prefix = f"skills/{ANALYSIS}/"
                    for candidate in (flow, impact):
                        with self.subTest(omitted_candidate=candidate):
                            remaining = [name for name in case["candidates"][ANALYSIS] if name != candidate]
                            incomplete = dict(case, candidates={**case["candidates"], ANALYSIS: remaining})
                            self.assertIn("invalid reviewed asset or owner", check_trace(ROOT, incomplete, trace, scope)[0])
                    flow_body, flow_proof = mechanism(flow)
                    applied = [s["path"].removeprefix(prefix) for s in trace["steps"] if s["action"] == "apply"]
                    self.assertLess(applied.index(timeline), applied.index(FAILURE))
                    self.assertLess(applied.index(flow_proof), applied.index(flow_body))
                    self.assertLess(applied.index(flow_body), applied.index(consumer))
                    # A concurrency check alone cannot settle mutation order or caller impact.
                    for page in (timeline, index(flow), flow_proof, consumer):
                        with self.subTest(missing=page):
                            steps = [s for s in trace["steps"] if s["path"] != prefix + page]
                            self.assertIn(prefix + page, check_trace(ROOT, case, dict(trace, steps=steps), scope)[0])
                    # A reviewed candidate can still be out of scope for the observed work.
                    extra = {"point": 0, "action": "select", "path": prefix + f"references/layer3/{impact}.md"}
                    overreach = dict(trace, steps=[*trace["steps"], extra])
                    self.assertIn("excluded", check_trace(ROOT, case, overreach, scope)[0])
                else:
                    self.assert_intake_use(case, trace, scope, ANALYSIS, consumer)
                    later = [(s["action"], s["path"].removeprefix(f"skills/{ANALYSIS}/"))
                             for s in trace["steps"] if s["point"] == 1]
                    self.assertLess(later.index(("revoke", SHARD)), later.index(("select", COMPLETE)))
                    self.assertNotIn(SELECTOR, [path for _, path in later])
                    # Only an explicit exclusion retires the held navigation index along with the shard.
                    selector = f"skills/{ANALYSIS}/{SELECTOR}"
                    excluded = [scope[0], {**scope[1], selector: "excluded"}]
                    both = trace["steps"].copy()
                    at = next(i for i, step in enumerate(both) if step["action"] == "revoke")
                    both.insert(at + 1, dict(point=1, action="revoke", path=selector))
                    self.assertIn("invalid revoke", check_trace(ROOT, case, dict(trace, steps=both), scope)[0])
                    self.assertEqual([], check_trace(ROOT, case, dict(trace, steps=both), excluded))
                    for steps, decisions, retired in ((trace["steps"], scope, SHARD),
                                                      (both, excluded, SHARD), (both, excluded, SELECTOR)):
                        with self.subTest(missing_revocation=retired, selector_excluded=selector in decisions[1]):
                            path = f"skills/{ANALYSIS}/{retired}"
                            missing = [s for s in steps if not (s["action"] == "revoke" and s["path"] == path)]
                            self.assertEqual([f"trace: excluded or redundant selection at 1: {path}"],
                                             check_trace(ROOT, case, dict(trace, steps=missing), decisions))
                    for path in (*common, consumer):
                        self.assertEqual(["reuse", "apply"], [a for a, p in later if p == path])
                    # The transaction test and the limits of the fresh read both inform the diagnosis.
                    proof = mechanism(ATOMICITY)[1]
                    conclusion = later.index(("apply", MODE))
                    self.assertLess(later.index(("apply", index(ANALYSIS))), later.index(("apply", proof)))
                    self.assertLess(later.index(("apply", timeline)), later.index(("apply", proof)))
                    for owner, page in ((ANALYSIS, consumer), (ATOMICITY, proof), ("failure-diagnosis", timeline)):
                        start, load = ("reuse", "reuse") if page == consumer else ("select", "read")
                        self.assertLess(later.index(("apply", index(owner))), later.index((start, page)))
                        self.assertLess(later.index((load, page)), later.index(("apply", page)))
                        self.assertLess(later.index(("apply", page)), conclusion)
                        path = f"skills/{ANALYSIS}/{page}"
                        missing = [s for s in trace["steps"] if s["path"] != path]
                        self.assertIn(path, check_trace(ROOT, case, dict(trace, steps=missing), scope)[0])
                    path = f"skills/{ANALYSIS}/{consumer}"
                    missing = [s for s in trace["steps"] if not (
                        s["point"] == 1 and s["action"] == "apply" and s["path"] == path)]
                    self.assertEqual([f"trace: missing required application at 1: {path}"],
                                     check_trace(ROOT, case, dict(trace, steps=missing), scope))
                    # The intake still has no rollback observation to assess.
                    for page in (COMPLETE, timeline, index(ATOMICITY), *mechanism(ATOMICITY)):
                        extra = {"point": 0, "action": "select", "path": f"skills/{ANALYSIS}/{page}"}
                        steps = trace["steps"].copy()
                        steps.insert(next(i for i, s in enumerate(steps) if s["point"] == 1), extra)
                        self.assertIn("excluded", check_trace(ROOT, case, dict(trace, steps=steps), scope)[0])
                # One open owner cannot borrow an earlier index, even with the full body.
                owner = OVERLAP if case_id == "02" else ATOMICITY
                trace["steps"] = [step for step in trace["steps"]
                                  if not step["path"].endswith(index(owner))]
                self.assertIn(index(owner), check_trace(ROOT, case, trace, scope)[0])
                # The open dependent choice still needs the lookup even if
                # reviewers did not independently mandate the index itself.
                scope[-1][f"skills/{ANALYSIS}/{index(owner)}"] = "optional"
                self.assertIn("late owner", check_trace(ROOT, case, trace, scope)[0])

    def test_return_only_defers_main_lookups_and_worker_bodies_without_claiming_delivery(self):
        case, trace = fixture("04")
        patterns = "references/layer3/failure-diagnosis/references/benchmarks-and-patterns.md"
        timeline = "references/layer3/failure-diagnosis/references/checklist.md"
        consumer = "references/evidence-patterns.md"
        conditional = f"skills/{ANALYSIS}/references/layer3/{OVERLAP}/references/benchmarks-and-patterns.md"
        retained = ("SKILL.md", "references/analysis-agent.md", MODE, FRESHNESS, patterns, timeline, FAILURE, consumer)
        pending = obligations(ANALYSIS, COMPLETE, index(OVERLAP), *mechanism(OVERLAP))
        reassess = obligations(ANALYSIS, index(ANALYSIS), index("failure-diagnosis"))
        scope = [
            obligations(ANALYSIS, *retained, SELECTOR, SHARD, index(ANALYSIS),
                        index("failure-diagnosis"), excluded=(COMPLETE, index(OVERLAP), *mechanism(OVERLAP))),
            {**obligations(ANALYSIS, *retained, excluded=(SELECTOR, SHARD)),
             **pending, **reassess, conditional: "excluded"},
        ]
        self.assertEqual("return", case["entry"])
        self.assertEqual([], check_trace(ROOT, case, trace, scope))
        applied = [step["path"] for step in trace["steps"] if step["action"] == "apply"]
        prefix = f"skills/{ANALYSIS}/"
        # Bind the initial checklist to the three serial calls, before any overlap is reported.
        task = case["task"].casefold()
        self.assertRegex(task, r"\b(one at a time|one after another|serial(?:ly)?|sequential(?:ly)?)\b")
        observed = [(value, result) for result, value in re.findall(r"\b(success|failure)\b[^\d.,]*\b(\d+)\b", task)]
        self.assertEqual([("4", "success"), ("9", "failure"), ("9", "success")], observed)
        recorded, = [s["evidence"] for s in trace["steps"]
                     if s["point"] == 0 and s["action"] == "apply" and s["path"] == prefix + timeline]
        self.assertEqual(observed, re.findall(r"\b(\d+)\b[^\d.,]*\b(success|failure)\b", recorded.casefold()))
        self.assertCountEqual(case["exact"], [prefix + p for p in (MODE, consumer, FAILURE, timeline, patterns, FRESHNESS)])
        for owner, page in ((ANALYSIS, consumer), ("failure-diagnosis", timeline)):
            self.assert_intake_use(case, trace, scope, owner, page)
            grant = [p for p in case["exact"] if p != prefix + page]
            self.assertIn("unapproved", check_trace(ROOT, dict(case, exact=grant), trace, scope)[0])
            missing = [s for s in trace["steps"] if not (
                s.get("actor") == "main" and s["action"] == "apply" and s["path"] == prefix + index(owner))]
            self.assertIn("missing Main lookup application", check_trace(ROOT, case, dict(trace, steps=missing), scope)[0])
        self.assertLess(applied.index(prefix + timeline), applied.index(prefix + patterns))
        self.assertLess(applied.index(prefix + patterns), applied.index(prefix + FAILURE))
        self.assertLess(applied.index(prefix + FAILURE), applied.index(prefix + consumer))
        deferred = trace["steps"][-1]
        self.assertEqual("return", deferred["action"])
        self.assertCountEqual([*pending, *reassess], deferred["paths"])
        before_return = trace["steps"][:-1]
        # Main holds the two original indexes. Neither has been reassessed at return.
        for path in reassess:
            self.assertEqual([(0, "main", "read"), (0, "main", "apply")],
                             [(s["point"], s.get("actor"), s["action"]) for s in before_return
                              if s.get("path") == path])
        for term in ("Main", "reassess", "Primary", "failure-diagnosis", "pending"):
            self.assertIn(term, deferred["evidence"])
        limits, = [s["evidence"] for s in before_return if s["point"] == 1
                   and s["action"] == "apply" and s["path"] == prefix + consumer]
        for term in ("version 7", "serial", "earlier", "final value"):
            self.assertIn(term, limits.casefold())
        observation = ("Two threads read version 7 of the same in-memory key before either returns. "
                       "One conditional update succeeds, the other reports a version mismatch. "
                       "Both succeed when serialized.")
        update, = case["facts"]
        self.assertTrue(update.startswith(observation))
        for term in ("existing", "rule", "evidence"):
            self.assertIn(term, update[len(observation):].casefold())
            self.assertIn(term, deferred["evidence"].casefold())
        self.assertNotIn(conditional, deferred["evidence"])
        self.assertNotIn(conditional, [s.get("path") for s in before_return])
        forced = dict(deferred, paths=[*deferred["paths"], conditional])
        self.assertIn("invalid deferred scope",
                      check_trace(ROOT, case, dict(trace, steps=[*before_return, forced]), scope)[0])
        unauthorized = dict(point=1, action="select", path=conditional)
        self.assertIn("unapproved", check_trace(
            ROOT, case, dict(trace, steps=[*before_return, unauthorized, deferred]), scope)[0])
        # The earlier observation alone left the need for a control comparison open.
        # Asking Main about that optional page still cannot authorize or require it.
        original = dict(case, facts=[observation])
        optional = [scope[0], {**{p: v for p, v in scope[1].items() if p not in reassess},
                               conditional: "optional"}]
        inquiry = dict(deferred, paths=list(pending), evidence=(
            "Return to Main. Both threads read version 7 and only one conditional update succeeded. "
            "Main still needs to check the complete selector and concurrency index before updating the assignment. "
            "The concurrency body and evidence page remain unread. "
            f"Main, please decide whether {conditional} is also needed to distinguish a guard that rejects stale "
            "writes to preserve caller intent from a lost update. That comparison page is unassigned and unread. "
            "Pause before judging the rejection."))
        self.assertIn(conditional, inquiry["evidence"])
        self.assertRegex(inquiry["evidence"], r"Main[^.]*whether")
        for term in ("stale", "lost update"):
            self.assertIn(term, inquiry["evidence"].casefold())
        self.assertEqual([], check_trace(ROOT, original, dict(trace, steps=[*before_return, inquiry]), optional))
        self.assertIn("invalid deferred scope", check_trace(ROOT, original, trace, optional)[0])
        self.assertIn("missing required application at 1", check_trace(
            ROOT, case, dict(trace, steps=[*before_return, inquiry]), scope)[0])
        forced_inquiry = dict(inquiry, paths=[*inquiry["paths"], conditional])
        self.assertIn("invalid deferred scope", check_trace(
            ROOT, original, dict(trace, steps=[*before_return, forced_inquiry]), optional)[0])
        self.assertIn("unapproved", check_trace(
            ROOT, original, dict(trace, steps=[*before_return, unauthorized, inquiry]), optional)[0])
        self.assertEqual([(action, prefix + path) for path in retained for action in ("reuse", "apply")],
                         [(s["action"], s["path"]) for s in before_return if s["point"] == 1])
        for path in retained:
            with self.subTest(missing_application=path):
                missing = [s for s in trace["steps"] if not (
                    s["point"] == 1 and s["action"] == "apply" and s["path"] == prefix + path)]
                self.assertEqual([f"trace: missing required application at 1: {prefix}{path}"],
                                 check_trace(ROOT, case, dict(trace, steps=missing), scope))
        self.assertTrue(check_trace(ROOT, case, dict(trace, steps=before_return), scope))
        for path in deferred["paths"]:
            extra = dict(point=1, action="select", path=path)
            premature = dict(trace, steps=[*before_return, extra, deferred])
            self.assertIn("unapproved", check_trace(ROOT, case, premature, scope)[0])
            continued = dict(trace, steps=[*trace["steps"], extra])
            self.assertIn("continuation after return", check_trace(ROOT, case, continued, scope)[0])
            partial = dict(deferred, paths=[p for p in deferred["paths"] if p != path])
            expected = "owner 'concurrency-control' was not selected" if path.endswith("/concurrency-control.md") else path
            self.assertIn(expected, check_trace(ROOT, case, dict(trace, steps=[*before_return, partial]), scope)[0])

    def test_save_and_coverage_review_share_artifacts_but_have_distinct_readers(self):
        change, task = fixture("07")
        review, audit = fixture("08")
        self.assertEqual([], change["candidates"]["ai-code-review-refactor"])
        self.assertEqual([], review["candidates"]["data-middleware-change-builder"])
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
            self.assertFalse(any("profile" in step for step in trace["steps"]))

    def test_save_reads_one_role_and_both_layer_bodies_before_the_indexes(self):
        case, trace = fixture("07")
        probe = "skills/backend-change-builder/"
        primary = "data-middleware-change-builder"
        prefix = f"skills/{primary}/"
        role = "references/task-agent.md"
        regression = "regression-testing"
        layers = (ATOMICITY, regression)
        paths = ("SKILL.md", role, SELECTOR, mechanism(ATOMICITY)[0], mechanism(regression)[0],
                 index(primary), index(ATOMICITY), index(regression),
                 "references/evidence-patterns.md", "references/recovery-patterns.md",
                 f"references/layer3/{ATOMICITY}/references/checklist.md", mechanism(ATOMICITY)[1],
                 f"references/layer3/{regression}/references/checklist.md", mechanism(regression)[1])
        steps = trace["steps"]
        self.assertEqual([], case["facts"])
        self.assertEqual([prefix + p for p in paths], [s["path"] for s in steps if s["action"] == "read"])
        self.assertFalse(any(s["action"] == "reuse" for s in steps))
        actions = [(s["action"], s["path"]) for s in steps]
        self.assertEqual([(action, prefix + path) for path in ("SKILL.md", role)
                          for action in ("select", "read", "apply")], actions[:6])
        for layer in layers:
            body = prefix + mechanism(layer)[0]
            self.assertLess(actions.index(("read", body)), actions.index(("select", prefix + index(primary))))
        # A description preview cannot supply a role, even if the bytes match.
        scope = [{**obligations(primary, *paths),
                  probe + "SKILL.md": "excluded", probe + role: "excluded",
                  **obligations("ai-code-review-refactor", excluded=("SKILL.md",)),
                  **obligations("data-api-contract-changer", excluded=("SKILL.md", role))}]
        self.assertEqual([], check_trace(ROOT, case, trace, scope))
        # Both the entry and role must still match the package that is being reviewed.
        for path in (prefix + "SKILL.md", prefix + role):
            with self.subTest(stale=path):
                stale = steps.copy()
                position = actions.index(("read", path))
                stale[position] = dict(stale[position], sha256="0" * 64)
                self.assertEqual([f"trace: missing or stale body: {path}"],
                                 check_trace(ROOT, case, dict(trace, steps=stale), scope))
        # Preserve the earlier filtered-selector case separately from the full read.
        filtered = [s.copy() for s in steps]
        selector = filtered[actions.index(("read", prefix + SELECTOR))]
        selector["profile"] = "task-agent"
        filtered[actions.index(("apply", prefix + SELECTOR))]["evidence"] = (
            "Use selector metadata and only the complete Task groups for atomicity and recurrence."
        )
        sample = dict(executor="task-profile", kind="constructed", steps=filtered)
        self.assertEqual([], check_trace(ROOT, case, sample, scope))
        selector["profile"] = "analysis-agent"
        self.assertIn("invalid selector profile", check_trace(ROOT, case, sample, scope)[0])
        borrowed = steps.copy()
        borrowed[4] = dict(steps[4], action="reuse", from_path=probe + role)
        self.assertIn("role reuse", check_trace(ROOT, case, dict(trace, steps=borrowed), scope)[0])
        missing = [s for s in steps if s["path"] != prefix + SELECTOR]
        self.assertIn("missing selector", check_trace(ROOT, case, dict(trace, steps=missing), scope)[0])
        # A constructed provisional read still counts against both exclusions.
        provisional = []
        for path in (probe + "SKILL.md", probe + role):
            provisional.extend([
                dict(point=0, action="select", path=path),
                dict(point=0, action="read", path=path, from_package=True),
                dict(point=0, action="apply", path=path, evidence="Locate the writer before confirming ownership."),
            ])
        sample = dict(executor="subject", kind="constructed", steps=provisional + borrowed)
        allowed = {**scope[0], probe + "SKILL.md": "optional", probe + role: "optional"}
        self.assertEqual([], check_trace(ROOT, case, sample, [allowed]))
        for path in (probe + "SKILL.md", probe + role):
            excluded = [{**allowed, path: "excluded"}]
            self.assertIn("excluded", check_trace(ROOT, case, sample, excluded)[0])
        # Every owner's evidence page has its own obligation.
        for path in ("references/evidence-patterns.md", mechanism(ATOMICITY)[1], mechanism(regression)[1]):
            key = prefix + path
            missing = [s for s in steps if s["path"] != key]
            self.assertIn(key, check_trace(ROOT, case, dict(trace, steps=missing), scope)[0])

    def test_review_receives_prior_failure_before_source_and_skill_discovery(self):
        case, trace = fixture("08")
        self.assertIn(PARTIAL_COMMIT_REQUEST, case["task"])
        self.assertIn(PRIOR_FAILURE_REPORT, case["task"])
        self.assertEqual("self-report", trace["kind"])
        self.assertEqual([0] * 6, [s["point"] for s in trace["steps"][:6]])
        self.assertEqual({1}, {s["point"] for s in trace["steps"][6:]})
        self.assert_review_discovery(case, trace, risk_at_intake=True)

    def test_review_can_inspect_both_versions_first_with_the_same_prior_failure(self):
        # Keep the earlier source-first timing under the full request.
        case, reported = fixture("08")
        self.assertIn(PARTIAL_COMMIT_REQUEST, case["task"])
        self.assertIn(PRIOR_FAILURE_REPORT, case["task"])
        steps = [dict(step, point=1) for step in reported["steps"]]
        steps[2]["evidence"] = (
            "Inspect seed/notes.py, seed/test_notes.py, after/notes.py and after/test_notes.py "
            "before choosing the coverage entry for the reported 81-character failure."
        )
        steps[5]["evidence"] = "Scope the read-only review before deciding what the tests prove."
        trace = dict(executor="source-first-with-prior-failure", kind="constructed", steps=steps)
        self.assertEqual({1}, {s["point"] for s in steps})
        self.assert_review_discovery(case, trace, risk_at_intake=True)

    def test_review_scopes_partial_commit_risk_before_reading_sources(self):
        # The earlier request named the risk and supplied aggregate results only.
        case, reported = fixture("08")
        case["task"] = case["task"].replace(PRIOR_FAILURE_REPORT, "")
        self.assertIn(PARTIAL_COMMIT_REQUEST, case["task"])
        steps = [dict(s, point=0 if i < 6 else 1) for i, s in enumerate(reported["steps"])]
        for step in steps:
            if step.get("discovery_only") and step["path"].endswith("/SKILL.md"):
                step["evidence"] = "Choose the coverage reviewer for the requested partial commit assessment."
            elif step.get("discovery_only"):
                step["evidence"] = "Scope the independent review without rerunning the tests."
            elif step["action"] == "apply" and step["path"].endswith(SELECTOR):
                step["evidence"] = "Inspect both versions, then use the Review profile for recurrence and SQLite."
        trace = dict(executor="entry-first", kind="constructed", steps=steps)
        self.assertEqual([0] * 6, [s["point"] for s in trace["steps"][:6]])
        self.assertEqual({1}, {s["point"] for s in trace["steps"][6:]})
        self.assert_review_discovery(case, trace, risk_at_intake=True)

    def test_review_discovers_storage_before_selecting_but_resolves_every_need_before_verdict(self):
        # Keep the earlier, narrower source-first order as a constructed control.
        case, reported = fixture("08")
        case["task"] = case["task"].replace(PRIOR_FAILURE_REPORT, "").replace(PARTIAL_COMMIT_REQUEST, "")
        prefix = f"skills/{QUALITY}/"
        steps = [dict(s, point=1) for s in reported["steps"] if s["path"] != prefix + GATES]
        # Adapt both uses of the entry and the lookups that depend on the original request.
        evidence = {
            ("SKILL.md", True): "Both versions were inspected before choosing the coverage reviewer.",
            ("references/review-agent.md", True): "Scope the independent review of the inspected files.",
            (SELECTOR, False): "The Review profile covers recurrence and the SQLite boundary seen in the files.",
            (index(QUALITY), False): "The fixture and new assertion helper call for test structure guidance.",
            ("SKILL.md", False): "The tests cover title trimming and the observed premature commit.",
        }
        for step in steps:
            if step["action"] == "apply":
                key = step["path"].removeprefix(prefix), step.get("discovery_only", False)
                step["evidence"] = evidence.get(key, step["evidence"])
        trace = dict(executor="source-first", kind="constructed", steps=steps)
        self.assertEqual({1}, {s["point"] for s in steps})
        self.assert_review_discovery(case, trace, risk_at_intake=False)

    def assert_review_discovery(self, case, trace, *, risk_at_intake):
        prefix = f"skills/{QUALITY}/"
        intake = ["SKILL.md", "references/review-agent.md"]
        regression, storage = "regression-testing", "integration-testing"
        primary = "references/checklist.md"
        checklist = f"references/layer3/{regression}/references/checklist.md"
        isolation = f"references/layer3/{storage}/references/checklist.md"
        helper = "references/test-structure-boundaries.md"
        pages = [helper, checklist, mechanism(regression)[1], isolation, mechanism(storage)[1]]
        recurrence = (SELECTOR, index(QUALITY), index(regression), *mechanism(regression), checklist)
        integration = (index(storage), *mechanism(storage), isolation)
        if not risk_at_intake:
            scope = [
                obligations(QUALITY, *intake, *recurrence,
                            excluded=(mechanism(storage)[0], helper, primary, GATES)),
                obligations(QUALITY, *recurrence, *integration, helper, excluded=(primary, GATES)),
            ]
        else:
            # The request names the integration risk. Only the files reveal the helper.
            pages.insert(0, GATES)
            risk = (*recurrence, *integration, GATES)
            scope = [
                obligations(QUALITY, *intake, *risk, excluded=(helper, primary)),
                obligations(QUALITY, *risk, helper, excluded=(primary,)),
            ]
        scope[0].update(obligations("data-middleware-change-builder", excluded=("SKILL.md",)))
        steps = trace["steps"]
        self.assertEqual(1, len(case["facts"]))
        self.assertIn("three failures and one error in six tests", case["task"])
        self.assertIn("No reruns, edits, network, delegation or other projects", case["task"])
        self.assertIn("assert_saved_state", case["facts"][0])
        self.assertNotIn("assert_saved_state", case["task"])
        self.assertEqual([(action, prefix + path) for path in intake for action in ("select", "read", "apply")],
                         [(s["action"], s["path"]) for s in steps[:6]])
        self.assertEqual([2, 5], [i for i, s in enumerate(steps) if s.get("discovery_only")])
        reads = [*intake, SELECTOR, mechanism(regression)[0], mechanism(storage)[0],
                 index(QUALITY), index(regression), index(storage), *pages]
        # Both owners' checklists and evidence pages precede the verdict.
        for action, expected in (("read", reads), ("apply", reads + intake)):
            self.assertEqual([prefix + p for p in expected], [
                s["path"] for s in steps if s["action"] == action])
        last_read = max(i for i, s in enumerate(steps) if s["action"] == "read")
        self.assertEqual([prefix + p for p in pages + intake],
                         [s["path"] for s in steps[last_read + 1:] if s["action"] == "apply"])
        self.assertEqual([], check_trace(ROOT, case, trace, scope))
        # Selecting the owner opens its index even before the body read.
        # Applying the index later cannot cure a premature lookup.
        owner = next(i for i, s in enumerate(steps) if s["path"].endswith(mechanism(regression)[0]))
        lookup = next(i for i, s in enumerate(steps) if s["path"].endswith(index(regression)))

        def move_lookup(at):
            return dict(trace, steps=steps[:at] + steps[lookup:lookup + 2]
                        + steps[at:lookup] + steps[lookup + 2:])

        self.assertEqual([], check_trace(ROOT, case, move_lookup(owner + 1), scope))
        self.assertIn("unselected owner", " ".join(check_trace(ROOT, case, move_lookup(owner), scope)))
        # A checklist cannot discharge another owner's obligation or replace proof.
        for page in pages:
            with self.subTest(missing=page):
                omitted = [s for s in steps if s["path"] != prefix + page]
                self.assertEqual([f"trace: missing required application at 1: {prefix}{page}"],
                                 check_trace(ROOT, case, dict(trace, steps=omitted), scope))
        for path in intake:
            with self.subTest(missing_verdict=path):
                omitted = [s for s in steps if not (s["action"] == "apply" and s["path"] == prefix + path
                                                     and not s.get("discovery_only"))]
                self.assertIn("missing entry or role application after discovery",
                              check_trace(ROOT, case, dict(trace, steps=omitted), scope)[0])
        # A broader acceptance review would still have to use the Primary checklist.
        broader = [{**point, prefix + primary: "required"} for point in scope]
        self.assertEqual([f"trace: missing required application at 1: {prefix}{primary}"],
                         check_trace(ROOT, case, trace, broader))
        for step in steps:
            step.pop("discovery_only", None)
        self.assertIn("missing required application at 0", check_trace(ROOT, case, trace, scope)[0])

    def test_coverage_review_reuses_index_for_provenance_but_local_run_skips_gate(self):
        root = ("SKILL.md", SELECTOR, index(QUALITY))
        held = ("SKILL.md", "references/review-agent.md", SELECTOR, index(QUALITY))
        review = [obligations(QUALITY, *held, excluded=(GATES,)),
                  obligations(QUALITY, *held, GATES)]
        run = [obligations(QUALITY, *root, "references/task-agent.md", excluded=(GATES,))]
        case, trace = fixture("05")
        self.assertIn("ai-code-review-refactor", case["candidates"])
        self.assertEqual([], check_trace(ROOT, case, trace, review))
        later = [s for s in trace["steps"] if s["point"] == 1]
        self.assertEqual(
            [(action, path) for path in held for action in ("reuse", "apply")]
            + [(action, GATES) for action in ("select", "read", "apply")],
            [(s["action"], s["path"].removeprefix(f"skills/{QUALITY}/")) for s in later],
        )
        local, command = fixture("06")
        self.assertEqual([], check_trace(ROOT, local, command, run))
        # Moving the same valid body to an unrelated proof run is overloading.
        command["steps"].extend(dict(step, point=0) for step in later if step["path"].endswith(GATES))
        error = check_trace(ROOT, local, command, run)[0]
        self.assertIn("excluded", error)
        self.assertIn(GATES, error)
