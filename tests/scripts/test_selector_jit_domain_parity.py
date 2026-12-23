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
        found_by_name = {
            row["name"]: row for row in FOUNDATION["foundation_skills"]
        }
        # All 7 L1 pairs must support left-only, right-only, both, neither,
        # and reject illegal unauthorized combinations at Runtime.
        seven_pairs = (
            (
                "experience-impact-modeler",
                "analysis-agent",
                "interaction-state-modeling",
                "design-system-rules",
                "observability",
            ),
            (
                "engineering-change-analysis",
                "analysis-agent",
                "consumer-impact-analysis",
                "failure-contract-design",
                "design-system-rules",
            ),
            (
                "delivery-release-gate",
                "analysis-agent",
                "release-rollback",
                "version-compatibility",
                "threat-modeling",
            ),
            (
                "reliability-observability-gate",
                "analysis-agent",
                "degradation-circuit-breaking",
                "observability",
                "web-security",
            ),
            (
                "security-privacy-gate",
                "analysis-agent",
                "threat-modeling",
                "web-security",
                "design-system-rules",
            ),
            (
                "security-privacy-gate",
                "analysis-agent",
                "permission-boundary-modeling",
                "tenant-isolation",
                "observability",
            ),
            (
                "security-privacy-gate",
                "analysis-agent",
                "secret-configuration-security",
                "cryptography-key-lifecycle",
                "release-rollback",
            ),
        )
        for prof, role, left, right, illegal in seven_pairs:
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
                l_pos = found_by_name[left]["trigger_signals"][0]
                r_pos = found_by_name[right]["trigger_signals"][0]
                l_neg = found_by_name[left]["anti_trigger_signals"][0]
                r_neg = found_by_name[right]["anti_trigger_signals"][0]
                # Left only
                self.assertEqual(
                    [left],
                    VALIDATION.layer3_selector_runtime_selection(
                        proj, evidence_signals=[l_pos], build_identity=build
                    ),
                )
                # Right only
                self.assertEqual(
                    [right],
                    VALIDATION.layer3_selector_runtime_selection(
                        proj, evidence_signals=[r_pos], build_identity=build
                    ),
                )
                # Both
                self.assertEqual(
                    [left, right],
                    VALIDATION.layer3_selector_runtime_selection(
                        proj,
                        evidence_signals=[l_pos, r_pos],
                        build_identity=build,
                    ),
                )
                # Neither (empty or both negated)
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
                # Member-scoped negation drops only that member
                self.assertEqual(
                    [left],
                    VALIDATION.layer3_selector_runtime_selection(
                        proj,
                        evidence_signals=[l_pos, r_pos, r_neg],
                        build_identity=build,
                    ),
                )
                # Illegal unauthorized combination fails closed
                with self.assertRaises(VALIDATION.ValidationProblem):
                    VALIDATION.layer3_selector_runtime_projection(
                        authority,
                        professional_skill=prof,
                        profile=role,
                        selection_owner="main-control-agent",
                        exact_layer3=[left, illegal],
                    )

        # Verify all 15 previously whole-group-unexpressible cases in cases.yaml
        # are expressible (0 forced siblings) and replayable on exact_layer3=None.
        cases_by_id = {
            row["id"]: row
            for row in VALIDATION.load_yaml_file(
                ROOT / "evals/routing/cases.yaml"
            )["cases"]
        }
        previously_unexpressible = (
            "high-risk-multi-task",
            "experience-analysis",
            "experience-design-analysis",
            "data-migration",
            "security",
            "iot-anti-cloud-only-no-firmware-physical",
            "t2b-preparation-tenant-authorization",
            "t2b-dedicated-tenant-authorization-analysis",
            "t2c-review-security-tenant-auth-diff",
            "t2c-review-regression-security-risk",
            "t2c-preparation-security-risk",
            "t2c-repair-security-material-logging-none",
            "t2c-repair-security-material-release-out-of-scope",
            "external-integration-consumer-only",
            "external-integration-failure-only",
        )
        for case_id in previously_unexpressible:
            with self.subTest(unexpressible_case=case_id):
                exp = cases_by_id[case_id]["expected"]
                proj = VALIDATION.layer3_selector_runtime_projection(
                    authority,
                    professional_skill=exp["primary_skill"],
                    profile=exp["profile"],
                    selection_owner="main-control-agent",
                    exact_layer3=None,
                )
                expected_set = set(exp["layer3_skills"])
                self.assertTrue(expected_set <= set(proj["authorized_layer3"]))
                # Zero selector rule forces an unwanted sibling
                for rec in proj["selectors"]:
                    sl = set(rec["selectable_layer3"])
                    if sl & expected_set:
                        self.assertTrue(sl <= expected_set)
                # Replay selector-covered members with independent evidence
                selector_by_l3 = {
                    rec["selectable_layer3"][0]: rec
                    for rec in proj["selectors"]
                    if len(rec["selectable_layer3"]) == 1
                }
                covered = [
                    item for item in exp["layer3_skills"] if item in selector_by_l3
                ]
                self.assertTrue(covered)
                evidence: list[str] = []
                for item in covered:
                    for grp in selector_by_l3[item]["positive_signal_groups"]:
                        if grp[0] not in evidence:
                            evidence.append(grp[0])
                selected = VALIDATION.layer3_selector_runtime_selection(
                    proj, evidence_signals=evidence, build_identity=build
                )
                self.assertEqual(set(covered), set(selected))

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
