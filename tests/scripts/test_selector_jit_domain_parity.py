from __future__ import annotations

import ast
import copy
import json
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = str(ROOT / "scripts")
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import deterministic_route_oracle as ORACLE
import validation_utils as VALIDATION


FOUNDATION = VALIDATION.load_yaml_file(
    ROOT / "src/registry/foundation-skills.yaml"
)
PROFESSIONAL = VALIDATION.load_yaml_file(
    ROOT / "src/registry/professional-skills.yaml"
)
DOMAIN = VALIDATION.load_yaml_file(ROOT / "src/registry/domain-skills.yaml")


class SelectorJitDomainParityTests(unittest.TestCase):
    def _authority(
        self,
        *,
        foundation: object | None = None,
        professional: object | None = None,
        domain: object | None = None,
    ) -> dict[str, object]:
        return VALIDATION.layer3_selector_authority(
            copy.deepcopy(FOUNDATION if foundation is None else foundation),
            copy.deepcopy(PROFESSIONAL if professional is None else professional),
            copy.deepcopy(DOMAIN if domain is None else domain),
            context="focused selector parity",
        )

    def test_task_failure_selection_uses_local_evidence_and_preserves_exact_handoff(self):
        authority = self._authority()
        owner = "backend-change-builder"
        contract = "failure-contract-design"
        diagnosis = "failure-diagnosis"
        causes = "A failure has competing explanations or an unverified cause"
        meaning = "Boundary decisions on error translation, retryability, cancellation or partial outcomes"
        projection = VALIDATION.layer3_selector_runtime_projection(
            authority, professional_skill=owner, profile="task-agent",
            selection_owner="main-control-agent", exact_layer3=None,
        )
        for signals, expected in (
            ([], []),
            (["coordination", "external-integration"], []),
            ([causes], [diagnosis]),
            ([meaning], [contract]),
            ([causes, meaning], [contract, diagnosis]),
            ([causes, meaning, "No causal question remains"], [contract]),
            ([causes, meaning, "Failure meaning stays unchanged"], [diagnosis]),
        ):
            with self.subTest(signals=signals):
                self.assertEqual(expected, VALIDATION.layer3_selector_runtime_selection(
                    projection, evidence_signals=signals, build_identity="AAAAAAAAAAAAAAAAAAAAAA",
                ))
        controls, partitions = VALIDATION.layer3_selector_normalized_control_projections(authority)
        base = controls[f"{owner}.json"]
        rules = VALIDATION.layer3_selector_ai_projection(base)["selection"][0]["rules"]
        for signal, skill in ((causes, diagnosis), (meaning, contract)):
            rule, = [rule for rule in rules if rule["layer3"] == [skill]]
            self.assertIn(signal, rule["when"][0])
        # Exact Layer 3 bypasses selection, never an unresolved Reference decision.
        selected = [contract, diagnosis]
        assigned = VALIDATION.layer3_selector_expand_runtime_projection(
            base, {key: partitions[f"{owner}/{key}.json"] for key in [owner, *selected]},
            profile="task-agent", selection_owner="main-control-agent",
            exact_layer3=selected, selected_layer3=selected, exact_references=None,
        )
        self.assertFalse(assigned["selector_loaded"])
        self.assertEqual(selected, assigned["exact_layer3"])
        self.assertTrue(assigned["reference_selector_loaded"])
        self.assertEqual({owner, *selected}, {r["owner_skill"] for r in assigned["reference_records"]})

    def test_external_change_vetoes_apply_to_each_selected_member(self):
        authority = self._authority()
        consumer = "consumer-impact-analysis"
        contract = "failure-contract-design"
        stable_failure = "Failure meaning stays unchanged"
        stable_consumer = "no task-local consumer impact analysis decision is required"
        for owner, role in (
            ("engineering-change-analysis", "analysis-agent"),
            ("integration-change-builder", "task-agent"),
        ):
            view = VALIDATION.layer3_selector_runtime_projection(
                authority, professional_skill=owner, profile=role,
                selection_owner="main-control-agent", exact_layer3=None,
            )
            for excluded, expected in (
                ([], [consumer, contract]),
                ([stable_failure], [consumer]),
                ([stable_consumer], [contract]),
                ([stable_failure, stable_consumer], []),
            ):
                with self.subTest(owner=owner, excluded=excluded):
                    self.assertEqual(expected, VALIDATION.layer3_selector_runtime_selection(
                        view, evidence_signals=["external-integration", *excluded],
                        build_identity="AAAAAAAAAAAAAAAAAAAAAA",
                    ))

    def test_review_failure_knowledge_requires_its_own_question(self):
        authority = self._authority()
        for owner, skill, question in (
            ("delivery-release-gate", "failure-diagnosis",
             "A failure has competing explanations or an unverified cause"),
            ("reliability-observability-gate", "failure-contract-design",
             "Boundary decisions on error translation, retryability, cancellation or partial outcomes"),
            ("logging-design-gate", "failure-contract-design",
             "Boundary decisions on error translation, retryability, cancellation or partial outcomes"),
        ):
            view = VALIDATION.layer3_selector_runtime_projection(
                authority, professional_skill=owner, profile="review-agent",
                selection_owner="main-control-agent", exact_layer3=None,
            )
            for signals, expected in (
                (["actual-diff", "external-integration", "coordination"], []),
                (["actual-diff", question], [skill]),
            ):
                with self.subTest(owner=owner, signals=signals):
                    self.assertEqual(expected, VALIDATION.layer3_selector_runtime_selection(
                        view, evidence_signals=signals, build_identity="AAAAAAAAAAAAAAAAAAAAAA",
                    ))

    def test_failure_selection_preserves_the_existing_review_risk_binding(self):
        for risk, reviewer in (
            ("recovery", "reliability-observability-gate"),
            ("production rollout", "delivery-release-gate"),
            ("logging redaction", "logging-design-gate"),
        ):
            for subject, owner in (
                ("a backend service", "backend-change-builder"),
                ("the internal Python CLI", "repository-tooling-change-builder"),
                ("a frontend component", "frontend-change-builder"),
                ("an installed-client application", "installed-client-change-builder"),
                ("a distributed library", "library-tool-product-builder"),
            ):
                prompt = f"Fix {subject} crash with competing causes"
                expected = ["failure-diagnosis"]
                if owner == "backend-change-builder":
                    prompt += " and change error translation"
                    expected.insert(0, "failure-contract-design")
                with self.subTest(owner=owner, risk=risk):
                    trace = ORACLE.route_with_trace(
                        f"{prompt} for {risk}.",
                        main_execution={"producer": "main-control-agent", "task_id": "local-risk"},
                    )
                    self.assertEqual(reviewer, trace["winner_trace"]["selected_candidate"]["review_skill"])
                    self.assertEqual({
                        "start_profile": "task-agent", "primary_skill": owner,
                        "layer3_skills": expected, "review_skill": None,
                    }, trace["route_decision"]["route_result"])

    def test_ordinary_failure_repair_stays_with_the_implementation_owner(self):
        diagnosis = "failure-diagnosis"
        contract = "failure-contract-design"
        for prompt, expected in (
            *((f"Implement an accepted backend service fix for an error with an unknown cause "
               f"in the {name} renderer.", [diagnosis]) for name in ("invoice", "label")),
            *((f"Implement an accepted backend service fix for an unexplained timeout "
               f"in the {name} exporter.", [diagnosis]) for name in ("spreadsheet", "documentation")),
            ("Fix a backend service crash with an unknown cause in the inventory service.", [diagnosis]),
            ("Fix a backend service crash with an unknown cause in documentation.", [diagnosis]),
            ("Implement an accepted backend service change to the label for an unexplained timeout.", []),
            ("Implement an accepted backend service change to the label text for an unexplained timeout.", []),
            ("Implement an accepted backend service change to the text of the label for an unexplained timeout.", []),
            *((f"Implement an accepted backend service change to the {subject} for an unexplained timeout.", [])
              for subject in ("documentation", "documentation page")),
            ("Implement an accepted backend service fix for a timeout with a verified cause. "
             "No causal question remains.", []),
            ("Implement an accepted backend service error contract change.", [contract]),
            ("Fix the backend service intermittent failure with competing causes.", [diagnosis]),
            ("Change backend service cancellation handling to distinguish retryable and terminal outcomes.", [contract]),
            ("Change backend service error translation to preserve the original cause.", [contract]),
            ("Change the existing failure contract for the backend service.", [contract]),
            ("Fix the backend service failure with competing explanations in the background worker.", [diagnosis]),
            ("Fix the backend service bug with the existing failure contract.", []),
            ("Fix a backend service crash. Competing causes have already been ruled out.", []),
            ("Change backend service cancellation button wording.", []),
            ("Fix a backend service crash with an unknown root cause.", [diagnosis]),
            ("Fix the backend service intermittent failure. The root cause remains unknown.", [diagnosis]),
            ("Fix a backend service crash with two plausible causes.", [diagnosis]),
            ("Change backend service error translation for partial failures and terminal states.", [contract]),
            ("Implement a backend service change to classify timeouts as retryable or terminal.", [contract]),
            ("Update backend service timeout handling to distinguish retryable and terminal failures.", [contract]),
            ("Fix the backend service crash with competing causes and change failure mapping for partial results.",
             [contract, diagnosis]),
            ("Fix an intermittent failure with competing causes in a Rust backend service FFI ownership boundary.",
             ["low-level-systems-extension", diagnosis, "rust-professional-usage"]),
            ("Fix the backend service local CI mismatch.", [diagnosis]),
            ("Fix a backend service crash with a verified cause. Keep failure mapping unchanged.", []),
            ("Fix the backend service label for retryable vs terminal failures.", []),
            ("Fix the backend service error translation typo.", []),
            ("Fix a backend service bug under the existing error translation rules.", []),
            ("Fix an unrelated backend service bug, preserving the failure contract.", []),
            ("Fix the backend service bug, failure contract is fixed.", []),
            ("Fix the backend service field typo without changing failure semantics.", []),
            ("Fix a backend service typo. Competing causes of past failures are background only.", []),
        ):
            with self.subTest(prompt=prompt):
                decision = ORACLE.route(
                    prompt, main_execution={"producer": "main-control-agent", "task_id": "local-repair"},
                )
                self.assertEqual("direct", decision["path"])
                self.assertEqual({
                    "start_profile": "task-agent", "primary_skill": "backend-change-builder",
                    "layer3_skills": expected, "review_skill": None,
                }, decision["route_result"])

    def test_generator_constraints_survive_ordinary_exact_expansion_and_replay(self) -> None:
        # One generator owner must preserve deterministic build inputs, atomic
        # output replacement, Python cleanup, and the affected consumer proof.
        # These are engineering obligations, not permission to add architecture.
        authority = self._authority()
        owner = "repository-tooling-change-builder"
        selected = [
            "build-tool-professional-usage",
            "filesystem-process-safety",
            "python-professional-usage",
            "targeted-validation-selection",
        ]
        projection = VALIDATION.layer3_selector_runtime_projection(
            authority, professional_skill=owner, profile="task-agent",
            selection_owner="main-control-agent", exact_layer3=None,
        )
        records = [record for record in projection["selectors"]
                   if set(record["selectable_layer3"]) <= set(selected)]
        evidence = list(dict.fromkeys(
            group[0] for record in records
            for group in record["positive_signal_groups"]
        ))
        build = "AAAAAAAAAAAAAAAAAAAAAA"
        receipt = VALIDATION.layer3_selector_runtime_selection_receipt(
            projection, evidence_signals=evidence, build_identity=build,
        )
        self.assertEqual(selected, receipt["selected_layer3"])
        self.assertEqual([], VALIDATION.layer3_selector_runtime_selection_receipt_errors(
            receipt, expected_owner="main-control-agent", expected_profile="task-agent",
            expected_professional=owner, expected_selection_kind="implementation-risk",
            expected_selected_layer3=selected, expected_build_identity=build,
        ))
        base = VALIDATION.layer3_selector_normalized_control_projections(authority)[0][f"{owner}.json"]
        expanded = VALIDATION.layer3_selector_expand_runtime_projection(
            base, None, profile="task-agent", selection_owner="main-control-agent",
            exact_layer3=selected, selected_layer3=selected, exact_references=[],
        )
        exact = VALIDATION.layer3_selector_runtime_selection_receipt(
            expanded, evidence_signals=[], build_identity=build,
        )
        self.assertEqual(selected, exact["selected_layer3"])
        self.assertEqual([], VALIDATION.layer3_selector_runtime_selection_receipt_errors(
            exact, expected_owner="main-control-agent", expected_profile="task-agent",
            expected_professional=owner, expected_selection_kind="implementation-risk",
            expected_selected_layer3=selected, expected_build_identity=build,
        ))
        # Additional quantity never masks unknown, wrong-owner, or duplicate items.
        for invalid in [selected + ["transaction-consistency"], selected + ["unknown-skill"],
                        selected + [selected[0]]]:
            with self.subTest(invalid=invalid), self.assertRaises(VALIDATION.ValidationProblem):
                VALIDATION.layer3_selector_runtime_projection(
                    authority, professional_skill=owner, profile="task-agent",
                    selection_owner="main-control-agent", exact_layer3=invalid,
                )
        # An already established command/coverage mapping suppresses the duplicate
        # validation-selection check, while output/cleanup constraints remain.
        validation_record = next(record for record in records
                                 if record["selectable_layer3"] == [selected[-1]])
        covered = VALIDATION.layer3_selector_runtime_selection_receipt(
            projection, evidence_signals=evidence + [validation_record["nearest_negative_signals"][-1]],
            build_identity=build,
        )
        self.assertEqual(selected[:-1], covered["selected_layer3"])

    def test_five_generator_constraints_are_legal_outside_the_render_sample(self) -> None:
        # Typed generator flags add a configuration invariant to the existing
        # four build/output/Python/consumer obligations. No new capacity applies.
        authority = self._authority()
        owner = "repository-tooling-change-builder"
        selected = ["build-tool-professional-usage", "configuration-runtime-policy",
                    "filesystem-process-safety", "python-professional-usage",
                    "targeted-validation-selection"]
        kwargs = dict(professional_skill=owner, profile="task-agent", selection_owner="main-control-agent")
        ordinary = VALIDATION.layer3_selector_runtime_projection(authority, exact_layer3=None, **kwargs)
        evidence = list(dict.fromkeys(group[0] for record in ordinary["selectors"]
                       if set(record["selectable_layer3"]) <= set(selected)
                       for group in record["positive_signal_groups"]))
        build = "AAAAAAAAAAAAAAAAAAAAAA"
        normal = VALIDATION.layer3_selector_runtime_selection_receipt(
            ordinary, evidence_signals=evidence, build_identity=build)
        base = VALIDATION.layer3_selector_normalized_control_projections(authority)[0][f"{owner}.json"]
        expanded = VALIDATION.layer3_selector_expand_runtime_projection(
            base, None, profile="task-agent", selection_owner="main-control-agent",
            exact_layer3=selected, selected_layer3=selected, exact_references=[])
        exact = VALIDATION.layer3_selector_runtime_selection_receipt(
            expanded, evidence_signals=[], build_identity=build)
        for receipt in [normal, exact]:
            self.assertEqual(selected, receipt["selected_layer3"])
            self.assertEqual([], VALIDATION.layer3_selector_runtime_selection_receipt_errors(
                receipt, expected_owner="main-control-agent", expected_profile="task-agent",
                expected_professional=owner, expected_selection_kind="implementation-risk",
                expected_selected_layer3=selected, expected_build_identity=build))

    def test_help_wording_with_unrelated_technology_names_stays_local(self) -> None:
        prompt = "Fix the internal Python CLI help wording."
        expected = dict(start_profile="task-agent", primary_skill="repository-tooling-change-builder",
                        layer3_skills=[], review_skill=None)
        for text in [prompt, prompt + " The help examples mention Kubernetes, transactions, "
                     "concurrency, rollback, authentication, and monitoring; all behavior remains unchanged."]:
            observed = ORACLE.route(text, main_execution={"producer": "main-control-agent", "task_id": "jit-wording"})
            self.assertEqual(expected, observed["route_result"])
            self.assertTrue(observed["route_once"])

    def test_new_evidence_revises_selection_without_conflating_empty_or_reusing_receipt(self) -> None:
        authority = self._authority()
        kwargs = dict(professional_skill="repository-tooling-change-builder",
                      profile="task-agent", selection_owner="main-control-agent")
        ordinary = VALIDATION.layer3_selector_runtime_projection(authority, exact_layer3=None, **kwargs)
        empty = VALIDATION.layer3_selector_runtime_projection(authority, exact_layer3=[], **kwargs)
        self.assertTrue(ordinary["selector_loaded"])
        self.assertFalse(empty["selector_loaded"])
        python = next(record for record in ordinary["selectors"]
                      if record["selectable_layer3"] == ["python-professional-usage"])
        evidence = [group[0] for group in python["positive_signal_groups"]]
        build = "AAAAAAAAAAAAAAAAAAAAAA"
        added = VALIDATION.layer3_selector_runtime_selection_receipt(
            ordinary, evidence_signals=evidence, build_identity=build,
        )
        self.assertEqual(["python-professional-usage"], added["selected_layer3"])
        removed = VALIDATION.layer3_selector_runtime_selection_receipt(
            ordinary, evidence_signals=evidence + [python["nearest_negative_signals"][-1]],
            build_identity=build,
        )
        self.assertEqual([], removed["selected_layer3"])
        replay = dict(expected_owner="main-control-agent", expected_profile="task-agent",
                      expected_professional=kwargs["professional_skill"],
                      expected_selection_kind="implementation-risk", expected_selected_layer3=[],
                      expected_build_identity=build)
        self.assertTrue(VALIDATION.layer3_selector_runtime_selection_receipt_errors(added, **replay))
        self.assertEqual([], VALIDATION.layer3_selector_runtime_selection_receipt_errors(removed, **replay))
        # This proves declared selection/revision consumption, not that a live
        # model independently notices evidence or chooses the right professional.

    def test_shared_authority_is_complete_and_oracle_consumes_it(self) -> None:
        authority = self._authority()
        self.assertEqual("changeforge.layer3-selector-authority/v1", authority["contract"])
        inventory = FOUNDATION["selector_authority"]["inventory"]
        self.assertEqual(inventory["selector_count"], len(authority["selectors"]))
        self.assertEqual(
            inventory["selectable_layer3_count"],
            len(
                {
                    skill
                    for record in authority["selectors"]
                    for skill in record["selectable_layer3"]
                }
            ),
        )
        self.assertEqual(
            inventory["owner_binding_count"],
            sum(len(record["owner_bindings"]) for record in authority["selectors"]),
        )
        oracle = ORACLE.oracle_admission_authority(
            foundation_registry=copy.deepcopy(FOUNDATION),
            professional_registry=copy.deepcopy(PROFESSIONAL),
        )
        expected = [
            {
                "selector_id": record.selector_id,
                "selectable_layer3": list(record.foundations),
                "source": {
                    "kind": record.source.kind,
                    "symbol": record.source.symbol,
                },
                "positive_evidence": list(record.evidence_ids),
                "owner_bindings": [
                    {
                        "primary_skill": binding.primary_skill,
                        "review_skill": binding.review_skill,
                    }
                    for binding in record.owner_bindings
                ],
            }
            for record in oracle.foundation_selectors
        ]
        actual = [
            {
                "selector_id": record["selector_id"],
                "selectable_layer3": record["selectable_layer3"],
                "source": record["source"],
                "positive_evidence": record["positive_evidence"],
                "owner_bindings": [
                    {
                        "primary_skill": binding["primary_skill"],
                        "review_skill": binding["review_skill"],
                    }
                    for binding in record["owner_bindings"]
                ],
            }
            for record in authority["selectors"]
        ]
        self.assertEqual(expected, actual)

    def test_selector_records_bind_role_negative_and_domain_authority(self) -> None:
        authority = self._authority()
        for record in authority["selectors"]:
            self.assertTrue(record["role_support"])
            self.assertTrue(record["nearest_negative"])
            for binding in record["owner_bindings"]:
                self.assertTrue(binding["role_support"])
                self.assertIsInstance(binding["domain_authorization"], list)

    def test_runtime_projection_is_professional_local_and_exact_fixed_skips(self) -> None:
        authority = self._authority()
        selected = VALIDATION.layer3_selector_runtime_projection(
            authority,
            professional_skill="data-api-contract-changer",
            profile="task-agent",
            selection_owner="main-control-agent",
            exact_layer3=None,
        )
        self.assertEqual("main-control-agent", selected["selection_owner"])
        self.assertEqual("professional-risk", selected["selection_basis"])
        self.assertTrue(selected["selectors"])
        self.assertNotIn("_route_impl", json.dumps(selected, sort_keys=True))
        self.assertNotIn("dynamic-helper:", json.dumps(selected, sort_keys=True))
        authorized = set(selected["authorized_layer3"])
        for record in selected["selectors"]:
            self.assertEqual(
                {
                    "selector_id",
                    "selector_kind",
                    "selectable_layer3",
                    "positive_signal_groups",
                    "nearest_negative_signals",
                },
                set(record),
            )
            self.assertTrue(set(record["selectable_layer3"]) <= authorized)
            self.assertTrue(record["positive_signal_groups"])
            self.assertTrue(record["nearest_negative_signals"])
        fixed = VALIDATION.layer3_selector_runtime_projection(
            authority,
            professional_skill="data-api-contract-changer",
            profile="task-agent",
            selection_owner="engineering-brief",
            exact_layer3=["api-contract-design"],
        )
        self.assertFalse(fixed["selector_loaded"])
        self.assertEqual([], fixed["selectors"])
        self.assertEqual(["api-contract-design"], fixed["exact_layer3"])

    def test_shared_exact_validation_preserves_order_authority_and_reference_tristate(self) -> None:
        authority = self._authority()
        kwargs = dict(
            professional_skill="repository-tooling-change-builder",
            profile="task-agent",
            selection_owner="main-control-agent",
        )
        ordinary = VALIDATION.layer3_selector_runtime_projection(
            authority, exact_layer3=None, **kwargs
        )
        boundary = dict(
            authorized_layer3=ordinary["authorized_layer3"],
            domain_authorization=ordinary["domain_authorization"],
            runtime_domains=authority["runtime_domains"],
        )
        valid = [
            [],
            ["python-professional-usage"],
            ["targeted-validation-selection", "python-professional-usage",
             "filesystem-process-safety", "build-tool-professional-usage"],
        ]
        original_authority = copy.deepcopy(authority)
        for selected in valid:
            with self.subTest(selected=selected):
                checked = VALIDATION.layer3_selector_validate_exact_selection(
                    selected, **boundary
                )
                fixed = VALIDATION.layer3_selector_runtime_projection(
                    authority, exact_layer3=selected, **kwargs
                )
                self.assertEqual(selected, checked)
                self.assertEqual(selected, fixed["exact_layer3"])
                self.assertFalse(fixed["selector_loaded"])
                self.assertEqual([], fixed["selectors"])
                self.assertTrue(fixed["reference_selector_loaded"])
                self.assertIsNone(fixed["exact_references"])
                expected_owners = {kwargs["professional_skill"], *selected}
                self.assertEqual(
                    [
                        record
                        for record in ordinary["reference_records"]
                        if record["owner_skill"] in expected_owners
                    ],
                    fixed["reference_records"],
                )
                checked.append("local-result-mutation")
                fixed["reference_records"][0]["required_output"].append("local-output")
                self.assertNotIn("local-result-mutation", selected)
                self.assertEqual(original_authority, authority)
        for selected in (
            "python-professional-usage", ("python-professional-usage",),
            ["python-professional-usage", "python-professional-usage"],
            ["unknown-layer3"], ["transaction-consistency"], [""], [7],
        ):
            with self.subTest(invalid=selected):
                with self.assertRaises(VALIDATION.ValidationProblem) as shared:
                    VALIDATION.layer3_selector_validate_exact_selection(selected, **boundary)
                with self.assertRaises(VALIDATION.ValidationProblem) as complete:
                    VALIDATION.layer3_selector_runtime_projection(
                        authority, exact_layer3=selected, **kwargs
                    )
                self.assertEqual(str(shared.exception), str(complete.exception))

        # A known Domain remains forbidden even if a malformed candidate list
        # includes it without the Professional's separate Domain authorization.
        domain = next(name for name in authority["runtime_domains"]
                      if name not in ordinary["domain_authorization"])
        changed = copy.deepcopy(authority)
        changed["runtime_professionals"][kwargs["professional_skill"]][
            "candidates_by_role"
        ][kwargs["profile"]].append(domain)
        with self.assertRaises(VALIDATION.ValidationProblem):
            VALIDATION.layer3_selector_validate_exact_selection(
                [domain], **{**boundary,
                            "authorized_layer3": [*boundary["authorized_layer3"], domain]}
            )
        with self.assertRaises(VALIDATION.ValidationProblem):
            VALIDATION.layer3_selector_runtime_projection(
                changed, exact_layer3=[domain], **kwargs
            )

    def test_exact_layer3_requires_itemwise_professional_role_and_domain_authorization(
        self,
    ) -> None:
        authority = self._authority()
        invalid = (
            (
                "direct-task-invented",
                "data-api-contract-changer",
                "task-agent",
                "main-control-agent",
                ["invented-layer3"],
            ),
            (
                "initial-analysis-sibling",
                "engineering-change-analysis",
                "analysis-agent",
                "main-control-agent",
                ["cryptography-key-lifecycle"],
            ),
            (
                "analyzed-task-consumer-impact",
                "backend-change-builder",
                "task-agent",
                "engineering-brief",
                ["consumer-impact-analysis"],
            ),
            (
                "direct-review-cryptography",
                "logging-design-gate",
                "review-agent",
                "main-control-agent",
                ["cryptography-key-lifecycle"],
            ),
            (
                "analyzed-review-release-rollback",
                "ai-code-review-refactor",
                "review-agent",
                "engineering-brief",
                ["release-rollback"],
            ),
            (
                "data-api-release-rollback",
                "data-api-contract-changer",
                "task-agent",
                "main-control-agent",
                ["release-rollback"],
            ),
            (
                "backend-tenant-isolation",
                "backend-change-builder",
                "task-agent",
                "main-control-agent",
                ["tenant-isolation"],
            ),
            (
                "data-api-unauthorized-domain",
                "data-api-contract-changer",
                "task-agent",
                "main-control-agent",
                ["web3-product-extension"],
            ),
            (
                "unsupported-profile-role",
                "data-api-contract-changer",
                "review-agent",
                "main-control-agent",
                ["api-contract-design"],
            ),
        )
        for label, professional, profile, owner, exact in invalid:
            with self.subTest(label=label):
                with self.assertRaises(VALIDATION.ValidationProblem):
                    VALIDATION.layer3_selector_runtime_projection(
                        authority,
                        professional_skill=professional,
                        profile=profile,
                        selection_owner=owner,
                        exact_layer3=exact,
                    )

        for professional, domain in (
            ("ai-code-review-refactor", "web3-product-extension"),
            ("ai-code-review-refactor", "low-level-systems-extension"),
            ("quality-test-gate", "bigdata-product-extension"),
        ):
            fixed = VALIDATION.layer3_selector_runtime_projection(
                authority,
                professional_skill=professional,
                profile="review-agent",
                selection_owner="main-control-agent",
                exact_layer3=[domain],
            )
            self.assertEqual([domain], fixed["exact_layer3"])
            self.assertFalse(fixed["selector_loaded"])

    def test_task_and_review_projection_filters_are_itemwise_and_independent(self) -> None:
        authority = self._authority()
        surfaces = {
            "logging-review": (
                "logging-design-gate",
                "review-agent",
                "main-control-agent",
            ),
            "data-api-task": (
                "data-api-contract-changer",
                "task-agent",
                "main-control-agent",
            ),
            "backend-task": (
                "backend-change-builder",
                "task-agent",
                "engineering-brief",
            ),
        }
        projected = {}
        for label, (professional, profile, owner) in surfaces.items():
            projection = VALIDATION.layer3_selector_runtime_projection(
                authority,
                professional_skill=professional,
                profile=profile,
                selection_owner=owner,
                exact_layer3=None,
            )
            projected[label] = {
                record["selector_id"]: record["selectable_layer3"]
                for record in projection["selectors"]
            }
            self.assertTrue(
                all(
                    set(record["selectable_layer3"])
                    <= set(projection["authorized_layer3"])
                    for record in projection["selectors"]
                )
            )

        self.assertEqual(
            ["secret-configuration-security"],
            projected["logging-review"]["cryptography-key-lifecycle"],
        )
        self.assertEqual(
            ["version-compatibility"],
            projected["data-api-task"]["production-release-decision"],
        )
        self.assertEqual(
            ["failure-contract-design"],
            projected["backend-task"]["external-integration-analysis"],
        )
        self.assertEqual(
            ["permission-boundary-modeling"],
            projected["backend-task"]["tenant-isolation-security"],
        )

    def test_control_projection_is_owner_reachable_without_professional_root_or_catalog(
        self,
    ) -> None:
        authority = self._authority()
        projections, partitions = (
            VALIDATION.layer3_selector_normalized_control_projections(authority)
        )
        self.assertIn("data-api-contract-changer.json", projections)
        self.assertIn(
            "data-api-contract-changer/data-api-contract-changer.json",
            partitions,
        )
        self.assertNotIn("index.json", projections)
        payload = projections["data-api-contract-changer.json"]
        self.assertEqual("data-api-contract-changer", payload["professional_skill"])
        self.assertTrue(payload["owner_surfaces"])
        self.assertTrue(payload["profile_authority"])
        self.assertNotIn("reference_records", payload)
        rendered = json.dumps(payload, sort_keys=True)
        for forbidden in (
            "_route_impl",
            "_review_risk_layer3",
            "dynamic-helper:",
            "deterministic_route_oracle",
            "primary_skill",
        ):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, rendered)
        router = (
            ROOT
            / "src/control-skills/engineering-control-plane/references/professional-skill-router.md"
        ).read_text(encoding="utf-8")
        self.assertIn(
            "Only when Layer 3 selection is unresolved, use its generated selector: read an inline `references/runtime/selector.json` directly",
            router,
        )
        self.assertIn("references/runtime/selectors/complete.json", router)
        self.assertNotIn(
            "Load only its generated `references/runtime/selector.json`",
            router,
        )

    def test_review_domain_consumer_uses_fixed_review_skill_and_review_risk(self) -> None:
        authority = self._authority()
        cases = (
            (
                "ai-code-review-refactor",
                "web3-product-extension",
                ["changed-surface", "blockchain", "finality"],
                "hash or signature terminology without chain or custody behavior",
            ),
            (
                "ai-code-review-refactor",
                "low-level-systems-extension",
                ["changed-surface", "ABI", "ownership"],
                "C++ or Rust usage without a native ABI, OS, or resource boundary",
            ),
            (
                "quality-test-gate",
                "bigdata-product-extension",
                ["changed-surface", "stream", "checkpoint"],
                "single-database large-table work without a distributed pipeline, replay, or downstream consumer boundary",
            ),
        )
        for professional, domain, positive, nearest_negative in cases:
            projection = VALIDATION.layer3_selector_runtime_projection(
                authority,
                professional_skill=professional,
                profile="review-agent",
                selection_owner="main-control-agent",
                exact_layer3=None,
            )
            self.assertEqual("review-risk", projection["selection_basis"])
            self.assertEqual(professional, projection["professional_skill"])
            with self.subTest(professional=professional, outcome="positive"):
                selected = VALIDATION.layer3_selector_runtime_selection_receipt(
                    projection,
                    evidence_signals=positive,
                    build_identity="AAECAwQFBgcICQoLDA0ODw",
                )["selected_layer3"]
                self.assertEqual([domain], selected)
            with self.subTest(professional=professional, outcome="nearest-negative"):
                selected = VALIDATION.layer3_selector_runtime_selection_receipt(
                    projection,
                    evidence_signals=[*positive, nearest_negative],
                    build_identity="AAECAwQFBgcICQoLDA0ODw",
                )["selected_layer3"]
                self.assertEqual([], selected)
            with self.subTest(professional=professional, outcome="background"):
                selected = VALIDATION.layer3_selector_runtime_selection_receipt(
                    projection,
                    evidence_signals=positive[1:],
                    build_identity="AAECAwQFBgcICQoLDA0ODw",
                )["selected_layer3"]
                self.assertEqual([], selected)

    def test_cardinality_fails_closed_without_truncation(self) -> None:
        authority = self._authority()
        with self.assertRaises(VALIDATION.ValidationProblem):
            VALIDATION.layer3_selector_runtime_projection(
                authority,
                professional_skill="engineering-change-analysis",
                profile="analysis-agent",
                selection_owner="main-control-agent",
                exact_layer3=["a", "b", "c", "d"],
            )
        duplicate = copy.deepcopy(FOUNDATION)
        duplicate["selector_authority"]["selectors"][0]["selectable_layer3"] *= 2
        with self.assertRaises(VALIDATION.ValidationProblem):
            self._authority(foundation=duplicate)

    def test_domain_edges_are_reciprocal_without_a_quantity_gate(self) -> None:
        authority = VALIDATION.domain_modifier_routing_authority(
            copy.deepcopy(DOMAIN),
            copy.deepcopy(PROFESSIONAL),
        )
        self.assertEqual(sum(len(row["used_by"]) for row in DOMAIN["domain_skills"]), authority["edge_count"])
        expected = {
            ("ai-code-review-refactor", "web3-product-extension"),
            ("ai-code-review-refactor", "low-level-systems-extension"),
            ("quality-test-gate", "bigdata-product-extension"),
        }
        observed = {
            (professional, domain)
            for professional, domains in authority["domains_by_professional"].items()
            for domain in domains
        }
        self.assertTrue(expected <= observed)

        selector_authority = self._authority()
        authorized = {
            binding["primary_skill"]: set(binding["domain_authorization"])
            for record in selector_authority["selectors"]
            for binding in record["owner_bindings"]
            if binding["primary_skill"] in {
                "ai-code-review-refactor",
                "quality-test-gate",
            }
        }
        self.assertTrue(
            {
                "web3-product-extension",
                "low-level-systems-extension",
            }
            <= authorized["ai-code-review-refactor"]
        )
        self.assertIn(
            "bigdata-product-extension",
            authorized["quality-test-gate"],
        )

    def test_domain_positive_and_nearest_negative_boundaries_are_exact(self) -> None:
        cases = {
            "web3-product-extension": (
                "Review blockchain chain custody finality and recovery.",
                "Review payment-only hash terminology without chain or custody behavior.",
            ),
            "bigdata-product-extension": (
                "Review a distributed stream pipeline replay checkpoint and downstream consumer.",
                "Review an ordinary database large table without a distributed pipeline replay boundary.",
            ),
            "low-level-systems-extension": (
                "Review a Rust ABI FFI native ownership and resource boundary.",
                "Review language-only C++ and Rust without a native ABI OS or resource boundary.",
            ),
        }
        for domain, (positive, negative) in cases.items():
            with self.subTest(domain=domain):
                positive_result = {
                    row["skill"]: row
                    for row in ORACLE.classify_domain_modifiers(positive)
                }
                negative_result = {
                    row["skill"]: row
                    for row in ORACLE.classify_domain_modifiers(negative)
                }
                self.assertTrue(positive_result[domain]["eligible"])
                self.assertFalse(negative_result[domain]["eligible"])
                self.assertIn(
                    "unchanged-or-anti-trigger",
                    negative_result[domain]["rejection_reasons"],
                )

    def test_core_selection_ownership_and_review_independence_are_closed(self) -> None:
        contract = VALIDATION.CORE_CONTRACTS["layer3_selector_contract"]
        self.assertEqual(
            {
                "direct-task": "main-control-agent",
                "direct-review": "main-control-agent",
                "initial-analysis": "main-control-agent",
                "analyzed-task": "engineering-brief",
                "analyzed-review": "engineering-brief",
            },
            contract["selection_owners"],
        )
        self.assertEqual("independent-review-risk", contract["review_selection"])
        self.assertNotIn("maximum", contract)
        self.assertNotIn("over_maximum", contract)
        self.assertFalse(contract["quantity_changes_route_or_workflow"])
        self.assertEqual(
            "professional-local-runtime-selector-closure",
            contract["delivery_projection"],
        )
        self.assertEqual(
            "references/runtime/selector.json",
            contract["delivery_path_template"],
        )
        router = (
            ROOT
            / "src/control-skills/engineering-control-plane/references/"
            "professional-skill-router.md"
        ).read_text(encoding="utf-8")
        self.assertIn(
            "Only when Layer 3 selection is unresolved, use its generated selector: read an inline `references/runtime/selector.json` directly",
            router,
        )
        self.assertIn("references/runtime/selectors/complete.json", router)
        self.assertNotIn(
            "Load only its generated `references/runtime/selector.json`",
            router,
        )
        self.assertNotIn(
            "load only `engineering-control-plane/references/selectors/",
            router,
        )

    def test_build_has_no_oracle_import_or_task_matcher(self) -> None:
        source = (ROOT / "scripts/build.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        imports = {
            alias.name
            for node in ast.walk(tree)
            if isinstance(node, (ast.Import, ast.ImportFrom))
            for alias in node.names
        }
        self.assertNotIn("deterministic_route_oracle", imports)
        forbidden_names = {
            node.name
            for node in ast.walk(tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and any(term in node.name for term in ("match_task", "route_task"))
        }
        self.assertEqual(set(), forbidden_names)
        self.assertIn(
            "_write_professional_runtime_selector_closure(",
            source,
        )
        self.assertNotIn(
            '_write_control_layer3_selector_projections(destination)',
            source,
        )
        self.assertNotIn("_write_layer3_selector_authority", source)
        self.assertNotIn("references/layer3/selector-authority.json", source)

    def test_l1_seven_pairs_member_independence_and_15_previously_unexpressible_cases(
        self,
    ) -> None:
        authority = self._authority()
        build = "AAAAAAAAAAAAAAAAAAAAAA"
        # All 7 L1 pairs must support left-only, right-only, both, neither,
        # member-scoped single-side exclusion, and reject unauthorized combinations.
        # Every fact and negative control is authored independently from the
        # problem domain (never backfilled from registry/selector rule[0]).
        seven_pairs = (
            (
                "experience-impact-modeler",
                "analysis-agent",
                "interaction-state-modeling",
                "model empty loading error success disabled focused and permission states",
                "no task-local interaction state modeling decision is required",
                "design-system-rules",
                "apply design tokens component conventions spacing typography and interaction rules",
                "no task-local design system rules decision is required",
                "observability",
            ),
            (
                "engineering-change-analysis",
                "analysis-agent",
                "consumer-impact-analysis",
                "consumer impact analysis API SDK schema event public export generated client mobile web backend consumer compatibility migration deprecation telemetry rollout rollback unknown consumer risk",
                "no task-local consumer impact analysis decision is required",
                "failure-contract-design",
                "Boundary decisions on error translation, retryability, cancellation or partial outcomes",
                "Failure meaning stays unchanged",
                "design-system-rules",
            ),
            (
                "delivery-release-gate",
                "analysis-agent",
                "release-rollback",
                "design release identity ordering compatibility exposure observation stop rollback and forward recovery across changed surfaces",
                "work is limited to pipeline mechanics image construction cluster resources data migration execution or local validation with no release decision",
                "version-compatibility",
                "assess backward compatibility deprecation version negotiation and client migration",
                "no task-local version compatibility decision is required",
                "threat-modeling",
            ),
            (
                "reliability-observability-gate",
                "analysis-agent",
                "degradation-circuit-breaking",
                "design fallback degradation timeout bulkhead circuit breaker and recovery behavior",
                "no task-local degradation circuit breaking decision is required",
                "observability",
                "design logs metrics traces dashboards alerts SLI and diagnostic context",
                "no task-local observability decision is required",
                "web-security",
            ),
            (
                "security-privacy-gate",
                "analysis-agent",
                "threat-modeling",
                "model changed protected assets trust boundaries reachable abuse paths impacts controls and residual risk",
                "no task-local protected asset trust boundary abuse path or control-placement decision is required",
                "web-security",
                "review changed web routes from browser or server trust boundary to rendering state-changing fetch upload redirect cross-origin embedding or protected-action sinks",
                "no task-local reachable web boundary or sink behavior changes",
                "design-system-rules",
            ),
            (
                "security-privacy-gate",
                "analysis-agent",
                "permission-boundary-modeling",
                "model subject resource action conditions object tenant scope privilege transitions and enforcement",
                "no task-local permission policy or enforcement decision is required",
                "tenant-isolation",
                "tenant isolation across storage caches queues execution context search telemetry operations migrations deletion export backup or restore changes",
                "authorization-policy-only work or SaaS lifecycle billing entitlement and customization work without an isolation mechanism change",
                "observability",
            ),
            (
                "security-privacy-gate",
                "analysis-agent",
                "secret-configuration-security",
                "secret or sensitive-config change affects exposure path, storage, access, redaction, rotation, revocation, or recovery",
                "configuration change contains no secret or security-sensitive value and does not alter an exposure boundary",
                "cryptography-key-lifecycle",
                "cryptographic construction construction-specific nonce policy envelope key rotation version routing compromise destruction recovery or agility changes",
                "generic secrets authentication-only provider mechanics custom primitives or legal compliance claims",
                "release-rollback",
            ),
        )
        for prof, role, left, l_pos, l_neg, right, r_pos, r_neg, illegal in seven_pairs:
            with self.subTest(pair=(prof, left, right)):
                proj = VALIDATION.layer3_selector_runtime_projection(
                    authority,
                    professional_skill=prof,
                    profile=role,
                    selection_owner="main-control-agent",
                    exact_layer3=None,
                )
                self.assertTrue(
                    all(
                        len(rec["selectable_layer3"]) == 1
                        for rec in proj["selectors"]
                    ),
                    f"{prof}:{role} still has a whole-group multi-member rule",
                )
                self.assertEqual(
                    [left],
                    VALIDATION.layer3_selector_runtime_selection(
                        proj, evidence_signals=[l_pos], build_identity=build
                    ),
                )
                self.assertEqual(
                    [right],
                    VALIDATION.layer3_selector_runtime_selection(
                        proj, evidence_signals=[r_pos], build_identity=build
                    ),
                )
                self.assertEqual(
                    [left, right],
                    VALIDATION.layer3_selector_runtime_selection(
                        proj,
                        evidence_signals=[l_pos, r_pos],
                        build_identity=build,
                    ),
                )
                self.assertEqual(
                    [],
                    VALIDATION.layer3_selector_runtime_selection(
                        proj, evidence_signals=[], build_identity=build
                    ),
                )
                self.assertEqual(
                    [],
                    VALIDATION.layer3_selector_runtime_selection(
                        proj,
                        evidence_signals=[l_pos, r_pos, l_neg, r_neg],
                        build_identity=build,
                    ),
                )
                self.assertEqual(
                    [left],
                    VALIDATION.layer3_selector_runtime_selection(
                        proj,
                        evidence_signals=[l_pos, r_pos, r_neg],
                        build_identity=build,
                    ),
                )
                self.assertEqual(
                    [right],
                    VALIDATION.layer3_selector_runtime_selection(
                        proj,
                        evidence_signals=[l_pos, r_pos, l_neg],
                        build_identity=build,
                    ),
                )
                with self.assertRaises(VALIDATION.ValidationProblem):
                    VALIDATION.layer3_selector_runtime_projection(
                        authority,
                        professional_skill=prof,
                        profile=role,
                        selection_owner="main-control-agent",
                        exact_layer3=[left, illegal],
                    )

        # Audit all 15 previously whole-group-unexpressible cases WITHOUT
        # backfilling facts from expected outputs or selector[0], and WITHOUT
        # filtering uncovered items. Explicitly separate all 5 layers:
        #   1) deterministic selector rules,
        #   2) name-only open candidates (`additional_layer3`),
        #   3) text oracle (`ORACLE.route`),
        #   4) installed-package discoverability (`skills/<primary>/...`),
        #   5) actual reads (never proved by selection/discoverability receipts).
        cases_by_id = {
            row["id"]: row
            for row in VALIDATION.load_yaml_file(
                ROOT / "evals/routing/cases.yaml"
            )["cases"]
        }
        normalized_selectors, _ = (
            VALIDATION.layer3_selector_normalized_control_projections(authority)
        )
        f_rel = "design release identity ordering compatibility exposure observation stop rollback and forward recovery across changed surfaces"
        f_rel_neg = "work is limited to pipeline mechanics image construction cluster resources data migration execution or local validation with no release decision"
        f_ism = "model empty loading error success disabled focused and permission states"
        f_ism_neg = "no task-local interaction state modeling decision is required"
        f_dsr = "apply design tokens component conventions spacing typography and interaction rules"
        f_dsr_neg = "no task-local design system rules decision is required"
        f_mig = "database-migration"
        f_tx = "design transaction boundaries isolation consistency locking and conflict handling"
        f_tx_neg = "no task-local transaction consistency decision is required"
        f_perm = "model subject resource action conditions object tenant scope privilege transitions and enforcement"
        f_perm_neg = "no task-local permission policy or enforcement decision is required"
        f_threat = "model changed protected assets trust boundaries reachable abuse paths impacts controls and residual risk"
        f_threat_neg = "no task-local protected asset trust boundary abuse path or control-placement decision is required"
        f_api = "design API endpoints resources methods payloads pagination and compatibility"
        f_api_neg = "no task-local api contract design decision is required"
        f_ver = "assess backward compatibility deprecation version negotiation and client migration"
        f_ver_neg = "no task-local version compatibility decision is required"
        f_reg = "protect a named prior failure mechanism and materially reachable same pattern variants from recurrence"
        f_reg_neg = "no accepted defect incident review finding or equivalent recurrence mechanism exists"
        f_cons = "consumer impact analysis API SDK schema event public export generated client mobile web backend consumer compatibility migration deprecation telemetry rollout rollback unknown consumer risk"
        f_cons_neg = "no task-local consumer impact analysis decision is required"
        f_fail = "Boundary decisions on error translation, retryability, cancellation or partial outcomes"
        f_fail_neg = "Failure meaning stays unchanged"

        # (case_id, independent_facts, neg_control_facts, expected_rule_selected, expected_open_candidates, neg_expected_rule_selected)
        audited_15_cases = (
            ("high-risk-multi-task", [f_rel], [f_rel, f_rel_neg], ["release-rollback"], [], []),
            ("experience-analysis", [f_ism], [f_ism, f_ism_neg], ["interaction-state-modeling"], [], []),
            ("experience-design-analysis", [f_dsr], [f_dsr, f_dsr_neg], ["design-system-rules"], [], []),
            (
                "data-migration",
                [f_mig, f_tx, f_rel],
                [f_mig, f_tx, f_tx_neg, f_rel],
                ["data-migration-design", "transaction-consistency", "release-rollback"],
                [],
                ["data-migration-design", "release-rollback"],
            ),
            (
                "security",
                [f_perm, f_threat],
                [f_perm, f_perm_neg, f_threat],
                ["permission-boundary-modeling", "threat-modeling"],
                [],
                ["threat-modeling"],
            ),
            (
                "iot-anti-cloud-only-no-firmware-physical",
                [f_api, f_ver],
                [f_api, f_api_neg, f_ver],
                ["api-contract-design", "version-compatibility"],
                [],
                ["version-compatibility"],
            ),
            # permission-boundary-modeling is an authorized open candidate
            # (`additional_layer3`) on engineering-change-analysis, NOT a hard
            # deterministic rule; never filter it out and never force a hard rule.
            (
                "t2b-preparation-tenant-authorization",
                [f_perm, f_threat],
                [f_perm, f_threat, f_threat_neg],
                ["threat-modeling"],
                ["permission-boundary-modeling"],
                [],
            ),
            (
                "t2b-dedicated-tenant-authorization-analysis",
                [f_perm, f_threat],
                [f_perm, f_threat, f_threat_neg],
                ["permission-boundary-modeling", "threat-modeling"],
                [],
                ["permission-boundary-modeling"],
            ),
            (
                "t2c-review-security-tenant-auth-diff",
                [f_perm, f_threat],
                [f_perm, f_threat, f_perm_neg],
                ["permission-boundary-modeling", "threat-modeling"],
                [],
                ["threat-modeling"],
            ),
            (
                "t2c-review-regression-security-risk",
                [f_perm, f_threat, f_reg],
                [f_perm, f_threat, f_reg, f_reg_neg],
                ["permission-boundary-modeling", "threat-modeling", "regression-testing"],
                [],
                ["permission-boundary-modeling", "threat-modeling"],
            ),
            (
                "t2c-preparation-security-risk",
                [f_perm, f_threat],
                [f_perm, f_threat, f_threat_neg],
                ["threat-modeling"],
                ["permission-boundary-modeling"],
                [],
            ),
            (
                "t2c-repair-security-material-logging-none",
                [f_perm, f_threat],
                [f_perm, f_threat, f_threat_neg],
                ["permission-boundary-modeling", "threat-modeling"],
                [],
                ["permission-boundary-modeling"],
            ),
            (
                "t2c-repair-security-material-release-out-of-scope",
                [f_perm, f_threat],
                [f_perm, f_threat, f_perm_neg],
                ["permission-boundary-modeling", "threat-modeling"],
                [],
                ["threat-modeling"],
            ),
            (
                "external-integration-consumer-only",
                [f_cons],
                [f_cons, f_cons_neg],
                ["consumer-impact-analysis"],
                [],
                [],
            ),
            (
                "external-integration-failure-only",
                [f_fail],
                [f_fail, f_fail_neg],
                ["failure-contract-design"],
                [],
                [],
            ),
        )
        self.assertEqual(15, len(audited_15_cases))
        for (
            case_id,
            independent_facts,
            neg_facts,
            expected_rule_selected,
            expected_open_candidates,
            neg_expected_rule_selected,
        ) in audited_15_cases:
            with self.subTest(audited_case=case_id):
                case = cases_by_id[case_id]
                exp = case["expected"]
                primary = exp["primary_skill"]
                profile = exp["profile"]
                expected_set = set(exp["layer3_skills"])
                # Every expected Layer 3 item must be accounted for explicitly
                # as either a deterministic rule or a named open candidate.
                self.assertEqual(
                    expected_set,
                    set(expected_rule_selected) | set(expected_open_candidates),
                )
                self.assertEqual(
                    set(),
                    set(expected_rule_selected) & set(expected_open_candidates),
                )
                # Layer 1: Deterministic selector rules
                proj = VALIDATION.layer3_selector_runtime_projection(
                    authority,
                    professional_skill=primary,
                    profile=profile,
                    selection_owner="main-control-agent",
                    exact_layer3=None,
                )
                self.assertTrue(expected_set <= set(proj["authorized_layer3"]))
                for rec in proj["selectors"]:
                    self.assertEqual(1, len(rec["selectable_layer3"]))
                receipt = VALIDATION.layer3_selector_runtime_selection_receipt(
                    proj, evidence_signals=independent_facts, build_identity=build
                )
                self.assertEqual(
                    set(expected_rule_selected),
                    set(receipt["selected_layer3"]),
                )
                neg_selected = VALIDATION.layer3_selector_runtime_selection(
                    proj, evidence_signals=neg_facts, build_identity=build
                )
                self.assertEqual(
                    set(neg_expected_rule_selected),
                    set(neg_selected),
                )
                # Layer 2: Name-only open candidates (`additional_layer3`)
                base_doc = normalized_selectors.get(
                    f"{primary}/complete.json",
                    normalized_selectors[f"{primary}.json"],
                )
                ai_view = VALIDATION.layer3_selector_ai_projection(base_doc)
                role_group = next(
                    grp for grp in ai_view["selection"] if profile in grp["profiles"]
                )
                rule_covered = {
                    name for rule in role_group["rules"] for name in rule["layer3"]
                }
                open_candidates = set(role_group["additional_layer3"])
                self.assertTrue(set(expected_rule_selected) <= rule_covered)
                self.assertTrue(set(expected_open_candidates) <= open_candidates)
                self.assertTrue(set(expected_open_candidates).isdisjoint(rule_covered))
                exact_proj = VALIDATION.layer3_selector_runtime_projection(
                    authority,
                    professional_skill=primary,
                    profile=profile,
                    selection_owner="main-control-agent",
                    exact_layer3=list(exp["layer3_skills"]),
                )
                self.assertEqual(exp["layer3_skills"], exact_proj["exact_layer3"])
                # Layer 3: Text oracle (separate from deterministic runtime rules)
                oracle_out = ORACLE.route(
                    case["prompt"],
                    main_execution={
                        "producer": "main-control-agent",
                        "task_id": f"parity-15-{case_id}",
                    },
                )
                self.assertEqual(profile, oracle_out["route_result"]["start_profile"])
                self.assertEqual(primary, oracle_out["route_result"]["primary_skill"])
                self.assertEqual(
                    expected_set,
                    set(oracle_out["route_result"]["layer3_skills"]),
                )
                # Layer 4: Installed-package discoverability (separate from actual reads)
                pkg_root = ROOT / "skills" / primary
                for l3 in exp["layer3_skills"]:
                    self.assertTrue(
                        (pkg_root / "references/layer3" / f"{l3}.md").is_file(),
                        f"missing compiled Layer 3 body {primary}/{l3}.md",
                    )
                    self.assertTrue(
                        (
                            pkg_root
                            / "references/runtime/reference-records"
                            / f"{l3}.json"
                        ).is_file(),
                        f"missing compiled reference partition {primary}/{l3}.json",
                    )
                # Layer 5: Receipt/discoverability does NOT prove actual reads
                self.assertNotIn("read_bodies", receipt)
                self.assertNotIn("loaded_markdown", receipt)

    def test_all_40_legal_start_combinations_and_six_ambiguity_spot_checks(
        self,
    ) -> None:
        authority = self._authority()
        normalized_selectors, _ = (
            VALIDATION.layer3_selector_normalized_control_projections(authority)
        )
        # Preserve inventory counts
        self.assertEqual(27, len(PROFESSIONAL["professional_skills"]))
        self.assertEqual(157, len(FOUNDATION["foundation_skills"]))
        self.assertEqual(20, len(DOMAIN["domain_skills"]))
        self.assertEqual(80, len(authority["selectors"]))
        self.assertEqual(
            87,
            len({x for r in authority["selectors"] for x in r["selectable_layer3"]}),
        )
        self.assertEqual(
            465, sum(len(r["owner_bindings"]) for r in authority["selectors"])
        )

        # Audit all 40 legal (professional, profile) start combinations
        combos: list[tuple[str, str]] = []
        open_candidates_by_combo: dict[tuple[str, str], set[str]] = {}
        rule_covered_by_combo: dict[tuple[str, str], set[str]] = {}
        for row in PROFESSIONAL["professional_skills"]:
            pname = row["name"]
            base_doc = normalized_selectors.get(
                f"{pname}/complete.json", normalized_selectors[f"{pname}.json"]
            )
            ai_view = VALIDATION.layer3_selector_ai_projection(base_doc)
            for role in row["role_support"]:
                combos.append((pname, role))
                with self.subTest(start_combo=(pname, role)):
                    proj = VALIDATION.layer3_selector_runtime_projection(
                        authority,
                        professional_skill=pname,
                        profile=role,
                        selection_owner="main-control-agent",
                        exact_layer3=None,
                    )
                    # Zero multi-member rules across all 40 start combos
                    self.assertTrue(
                        all(len(rec["selectable_layer3"]) == 1 for rec in proj["selectors"])
                    )
                    # Exact Domain authorization parity
                    dom_rules = {
                        rec["selectable_layer3"][0]
                        for rec in proj["selectors"]
                        if rec["selector_kind"] == "domain"
                    }
                    auth_doms = set(proj["domain_authorization"]) & set(
                        proj["authorized_layer3"]
                    )
                    self.assertEqual(auth_doms, dom_rules)
                    # Index trimming and strict role/required_by filtering
                    for ref in proj["reference_records"]:
                        self.assertNotEqual("index", ref["type"])
                        self.assertIn(role, ref["required_by"])
                    # AI selector partition matches authorized set exactly
                    role_group = next(
                        grp for grp in ai_view["selection"] if role in grp["profiles"]
                    )
                    covered = {
                        name for rule in role_group["rules"] for name in rule["layer3"]
                    }
                    addl = set(role_group["additional_layer3"])
                    self.assertEqual(set(), covered & addl)
                    self.assertEqual(set(proj["authorized_layer3"]), covered | addl)
                    open_candidates_by_combo[(pname, role)] = addl
                    rule_covered_by_combo[(pname, role)] = covered
        self.assertEqual(42, len(combos))

        # High-risk start combinations: verify authorized open candidates stay
        # reachable without forcing hard rules, and key ruled skills stay ruled.
        self.assertEqual(
            {"code-review"},
            open_candidates_by_combo[("engineering-artifact-review", "review-agent")],
        )
        self.assertIn(
            "permission-boundary-modeling",
            open_candidates_by_combo[("engineering-change-analysis", "analysis-agent")],
        )
        self.assertIn(
            "contract-testing",
            open_candidates_by_combo[("data-api-contract-changer", "task-agent")],
        )
        self.assertIn(
            "contract-testing",
            open_candidates_by_combo[("quality-test-gate", "task-agent")],
        )
        self.assertIn(
            "privacy-data-lifecycle",
            rule_covered_by_combo[("security-privacy-gate", "analysis-agent")],
        )
        self.assertIn(
            "privacy-data-lifecycle",
            rule_covered_by_combo[("security-privacy-gate", "task-agent")],
        )
        self.assertIn(
            "privacy-data-lifecycle",
            rule_covered_by_combo[("security-privacy-gate", "review-agent")],
        )

        # Spot-check async, cache, consistency, storage, indexing, and SQL
        # open-candidate vs rule boundaries & verified SQL-vs-indexing criterion.
        found_by_name = {row["name"]: row for row in FOUNDATION["foundation_skills"]}
        six_spot_checks = (
            ("backend-change-builder", "task-agent", "async-job-design", False),
            ("ai-code-review-refactor", "review-agent", "async-job-design", False),
            ("data-middleware-change-builder", "task-agent", "cache-design", False),
            ("ai-code-review-refactor", "review-agent", "cache-design", False),
            ("data-middleware-change-builder", "task-agent", "transaction-consistency", True),
            ("data-middleware-change-builder", "task-agent", "distributed-workflow-consistency", True),
            ("ai-code-review-refactor", "review-agent", "distributed-workflow-consistency", False),
            ("data-middleware-change-builder", "task-agent", "file-storage-processing", False),
            ("ai-code-review-refactor", "review-agent", "file-storage-processing", False),
            ("data-middleware-change-builder", "task-agent", "indexing-query-optimization", False),
            ("ai-code-review-refactor", "review-agent", "indexing-query-optimization", False),
            ("data-middleware-change-builder", "task-agent", "sql-professional-usage", False),
            ("ai-code-review-refactor", "review-agent", "sql-professional-usage", False),
        )
        for pname, role, skill, expect_ruled in six_spot_checks:
            with self.subTest(spot_check=(pname, role, skill)):
                if expect_ruled:
                    self.assertIn(skill, rule_covered_by_combo[(pname, role)])
                else:
                    self.assertIn(skill, open_candidates_by_combo[(pname, role)])
                # Discoverable in compiled package
                self.assertTrue(
                    (ROOT / "skills" / pname / "references/layer3" / f"{skill}.md").is_file()
                )
        # Verified SQL-vs-indexing ambiguity criterion on both sides
        self.assertTrue(
            any(
                "sql" in s.casefold() and "query-plan" in s.casefold()
                for s in found_by_name["indexing-query-optimization"]["anti_trigger_signals"]
            )
        )
        self.assertTrue(
            any(
                "deep plan tuning" in s.casefold()
                for s in found_by_name["sql-professional-usage"]["anti_trigger_signals"]
            )
        )

    def test_p1_necessary_combinations_stay_conjunctive(self) -> None:
        authority = self._authority()
        build = "AAAAAAAAAAAAAAAAAAAAAA"

        def select(prof: str, role: str, signals: list[str]) -> list[str]:
            proj = VALIDATION.layer3_selector_runtime_projection(
                authority,
                professional_skill=prof,
                profile=role,
                selection_owner="main-control-agent",
                exact_layer3=None,
            )
            return VALIDATION.layer3_selector_runtime_selection(
                proj, evidence_signals=signals, build_identity=build
            )

        # Genuine necessary combinations remain conjunctive (NOT globally switched to OR).
        self.assertEqual([], select("task-dag-planner", "analysis-agent", ["accepted-engineering-brief"]))
        self.assertEqual([], select("task-dag-planner", "analysis-agent", ["explicit-task-dag"]))
        self.assertEqual(
            ["task-dag-decomposition"],
            select("task-dag-planner", "analysis-agent", ["accepted-engineering-brief", "explicit-task-dag"]),
        )
        self.assertEqual([], select("engineering-change-analysis", "analysis-agent", ["refactoring-change"]))
        self.assertEqual([], select("engineering-change-analysis", "analysis-agent", ["fixed-destination"]))
        self.assertEqual(
            ["refactoring"],
            select("engineering-change-analysis", "analysis-agent", ["refactoring-change", "fixed-destination"]),
        )
        self.assertEqual([], select("ai-code-review-refactor", "review-agent", ["actual-diff"]))
        self.assertEqual(
            [],
            select("quality-test-gate", "analysis-agent", ["analysis-action", "proof-portfolio-open"]),
        )
        self.assertEqual(
            ["test-strategy"],
            select(
                "quality-test-gate",
                "analysis-agent",
                ["analysis-action", "proof-portfolio-open", "failure-oracle-mapping"],
            ),
        )

    def test_p1_tenant_isolation_unchanged_boundary_missing_negative_evidence(
        self,
    ) -> None:
        authority = self._authority()
        build = "AAAAAAAAAAAAAAAAAAAAAA"
        # Tenant boundary unchanged + missing cross-tenant negative evidence ->
        # outer selects tenant-isolation, inner reference_records includes evidence
        # pages; skip if sufficient cross-tenant negative evidence already exists.
        missing_tenant_neg = (
            "missing cross-tenant negative evidence across storage caches queues "
            "execution context search telemetry operations or lifecycle surfaces"
        )
        sufficient_tenant_neg = (
            "no tenant identity propagation isolation or privileged lifecycle "
            "boundary changes and current cross-tenant negative evidence already "
            "covers affected surfaces"
        )
        for role in ("analysis-agent", "task-agent", "review-agent"):
            with self.subTest(tenant_isolation_role=role):
                proj = VALIDATION.layer3_selector_runtime_projection(
                    authority,
                    professional_skill="security-privacy-gate",
                    profile=role,
                    selection_owner="main-control-agent",
                    exact_layer3=None,
                )
                self.assertEqual(
                    ["tenant-isolation"],
                    VALIDATION.layer3_selector_runtime_selection(
                        proj, evidence_signals=[missing_tenant_neg], build_identity=build
                    ),
                )
                self.assertEqual(
                    [],
                    VALIDATION.layer3_selector_runtime_selection(
                        proj,
                        evidence_signals=[missing_tenant_neg, sufficient_tenant_neg],
                        build_identity=build,
                    ),
                )
                tenant_refs = [
                    rec
                    for rec in proj["reference_records"]
                    if rec["owner_skill"] == "tenant-isolation"
                ]
                self.assertEqual(3, len(tenant_refs))
                for ref in tenant_refs:
                    self.assertIn("cross-tenant negative evidence", ref["load_when"].casefold())
                    self.assertIn("negative evidence covers affected surfaces", ref["do_not_load_when"].casefold())

    def test_p1_reachability_independent_facts_background_and_readonly_domains(
        self,
    ) -> None:
        authority = self._authority()
        build = "AAAAAAAAAAAAAAAAAAAAAA"

        def select(prof: str, role: str, signals: list[str]) -> list[str]:
            proj = VALIDATION.layer3_selector_runtime_projection(
                authority,
                professional_skill=prof,
                profile=role,
                selection_owner="main-control-agent",
                exact_layer3=None,
            )
            return VALIDATION.layer3_selector_runtime_selection(
                proj, evidence_signals=signals, build_identity=build
            )

        # 1) Background/guard alone must NOT select DTO, SDK, or API design;
        # without Brief, dto-mapping -> model-boundary-mapping and
        # sdk-contract -> sdk-library-contract-design; adding Brief never cross-selects.
        for role in ("analysis-agent", "task-agent"):
            with self.subTest(background_and_brief_independence=role):
                self.assertEqual([], select("data-api-contract-changer", role, ["accepted-brief"]))
                self.assertEqual([], select("data-api-contract-changer", role, ["no-security-sink"]))
                self.assertEqual(
                    ["model-boundary-mapping"],
                    select("data-api-contract-changer", role, ["dto-mapping"]),
                )
                self.assertEqual(
                    ["model-boundary-mapping"],
                    select("data-api-contract-changer", role, ["dto-mapping", "accepted-brief"]),
                )
                self.assertEqual(
                    ["sdk-library-contract-design"],
                    select("data-api-contract-changer", role, ["sdk-contract"]),
                )
                self.assertEqual(
                    ["sdk-library-contract-design"],
                    select("data-api-contract-changer", role, ["sdk-contract", "accepted-brief"]),
                )
                self.assertEqual(
                    ["api-contract-design"],
                    select("data-api-contract-changer", role, ["input-shape-change"]),
                )
                self.assertEqual(
                    ["api-contract-design"],
                    select("data-api-contract-changer", role, ["input-shape-change", "no-security-sink"]),
                )
        self.assertEqual([], select("engineering-change-analysis", "analysis-agent", ["no-security-sink"]))

        # 2) Personal data purpose change alone OR retention change alone ->
        # privacy-data-lifecycle across all 3 roles; ordinary logs excluded.
        ordinary_logs_neg = (
            "ordinary application or operational logs without personal or sensitive data"
        )
        for prof, role in (
            ("security-privacy-gate", "analysis-agent"),
            ("security-privacy-gate", "task-agent"),
            ("security-privacy-gate", "review-agent"),
            ("installed-client-change-builder", "task-agent"),
        ):
            with self.subTest(privacy_owner=(prof, role)):
                self.assertEqual(
                    ["privacy-data-lifecycle"],
                    select(prof, role, ["personal-data-purpose"]),
                )
                self.assertEqual(
                    ["privacy-data-lifecycle"],
                    select(prof, role, ["retention"]),
                )
                self.assertEqual(
                    [],
                    select(prof, role, [ordinary_logs_neg]),
                )
                self.assertEqual(
                    [],
                    select(
                        prof,
                        role,
                        ["personal-data-purpose", ordinary_logs_neg],
                    ),
                )

        # 3) Consumer compatibility proof -> contract-testing; handoff labels alone insufficient.
        compat_fact = (
            "prove provider consumer compatibility for an API event schema "
            "generated client or captured external behavior"
        )
        for role in ("analysis-agent", "task-agent"):
            with self.subTest(contract_testing_role=role):
                self.assertEqual([], select("integration-change-builder", role, ["accepted-brief"]))
                self.assertEqual([], select("integration-change-builder", role, ["integration-handoff"]))
                self.assertEqual(
                    [],
                    select("integration-change-builder", role, ["accepted-brief", "integration-handoff"]),
                )
                self.assertEqual(
                    ["contract-testing"],
                    select("integration-change-builder", role, [compat_fact]),
                )
                self.assertEqual(
                    ["contract-testing"],
                    select(
                        "integration-change-builder",
                        role,
                        ["accepted-brief", "integration-handoff", compat_fact],
                    ),
                )
        # Review owners in integration-handoff-artifact do not authorize contract-testing;
        # handoff labels never leak it, while quality-test-gate:review-agent authorizes it
        # as an open candidate.
        for review_owner in ("ai-code-review-refactor", "security-privacy-gate"):
            with self.subTest(contract_testing_review_owner=review_owner):
                self.assertNotIn(
                    "contract-testing",
                    select(review_owner, "review-agent", ["accepted-brief", "integration-handoff"]),
                )
                self.assertNotIn(
                    "contract-testing",
                    select(review_owner, "review-agent", [compat_fact]),
                )
        qtg_review = VALIDATION.layer3_selector_runtime_projection(
            authority,
            professional_skill="quality-test-gate",
            profile="review-agent",
            selection_owner="main-control-agent",
            exact_layer3=["contract-testing"],
        )
        self.assertEqual(["contract-testing"], qtg_review["exact_layer3"])

        # 4) Local concurrent write failure requiring transaction rollback ->
        # simultaneously selects concurrency-control AND transaction-consistency
        # WITHOUT cache, lease, or distributed signals, and WITHOUT pulling
        # distributed-workflow-consistency. Plus single-sided, retry-only, serial.
        local_conc = (
            "local concurrent write failure race lock or optimistic conflict"
        )
        local_tx = (
            "local transaction rollback or atomic multi-step write failure boundary"
        )
        for forbidden_term in ("cache", "lease", "distributed"):
            self.assertNotIn(forbidden_term, local_conc.casefold())
            self.assertNotIn(forbidden_term, local_tx.casefold())
        retry_only = "retry-replay-or-duplicate-side-effect"
        serial_conc_neg = (
            "serialized single-writer execution with no concurrent overlap or retry race"
        )
        serial_tx = (
            "serial read or write path with unchanged transaction boundaries and isolation"
        )
        serial_tx_neg = serial_tx + " and no atomicity or rollback question"
        for prof, role in (
            ("data-middleware-change-builder", "task-agent"),
            ("data-middleware-change-builder", "analysis-agent"),
            ("backend-change-builder", "task-agent"),
            ("engineering-change-analysis", "analysis-agent"),
        ):
            with self.subTest(local_conc_tx=(prof, role)):
                both = select(prof, role, [local_conc, local_tx])
                self.assertEqual({"concurrency-control", "transaction-consistency"}, set(both))
                self.assertNotIn("distributed-workflow-consistency", both)
                self.assertEqual(["concurrency-control"], select(prof, role, [local_conc]))
                self.assertEqual(["transaction-consistency"], select(prof, role, [local_tx]))
                self.assertEqual(
                    ["transaction-consistency"],
                    select(prof, role, [local_tx, serial_tx]),
                )
                self.assertEqual(["idempotency-retry-design"], select(prof, role, [retry_only]))
                self.assertEqual(
                    [],
                    select(prof, role, [local_conc, local_tx, serial_conc_neg, serial_tx_neg]),
                )

        # 5) Explicit read-only assessment of existing Android, iOS, or Linux desktop
        # mechanisms (permissions, keys, sessions) selects corresponding Domain without
        # fabricating changed-surface; mere platform mention is insufficient.
        ro_scope = "read-only-existing-mechanism-assessment"
        platform_ro_cases = (
            ("android-platform-extension", "Android", "exported component permission"),
            ("android-platform-extension", "Android", "keystore"),
            ("ios-ipados-platform-extension", "iOS/iPadOS", "entitlement"),
            ("ios-ipados-platform-extension", "iOS/iPadOS", "keychain"),
            ("ios-ipados-platform-extension", "iOS/iPadOS", "background session"),
            ("linux-desktop-platform-extension", "Linux graphical desktop", "desktop session"),
            ("linux-desktop-platform-extension", "Linux graphical desktop", "portal permission"),
            ("linux-desktop-platform-extension", "Linux graphical desktop", "keyring"),
        )
        for domain_name, trig, boundary in platform_ro_cases:
            for prof, role in (
                ("engineering-change-analysis", "analysis-agent"),
                ("ai-code-review-refactor", "review-agent"),
            ):
                with self.subTest(readonly_domain=(domain_name, boundary, prof, role)):
                    self.assertEqual(
                        [domain_name],
                        select(prof, role, [trig, boundary, ro_scope]),
                    )
                    self.assertEqual([], select(prof, role, [trig]))
                    self.assertEqual([], select(prof, role, [trig, ro_scope]))
                    self.assertEqual([], select(prof, role, [trig, boundary]))
            with self.subTest(task_rejects_readonly_without_change=(domain_name, boundary)):
                self.assertEqual(
                    [],
                    select("installed-client-change-builder", "task-agent", [trig, boundary, ro_scope]),
                )

        # 6) Diagnosis small slice vs known-at-entry complete local rules vs
        # discovered-later incremental supplementation, preserving diagnosis-only.
        with self.subTest(diagnosis_modes="small-slice-and-supplement"):
            diag_doc = (
                ROOT / "src/professional-skills/engineering-change-analysis/references/diagnosis-only.md"
            ).read_text(encoding="utf-8")
            self.assertIn("failure-diagnosis", diag_doc)
            self.assertIn("selectors/complete.json", diag_doc)
            self.assertIn("diagnosis-only", diag_doc)
            eca_proj = VALIDATION.layer3_selector_runtime_projection(
                authority,
                professional_skill="engineering-change-analysis",
                profile="analysis-agent",
                selection_owner="main-control-agent",
                exact_layer3=None,
            )
            fd_fact = "A failure has competing explanations or an unverified cause"
            small = VALIDATION.layer3_selector_runtime_selection_receipt(
                eca_proj, evidence_signals=[fd_fact], build_identity=build
            )
            self.assertEqual(["failure-diagnosis"], small["selected_layer3"])
            supplemented = VALIDATION.layer3_selector_runtime_selection_receipt(
                eca_proj,
                evidence_signals=[fd_fact, retry_only, local_conc, local_tx],
                build_identity=build,
            )
            self.assertEqual(
                {
                    "failure-diagnosis",
                    "idempotency-retry-design",
                    "concurrency-control",
                    "transaction-consistency",
                },
                set(supplemented["selected_layer3"]),
            )
            self.assertTrue(
                VALIDATION.layer3_selector_runtime_selection_receipt_errors(
                    small,
                    expected_owner="main-control-agent",
                    expected_profile="analysis-agent",
                    expected_professional="engineering-change-analysis",
                    expected_selection_kind="analysis-risk",
                    expected_selected_layer3=supplemented["selected_layer3"],
                    expected_build_identity=build,
                )
            )

    def test_l2_precondition_anti_collapse_and_positive_controls(self) -> None:
        authority = self._authority()
        build = "AAAAAAAAAAAAAAAAAAAAAA"
        # Precondition-only signals must not fire DTO, SDK, API, or reliability rules.
        misfire_checks = (
            ("data-api-contract-changer", "analysis-agent", ["accepted-brief"]),
            ("data-api-contract-changer", "task-agent", ["no-security-sink"]),
            ("integration-change-builder", "analysis-agent", ["accepted-brief"]),
            ("security-privacy-gate", "analysis-agent", ["propagated-boundary"]),
            ("security-privacy-gate", "task-agent", ["url-fetch"]),
            (
                "reliability-observability-gate",
                "analysis-agent",
                ["no-abuse-or-privacy-risk"],
            ),
            ("change-documentation-gate", "task-agent", ["no-security-verdict"]),
        )
        for prof, role, signals in misfire_checks:
            with self.subTest(misfire=(prof, role, signals)):
                proj = VALIDATION.layer3_selector_runtime_projection(
                    authority,
                    professional_skill=prof,
                    profile=role,
                    selection_owner="main-control-agent",
                    exact_layer3=None,
                )
                self.assertEqual(
                    [],
                    VALIDATION.layer3_selector_runtime_selection(
                        proj, evidence_signals=signals, build_identity=build
                    ),
                )

        # Ordinary documentation update reaches documentation-generation at Runtime
        doc_proj = VALIDATION.layer3_selector_runtime_projection(
            authority,
            professional_skill="change-documentation-gate",
            profile="task-agent",
            selection_owner="main-control-agent",
            exact_layer3=None,
        )
        doc_trigger = next(
            row["trigger_signals"][0]
            for row in FOUNDATION["foundation_skills"]
            if row["name"] == "documentation-generation"
        )
        self.assertEqual(
            ["documentation-generation"],
            VALIDATION.layer3_selector_runtime_selection(
                doc_proj, evidence_signals=[doc_trigger], build_identity=build
            ),
        )

        # Oracle positive controls: old-client compatibility, local concurrent
        # write + transaction rollback, ordinary docs update, alert-only observability.
        oracle_positives = (
            (
                "old-client-compat",
                "Analyze response payload compatibility for old clients.",
                "engineering-change-analysis",
                {"version-compatibility"},
                {"release-rollback"},
            ),
            (
                "local-concurrent-write-rollback",
                "Implement a backend service concurrent write fix with transaction rollback safety.",
                "backend-change-builder",
                {"concurrency-control", "transaction-consistency"},
                {"distributed-workflow-consistency"},
            ),
            (
                "ordinary-docs-update",
                "Update README and API usage guide for the new flag.",
                "change-documentation-gate",
                {"documentation-generation"},
                {"threat-modeling"},
            ),
            (
                "alert-only-observability",
                "Update the alert rule and prove alert delivery; degradation, fallback, and circuit breaking remain unchanged.",
                "reliability-observability-gate",
                {"observability"},
                {"degradation-circuit-breaking"},
            ),
        )
        for label, prompt, primary, req_l3, forbid_l3 in oracle_positives:
            with self.subTest(oracle_positive=label):
                out = ORACLE.route(
                    prompt,
                    main_execution={
                        "producer": "main-control-agent",
                        "task_id": f"l2-{label}",
                    },
                )
                rr = out["route_result"]
                self.assertEqual(primary, rr["primary_skill"])
                self.assertTrue(req_l3 <= set(rr["layer3_skills"]), rr)
                self.assertTrue(forbid_l3.isdisjoint(rr["layer3_skills"]), rr)


if __name__ == "__main__":
    unittest.main()
