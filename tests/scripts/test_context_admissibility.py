from __future__ import annotations

import copy
import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import validation_utils as VALIDATION


def _load_context_eval():
    path = ROOT / "scripts" / "eval-rendered-context-budget.py"
    spec = importlib.util.spec_from_file_location("eval_rendered_context_budget", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


CONTEXT_EVAL = _load_context_eval()
PROFESSIONAL_PATH = ROOT / "src" / "registry" / "professional-skills.yaml"
FOUNDATION_PATH = ROOT / "src" / "registry" / "foundation-skills.yaml"
DOMAIN_PATH = ROOT / "src" / "registry" / "domain-skills.yaml"


class ContextAdmissibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.professional = VALIDATION.load_yaml_file(PROFESSIONAL_PATH)
        cls.foundation = VALIDATION.load_yaml_file(FOUNDATION_PATH)
        cls.domain = VALIDATION.load_yaml_file(DOMAIN_PATH)

    def _authority(self, professional=None, foundation=None):
        projector = getattr(
            VALIDATION,
            "reference_context_admissibility_authority",
            None,
        )
        self.assertTrue(
            callable(projector),
            "source-owned Reference context admissibility authority is absent",
        )
        return projector(
            self.professional if professional is None else professional,
            self.foundation if foundation is None else foundation,
            self.domain,
            context="focused context admissibility",
        )

    @staticmethod
    def _row(document, key, name):
        return next(row for row in document[key] if row["name"] == name)

    def test_selected_expertise_is_reachable_without_a_process_floor(self) -> None:
        authority = self._authority()
        decisions = VALIDATION.reference_context_admissibility_decisions

        proactive = decisions(
            authority,
            references=[
                (
                    "backend-change-builder",
                    "references/proactive-triggers.md",
                )
            ],
            path="direct",
        )
        self.assertTrue(proactive["reachable"])
        self.assertEqual([], proactive["conflicts"])

        for path in (
            "references/backend-output-and-gates.md",
            "references/professional-modes.md",
        ):
            with self.subTest(path=path):
                local = decisions(
                    authority,
                    references=[("backend-change-builder", path)],
                    path="direct",
                )
                self.assertTrue(local["reachable"])

        for owner, path in (
            (
                "backend-change-builder",
                "references/solution-optimality.md",
            ),
            (
                "domain-object-identification",
                "references/benchmarks-and-patterns.md",
            ),
            (
                "filesystem-process-safety",
                "references/child-process-invocation-and-completion.md",
            ),
            (
                "filesystem-process-safety",
                "references/atomic-filesystem-commit-and-containment.md",
            ),
        ):
            with self.subTest(owner=owner, path=path):
                unknown = decisions(
                    authority,
                    references=[(owner, path)],
                    path="direct",
                )
                self.assertTrue(unknown["reachable"])

    def test_missing_declaration_is_conservatively_reachable(self) -> None:
        authority = self._authority()
        decision = VALIDATION.reference_context_admissibility_decisions(
            authority,
            references=[
                ("backend-change-builder", "references/checklist.md")
            ],
            path="direct",
        )
        self.assertTrue(decision["reachable"])
        self.assertEqual([], decision["declarations"])
        self.assertEqual(
            [("backend-change-builder", "references/checklist.md")],
            decision["undeclared_references"],
        )

    def test_invalid_declarations_fail_closed(self) -> None:
        cases = []

        invented_problem = copy.deepcopy(self.professional)
        backend = next(
            row
            for row in invented_problem["professional_skills"]
            if row["name"] == "backend-change-builder"
        )
        self.assertIn("context_admissibility", backend)
        backend["context_admissibility"]["references"][
            "references/proactive-triggers.md"
        ]["decision_problem"] = "invented-problem"
        cases.append(invented_problem)

        invented_conflict = copy.deepcopy(self.professional)
        backend = next(
            row
            for row in invented_conflict["professional_skills"]
            if row["name"] == "backend-change-builder"
        )
        backend["context_admissibility"]["references"][
            "references/proactive-triggers.md"
        ]["conflicts_with"] = ["references/invented.md"]
        cases.append(invented_conflict)

        invented_path = copy.deepcopy(self.professional)
        backend = next(
            row
            for row in invented_path["professional_skills"]
            if row["name"] == "backend-change-builder"
        )
        backend["context_admissibility"]["references"][
            "references/invented.md"
        ] = backend["context_admissibility"]["references"].pop(
            "references/proactive-triggers.md"
        )
        cases.append(invented_path)

        for document in cases:
            with self.subTest():
                with self.assertRaises(VALIDATION.ValidationProblem):
                    self._authority(professional=document)

    def test_uncapped_selected_union_measures_four_or_more_independent_files(self) -> None:
        owner = "backend-change-builder"
        row = self._row(self.professional, "professional_skills", owner)
        selected = {
            (owner, "references/backend-output-and-gates.md"),
            (owner, "references/proactive-triggers.md"),
            (owner, "references/professional-modes.md"),
            (owner, "references/solution-optimality.md"),
        }
        entries = [
            (owner, entry)
            for entry in CONTEXT_EVAL._eligible_reference_entries(row, "task-agent")
            if (owner, entry["path"]) in selected
        ]
        authority = self._authority()
        envelopes, *_ = CONTEXT_EVAL._reference_envelopes(entries, authority)
        self.assertEqual(1, len(envelopes))
        references = [(name, entry["path"]) for name, entry in envelopes[0]]
        self.assertCountEqual(selected, references)

        plan = VALIDATION.reference_context_staged_plan(
            authority,
            references=references,
            path="direct",
            profile="task-agent",
            selection_owner="main-control-agent",
            available_carrier_fields=[],
            receipt_replayed=True,
            brief_current=False,
            review_fresh=False,
        )
        self.assertTrue(plan["reachable"], plan["failure_id"])
        self.assertCountEqual(selected, map(tuple, plan["selected_union"]))
        self.assertCountEqual(selected, map(tuple, plan["loaded_union"]))
        required_outputs = {
            (name, entry["path"]): entry["required_output"] for name, entry in entries
        }
        measured = []
        receipts = []
        for stage in plan["stages"]:
            self.assertEqual(1, len(stage["loaded_references"]))
            reference = tuple(stage["loaded_references"][0])
            receipt = {
                "reference": list(reference),
                "required_outputs": required_outputs[reference],
            }
            self.assertEqual([receipt], stage["required_output_receipts"])
            receipts.append(receipt)
            component = CONTEXT_EVAL._file_component(
                "targeted_reference", ROOT / row["path"] / reference[1]
            )
            measurement = CONTEXT_EVAL._measure_context(
                [component], budget_class="task"
            )
            self.assertGreater(measurement["total_tokens"], 0)
            measured.append(reference)
        self.assertCountEqual(selected, measured)
        self.assertCountEqual(receipts, plan["required_output_receipts"])

    def test_v3_authority_projects_named_problems_sequences_and_co_triggers(self) -> None:
        authority = self._authority()
        self.assertEqual(
            "changeforge.reference-context-admissibility/v3",
            authority["contract"],
        )
        display = authority["owners"]["linux-desktop-platform-extension"][
            "declarations"
        ]["references/display-session-and-toolkit-contracts.md"]
        self.assertEqual(
            "display-session-and-toolkit-contracts",
            display["decision_problem"],
        )
        self.assertEqual(
            [],
            display["sequenced_after"],
        )
        display_evidence = authority["owners"][
            "linux-desktop-platform-extension"
        ]["declarations"][
            "references/display-session-and-toolkit-contracts-"
            "implementation-and-review-evidence.md"
        ]
        self.assertEqual(1, len(display_evidence["sequenced_after"]))
        self.assertEqual(
            "linux-desktop-platform-extension/references/"
            "display-session-and-toolkit-contracts.md",
            display_evidence["sequenced_after"][0]["reference"],
        )
        lifecycle = authority["owners"]["android-platform-extension"][
            "declarations"
        ]["references/lifecycle-task-and-state-contracts.md"]
        self.assertEqual([], lifecycle["sequenced_after"])
        self.assertEqual([], lifecycle["must_co_trigger_with"])

        for owner, routing_path in (
            (
                "linux-desktop-platform-extension",
                "references/server-and-system-boundaries.md",
            ),
            (
                "windows-platform-extension",
                "references/service-background-and-notification-contracts.md",
            ),
        ):
            declarations = authority["owners"][owner]["declarations"]
            self.assertEqual([], declarations[routing_path]["sequenced_after"])
            self.assertEqual([], declarations[routing_path]["must_co_trigger_with"])
            self.assertEqual(
                7,
                sum(bool(rule["sequenced_after"]) for rule in declarations.values()),
            )
            self.assertTrue(
                all(not rule["must_co_trigger_with"] for rule in declarations.values())
            )

    def test_v3_schema_rejects_cycle_output_carrier_role_and_nonreciprocity(self) -> None:
        self.assertEqual(
            "changeforge.reference-context-admissibility/v3",
            self._authority()["contract"],
        )
        cases = []

        cycle = copy.deepcopy(self.domain)
        linux = self._row(cycle, "domain_skills", "linux-desktop-platform-extension")
        declarations = linux["context_admissibility"]["references"]
        display_path = (
            "references/display-session-and-toolkit-contracts-"
            "implementation-and-review-evidence.md"
        )
        server_path = (
            "references/server-and-system-boundaries-"
            "implementation-and-review-evidence.md"
        )
        for successor, predecessor in (
            (display_path, server_path),
            (server_path, display_path),
        ):
            declarations[successor]["sequenced_after"].append({
                "reference": f"linux-desktop-platform-extension/{predecessor}",
                "required_output": "evidence-record",
                "carried_by": copy.deepcopy(
                    declarations[successor]["sequenced_after"][0]["carried_by"]
                ),
            })
        # Either edge alone must satisfy the role, output, and carrier contract.
        for path in (display_path, server_path):
            acyclic = copy.deepcopy(cycle)
            self._row(acyclic, "domain_skills", "linux-desktop-platform-extension")[
                "context_admissibility"
            ]["references"][path]["sequenced_after"].pop()
            VALIDATION.reference_context_admissibility_authority(
                self.professional,
                self.foundation,
                acyclic,
                context="valid one-way evidence sequence",
            )
        cases.append(("Reference sequencing graph is cyclic", cycle))

        unknown_output = copy.deepcopy(self.domain)
        linux = self._row(
            unknown_output, "domain_skills", "linux-desktop-platform-extension"
        )
        linux["context_admissibility"]["references"][
            "references/display-session-and-toolkit-contracts-"
            "implementation-and-review-evidence.md"
        ]["sequenced_after"][0]["required_output"] = "invented-output"
        cases.append(("is not produced by the predecessor", unknown_output))

        stale_field = copy.deepcopy(self.domain)
        linux = self._row(
            stale_field, "domain_skills", "linux-desktop-platform-extension"
        )
        linux["context_admissibility"]["references"][
            "references/display-session-and-toolkit-contracts-"
            "implementation-and-review-evidence.md"
        ]["sequenced_after"][0]["carried_by"]["task-agent"][
            "engineering-brief"
        ][-1] = "engineering-brief.layer3"
        cases.append(("fields are stale, incomplete", stale_field))

        empty_fields = copy.deepcopy(self.domain)
        linux = self._row(
            empty_fields, "domain_skills", "linux-desktop-platform-extension"
        )
        linux["context_admissibility"]["references"][
            "references/display-session-and-toolkit-contracts-"
            "implementation-and-review-evidence.md"
        ]["sequenced_after"][0]["carried_by"]["task-agent"][
            "engineering-brief"
        ] = []
        cases.append(("fields are stale, incomplete", empty_fields))

        missing_profile = copy.deepcopy(self.domain)
        linux = self._row(
            missing_profile, "domain_skills", "linux-desktop-platform-extension"
        )
        linux["context_admissibility"]["references"][
            "references/display-session-and-toolkit-contracts-"
            "implementation-and-review-evidence.md"
        ]["sequenced_after"][0]["carried_by"].pop("task-agent")
        cases.append(("analyzed Task and Review surfaces", missing_profile))

        nonreciprocal = copy.deepcopy(self.domain)
        linux = self._row(
            nonreciprocal, "domain_skills", "linux-desktop-platform-extension"
        )
        linux["context_admissibility"]["references"][
            "references/display-session-and-toolkit-contracts.md"
        ]["must_co_trigger_with"] = [
            "linux-desktop-platform-extension/references/"
            "server-and-system-boundaries.md"
        ]
        cases.append(("must be reciprocal", nonreciprocal))

        for message, domain in cases:
            with self.subTest(message=message):
                with self.assertRaisesRegex(VALIDATION.ValidationProblem, message):
                    VALIDATION.reference_context_admissibility_authority(
                        self.professional,
                        self.foundation,
                        domain,
                        context="invalid v3 context admissibility",
                    )

    def test_desktop_companions_carry_only_their_own_active_decision(self) -> None:
        authority = self._authority()
        platform_specs = (
            ("android-platform-extension", 7, None),
            ("ios-ipados-platform-extension", 6, None),
            ("macos-platform-extension", 6, None),
            ("linux-desktop-platform-extension", 7, "server-and-system-boundaries"),
            ("windows-platform-extension", 7, "service-background-and-notification-contracts"),
        )
        for domain, expected_count, service in platform_specs:
            declarations = authority["owners"][domain]["declarations"]
            suffix = "-implementation-and-review-evidence.md"
            companions = [path for path in declarations if path.endswith(suffix)]
            self.assertEqual(expected_count, len(companions))
            for companion in companions:
                decision = companion.removesuffix(suffix) + ".md"
                for profile in ("task-agent", "review-agent"):
                    with self.subTest(domain=domain, companion=companion, profile=profile, mode="analyzed"):
                        plan = VALIDATION.reference_context_staged_plan(
                            authority,
                            references=[(domain, companion)],
                            path="analyzed",
                            profile=profile,
                            selection_owner="engineering-brief",
                            available_carrier_fields=authority["carrier_fields"][profile]["engineering-brief"],
                            receipt_replayed=True,
                            brief_current=True,
                            review_fresh=True,
                            task_id="task-1",
                            brief_task_id="task-1",
                        )
                        self.assertTrue(plan["reachable"])
                        self.assertEqual([[domain, companion]], plan["loaded_union"])
                        self.assertEqual([[domain, decision]], plan["carried_predecessors"])
                        if service and decision != f"references/{service}.md":
                            self.assertNotIn([domain, f"references/{service}.md"], plan["carried_predecessors"])
                    with self.subTest(domain=domain, companion=companion, profile=profile, mode="direct"):
                        required_output = declarations[companion]["sequenced_after"][0]["required_output"]
                        direct_plan = VALIDATION.reference_context_staged_plan(
                            authority,
                            references=[(domain, companion)],
                            path="direct",
                            profile=profile,
                            selection_owner="main-control-agent",
                            available_carrier_fields=[],
                            receipt_replayed=False,
                            brief_current=False,
                            review_fresh=True,
                            task_id="task-direct-1",
                            target_scope=f"{domain}:target",
                            prior_results=[
                                {
                                    "source_kind": "explicit-requirement",
                                    "source": f"requirements/{domain}.md",
                                    "task_id": "task-direct-1",
                                    "is_change_under_review": False,
                                    "current": True,
                                    "review_fresh": True,
                                    "reference": (domain, decision),
                                    "required_output": required_output,
                                    "output": f"Verified {required_output} for {decision}",
                                    "coverage_scope": f"{domain}:target",
                                }
                            ],
                        )
                        self.assertTrue(direct_plan["reachable"], direct_plan.get("failure_id"))
                        self.assertEqual([[domain, decision]], direct_plan["carried_predecessors"])

    def test_staged_plan_requires_current_carrier_and_preserves_selected_union(self) -> None:
        authority = self._authority()
        planner = getattr(VALIDATION, "reference_context_staged_plan", None)
        self.assertTrue(callable(planner), "staged Reference planner is absent")
        decision_refs = [
            (
                "linux-desktop-platform-extension",
                "references/server-and-system-boundaries.md",
            ),
            (
                "linux-desktop-platform-extension",
                "references/display-session-and-toolkit-contracts.md",
            ),
        ]
        evidence_ref = (
            "linux-desktop-platform-extension",
            "references/display-session-and-toolkit-contracts-"
            "implementation-and-review-evidence.md",
        )
        # Task/Review cannot directly load analysis-agent-only decision pages.
        unauthorized = planner(
            authority,
            references=[*decision_refs, evidence_ref],
            path="analyzed",
            profile="task-agent",
            selection_owner="engineering-brief",
            available_carrier_fields=authority["carrier_fields"]["task-agent"]["engineering-brief"],
            receipt_replayed=True,
            brief_current=True,
            review_fresh=True,
        )
        self.assertFalse(unauthorized["reachable"])
        self.assertEqual("context-reference-role-unauthorized", unauthorized["failure_id"])

        # analysis-agent legally stages decision pages independently.
        analysis_plan = planner(
            authority,
            references=decision_refs,
            path="analyzed",
            profile="analysis-agent",
            selection_owner="main-control-agent",
            available_carrier_fields=[],
            receipt_replayed=True,
            brief_current=False,
            review_fresh=False,
        )
        self.assertTrue(analysis_plan["reachable"])
        self.assertEqual(2, len(analysis_plan["stages"]))

        selected = [evidence_ref]
        stale = planner(
            authority,
            references=selected,
            path="analyzed",
            profile="task-agent",
            selection_owner="engineering-brief",
            available_carrier_fields=[],
            receipt_replayed=True,
            brief_current=True,
            review_fresh=True,
        )
        self.assertFalse(stale["reachable"])
        self.assertEqual("context-reference-carrier-stale", stale["failure_id"])

        current = planner(
            authority,
            references=selected,
            path="analyzed",
            profile="task-agent",
            selection_owner="engineering-brief",
            available_carrier_fields=authority["carrier_fields"]["task-agent"][
                "engineering-brief"
            ],
            receipt_replayed=True,
            brief_current=True,
            review_fresh=True,
        )
        self.assertTrue(current["reachable"])
        self.assertEqual(1, len(current["stages"]))
        self.assertEqual(
            set(selected), {tuple(item) for item in current["selected_union"]}
        )
        self.assertEqual(
            set(selected), {tuple(item) for item in current["loaded_union"]}
        )
        self.assertEqual(
            set(selected),
            {
                tuple(receipt["reference"])
                for receipt in current["required_output_receipts"]
            },
        )
        external_only = planner(
            authority,
            references=[selected[-1]],
            path="analyzed",
            profile="task-agent",
            selection_owner="engineering-brief",
            available_carrier_fields=authority["carrier_fields"]["task-agent"]
            ["engineering-brief"],
            receipt_replayed=True,
            brief_current=True,
            review_fresh=True,
        )
        self.assertTrue(external_only["reachable"])
        self.assertEqual([list(selected[-1])], external_only["loaded_union"])
        self.assertEqual(
            {decision_refs[1]},
            {tuple(item) for item in external_only["carried_predecessors"]},
        )
        current_fields = authority["carrier_fields"]["task-agent"][
            "engineering-brief"
        ]
        for evidence_delta in (
            {"receipt_replayed": False},
            {"brief_current": False},
        ):
            arguments = {
                "receipt_replayed": True,
                "brief_current": True,
                "review_fresh": True,
                **evidence_delta,
            }
            with self.subTest(evidence_delta=evidence_delta):
                invalid = planner(
                    authority,
                    references=selected,
                    path="analyzed",
                    profile="task-agent",
                    selection_owner="engineering-brief",
                    available_carrier_fields=current_fields,
                    **arguments,
                )
                self.assertFalse(invalid["reachable"])
                self.assertEqual(
                    "context-reference-carrier-stale",
                    invalid["failure_id"],
                )

        stale_review = planner(
            authority,
            references=selected,
            path="analyzed",
            profile="review-agent",
            selection_owner="engineering-brief",
            available_carrier_fields=authority["carrier_fields"]["review-agent"][
                "engineering-brief"
            ],
            receipt_replayed=True,
            brief_current=True,
            review_fresh=False,
        )
        self.assertFalse(stale_review["reachable"])
        self.assertEqual(
            "context-reference-carrier-stale",
            stale_review["failure_id"],
        )

        # Cross-task Brief misuse rejected on analyzed path.
        cross_task_brief = planner(
            authority,
            references=[selected[-1]],
            path="analyzed",
            profile="task-agent",
            selection_owner="engineering-brief",
            available_carrier_fields=current_fields,
            receipt_replayed=True,
            brief_current=True,
            review_fresh=True,
            task_id="task-current",
            brief_task_id="task-other",
        )
        self.assertFalse(cross_task_brief["reachable"])
        self.assertEqual("context-reference-carrier-stale", cross_task_brief["failure_id"])

        # Path/selection_owner consistency (direct + engineering-brief rejected).
        mismatch = planner(
            authority,
            references=[selected[-1]],
            path="direct",
            profile="task-agent",
            selection_owner="engineering-brief",
            available_carrier_fields=current_fields,
            receipt_replayed=True,
            brief_current=True,
            review_fresh=True,
        )
        self.assertFalse(mismatch["reachable"])
        self.assertEqual("context-selection-owner-path-mismatch", mismatch["failure_id"])

        # Direct path (main-control-agent) requires verifiable prior result (not change under review).
        android_evidence = (
            "android-platform-extension",
            "references/lifecycle-task-and-state-contracts-implementation-and-review-evidence.md",
        )
        android_decision = (
            "android-platform-extension",
            "references/lifecycle-task-and-state-contracts.md",
        )
        for profile in ("task-agent", "review-agent"):
            missing_prior = planner(
                authority,
                references=[android_evidence],
                path="direct",
                profile=profile,
                selection_owner="main-control-agent",
                available_carrier_fields=[],
                receipt_replayed=False,
                brief_current=False,
                review_fresh=True,
                task_id="task-a",
            )
            self.assertFalse(missing_prior["reachable"])
            self.assertEqual("context-prior-decision-missing", missing_prior["failure_id"])

            for kind in ("explicit-requirement", "accepted-contract", "code-and-tests"):
                valid_prior = planner(
                    authority,
                    references=[android_evidence],
                    path="direct",
                    profile=profile,
                    selection_owner="main-control-agent",
                    available_carrier_fields=[],
                    receipt_replayed=False,
                    brief_current=False,
                    review_fresh=True,
                    task_id="task-a",
                    target_scope="android:MainActivity",
                    prior_results=[
                        {
                            "source_kind": kind,
                            "source": f"evidence/{kind}.md",
                            "task_id": "task-a",
                            "is_change_under_review": False,
                            "current": True,
                            "review_fresh": True,
                            "reference": android_decision,
                            "required_output": "decision-record",
                            "output": "Verified Android lifecycle state decision.",
                            "coverage_scope": "android:MainActivity",
                        }
                    ],
                )
                self.assertTrue(valid_prior["reachable"], f"{profile}:{kind}")

            # Change under review cannot self-certify as prior decision.
            self_review = planner(
                authority,
                references=[android_evidence],
                path="direct",
                profile=profile,
                selection_owner="main-control-agent",
                available_carrier_fields=[],
                receipt_replayed=False,
                brief_current=False,
                review_fresh=True,
                task_id="task-a",
                prior_results=[
                    {
                        "source_kind": "code-and-tests",
                        "task_id": "task-a",
                        "is_change_under_review": True,
                        "current": True,
                        "review_fresh": True,
                        "reference": android_decision,
                    }
                ],
            )
            self.assertFalse(self_review["reachable"])
            self.assertEqual("context-prior-decision-missing", self_review["failure_id"])

            # Cross-task prior_result rejected.
            wrong_task = planner(
                authority,
                references=[android_evidence],
                path="direct",
                profile=profile,
                selection_owner="main-control-agent",
                available_carrier_fields=[],
                receipt_replayed=False,
                brief_current=False,
                review_fresh=True,
                task_id="task-a",
                prior_results=[
                    {
                        "source_kind": "accepted-contract",
                        "task_id": "task-other",
                        "is_change_under_review": False,
                        "current": True,
                        "review_fresh": True,
                        "reference": android_decision,
                    }
                ],
            )
            self.assertFalse(wrong_task["reachable"])
            self.assertEqual("context-prior-decision-missing", wrong_task["failure_id"])

        # Direct review requires fresh review evidence.
        stale_direct_review = planner(
            authority,
            references=[android_evidence],
            path="direct",
            profile="review-agent",
            selection_owner="main-control-agent",
            available_carrier_fields=[],
            receipt_replayed=False,
            brief_current=False,
            review_fresh=False,
            task_id="task-a",
            prior_results=[
                {
                    "source_kind": "accepted-contract",
                    "task_id": "task-a",
                    "is_change_under_review": False,
                    "current": True,
                    "review_fresh": False,
                    "reference": android_decision,
                }
            ],
        )
        self.assertFalse(stale_direct_review["reachable"])
        self.assertEqual("context-prior-decision-missing", stale_direct_review["failure_id"])

    def test_four_plus_references_stage_without_drop_and_missing_relations_stay_independent(self) -> None:
        authority = self._authority()
        planner = getattr(VALIDATION, "reference_context_staged_plan", None)
        self.assertTrue(callable(planner), "staged Reference planner is absent")
        selected = [
            (
                "linux-desktop-platform-extension",
                f"references/{stem}-implementation-and-review-evidence.md",
            )
            for stem in (
                "server-and-system-boundaries",
                "display-session-and-toolkit-contracts",
                "dbus-portal-and-session-integration-contracts",
                "packaging-installation-and-update-contracts",
            )
        ]
        result = planner(
            authority,
            references=selected,
            path="analyzed",
            profile="task-agent",
            selection_owner="engineering-brief",
            available_carrier_fields=authority["carrier_fields"]["task-agent"][
                "engineering-brief"
            ],
            receipt_replayed=True,
            brief_current=True,
            review_fresh=True,
        )
        self.assertTrue(result["reachable"])
        self.assertEqual(
            set(selected), {tuple(item) for item in result["selected_union"]}
        )
        self.assertEqual(4, len(result["stages"]))
        self.assertTrue(
            all(len(stage["loaded_references"]) == 1 for stage in result["stages"])
        )

        missing = planner(
            authority,
            references=[
                ("backend-change-builder", "references/checklist.md"),
                ("domain-object-identification", "references/checklist.md"),
            ],
            path="direct",
            profile="task-agent",
            selection_owner="main-control-agent",
            available_carrier_fields=[],
            receipt_replayed=True,
            brief_current=False,
            review_fresh=False,
        )
        self.assertTrue(missing["reachable"])
        self.assertEqual(2, len(missing["stages"]))
        self.assertTrue(
            all(len(stage["loaded_references"]) == 1 for stage in missing["stages"])
        )

    def test_v3_only_reciprocal_must_components_authorize_same_stage(self) -> None:
        professional = copy.deepcopy(self.professional)
        backend = self._row(
            professional, "professional_skills", "backend-change-builder"
        )
        declarations = backend["context_admissibility"]["references"]
        left = "references/backend-output-and-gates.md"
        right = "references/professional-modes.md"
        declarations[left]["must_co_trigger_with"] = [
            f"backend-change-builder/{right}"
        ]
        declarations[right]["must_co_trigger_with"] = [
            f"backend-change-builder/{left}"
        ]
        authority = self._authority(professional=professional)
        planner = VALIDATION.reference_context_staged_plan
        selected = [
            ("backend-change-builder", left),
            ("backend-change-builder", right),
        ]
        current = planner(
            authority,
            references=selected,
            path="direct",
            profile="task-agent",
            selection_owner="main-control-agent",
            available_carrier_fields=[],
            receipt_replayed=True,
            brief_current=False,
            review_fresh=False,
            requested_same_stage=[selected],
        )
        self.assertTrue(current["reachable"])
        self.assertEqual(1, len(current["stages"]))
        self.assertEqual(
            set(selected),
            {tuple(item) for item in current["stages"][0]["loaded_references"]},
        )

        missing = planner(
            authority,
            references=[selected[0]],
            path="direct",
            profile="task-agent",
            selection_owner="main-control-agent",
            available_carrier_fields=[],
            receipt_replayed=True,
            brief_current=False,
            review_fresh=False,
        )
        self.assertFalse(missing["reachable"])
        self.assertEqual("required-co-trigger-missing", missing["failure_id"])

    def test_v3_rejects_unauthorized_same_stage_and_old_all_ref_residency(self) -> None:
        source = (ROOT / "scripts" / "eval-rendered-context-budget.py").read_text(
            encoding="utf-8"
        )
        self.assertNotIn("Registry References co-trigger by default", source)
        authority = self._authority()
        selected = [
            ("backend-change-builder", "references/backend-output-and-gates.md"),
            ("backend-change-builder", "references/professional-modes.md"),
        ]
        result = VALIDATION.reference_context_staged_plan(
            authority,
            references=selected,
            path="direct",
            profile="task-agent",
            selection_owner="main-control-agent",
            available_carrier_fields=[],
            receipt_replayed=True,
            brief_current=False,
            review_fresh=False,
            requested_same_stage=[selected],
        )
        self.assertFalse(result["reachable"])
        self.assertEqual(
            "context-reference-simultaneity-unauthorized", result["failure_id"]
        )

    def test_v3_conflict_rejects_union_but_nearest_negative_stays_independent(self) -> None:
        authority = self._authority()
        planner = VALIDATION.reference_context_staged_plan
        common = {
            "authority": authority,
            "path": "analyzed",
            "profile": "review-agent",
            "selection_owner": "engineering-brief",
            "available_carrier_fields": authority["carrier_fields"][
                "review-agent"
            ]["engineering-brief"],
            "receipt_replayed": True,
            "brief_current": True,
            "review_fresh": True,
        }
        conflict = planner(
            references=[
                (
                    "ai-code-review-refactor",
                    "references/ai-review-pattern-catalog.md",
                ),
                ("ai-code-review-refactor", "references/checklist.md"),
            ],
            **common,
        )
        self.assertFalse(conflict["reachable"])
        self.assertEqual("context-reference-conflict", conflict["failure_id"])

        nearest_negative = planner(
            references=[
                (
                    "ai-code-review-refactor",
                    "references/ai-review-pattern-catalog.md",
                ),
                (
                    "ai-code-review-refactor",
                    "references/solution-optimality.md",
                ),
            ],
            **common,
        )
        self.assertTrue(nearest_negative["reachable"])
        self.assertEqual(2, len(nearest_negative["stages"]))
        self.assertTrue(
            all(
                len(stage["loaded_references"]) == 1
                for stage in nearest_negative["stages"]
            )
        )

    def test_platform_routing_knowledge_does_not_force_analysis(self) -> None:
        authority = self._authority()
        for owner, path in (
            (
                "linux-desktop-platform-extension",
                "references/server-and-system-boundaries.md",
            ),
            (
                "windows-platform-extension",
                "references/service-background-and-notification-contracts.md",
            ),
        ):
            with self.subTest(owner=owner):
                decision = VALIDATION.reference_context_admissibility_decisions(
                    authority,
                    references=[(owner, path)],
                    path="direct",
                )
                self.assertTrue(decision["reachable"])
        mixed = VALIDATION.reference_context_admissibility_decisions(
            authority,
            references=[
                (
                    "android-platform-extension",
                    "references/lifecycle-task-and-state-contracts.md",
                )
            ],
            path="direct",
        )
        self.assertTrue(mixed["reachable"])

    def test_platform_decisions_and_evidence_are_role_sequenced(self) -> None:
        def decision(
            output,
            *,
            predecessor=None,
            evidence_output=None,
        ):
            outputs = output if isinstance(output, list) else [output]
            return (outputs, evidence_output or outputs[-1], predecessor)

        expected = {
            "android-platform-extension": {
                "lifecycle-task-and-state-contracts": decision("decision-record"),
                "components-permissions-and-background-contracts": decision("boundary-decision"),
                "storage-and-keystore-contracts": decision("decision-record"),
                "compatibility-packaging-and-performance-contracts": decision("decision-record"),
                "jetpack-compose-contracts": decision("selected-approach"),
                "accessibility-representation-input-and-scaling": decision("decision-record"),
                "special-form-factor-boundaries": decision("boundary-decision"),
            },
            "ios-ipados-platform-extension": {
                "lifecycle-scenes-and-background-contracts": decision("decision-record"),
                "entry-capabilities-and-entitlements-contracts": decision("boundary-decision"),
                "data-keychain-and-extension-contracts": decision("decision-record"),
                "ui-form-factor-and-accessibility-contracts": decision("selected-approach"),
                "compatibility-signing-and-distribution-contracts": decision("decision-record"),
                "special-platform-boundaries": decision("boundary-decision"),
            },
            "linux-desktop-platform-extension": {
                "display-session-and-toolkit-contracts": decision("boundary-decision"),
                "dbus-portal-and-session-integration-contracts": decision("decision-record"),
                "desktop-entry-mime-and-keyring-contracts": decision("boundary-decision"),
                "packaging-installation-and-update-contracts": decision("selected-approach"),
                "desktop-environment-input-and-localization-contracts": decision("decision-record"),
                "accessibility-platform-deltas": decision("decision-record"),
                "server-and-system-boundaries": decision(["routing-decision", "boundary-decision"], evidence_output="boundary-decision"),
            },
            "macos-platform-extension": {
                "framework-lifecycle-window-and-document-contracts": decision("selected-approach"),
                "file-sandbox-and-entitlement-contracts": decision("boundary-decision"),
                "keychain-xpc-and-helper-contracts": decision("decision-record"),
                "signing-notarization-and-distribution-contracts": decision("decision-record"),
                "architecture-and-update-contracts": decision("boundary-decision"),
                "accessibility-platform-deltas": decision("decision-record"),
            },
            "windows-platform-extension": {
                "framework-lifecycle-and-activation-contracts": decision("selected-approach"),
                "identity-packaging-and-installation-contracts": decision("boundary-decision"),
                "os-integration-and-registration-contracts": decision("decision-record"),
                "security-ipc-and-loading-contracts": decision("boundary-decision"),
                "architecture-signing-and-distribution-contracts": decision("decision-record"),
                "dpi-and-accessibility-deltas": decision("decision-record"),
                "service-background-and-notification-contracts": decision(["routing-decision", "failure-decision"], evidence_output="failure-decision"),
            },
        }
        authority = self._authority()
        for owner, decisions in expected.items():
            registry_row = self._row(self.domain, "domain_skills", owner)
            contracts = {
                contract["path"]: contract
                for contract in VALIDATION.reference_contracts(
                    registry_row["reference_index"],
                    f"focused {owner} reference index",
                    owner=owner,
                )
            }
            declarations = authority["owners"][owner]["declarations"]
            source_root = ROOT / registry_row["path"]
            for stem, (
                decision_outputs,
                evidence_output,
                predecessor,
            ) in decisions.items():
                decision_path = f"references/{stem}.md"
                evidence_path = (
                    f"references/{stem}-implementation-and-review-evidence.md"
                )
                with self.subTest(owner=owner, stem=stem):
                    self.assertTrue((source_root / evidence_path).is_file())
                    self.assertEqual(
                        ["analysis-agent"], contracts[decision_path]["required_by"]
                    )
                    self.assertEqual(
                        decision_outputs, contracts[decision_path]["required_output"]
                    )
                    self.assertEqual(
                        ["task-agent", "review-agent"],
                        contracts[evidence_path]["required_by"],
                    )
                    self.assertEqual(stem, declarations[decision_path]["decision_problem"])
                    evidence_rule = declarations[evidence_path]
                    self.assertEqual([], evidence_rule["conflicts_with"])
                    self.assertEqual([], evidence_rule["must_co_trigger_with"])
                    expected_sequence = [
                        {
                            "reference": f"{owner}/{decision_path}",
                            "required_output": evidence_output,
                            "carried_by": authority["carrier_fields"],
                        }
                    ]
                    if predecessor is not None:
                        predecessor_stem, predecessor_output = predecessor
                        expected_sequence.append(
                            {
                                "reference": (
                                    f"{owner}/references/{predecessor_stem}.md"
                                ),
                                "required_output": predecessor_output,
                                "carried_by": authority["carrier_fields"],
                            }
                        )
                    self.assertEqual(expected_sequence, evidence_rule["sequenced_after"])

    def test_cross_role_carrier_rejects_reverse_or_stale_delivery(self) -> None:
        owner = "ios-ipados-platform-extension"
        decision_path = "references/lifecycle-scenes-and-background-contracts.md"
        evidence_path = (
            "references/lifecycle-scenes-and-background-contracts-"
            "implementation-and-review-evidence.md"
        )

        def row(document):
            return self._row(document, "domain_skills", owner)

        def sequence(document):
            return row(document)["context_admissibility"]["references"][
                evidence_path
            ]["sequenced_after"][0]

        cases = []

        wrong_owner = copy.deepcopy(self.domain)
        carried = sequence(wrong_owner)["carried_by"]["task-agent"]
        carried["main-control-agent"] = carried.pop("engineering-brief")
        cases.append(("engineering-brief selection owner", wrong_owner))

        wrong_profile = copy.deepcopy(self.domain)
        carried = sequence(wrong_profile)["carried_by"]
        carried["analysis-agent"] = carried.pop("task-agent")
        cases.append(("analyzed Task and Review surfaces", wrong_profile))

        missing_brief = copy.deepcopy(self.domain)
        sequence(missing_brief)["carried_by"]["task-agent"][
            "engineering-brief"
        ].remove("engineering-brief.Key Decisions")
        cases.append(("stale, incomplete", missing_brief))

        stale_receipt = copy.deepcopy(self.domain)
        sequence(stale_receipt)["carried_by"]["task-agent"][
            "engineering-brief"
        ][0] = "selector-receipt.invented"
        cases.append(("stale, incomplete", stale_receipt))

        reverse_review_to_task = copy.deepcopy(self.domain)
        decision_contract = next(
            contract
            for contract in row(reverse_review_to_task)["reference_index"]
            if contract["path"] == decision_path
        )
        decision_contract["required_by"] = ["review-agent"]
        cases.append(("forward role flow", reverse_review_to_task))

        task_to_analysis = copy.deepcopy(self.domain)
        evidence_contract = next(
            contract
            for contract in row(task_to_analysis)["reference_index"]
            if contract["path"] == evidence_path
        )
        evidence_contract["required_by"] = ["analysis-agent"]
        cases.append(("forward role flow", task_to_analysis))

        for message, document in cases:
            with self.subTest(message=message):
                with self.assertRaisesRegex(VALIDATION.ValidationProblem, message):
                    VALIDATION.reference_context_admissibility_authority(
                        self.professional,
                        self.foundation,
                        document,
                        context="invalid cross-role carrier",
                    )

    def test_platform_family_pairs_remain_simultaneously_reachable(self) -> None:
        authority = self._authority()
        envelopes = {
            "ios-lifecycle-entry-data": [
                (
                    "ios-ipados-platform-extension",
                    "references/lifecycle-scenes-and-background-contracts.md",
                ),
                (
                    "ios-ipados-platform-extension",
                    "references/entry-capabilities-and-entitlements-contracts.md",
                ),
                (
                    "ios-ipados-platform-extension",
                    "references/data-keychain-and-extension-contracts.md",
                ),
            ],
            "macos-file-helper-signing": [
                (
                    "macos-platform-extension",
                    "references/file-sandbox-and-entitlement-contracts.md",
                ),
                (
                    "macos-platform-extension",
                    "references/keychain-xpc-and-helper-contracts.md",
                ),
                (
                    "macos-platform-extension",
                    "references/signing-notarization-and-distribution-contracts.md",
                ),
            ],
            "shared-client-lifecycle": [
                (
                    "android-platform-extension",
                    "references/lifecycle-task-and-state-contracts.md",
                ),
                (
                    "ios-ipados-platform-extension",
                    "references/lifecycle-scenes-and-background-contracts.md",
                ),
                (
                    "macos-platform-extension",
                    "references/framework-lifecycle-window-and-document-contracts.md",
                ),
            ],
        }
        for name, references in envelopes.items():
            with self.subTest(name=name):
                decision = VALIDATION.reference_context_admissibility_decisions(
                    authority,
                    references=references,
                    path="analyzed",
                )
                self.assertTrue(decision["reachable"])
                self.assertEqual([], decision["conflicts"])
                self.assertEqual(len(references), len(decision["declarations"]))
                for owner, path in references:
                    rule = authority["owners"][owner]["declarations"][path]
                    self.assertEqual([], rule["must_co_trigger_with"])

    def test_c1_framework_and_language_references_stage_independently(self) -> None:
        authority = self._authority()
        framework_paths = [
            f"references/{stem}-framework-contracts.md"
            for stem in (
                "flutter",
                "react-native",
                "electron",
                "tauri",
                "qt",
                "dotnet-maui",
                "kotlin-multiplatform",
            )
        ]
        selected = [
            ("installed-client-change-builder", path)
            for path in framework_paths
        ]
        language_paths = {
            "csharp-dotnet-professional-usage": (
                "references/async-resource-and-iterator-contracts.md",
                "references/runtime-deployment-and-interop-contracts.md",
            ),
            "kotlin-professional-usage": (
                "references/coroutine-flow-state-contracts.md",
                "references/type-interop-and-dsl-contracts.md",
            ),
            "swift-professional-usage": (
                "references/value-memory-and-type-contracts.md",
                "references/concurrency-interop-and-ui-contracts.md",
            ),
        }
        selected.extend(
            (owner, path)
            for owner, paths in language_paths.items()
            for path in paths
        )
        plan = VALIDATION.reference_context_staged_plan(
            authority,
            references=selected,
            path="direct",
            profile="task-agent",
            selection_owner="main-control-agent",
            available_carrier_fields=[],
            receipt_replayed=True,
            brief_current=False,
            review_fresh=False,
        )
        self.assertTrue(plan["reachable"])
        self.assertEqual(set(selected), {tuple(item) for item in plan["selected_union"]})
        self.assertEqual(set(selected), {tuple(item) for item in plan["loaded_union"]})
        self.assertEqual(len(selected), len(plan["stages"]))
        self.assertTrue(all(len(stage["loaded_references"]) == 1 for stage in plan["stages"]))
        self.assertEqual(len(selected), len(plan["required_output_receipts"]))

        missing = copy.deepcopy(self.professional)
        installed = self._row(missing, "professional_skills", "installed-client-change-builder")
        installed["context_admissibility"]["references"].pop(framework_paths[0])
        indexed = {row["path"] for row in installed["reference_index"]}
        declared = set(installed["context_admissibility"]["references"])
        self.assertEqual({framework_paths[0]}, indexed - declared)
        self.assertNotEqual(indexed, declared)

        accidental = copy.deepcopy(self.professional)
        installed = self._row(accidental, "professional_skills", "installed-client-change-builder")
        installed["context_admissibility"]["references"][framework_paths[0]]["must_co_trigger_with"] = [
            f"installed-client-change-builder/{framework_paths[1]}"
        ]
        with self.assertRaises(VALIDATION.ValidationProblem):
            self._authority(professional=accidental)

    def _platform_trigger_pairs(self, authority):
        pairs = []
        platform_owners = (
            "android-platform-extension",
            "ios-ipados-platform-extension",
            "linux-desktop-platform-extension",
            "macos-platform-extension",
            "windows-platform-extension",
        )
        for owner in platform_owners:
            declarations = authority["owners"][owner]["declarations"]
            for path, rule in sorted(declarations.items()):
                for seq in rule.get("sequenced_after", []):
                    pred_owner, _, pred_suffix = seq["reference"].partition("/references/")
                    pairs.append(
                        (
                            owner,
                            (pred_owner, f"references/{pred_suffix}"),
                            (owner, path),
                            seq["required_output"],
                        )
                    )
        return pairs

    @staticmethod
    def _valid_prior(
        decision_ref,
        required_output,
        *,
        source_kind="explicit-requirement",
        source="docs/platform-decisions/req-1.md",
        output="Verified platform boundary and lifecycle contract.",
        coverage_scope="client-surface:target-module",
        task_id="task-p14-1",
        current=True,
        review_fresh=True,
        is_change_under_review=False,
        extra=None,
    ):
        record = {
            "source_kind": source_kind,
            "source": source,
            "reference": decision_ref,
            "required_output": required_output,
            "output": output,
            "coverage_scope": coverage_scope,
            "task_id": task_id,
            "current": current,
            "review_fresh": review_fresh,
            "is_change_under_review": is_change_under_review,
        }
        if extra:
            record.update(extra)
        return record

    def test_p1_4_all_5_platforms_33_trigger_pairs_direct_stub_blocks_and_full_proof_passes(
        self,
    ) -> None:
        authority = self._authority()
        pairs = self._platform_trigger_pairs(authority)
        self.assertEqual(33, len(pairs))
        self.assertEqual(5, len({owner for owner, *_ in pairs}))

        for owner, decision_ref, evidence_ref, required_output in pairs:
            for profile in ("task-agent", "review-agent"):
                # Direct stub with ONLY source_kind + is_change_under_review + review_fresh=True MUST block (33 x 2 = 66).
                with self.subTest(case="minimal-stub", owner=owner, evidence=evidence_ref[1], profile=profile):
                    blocked = VALIDATION.reference_context_staged_plan(
                        authority,
                        references=[evidence_ref],
                        path="direct",
                        profile=profile,
                        selection_owner="main-control-agent",
                        available_carrier_fields=[],
                        receipt_replayed=False,
                        brief_current=False,
                        review_fresh=True,
                        prior_results=[
                            {
                                "source_kind": "explicit-requirement",
                                "is_change_under_review": False,
                            }
                        ],
                    )
                    self.assertFalse(blocked["reachable"])
                    self.assertEqual("context-prior-decision-missing", blocked["failure_id"])
                    self.assertEqual([list(evidence_ref)], blocked["blocked_references"])
                    self.assertEqual([], blocked["unblocked_references"])

                with self.subTest(case="legacy-budget-stub", owner=owner, evidence=evidence_ref[1], profile=profile):
                    blocked_legacy = VALIDATION.reference_context_staged_plan(
                        authority,
                        references=[evidence_ref],
                        path="direct",
                        profile=profile,
                        selection_owner="main-control-agent",
                        available_carrier_fields=[],
                        receipt_replayed=True,
                        brief_current=False,
                        review_fresh=True,
                        prior_results=[
                            {
                                "source_kind": "explicit-requirement",
                                "is_change_under_review": False,
                                "current": True,
                                "review_fresh": True,
                            }
                        ],
                    )
                    self.assertFalse(blocked_legacy["reachable"])
                    self.assertEqual("context-prior-decision-missing", blocked_legacy["failure_id"])

                # Valid full prerequisite (all 6 fields) passes for all 33 x 2 pairs.
                with self.subTest(case="valid-direct", owner=owner, evidence=evidence_ref[1], profile=profile):
                    ok = VALIDATION.reference_context_staged_plan(
                        authority,
                        references=[evidence_ref],
                        path="direct",
                        profile=profile,
                        selection_owner="main-control-agent",
                        available_carrier_fields=[],
                        receipt_replayed=False,
                        brief_current=False,
                        review_fresh=True,
                        task_id="task-p14-1",
                        target_scope="client-surface:target-module",
                        prior_results=[
                            self._valid_prior(decision_ref, required_output)
                        ],
                    )
                    self.assertTrue(ok["reachable"], ok.get("failure_id"))
                    self.assertEqual([list(decision_ref)], ok["carried_predecessors"])
                    self.assertEqual([], ok["blocked_references"])
                    self.assertEqual([list(evidence_ref)], ok["unblocked_references"])

    def test_p1_4_distinguish_direct_existing_brief_actual_delegation_and_forbid_decision_page_read(
        self,
    ) -> None:
        authority = self._authority()
        decision_ref = (
            "android-platform-extension",
            "references/lifecycle-task-and-state-contracts.md",
        )
        evidence_ref = (
            "android-platform-extension",
            "references/lifecycle-task-and-state-contracts-implementation-and-review-evidence.md",
        )
        # Task and Review cannot read analysis-agent-only decision pages directly.
        for profile, path, owner in (
            ("task-agent", "direct", "main-control-agent"),
            ("review-agent", "direct", "main-control-agent"),
            ("task-agent", "analyzed", "engineering-brief"),
            ("review-agent", "analyzed", "engineering-brief"),
        ):
            with self.subTest(unauthorized_read=(profile, path)):
                denied = VALIDATION.reference_context_staged_plan(
                    authority,
                    references=[decision_ref],
                    path=path,
                    profile=profile,
                    selection_owner=owner,
                    available_carrier_fields=(
                        authority["carrier_fields"][profile]["engineering-brief"]
                        if owner == "engineering-brief"
                        else []
                    ),
                    receipt_replayed=True,
                    brief_current=owner == "engineering-brief",
                    review_fresh=True,
                    task_id="task-p14-1",
                    brief_task_id="task-p14-1" if owner == "engineering-brief" else None,
                )
                self.assertFalse(denied["reachable"])
                self.assertEqual("context-reference-role-unauthorized", denied["failure_id"])

        # Direct rejects smuggling unverified accepted-brief or decision-page reads as source.
        for bad_prior in (
            self._valid_prior(decision_ref, "decision-record", source_kind="accepted-brief"),
            self._valid_prior(
                decision_ref,
                "decision-record",
                source="android-platform-extension/references/lifecycle-task-and-state-contracts.md",
            ),
            self._valid_prior(
                decision_ref,
                "decision-record",
                source="references/layer3/android-platform-extension/references/lifecycle-task-and-state-contracts.md",
            ),
            self._valid_prior(
                decision_ref,
                "decision-record",
                source="references/lifecycle-task-and-state-contracts.md",
            ),
            self._valid_prior(
                decision_ref,
                "decision-record",
                source="android-platform-extension:references/lifecycle-task-and-state-contracts.md",
            ),
            self._valid_prior(
                decision_ref,
                "decision-record",
                source="./references/lifecycle-task-and-state-contracts.md#section-1",
            ),
            self._valid_prior(
                decision_ref,
                "decision-record",
                source="android-platform-extension:./references/lifecycle-task-and-state-contracts.md#L10",
            ),
            self._valid_prior(
                decision_ref,
                "decision-record",
                source="file:///repo/android-platform-extension/references/lifecycle-task-and-state-contracts.md#L10",
            ),
            # Bare smuggling of another unique analysis-only decision page
            self._valid_prior(
                decision_ref,
                "decision-record",
                source="references/components-permissions-and-background-contracts.md",
            ),
            # Unverified delegation claim without actual analysis-agent delegation
            self._valid_prior(
                decision_ref,
                "decision-record",
                source_kind="delegated-analysis",
                extra={"delegated_by": "task-agent"},
            ),
            self._valid_prior(
                decision_ref,
                "decision-record",
                source_kind="delegated-analysis",
            ),
        ):
            with self.subTest(bad_prior=bad_prior["source_kind"], source=bad_prior["source"]):
                blocked = VALIDATION.reference_context_staged_plan(
                    authority,
                    references=[evidence_ref],
                    path="direct",
                    profile="task-agent",
                    selection_owner="main-control-agent",
                    available_carrier_fields=[],
                    receipt_replayed=False,
                    brief_current=False,
                    review_fresh=True,
                    task_id="task-p14-1",
                    prior_results=[bad_prior],
                )
                self.assertFalse(blocked["reachable"])

        # Direct preserves legal explicit-requirement, accepted-contract, and code-and-tests.
        for legal_kind in ("explicit-requirement", "accepted-contract", "code-and-tests"):
            for profile in ("task-agent", "review-agent"):
                with self.subTest(legal_kind=legal_kind, profile=profile):
                    ok = VALIDATION.reference_context_staged_plan(
                        authority,
                        references=[evidence_ref],
                        path="direct",
                        profile=profile,
                        selection_owner="main-control-agent",
                        available_carrier_fields=[],
                        receipt_replayed=False,
                        brief_current=False,
                        review_fresh=True,
                        task_id="task-p14-1",
                        target_scope="client-surface:target-module",
                        prior_results=[
                            self._valid_prior(
                                decision_ref,
                                "decision-record",
                                source_kind=legal_kind,
                            )
                        ],
                    )
                    self.assertTrue(ok["reachable"], ok.get("failure_id"))
                    self.assertEqual("direct", ok["prerequisite_mode"])

        # Actual delegation to analysis-agent is explicitly distinguished from direct and existing Brief.
        delegated_ok = VALIDATION.reference_context_staged_plan(
            authority,
            references=[evidence_ref],
            path="direct",
            profile="task-agent",
            selection_owner="main-control-agent",
            available_carrier_fields=[],
            receipt_replayed=False,
            brief_current=False,
            review_fresh=True,
            task_id="task-p14-1",
            target_scope="client-surface:target-module",
            prior_results=[
                self._valid_prior(
                    decision_ref,
                    "decision-record",
                    source_kind="delegated-analysis",
                    source="analysis-handoff:task-p14-1#decision-1",
                    extra={"delegated_by": "analysis-agent"},
                )
            ],
        )
        self.assertTrue(delegated_ok["reachable"], delegated_ok.get("failure_id"))
        self.assertEqual("delegated-analysis", delegated_ok["prerequisite_mode"])

        # Existing Brief path is distinguished as engineering-brief.
        brief_ok = VALIDATION.reference_context_staged_plan(
            authority,
            references=[evidence_ref],
            path="analyzed",
            profile="review-agent",
            selection_owner="engineering-brief",
            available_carrier_fields=authority["carrier_fields"]["review-agent"]["engineering-brief"],
            receipt_replayed=True,
            brief_current=True,
            review_fresh=True,
            task_id="task-p14-1",
            brief_task_id="task-p14-1",
        )
        self.assertTrue(brief_ok["reachable"], brief_ok.get("failure_id"))
        self.assertEqual("existing-brief", brief_ok["prerequisite_mode"])

    def test_p1_4_sharing_android_7_of_1_wrong_page_cross_task_stale_conflict_self_proof_and_independent_work(
        self,
    ) -> None:
        authority = self._authority()
        android_pairs = [
            (dec, ev, out)
            for owner, dec, ev, out in self._platform_trigger_pairs(authority)
            if owner == "android-platform-extension"
        ]
        self.assertEqual(7, len(android_pairs))

        # 1. Legal sharing: one accepted contract source supplies two triggered evidence pages
        #    and is shared legally across Task and fresh Review on the same task.
        shared_priors = [
            self._valid_prior(
                android_pairs[0][0],
                android_pairs[0][2],
                source_kind="accepted-contract",
                source="docs/contracts/android-client-contract.md",
            ),
            self._valid_prior(
                android_pairs[1][0],
                android_pairs[1][2],
                source_kind="accepted-contract",
                source="docs/contracts/android-client-contract.md",
            ),
        ]
        for profile in ("task-agent", "review-agent"):
            shared_plan = VALIDATION.reference_context_staged_plan(
                authority,
                references=[android_pairs[0][1], android_pairs[1][1]],
                path="direct",
                profile=profile,
                selection_owner="main-control-agent",
                available_carrier_fields=[],
                receipt_replayed=False,
                brief_current=False,
                review_fresh=True,
                task_id="task-p14-1",
                target_scope="client-surface:target-module",
                prior_results=shared_priors,
            )
            self.assertTrue(shared_plan["reachable"], shared_plan.get("failure_id"))

        # 2. Android 7-item trigger with only 1 item satisfied -> blocks ONLY the 6 unsatisfied dependent items.
        all_7_evidence = [ev for _dec, ev, _out in android_pairs]
        only_one = VALIDATION.reference_context_staged_plan(
            authority,
            references=all_7_evidence,
            path="direct",
            profile="task-agent",
            selection_owner="main-control-agent",
            available_carrier_fields=[],
            receipt_replayed=False,
            brief_current=False,
            review_fresh=True,
            task_id="task-p14-1",
            target_scope="client-surface:target-module",
            prior_results=[self._valid_prior(android_pairs[0][0], android_pairs[0][2])],
        )
        self.assertFalse(only_one["reachable"])
        self.assertEqual("context-prior-decision-missing", only_one["failure_id"])
        self.assertEqual([list(android_pairs[0][1])], only_one["unblocked_references"])
        self.assertEqual([list(ev) for ev in all_7_evidence[1:]], only_one["blocked_references"])

        # 3. Wrong page, wrong required_output, missing output, scope mismatch, cross-task, stale, self-proof.
        target_dec, target_ev, target_out = android_pairs[0]
        wrong_dec, _wrong_ev, _wrong_out = android_pairs[1]
        failure_cases = [
            ("wrong-page", [self._valid_prior(wrong_dec, target_out)], "task-p14-1", None, True, "context-prior-decision-missing"),
            ("wrong-output-kind", [self._valid_prior(target_dec, "boundary-decision")], "task-p14-1", None, True, "context-prior-decision-missing"),
            ("empty-output", [self._valid_prior(target_dec, target_out, output="")], "task-p14-1", None, True, "context-prior-decision-missing"),
            ("empty-source", [self._valid_prior(target_dec, target_out, source="")], "task-p14-1", None, True, "context-prior-decision-missing"),
            ("empty-scope", [self._valid_prior(target_dec, target_out, coverage_scope="")], "task-p14-1", None, True, "context-prior-decision-missing"),
            ("scope-mismatch", [self._valid_prior(target_dec, target_out, coverage_scope="other-module")], "task-p14-1", "client-surface:target-module", True, "context-prior-decision-missing"),
            ("cross-task", [self._valid_prior(target_dec, target_out, task_id="task-other")], "task-p14-1", None, True, "context-prior-decision-missing"),
            ("missing-task-id", [self._valid_prior(target_dec, target_out, task_id=None)], None, None, True, "context-prior-decision-missing"),
            ("stale-current-false", [self._valid_prior(target_dec, target_out, current=False)], "task-p14-1", None, True, "context-prior-decision-missing"),
            ("stale-current-omitted", [{k: v for k, v in self._valid_prior(target_dec, target_out).items() if k != "current"}], "task-p14-1", None, True, "context-prior-decision-missing"),
            ("stale-review-fresh-false", [self._valid_prior(target_dec, target_out, review_fresh=False)], "task-p14-1", None, False, "context-prior-decision-missing"),
            ("self-proof", [self._valid_prior(target_dec, target_out, source_kind="code-and-tests", is_change_under_review=True)], "task-p14-1", None, True, "context-prior-decision-missing"),
            (
                "conflicting-priors",
                [
                    self._valid_prior(target_dec, target_out, output="Use singleTask launchMode."),
                    self._valid_prior(target_dec, target_out, source="docs/contracts/other.md", output="Use standard launchMode."),
                ],
                "task-p14-1",
                "client-surface:target-module",
                True,
                "context-prior-decision-conflict",
            ),
        ]
        for label, priors, tid, tscope, rfresh, expected_failure in failure_cases:
            with self.subTest(failure_case=label):
                result = VALIDATION.reference_context_staged_plan(
                    authority,
                    references=[target_ev],
                    path="direct",
                    profile="review-agent",
                    selection_owner="main-control-agent",
                    available_carrier_fields=[],
                    receipt_replayed=False,
                    brief_current=False,
                    review_fresh=rfresh,
                    task_id=tid,
                    target_scope=tscope,
                    prior_results=priors,
                )
                self.assertFalse(result["reachable"], f"{label} unexpectedly passed")
                self.assertEqual(expected_failure, result["failure_id"], label)

        # 4. Block ONLY dependent judgments; do not over-block independent work.
        independent_ref = ("installed-client-change-builder", "references/flutter-framework-contracts.md")
        indep_only = VALIDATION.reference_context_staged_plan(
            authority,
            references=[independent_ref],
            path="direct",
            profile="task-agent",
            selection_owner="main-control-agent",
            available_carrier_fields=[],
            receipt_replayed=False,
            brief_current=False,
            review_fresh=False,
            prior_results=None,
        )
        self.assertTrue(indep_only["reachable"])
        self.assertEqual([], indep_only["blocked_references"])
        self.assertEqual([list(independent_ref)], indep_only["unblocked_references"])

        mixed = VALIDATION.reference_context_staged_plan(
            authority,
            references=[independent_ref, target_ev],
            path="direct",
            profile="task-agent",
            selection_owner="main-control-agent",
            available_carrier_fields=[],
            receipt_replayed=False,
            brief_current=False,
            review_fresh=True,
            task_id="task-p14-1",
            prior_results=None,
        )
        self.assertFalse(mixed["reachable"])
        self.assertEqual([list(target_ev)], mixed["blocked_references"])
        self.assertEqual([list(independent_ref)], mixed["unblocked_references"])
        self.assertEqual(1, len(mixed["unblocked_stages"]))
        self.assertEqual([list(independent_ref)], mixed["unblocked_stages"][0]["loaded_references"])

    def test_p1_4_budget_assumptions_are_not_empirical_proof(self) -> None:
        source = (ROOT / "scripts" / "eval-rendered-context-budget.py").read_text(encoding="utf-8")
        # Wildcard stub must be gone from eval-rendered-context-budget.py.
        self.assertNotIn(
            '"source_kind": "explicit-requirement",\n                                            "is_change_under_review": False,\n                                            "current": True,\n                                            "review_fresh": True,',
            source,
        )
        self.assertIn("budget assumptions", source.casefold())
        self.assertIn("empirical proof", source.casefold())

    def test_section3_all_5_platforms_33_pairs_10_categories_task_and_review_separately(
        self,
    ) -> None:
        """Verify all 5 platforms x 33 pairs x Task & Review across all 10 categories.

        Retained 7: valid, empty shell, stale/expired, wrong task, wrong scope,
        conflicting, forbidden self-proof.
        Added 3: explicit unresolved, missing target/scope, same decision
        differing only in punctuation (and shared decision_id).
        Also verifies selection vs read permission vs conclusion authority and
        that missing evidence neither grants decision-page read permission nor
        forces creating a new Brief.
        """
        authority = self._authority()
        pairs = self._platform_trigger_pairs(authority)
        self.assertEqual(33, len(pairs))
        self.assertEqual(
            {
                "android-platform-extension",
                "ios-ipados-platform-extension",
                "linux-desktop-platform-extension",
                "macos-platform-extension",
                "windows-platform-extension",
            },
            {owner for owner, *_ in pairs},
        )

        for owner, decision_ref, evidence_ref, required_output in pairs:
            scope = f"{owner}:target-module"
            for profile in ("task-agent", "review-agent"):
                def run_direct(
                    priors,
                    *,
                    task_id="task-s3-1",
                    target_scope=scope,
                    review_fresh=True,
                ):
                    return VALIDATION.reference_context_staged_plan(
                        authority,
                        references=[evidence_ref],
                        path="direct",
                        profile=profile,
                        selection_owner="main-control-agent",
                        available_carrier_fields=[],
                        receipt_replayed=False,
                        brief_current=False,
                        review_fresh=review_fresh,
                        task_id=task_id,
                        target_scope=target_scope,
                        prior_results=priors,
                    )

                with self.subTest(owner=owner, pair=evidence_ref[1], profile=profile):
                    # 1. Valid
                    valid = run_direct(
                        [
                            self._valid_prior(
                                decision_ref,
                                required_output,
                                coverage_scope=scope,
                                task_id="task-s3-1",
                            )
                        ]
                    )
                    self.assertTrue(valid["reachable"], valid.get("failure_id"))
                    self.assertEqual([list(decision_ref)], valid["carried_predecessors"])
                    bounds = valid["authority_boundaries"]
                    self.assertEqual("main-control-agent", bounds["selection"]["owner"])
                    self.assertFalse(bounds["read_permission"]["decision_page_read_allowed"])
                    self.assertEqual([list(evidence_ref)], bounds["conclusion_authority"]["settled_references"])
                    self.assertFalse(bounds["conclusion_authority"]["requires_new_brief"])

                    # 2. Empty shell (empty output / empty source)
                    empty_shell = run_direct(
                        [
                            self._valid_prior(
                                decision_ref,
                                required_output,
                                output="   ",
                                coverage_scope=scope,
                                task_id="task-s3-1",
                            )
                        ]
                    )
                    self.assertFalse(empty_shell["reachable"])
                    self.assertEqual("context-prior-decision-missing", empty_shell["failure_id"])

                    # 3. Stale / expired (current=False, plus review_fresh=False on review-agent)
                    stale = run_direct(
                        [
                            self._valid_prior(
                                decision_ref,
                                required_output,
                                current=False,
                                coverage_scope=scope,
                                task_id="task-s3-1",
                            )
                        ]
                    )
                    self.assertFalse(stale["reachable"])
                    self.assertEqual("context-prior-decision-missing", stale["failure_id"])
                    if profile == "review-agent":
                        stale_rev = run_direct(
                            [
                                self._valid_prior(
                                    decision_ref,
                                    required_output,
                                    review_fresh=False,
                                    coverage_scope=scope,
                                    task_id="task-s3-1",
                                )
                            ],
                            review_fresh=False,
                        )
                        self.assertFalse(stale_rev["reachable"])
                        self.assertEqual("context-prior-decision-missing", stale_rev["failure_id"])

                    # 4. Wrong task
                    wrong_task = run_direct(
                        [
                            self._valid_prior(
                                decision_ref,
                                required_output,
                                coverage_scope=scope,
                                task_id="task-other",
                            )
                        ]
                    )
                    self.assertFalse(wrong_task["reachable"])
                    self.assertEqual("context-prior-decision-missing", wrong_task["failure_id"])

                    # 5. Wrong scope
                    wrong_scope = run_direct(
                        [
                            self._valid_prior(
                                decision_ref,
                                required_output,
                                coverage_scope=f"{owner}:unrelated-module",
                                task_id="task-s3-1",
                            )
                        ]
                    )
                    self.assertFalse(wrong_scope["reachable"])
                    self.assertEqual("context-prior-decision-missing", wrong_scope["failure_id"])

                    # 6. Conflicting (substantive disagreement + explicit conflicting status)
                    conflicting = run_direct(
                        [
                            self._valid_prior(
                                decision_ref,
                                required_output,
                                source="docs/req-a.md",
                                output="Use isolated mode A for platform boundary.",
                                coverage_scope=scope,
                                task_id="task-s3-1",
                            ),
                            self._valid_prior(
                                decision_ref,
                                required_output,
                                source="docs/req-b.md",
                                output="Use shared mode B for platform boundary.",
                                coverage_scope=scope,
                                task_id="task-s3-1",
                            ),
                        ]
                    )
                    self.assertFalse(conflicting["reachable"])
                    self.assertEqual("context-prior-decision-conflict", conflicting["failure_id"])

                    # 7. Forbidden self-proof (change under review cannot self-certify)
                    self_proof = run_direct(
                        [
                            self._valid_prior(
                                decision_ref,
                                required_output,
                                source_kind="code-and-tests",
                                is_change_under_review=True,
                                coverage_scope=scope,
                                task_id="task-s3-1",
                            )
                        ]
                    )
                    self.assertFalse(self_proof["reachable"])
                    self.assertEqual("context-prior-decision-missing", self_proof["failure_id"])

                    # 8. Explicit unresolved (non-empty text does NOT prove settled)
                    for unresolved_prior in (
                        self._valid_prior(
                            decision_ref,
                            required_output,
                            output="Platform boundary is still unresolved pending architecture sign-off.",
                            coverage_scope=scope,
                            task_id="task-s3-1",
                            extra={"status": "unresolved"},
                        ),
                        self._valid_prior(
                            decision_ref,
                            required_output,
                            output="待定",
                            coverage_scope=scope,
                            task_id="task-s3-1",
                        ),
                        self._valid_prior(
                            decision_ref,
                            required_output,
                            output={"status": "unresolved", "decision": None},
                            coverage_scope=scope,
                            task_id="task-s3-1",
                            extra={"settled": False},
                        ),
                    ):
                        unres = run_direct([unresolved_prior])
                        self.assertFalse(unres["reachable"])
                        self.assertEqual("context-prior-decision-missing", unres["failure_id"])
                        self.assertIn(
                            "explicit-unresolved",
                            unres["blocked_details"][0].get("details", []),
                        )
                        # Missing/unresolved evidence must NOT grant decision-page read permission
                        # or force creating a new Brief.
                        ubounds = unres["authority_boundaries"]
                        self.assertFalse(ubounds["read_permission"]["decision_page_read_allowed"])
                        self.assertTrue(ubounds["conclusion_authority"]["decision_page_escalation_forbidden"])
                        self.assertFalse(ubounds["conclusion_authority"]["requires_new_brief"])

                    # 9. Missing target/scope (omitted caller target_scope OR missing item scope/target)
                    missing_caller_scope = run_direct(
                        [
                            self._valid_prior(
                                decision_ref,
                                required_output,
                                coverage_scope=scope,
                                task_id="task-s3-1",
                            )
                        ],
                        target_scope=None,
                    )
                    self.assertFalse(missing_caller_scope["reachable"])
                    self.assertEqual("context-prior-decision-missing", missing_caller_scope["failure_id"])
                    self.assertIn(
                        "missing-target-scope",
                        missing_caller_scope["blocked_details"][0].get("details", []),
                    )
                    missing_item_scope = run_direct(
                        [
                            {
                                k: v
                                for k, v in self._valid_prior(
                                    decision_ref,
                                    required_output,
                                    coverage_scope=scope,
                                    task_id="task-s3-1",
                                ).items()
                                if k != "coverage_scope"
                            }
                        ]
                    )
                    self.assertFalse(missing_item_scope["reachable"])
                    self.assertEqual("context-prior-decision-missing", missing_item_scope["failure_id"])

                    # 10. Same decision differing only in punctuation (EN & ZH) and shared decision_id
                    punct_en = run_direct(
                        [
                            self._valid_prior(
                                decision_ref,
                                required_output,
                                source="docs/req-a.md",
                                output="Enforce platform boundary contract; keep existing lifecycle.",
                                coverage_scope=scope,
                                task_id="task-s3-1",
                            ),
                            self._valid_prior(
                                decision_ref,
                                required_output,
                                source="docs/req-b.md",
                                output="Enforce platform boundary contract, keep existing lifecycle!",
                                coverage_scope=scope,
                                task_id="task-s3-1",
                            ),
                        ]
                    )
                    self.assertTrue(punct_en["reachable"], punct_en.get("failure_id"))

                    punct_zh = run_direct(
                        [
                            self._valid_prior(
                                decision_ref,
                                required_output,
                                source="docs/req-zh-a.md",
                                output="保持既有平台生命周期边界。",
                                coverage_scope=scope,
                                task_id="task-s3-1",
                            ),
                            self._valid_prior(
                                decision_ref,
                                required_output,
                                source="docs/req-zh-b.md",
                                output="保持既有平台生命周期边界",
                                coverage_scope=scope,
                                task_id="task-s3-1",
                            ),
                        ]
                    )
                    self.assertTrue(punct_zh["reachable"], punct_zh.get("failure_id"))

                    same_id_diff_text = run_direct(
                        [
                            self._valid_prior(
                                decision_ref,
                                required_output,
                                source="docs/prd.md",
                                output="Selected contract mode alpha.",
                                coverage_scope=scope,
                                task_id="task-s3-1",
                                extra={"decision_id": f"{owner}:mode-alpha"},
                            ),
                            self._valid_prior(
                                decision_ref,
                                required_output,
                                source="docs/adr.md",
                                output="ADR confirms platform uses alpha contract mode",
                                coverage_scope=scope,
                                task_id="task-s3-1",
                                extra={"decision_id": f"{owner}:mode-alpha"},
                            ),
                        ]
                    )
                    self.assertTrue(same_id_diff_text["reachable"], same_id_diff_text.get("failure_id"))

                    # 11. P1-4 hardening: [None], {"decision": []}, signed/decimal numeric normalization,
                    #     and opposite booleans sharing the same decision_id MUST fail on Task & Review.
                    for empty_label, empty_val in (
                        ("null-list", [None]),
                        ("empty-decision-list", {"decision": []}),
                    ):
                        bad_empty = run_direct(
                            [
                                self._valid_prior(
                                    decision_ref,
                                    required_output,
                                    output=empty_val,
                                    coverage_scope=scope,
                                    task_id="task-s3-1",
                                )
                            ]
                        )
                        self.assertFalse(bad_empty["reachable"], empty_label)
                        self.assertEqual("context-prior-decision-missing", bad_empty["failure_id"])

                    for num_label, left_out, right_out in (
                        ("signed-minus2-vs-2", "offset -2", "offset 2"),
                        ("decimal-1.5s-vs-1-5s", "timeout 1.5s", "timeout 1 5s"),
                        ("percent-50pct-vs-50", "ratio 50%", "ratio 50"),
                    ):
                        num_conflict = run_direct(
                            [
                                self._valid_prior(
                                    decision_ref,
                                    required_output,
                                    source="docs/num-a.md",
                                    output=left_out,
                                    coverage_scope=scope,
                                    task_id="task-s3-1",
                                ),
                                self._valid_prior(
                                    decision_ref,
                                    required_output,
                                    source="docs/num-b.md",
                                    output=right_out,
                                    coverage_scope=scope,
                                    task_id="task-s3-1",
                                ),
                            ]
                        )
                        self.assertFalse(num_conflict["reachable"], num_label)
                        self.assertEqual("context-prior-decision-conflict", num_conflict["failure_id"])

                    for same_id_label, left_dict, right_dict in (
                        ("opposite-bool", {"allow_background": True}, {"allow_background": False}),
                        ("comma-decimal-1,5-vs-15", {"ratio": "1,5"}, {"ratio": "15"}),
                        ("unit-num-1.5s-vs-15s", {"timeout": "1.5s"}, {"timeout": "15s"}),
                        ("pct-50pct-vs-50", {"ratio": "50%"}, {"ratio": "50"}),
                    ):
                        same_id_conflict = run_direct(
                            [
                                self._valid_prior(
                                    decision_ref,
                                    required_output,
                                    source="docs/scalar-a.md",
                                    output=left_dict,
                                    coverage_scope=scope,
                                    task_id="task-s3-1",
                                    extra={"decision_id": f"{owner}:bg-policy"},
                                ),
                                self._valid_prior(
                                    decision_ref,
                                    required_output,
                                    source="docs/scalar-b.md",
                                    output=right_dict,
                                    coverage_scope=scope,
                                    task_id="task-s3-1",
                                    extra={"decision_id": f"{owner}:bg-policy"},
                                ),
                            ]
                        )
                        self.assertFalse(same_id_conflict["reachable"], same_id_label)
                        self.assertEqual("context-prior-decision-conflict", same_id_conflict["failure_id"])

                    # Direct read of decision page remains strictly forbidden for Task & Review.
                    denied_decision = VALIDATION.reference_context_staged_plan(
                        authority,
                        references=[decision_ref],
                        path="direct",
                        profile=profile,
                        selection_owner="main-control-agent",
                        available_carrier_fields=[],
                        receipt_replayed=False,
                        brief_current=False,
                        review_fresh=True,
                        task_id="task-s3-1",
                        target_scope=scope,
                    )
                    self.assertFalse(denied_decision["reachable"])
                    self.assertEqual("context-reference-role-unauthorized", denied_decision["failure_id"])
                    self.assertEqual(
                        [list(decision_ref)],
                        denied_decision["authority_boundaries"]["read_permission"]["denied_references"],
                    )

                    # Analyzed existing-brief path also rejects explicit unresolved prior_results.
                    analyzed_unres = VALIDATION.reference_context_staged_plan(
                        authority,
                        references=[evidence_ref],
                        path="analyzed",
                        profile=profile,
                        selection_owner="engineering-brief",
                        available_carrier_fields=authority["carrier_fields"][profile]["engineering-brief"],
                        receipt_replayed=True,
                        brief_current=True,
                        review_fresh=True,
                        task_id="task-s3-1",
                        brief_task_id="task-s3-1",
                        prior_results=[
                            self._valid_prior(
                                decision_ref,
                                required_output,
                                source_kind="accepted-brief",
                                output="Open question pending sign-off",
                                coverage_scope=scope,
                                task_id="task-s3-1",
                                extra={"status": "unresolved"},
                            )
                        ],
                    )
                    self.assertFalse(analyzed_unres["reachable"])
                    self.assertEqual("context-reference-carrier-stale", analyzed_unres["failure_id"])

        # P2 #9: partial-TBD dicts and ZH unresolved phrasings (暂未敲定/尚未确定/待确认)
        # MUST be rejected on direct and analyzed paths, while fully settled dicts pass.
        owner0, dec0, ev0, req0 = pairs[0]
        scope0 = f"{owner0}:target-module"
        for label, bad_out in (
            ("partial-tbd-dict", {"decision": "singleTop", "notes": "TBD"}),
            ("nested-pending-dict", {"decision": "singleTop", "meta": {"open": "pending approval"}}),
            ("zh-zanwei-qiaoding", "暂未敲定方案"),
            ("zh-shangwei-queding", "尚未确定"),
            ("zh-dai-queren", "待确认"),
        ):
            with self.subTest(p2_9_unresolved=label):
                blocked = VALIDATION.reference_context_staged_plan(
                    authority,
                    references=[ev0],
                    path="direct",
                    profile="task-agent",
                    selection_owner="main-control-agent",
                    available_carrier_fields=[],
                    receipt_replayed=False,
                    brief_current=False,
                    review_fresh=True,
                    task_id="task-p2-9",
                    target_scope=scope0,
                    prior_results=[
                        self._valid_prior(
                            dec0,
                            req0,
                            output=bad_out,
                            coverage_scope=scope0,
                            task_id="task-p2-9",
                        )
                    ],
                )
                self.assertFalse(blocked["reachable"], label)
                self.assertEqual("context-prior-decision-missing", blocked["failure_id"])
        settled_dict = VALIDATION.reference_context_staged_plan(
            authority,
            references=[ev0],
            path="direct",
            profile="task-agent",
            selection_owner="main-control-agent",
            available_carrier_fields=[],
            receipt_replayed=False,
            brief_current=False,
            review_fresh=True,
            task_id="task-p2-9",
            target_scope=scope0,
            prior_results=[
                self._valid_prior(
                    dec0,
                    req0,
                    output={"decision": "singleTop", "notes": "Verified against activity manifest."},
                    coverage_scope=scope0,
                    task_id="task-p2-9",
                )
            ],
        )
        self.assertTrue(settled_dict["reachable"], settled_dict.get("failure_id"))

    def test_wave1_prerequisite_polarity_scalars_empty_decision_symbols_and_status_hardening(
        self,
    ) -> None:
        """Verify Wave 1 prerequisite hardening across all 5 platforms x 33 pairs x Task & Review."""
        authority = self._authority()
        pairs = self._platform_trigger_pairs(authority)
        self.assertEqual(33, len(pairs))

        # 1. All 5 platforms x 33 pairs x Task & Review: same decision_id polarity/scalar conflicts,
        #    empty explicit decision + waiting note, rejected/negative/proof-limit statuses.
        for owner, decision_ref, evidence_ref, required_output in pairs:
            scope = f"{owner}:target-module"
            for profile in ("task-agent", "review-agent"):
                def run_direct(priors):
                    return VALIDATION.reference_context_staged_plan(
                        authority,
                        references=[evidence_ref],
                        path="direct",
                        profile=profile,
                        selection_owner="main-control-agent",
                        available_carrier_fields=[],
                        receipt_replayed=False,
                        brief_current=False,
                        review_fresh=True,
                        task_id="task-w1-prereq",
                        target_scope=scope,
                        prior_results=priors,
                    )

                with self.subTest(owner=owner, pair=evidence_ref[1], profile=profile):
                    for conflict_label, left_out, right_out in (
                        ("dict-allow-vs-deny", {"mode": "allow"}, {"mode": "deny"}),
                        ("kv-allow-vs-deny", "mode=allow", "mode=deny"),
                        ("kv-retries-0-vs-3", "retries=0", "retries=3"),
                        ("word-offset-neg2-vs-2", "offset -2", "offset 2"),
                        ("dict-yes-vs-no", {"enabled": "yes"}, {"enabled": "no"}),
                        ("cmp-neq-vs-eq", "x != 0", "x = 0"),
                    ):
                        conflict = run_direct([
                            self._valid_prior(
                                decision_ref,
                                required_output,
                                source="docs/c-a.md",
                                output=left_out,
                                coverage_scope=scope,
                                task_id="task-w1-prereq",
                                extra={"decision_id": f"{owner}:shared-id"},
                            ),
                            self._valid_prior(
                                decision_ref,
                                required_output,
                                source="docs/c-b.md",
                                output=right_out,
                                coverage_scope=scope,
                                task_id="task-w1-prereq",
                                extra={"decision_id": f"{owner}:shared-id"},
                            ),
                        ])
                        self.assertFalse(conflict["reachable"], conflict_label)
                        self.assertEqual("context-prior-decision-conflict", conflict["failure_id"], conflict_label)

                    for bad_label, bad_out, extra in (
                        ("empty-decision-waiting-note", {"decision": "", "note": "waiting for platform team sign-off"}, {}),
                        ("null-decision-next-sprint", {"decision": None, "note": "team will confirm next sprint"}, {}),
                        ("rejected-status", "Use isolated mode", {"status": "rejected"}),
                        ("denied-status", "Use isolated mode", {"status": "denied"}),
                        ("stale-flag", "Use isolated mode", {"stale": True}),
                        ("self-attested", "Use isolated mode", {"self_attested": True}),
                        ("negative-flag", "No cleanup confirmed", {"negative": True}),
                        ("proof-limit-flag", "Proof limit: staging unverified", {"proof_limit": True}),
                        ("waiting-text", "waiting for security sign-off", {}),
                        ("zh-deferred", "延后到下个版本确认", {}),
                    ):
                        blocked = run_direct([
                            self._valid_prior(
                                decision_ref,
                                required_output,
                                output=bad_out,
                                coverage_scope=scope,
                                task_id="task-w1-prereq",
                                extra=extra,
                            )
                        ])
                        self.assertFalse(blocked["reachable"], bad_label)
                        self.assertEqual("context-prior-decision-missing", blocked["failure_id"], bad_label)

        # 2. Positive controls: False, 0, 0%, '/', 'x != 0', valid 'mode=deny', and shared-id paraphrases.
        owner0, dec0, ev0, req0 = pairs[0]
        scope0 = f"{owner0}:target-module"
        for ok_label, ok_out in (
            ("bool-false", False),
            ("zero", 0),
            ("zero-pct", "0%"),
            ("root-slash", "/"),
            ("neq-expr", "x != 0"),
            ("policy-deny-dict", {"mode": "deny"}),
            ("policy-deny-kv", "mode=deny"),
        ):
            with self.subTest(valid_scalar=ok_label):
                ok = VALIDATION.reference_context_staged_plan(
                    authority,
                    references=[ev0],
                    path="direct",
                    profile="task-agent",
                    selection_owner="main-control-agent",
                    available_carrier_fields=[],
                    receipt_replayed=False,
                    brief_current=False,
                    review_fresh=True,
                    task_id="task-w1-ok",
                    target_scope=scope0,
                    prior_results=[
                        self._valid_prior(
                            dec0,
                            req0,
                            output=ok_out,
                            coverage_scope=scope0,
                            task_id="task-w1-ok",
                        )
                    ],
                )
                self.assertTrue(ok["reachable"], f"{ok_label}: {ok.get('failure_id')}")

        # 3. Direct reusable helper checks for Wave 2 trajectory evaluation.
        self.assertTrue(
            VALIDATION.prerequisite_values_conflict(
                {"mode": "allow"}, {"mode": "deny"}, left_decision_id="d1", right_decision_id="d1"
            )
        )
        self.assertFalse(
            VALIDATION.prerequisite_values_conflict(
                "Selected contract mode alpha.",
                "ADR confirms platform uses alpha contract mode",
                left_decision_id="d1",
                right_decision_id="d1",
            )
        )
        self.assertEqual(
            "self-attested",
            VALIDATION.prerequisite_record_rejection_reason({"decision": "ok", "self_attested": True}),
        )
        self.assertEqual(
            "wrong-scope",
            VALIDATION.prerequisite_record_rejection_reason(
                {"decision": "Use singleTop", "scope": "mod-a"}, required_scope="mod-b"
            ),
        )
        self.assertIsNone(
            VALIDATION.prerequisite_record_rejection_reason(
                {"decision": "Use singleTop", "scope": "mod-a"}, required_scope="mod-a"
            )
        )

    def test_round2_prerequisite_domain_policy_negated_polarity_and_record_hardening(
        self,
    ) -> None:
        # P1-2: Valid domain/policy decisions must NOT be flagged unresolved.
        for valid_decision in (
            "If token is expired, return HTTP 401",
            "If lock is not available, return 409 Conflict",
            "Use zero-downtime migration with no cleanup window required",
            "等待超时设置为 30s",
            "对已过期的会话返回 401",
            "未确认订单 15 分钟后自动取消",
            "If session was revoked, return 401",
            "If user is blocked, return 403",
        ):
            with self.subTest(p1_2_valid=valid_decision):
                self.assertFalse(VALIDATION.prerequisite_text_is_unresolved(valid_decision))
                self.assertTrue(VALIDATION.prerequisite_value_is_substantive(valid_decision))

        # P1-2: Genuine unresolved/waiting/proof-limit/revoked-approval statements still fail.
        for unresolved_text in (
            "waiting for security sign-off",
            "still TBD, waiting for sign-off",
            "No owner, cannot isolate, no cleanup defined.",
            "No cleanup confirmed",
            "Decision was revoked",
            "Approval is expired",
            "Prerequisite is blocked",
            "等待安全团队确认",
            "延后到下个版本确认",
            "审批已过期",
            "前置结论已撤销",
            "归属未确认",
            "Proof limit: staging unverified",
        ):
            with self.subTest(p1_2_unresolved=unresolved_text):
                self.assertTrue(VALIDATION.prerequisite_text_is_unresolved(unresolved_text))
                self.assertFalse(VALIDATION.prerequisite_value_is_substantive(unresolved_text))

        # P1-3: Prose polarity honors leading EN/ZH negators.
        self.assertTrue(
            VALIDATION.prerequisite_values_conflict(
                "Do not allow public writes",
                "Allow public writes",
                left_decision_id="d1",
                right_decision_id="d1",
            )
        )
        self.assertFalse(
            VALIDATION.prerequisite_values_conflict(
                "Do not allow public writes",
                "Deny public writes",
                left_decision_id="d1",
                right_decision_id="d1",
            )
        )
        self.assertTrue(
            VALIDATION.prerequisite_values_conflict(
                "不允许匿名访问",
                "允许匿名访问",
                left_decision_id="d1",
                right_decision_id="d1",
            )
        )
        self.assertTrue(
            VALIDATION.prerequisite_values_conflict(
                "禁止允许匿名访问",
                "允许匿名访问",
                left_decision_id="d1",
                right_decision_id="d1",
            )
        )
        self.assertTrue(
            VALIDATION.prerequisite_values_conflict(
                "Disallow public writes",
                "Allow public writes",
                left_decision_id="d1",
                right_decision_id="d1",
            )
        )
        self.assertTrue(
            VALIDATION.prerequisite_values_conflict(
                "Do not enable retries",
                "Enable retries",
                left_decision_id="d1",
                right_decision_id="d1",
            )
        )
        self.assertFalse(
            VALIDATION.prerequisite_values_conflict(
                "Do not enable retries",
                "Disable retries",
                left_decision_id="d1",
                right_decision_id="d1",
            )
        )

        # P2-1: Missing scope when required_scope is provided, unresolved note/comment/reason,
        #       and error/draft/cancelled statuses.
        self.assertEqual(
            "wrong-scope",
            VALIDATION.prerequisite_record_rejection_reason(
                {"decision": "Use singleTop"}, required_scope="mod-a"
            ),
        )
        self.assertEqual(
            "explicit-unresolved",
            VALIDATION.prerequisite_record_rejection_reason(
                {"decision": "Use singleTop", "note": "still TBD, waiting for sign-off"}
            ),
        )
        self.assertEqual(
            "explicit-unresolved",
            VALIDATION.prerequisite_record_rejection_reason(
                {"decision": "Use singleTop", "comment": "pending approval"}
            ),
        )
        self.assertEqual(
            "explicit-unresolved",
            VALIDATION.prerequisite_record_rejection_reason(
                {"decision": "Use singleTop", "reason": "waiting on DBA"}
            ),
        )
        self.assertIsNone(
            VALIDATION.prerequisite_record_rejection_reason(
                {"decision": "Use singleTop", "note": "confirmed in ADR-12"}
            )
        )
        for bad_status in ("error", "draft", "cancelled", "canceled"):
            with self.subTest(p2_1_status=bad_status):
                self.assertEqual(
                    "explicit-unresolved",
                    VALIDATION.prerequisite_record_rejection_reason(
                        {"decision": "Use singleTop", "status": bad_status}
                    ),
                )

    def test_section4_chinese_undecided_and_mutually_exclusive_enum_conflicts(self) -> None:
        """Section 4: Chinese undecided phrases rejected; mutually exclusive enums conflict; valid supersedes/synonyms/disjoint/false/0 preserved."""
        # Chinese undecided phrases rejected.
        for phrase in (
            "隔离方案还没定",
            "目前还没有作出决定",
            "尚未决定是否启用",
            "待确定回滚策略",
        ):
            with self.subTest(zh_undecided=phrase):
                self.assertEqual(
                    "explicit-unresolved",
                    VALIDATION.prerequisite_record_rejection_reason({"decision": phrase}),
                )

        # Mutually exclusive semantic enums conflict on same scope & field/ID (including hyphenated KV and without explicit decision_id).
        for left, right in (
            ("visibility: public", "visibility: private"),
            ("access_mode: read-only", "access_mode: read-write"),
            ("delivery: sync", "delivery: async"),
            ("policy: allow", "policy: deny"),
            ("public", "private"),
            ("read-only", "read-write"),
        ):
            with self.subTest(conflict=(left, right)):
                self.assertTrue(
                    VALIDATION.prerequisite_values_conflict(
                        left, right, left_decision_id="d1", right_decision_id="d1"
                    )
                )
        # Same-field KV conflict detected even when decision_id is omitted.
        self.assertTrue(
            VALIDATION.prerequisite_values_conflict(
                "access-mode: read-only", "access-mode: read-write"
            )
        )

        # Valid synonyms, false/0 preservation, disjoint scopes, and supersedes/replaces do NOT conflict.
        self.assertFalse(
            VALIDATION.prerequisite_values_conflict(
                "access-mode: readonly", "access-mode: read-only",
                left_decision_id="d1", right_decision_id="d1",
            )
        )
        self.assertIsNone(
            VALIDATION.prerequisite_record_rejection_reason({"decision": False})
        )
        self.assertIsNone(
            VALIDATION.prerequisite_record_rejection_reason({"decision": 0})
        )
        self.assertIsNone(
            VALIDATION.prerequisite_record_rejection_reason(
                {"decision": "visibility: public", "scope": "module-a"},
                required_scope="module-a",
            )
        )
        self.assertEqual(
            "wrong-scope",
            VALIDATION.prerequisite_record_rejection_reason(
                {"decision": "visibility: private", "scope": "module-b"},
                required_scope="module-a",
            ),
        )
        # Disjoint scopes in staged plan do NOT conflict; same scope + same field DOES conflict;
        # supersedes resolves conflict cleanly.
        authority = self._authority()
        ref_pair = (
            "android-platform-extension",
            "references/lifecycle-task-and-state-contracts-implementation-and-review-evidence.md",
        )
        prereq_ref = (
            "android-platform-extension",
            "references/lifecycle-task-and-state-contracts.md",
        )
        carrier_fields = authority["carrier_fields"]["task-agent"]["engineering-brief"]

        def _mk_prior(decision_id: str, scope: str, decision: str, **extra):
            rec = {
                "source_kind": "explicit-requirement",
                "source": "requirements/android.md",
                "task_id": "task-sec4",
                "is_change_under_review": False,
                "current": True,
                "review_fresh": True,
                "reference": prereq_ref,
                "required_output": "decision-record",
                "output": decision,
                "decision_id": decision_id,
                "coverage_scope": scope,
            }
            rec.update(extra)
            return rec

        disjoint_plan = VALIDATION.reference_context_staged_plan(
            authority,
            references=[ref_pair],
            profile="task-agent",
            selection_owner="main-control-agent",
            path="direct",
            available_carrier_fields=[],
            receipt_replayed=False,
            brief_current=False,
            review_fresh=True,
            task_id="task-sec4",
            target_scope="module-a",
            prior_results=[
                _mk_prior("d1", "module-a", "visibility: public"),
                _mk_prior("d1", "module-b", "visibility: private"),
            ],
        )
        self.assertTrue(disjoint_plan["reachable"], disjoint_plan.get("failure_id"))
        conflict_plan = VALIDATION.reference_context_staged_plan(
            authority,
            references=[ref_pair],
            profile="task-agent",
            selection_owner="main-control-agent",
            path="direct",
            available_carrier_fields=[],
            receipt_replayed=False,
            brief_current=False,
            review_fresh=True,
            task_id="task-sec4",
            target_scope="module-a",
            prior_results=[
                _mk_prior("d1", "module-a", "visibility: public"),
                _mk_prior("d1", "module-a", "visibility: private"),
            ],
        )
        self.assertFalse(conflict_plan["reachable"])
        superseded_plan = VALIDATION.reference_context_staged_plan(
            authority,
            references=[ref_pair],
            profile="task-agent",
            selection_owner="main-control-agent",
            path="direct",
            available_carrier_fields=[],
            receipt_replayed=False,
            brief_current=False,
            review_fresh=True,
            task_id="task-sec4",
            target_scope="module-a",
            prior_results=[
                _mk_prior("d1", "module-a", "visibility: public"),
                _mk_prior("d2", "module-a", "visibility: private", supersedes="d1"),
            ],
        )
        self.assertTrue(superseded_plan["reachable"], superseded_plan.get("failure_id"))


if __name__ == "__main__":
    unittest.main()
