"""Actual Profile, selected owner and exact nested Reference authorization."""
import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
from fixture_capsule_contract import FIXTURE_HOST_SKILLS_ROOT, FixtureCapsuleError, validate_and_render_fixture_capsule


class Layer3ReferenceTests(unittest.TestCase):
    def step(self):
        return dict(profile='review-agent', primary_skill='ai-code-review-refactor',
                    goal='Inspect changed failure behavior and reachable consumers.',
                    layer3_skills=['code-review'],
                    layer3_references=['references/layer3/code-review/references/finding-taxonomy.md'])

    def test_expanded_references_reach_exact_owners_and_reject_unselected_or_wrong_roles(self):
        # Independent assignments exercise role/owner authorization and Host paths.
        # They prove legal delivery, not a model's conditional-loading judgment.
        groups = {
            "java-jvm-professional-usage": ("backend-change-builder", "spring-runtime-wiring-and-advice scala-types-collections-and-effects"),
            "python-professional-usage": ("backend-change-builder", "asgi-request-resource-lifecycle django-orm-evaluation-and-transactions sqlalchemy-session-and-loading"),
            "test-strategy": ("quality-test-gate", "load-model-and-capacity-evidence"),
            "unit-testing": ("quality-test-gate", "generative-invariant-testing"),
            "ai-product-extension": ("backend-change-builder", "ai-evaluation-design-and-analysis llm-inference-performance ml-training-and-experiment-engineering rag-quality-and-retrieval-design"),
            "data-format-contract-usage": ("library-tool-product-builder", "incremental-stream-codecs"),
            "search-analytics-design": ("quality-test-gate", "experiment-decision-validity"),
            "commerce-fulfillment-extension": ("backend-change-builder", "reservation-fulfillment-and-return-transitions"),
            "game-simulation-extension": ("installed-client-change-builder", "scene-assets-and-save-migration simulation-clock-authority-and-replay"),
            "graphics-compute-extension": ("installed-client-change-builder", "cuda-hip-execution-and-memory metal-resource-synchronization vulkan-synchronization-and-layouts webgpu-device-and-render-contracts"),
            "hosted-app-extension": ("installed-client-change-builder", "browser-extension-lifecycle-and-messaging ide-extension-host-and-workspace mini-program-lifecycle-and-bridge"),
            "realtime-media-extension": ("installed-client-change-builder", "media-processing-completeness-and-seek timing-buffering-and-track-lifecycle"),
            "saas-product-extension": ("backend-change-builder", "subscription-entitlement-timelines usage-seats-and-corrections"),
            "scientific-computing-extension": ("library-tool-product-builder", "solver-validity-and-reproducibility"),
            "beam-professional-usage": ("backend-change-builder", "process-messages-and-supervision"),
            "dart-professional-usage": ("backend-change-builder", "async-streams-and-isolates"),
            "julia-professional-usage": ("library-tool-product-builder", "arrays-dispatch-and-randomness"),
            "numerical-correctness": ("library-tool-product-builder", "error-budget-and-oracles"),
            "php-professional-usage": ("backend-change-builder", "values-errors-and-worker-lifetime"),
            "r-professional-usage": ("library-tool-product-builder", "shape-missing-values-and-reproducibility"),
            "ruby-professional-usage": ("backend-change-builder", "dispatch-blocks-and-concurrency"),
        }
        for owner, (task_primary, names) in groups.items():
            for name in names.split():
                reference = f"references/layer3/{owner}/references/{name}.md"
                for role, primary in (
                    ("task-agent", task_primary),
                    ("analysis-agent", "quality-test-gate" if owner in {"unit-testing", "test-strategy"} else "engineering-change-analysis"),
                    ("review-agent", "quality-test-gate" if owner in {"unit-testing", "test-strategy", "search-analytics-design"} else "ai-code-review-refactor"),
                ):
                    with self.subTest(reference=reference, role=role):
                        step = dict(profile=role, primary_skill=primary, goal="Examine the assigned mechanism and its failure boundary.", layer3_skills=[owner], professional_references=[], layer3_references=[reference])
                        text = validate_and_render_fixture_capsule(step)
                        self.assertIn(str(FIXTURE_HOST_SKILLS_ROOT / primary / reference), text)
                        step["layer3_skills"] = []
                        with self.assertRaises(FixtureCapsuleError):
                            validate_and_render_fixture_capsule(step)
        for primary, names in {
            "frontend-change-builder": "react-render-effects-and-identity server-client-rendering-contracts vue-reactivity-and-effect-lifetime",
            "integration-change-builder": "mcp-protocol-contracts",
        }.items():
            for name in names.split():
                step = dict(profile="task-agent", primary_skill=primary, goal="Implement the bounded framework or protocol behavior.", layer3_skills=[], professional_references=[f"references/{name}.md"], layer3_references=[])
                self.assertIn(name, validate_and_render_fixture_capsule(step))
                step["profile"] = "review-agent"
                with self.assertRaises(FixtureCapsuleError):
                    validate_and_render_fixture_capsule(step)

    def test_selected_current_reference_is_rendered(self):
        self.assertIn('finding-taxonomy.md', validate_and_render_fixture_capsule(self.step()))

    def test_both_reference_owners_have_direct_host_paths(self):
        step = dict(profile='task-agent', primary_skill='repository-tooling-change-builder',
                    goal='Repair the generator.', layer3_skills=[], layer3_references=[],
                    professional_references=['references/generator-and-plugin-contracts.md'])
        rendered = validate_and_render_fixture_capsule(step)
        host_root = FIXTURE_HOST_SKILLS_ROOT / 'repository-tooling-change-builder'
        self.assertIn(str(host_root / 'SKILL.md'), rendered)
        self.assertIn(str(host_root / step['professional_references'][0]), rendered)
        nested = self.step()
        host_root = FIXTURE_HOST_SKILLS_ROOT / 'ai-code-review-refactor'
        rendered = validate_and_render_fixture_capsule(nested)
        self.assertIn(str(host_root / 'references/layer3/code-review.md'), rendered)
        self.assertIn(str(host_root / nested['layer3_references'][0]), rendered)

    def test_exact_layer3_does_not_imply_exact_references(self):
        step = self.step()
        del step['layer3_references']
        rendered = validate_and_render_fixture_capsule(step)
        self.assertIn('References unresolved', rendered)
        self.assertIn('references/runtime/reference-records/ai-code-review-refactor.json', rendered)
        self.assertIn('references/runtime/reference-records/code-review.json', rendered)
        self.assertNotIn('references/runtime/selector.json', rendered)
        self.assertIn('Read these owner partitions directly for Reference loading rules', rendered)
        step.update(professional_references=[], layer3_references=[])
        rendered = validate_and_render_fixture_capsule(step)
        self.assertIn('References exact: []', rendered)
        self.assertNotIn('References unresolved', rendered)

        # Absent layer3_skills key must remain unresolved, never default to [].
        unresolved_l3 = dict(
            profile='task-agent',
            primary_skill='backend-change-builder',
            goal='Fix null handling bug.',
            professional_references=[],
        )
        rendered_unres = validate_and_render_fixture_capsule(unresolved_l3)
        self.assertIn('Layer 3 unresolved: use selector', rendered_unres)
        self.assertIn('references/runtime/selector.json', rendered_unres)
        self.assertNotIn('Layer 3 exact: []', rendered_unres)

        # Partial unresolved layer3_references keeps known items and marks missing owners unresolved.
        partial = dict(
            profile='task-agent',
            primary_skill='data-middleware-change-builder',
            goal='Migrate schema with rollback safety.',
            layer3_skills=['transaction-consistency', 'release-rollback'],
            professional_references=[],
            layer3_references=['references/layer3/transaction-consistency/references/evidence-patterns.md'],
        )
        rendered_partial = validate_and_render_fixture_capsule(partial)
        self.assertIn('evidence-patterns.md', rendered_partial)
        self.assertIn('still unresolved: read release-rollback reference index', rendered_partial)
        self.assertIn('references/runtime/reference-records/release-rollback.json', rendered_partial)

    def test_explicit_host_root_remains_verbatim_and_unsafe_roots_fail(self):
        step = self.step()
        actual = Path('/actual-host/installed/ai-code-review-refactor')
        rendered = validate_and_render_fixture_capsule(step, professional_root=actual)
        self.assertIn(str(actual / 'SKILL.md'), rendered)
        self.assertNotIn(str(FIXTURE_HOST_SKILLS_ROOT), rendered)
        for unsafe in (Path('relative/ai-code-review-refactor'),
                       Path('/host/../ai-code-review-refactor'), Path('/host/wrong-primary')):
            with self.subTest(root=unsafe), self.assertRaises(FixtureCapsuleError):
                validate_and_render_fixture_capsule(step, professional_root=unsafe)

    def test_owner_must_be_selected(self):
        step = self.step(); step['layer3_skills'] = []
        with self.assertRaises(FixtureCapsuleError):
            validate_and_render_fixture_capsule(step)

    def test_missing_reference_is_rejected(self):
        step = self.step(); step['layer3_references'] = ['references/layer3/code-review/references/missing.md']
        with self.assertRaises(FixtureCapsuleError):
            validate_and_render_fixture_capsule(step)

    def test_reference_lists_reject_unknown_duplicate_and_malformed_values(self):
        for field in ('professional_references', 'layer3_references'):
            for value in ('references/checklist.md', {}, [None], ['references/missing.md'],
                          ['references/index.md'],
                          ['references/checklist.md', 'references/checklist.md']):
                step = self.step()
                step[field] = value
                with self.subTest(field=field, value=value), self.assertRaises(FixtureCapsuleError):
                    validate_and_render_fixture_capsule(step)

    def test_mode_contracts_and_read_only_boundaries_fail_closed(self):
        # Exact empty professional_references missing selected mode body is rejected.
        with self.assertRaises(FixtureCapsuleError):
            validate_and_render_fixture_capsule(dict(
                profile='analysis-agent',
                primary_skill='engineering-change-analysis',
                mode='source-backed-answer',
                goal='Answer owner question.',
                layer3_skills=[],
                professional_references=[],
                layer3_references=[],
            ))
        # Combining two mode-contracts is rejected.
        with self.assertRaises(FixtureCapsuleError):
            validate_and_render_fixture_capsule(dict(
                profile='analysis-agent',
                primary_skill='engineering-change-analysis',
                mode='source-backed-answer',
                goal='Answer owner question.',
                layer3_skills=[],
                professional_references=['references/source-backed-answer.md', 'references/diagnosis-only.md'],
                layer3_references=[],
            ))
        # snapshot-audit rejects diff-only checklist and requires snapshot-audit body when exact.
        with self.assertRaises(FixtureCapsuleError):
            validate_and_render_fixture_capsule(dict(
                profile='review-agent',
                primary_skill='ai-code-review-refactor',
                mode='snapshot-audit',
                goal='Audit fixed commit snapshot.',
                layer3_skills=[],
                professional_references=['references/snapshot-audit.md', 'references/checklist.md'],
                layer3_references=[],
            ))
        ok_snap = validate_and_render_fixture_capsule(dict(
            profile='review-agent',
            primary_skill='ai-code-review-refactor',
            mode='snapshot-audit',
            goal='Audit fixed commit snapshot.',
            layer3_skills=[],
            professional_references=['references/snapshot-audit.md'],
            layer3_references=[],
        ))
        self.assertIn('Mode: snapshot-audit', ok_snap)
        # analysis-agent and review-agent reject write_scope and post-edit validation.
        for bad_step in (
            dict(
                profile='analysis-agent',
                primary_skill='engineering-change-analysis',
                mode='source-backed-answer',
                goal='Answer owner question.',
                write_scope=['src/x.py'],
                layer3_skills=[],
                professional_references=['references/source-backed-answer.md'],
                layer3_references=[],
            ),
            dict(
                profile='review-agent',
                primary_skill='ai-code-review-refactor',
                mode='diff-review',
                goal='Review current diff.',
                validation='Run tests after final edit.',
                layer3_skills=[],
                professional_references=[],
                layer3_references=[],
            ),
        ):
            with self.subTest(role=bad_step['profile']), self.assertRaises(FixtureCapsuleError):
                validate_and_render_fixture_capsule(bad_step)

    def test_role_authorization_is_itemwise(self):
        step = dict(profile='review-agent', primary_skill='architecture-impact-reviewer',
                    goal='Inspect the module boundary.', layer3_skills=['architecture-style-selection'])
        with self.assertRaises(FixtureCapsuleError):
            validate_and_render_fixture_capsule(step)

    def test_duplicate_selection_is_rejected_at_multiple_cardinalities(self):
        for selection in (['code-review', 'code-review'], ['code-review'] * 4):
            step = self.step(); step['layer3_skills'] = selection
            with self.assertRaises(FixtureCapsuleError):
                validate_and_render_fixture_capsule(step)

    def test_reference_path_cannot_escape_or_load_catalog(self):
        for suffix in ('../SKILL.md', 'index.md', 'catalog.md', '/absolute.md'):
            step = self.step(); step['layer3_references'] = ['references/layer3/code-review/references/' + suffix]
            with self.assertRaises(FixtureCapsuleError):
                validate_and_render_fixture_capsule(step)

    def test_two_layer_body_trajectories_and_operational_boundaries(self):
        """Static delivery + simulated trajectory proof across analysis, task, and independent review.

        Real-host first-read behavior is unverified by this deterministic test
        and must not be inferred from simulated trajectory or receipt replay.
        """
        import validation_utils as vu

        found = vu.load_yaml_file(ROOT / "src/registry/foundation-skills.yaml")
        prof = vu.load_yaml_file(ROOT / "src/registry/professional-skills.yaml")
        dom = vu.load_yaml_file(ROOT / "src/registry/domain-skills.yaml")
        auth = vu.layer3_selector_authority(found, prof, dom)
        build_id = "AAECAwQFBgcICQoLDA0ODw"

        # 1. Analysis, Task, and Independent Review walking through BOTH
        # Professional Reference body AND Layer 3 Reference body (single-package
        # direct use + delegated resolved body separated from unresolved index handoff).
        two_layer_cases = (
            (
                "analysis-two-layer",
                dict(
                    profile="analysis-agent",
                    primary_skill="engineering-change-analysis",
                    mode="diagnosis-only",
                    goal="Diagnose repeated duplicate side-effect on retry.",
                    layer3_skills=["failure-diagnosis"],
                    professional_references=["references/diagnosis-only.md"],
                    layer3_references=[
                        "references/layer3/failure-diagnosis/references/evidence-freshness.md"
                    ],
                ),
                ["diagnosis-only.md", "failure-diagnosis/references/evidence-freshness.md"],
            ),
            (
                "task-two-layer",
                dict(
                    profile="task-agent",
                    primary_skill="reliability-observability-gate",
                    goal="Update alert rule and prove alert delivery end-to-end.",
                    layer3_skills=["observability"],
                    professional_references=["references/checklist.md"],
                    layer3_references=[
                        "references/layer3/observability/references/evidence-patterns.md"
                    ],
                ),
                ["checklist.md", "observability/references/evidence-patterns.md"],
            ),
            (
                "review-two-layer",
                dict(
                    profile="review-agent",
                    primary_skill="ai-code-review-refactor",
                    mode="diff-review",
                    goal="Independently review changed diff for reachable defects.",
                    layer3_skills=["code-review"],
                    professional_references=["references/checklist.md"],
                    layer3_references=[
                        "references/layer3/code-review/references/finding-taxonomy.md"
                    ],
                ),
                ["checklist.md", "code-review/references/finding-taxonomy.md"],
            ),
        )
        for label, resolved_step, required_bodies in two_layer_cases:
            with self.subTest(trajectory=label):
                # Single-package direct use: self-contained under skills/<primary>/
                pkg_root = ROOT / "skills" / resolved_step["primary_skill"]
                self.assertTrue((pkg_root / "SKILL.md").is_file())
                self.assertTrue(
                    (pkg_root / "references" / f"{resolved_step['profile']}.md").is_file()
                )
                self.assertTrue((pkg_root / "references/runtime/selector.json").is_file())
                # Unresolved index handoff is explicitly distinct from body-resolved delivery
                handoff_step = copy.deepcopy(resolved_step)
                del handoff_step["layer3_references"]
                handoff_rendered = validate_and_render_fixture_capsule(handoff_step)
                self.assertIn("References unresolved", handoff_rendered)
                self.assertNotIn(required_bodies[1], handoff_rendered)
                # Final resolved capsule delivers both Professional body and Layer 3 body
                resolved_rendered = validate_and_render_fixture_capsule(resolved_step)
                self.assertNotIn("References unresolved", resolved_rendered)
                for body_marker in required_bodies:
                    self.assertIn(body_marker, resolved_rendered)

        # 2. No-delegation fallback & independent-review boundary in Main prompt
        main_prompt = (
            ROOT / "src/control-prompts/main-control-agent.md"
        ).read_text(encoding="utf-8")
        self.assertIn("report the blocker and leave Main", main_prompt)
        self.assertIn("Self-checks do not constitute independent review", main_prompt)
        self.assertIn("Report unavailable independence", main_prompt)

        # 3. Invisible / escaped path rejected fail-closed
        with self.assertRaises(FixtureCapsuleError):
            validate_and_render_fixture_capsule(
                self.step(), professional_root=Path("/invisible/wrong-owner")
            )

        # 4. Reuse & context-compaction affected-only refresh: exact_references
        # skips index loading; invalidated input re-checks only affected owner.
        reused = validate_and_render_fixture_capsule(
            dict(
                profile="task-agent",
                primary_skill="reliability-observability-gate",
                goal="Reuse already-verified observability evidence after compaction; refresh only alert rule check.",
                layer3_skills=["observability"],
                professional_references=[],
                layer3_references=[
                    "references/layer3/observability/references/evidence-patterns.md"
                ],
            )
        )
        self.assertNotIn("References unresolved", reused)
        self.assertNotIn("references/runtime/selector.json", reused)
        self.assertIn("observability/references/evidence-patterns.md", reused)

        # 5. Four contrast tasks with structured facts, required/forbidden/optional sets
        # (a) Small copy edit: excludes unrelated coding/design guidance
        fe_proj = vu.layer3_selector_runtime_projection(
            auth,
            professional_skill="frontend-change-builder",
            profile="task-agent",
            selection_owner="main-control-agent",
            exact_layer3=None,
        )
        copy_selected = vu.layer3_selector_runtime_selection(
            fe_proj, evidence_signals=[], build_identity=build_id
        )
        self.assertEqual([], copy_selected)
        copy_capsule = validate_and_render_fixture_capsule(
            dict(
                profile="task-agent",
                primary_skill="frontend-change-builder",
                goal="Update submit button label copy only; behavior and design tokens unchanged.",
                layer3_skills=[],
                professional_references=[],
                layer3_references=[],
            )
        )
        self.assertIn("Layer 3 exact: []", copy_capsule)
        self.assertIn("References exact: []", copy_capsule)
        for forbidden in (
            "web-platform-professional-usage",
            "typescript-professional-usage",
            "design-system-rules",
            "interaction-state-modeling",
        ):
            self.assertNotIn(forbidden, copy_capsule)

        # (b) Partial-success & focus analysis only: requires interaction-state-modeling,
        # forbids design-system-rules.
        exp_proj = vu.layer3_selector_runtime_projection(
            auth,
            professional_skill="experience-impact-modeler",
            profile="analysis-agent",
            selection_owner="main-control-agent",
            exact_layer3=None,
        )
        ism_trigger = next(
            row["trigger_signals"][0]
            for row in found["foundation_skills"]
            if row["name"] == "interaction-state-modeling"
        )
        dsr_anti = next(
            row["anti_trigger_signals"][0]
            for row in found["foundation_skills"]
            if row["name"] == "design-system-rules"
        )
        exp_selected = vu.layer3_selector_runtime_selection(
            exp_proj,
            evidence_signals=[ism_trigger, dsr_anti],
            build_identity=build_id,
        )
        self.assertEqual(["interaction-state-modeling"], exp_selected)
        exp_capsule = validate_and_render_fixture_capsule(
            dict(
                profile="analysis-agent",
                primary_skill="experience-impact-modeler",
                goal="Analyze partial-success and focus restoration states; design tokens are settled.",
                layer3_skills=exp_selected,
                professional_references=[],
                layer3_references=[
                    "references/layer3/interaction-state-modeling/references/state-distinction-and-outcome-patterns.md",
                    "references/layer3/interaction-state-modeling/references/state-accessibility-evidence.md",
                ],
            )
        )
        self.assertIn("state-distinction-and-outcome-patterns.md", exp_capsule)
        self.assertIn("state-accessibility-evidence.md", exp_capsule)
        self.assertNotIn("design-system-rules", exp_capsule)

        # (c) Alert-only change + prove alert delivery: requires observability +
        # evidence-patterns.md, forbids degradation-circuit-breaking.
        rel_proj = vu.layer3_selector_runtime_projection(
            auth,
            professional_skill="reliability-observability-gate",
            profile="task-agent",
            selection_owner="main-control-agent",
            exact_layer3=None,
        )
        obs_trigger = next(
            row["trigger_signals"][0]
            for row in found["foundation_skills"]
            if row["name"] == "observability"
        )
        deg_anti = next(
            row["anti_trigger_signals"][0]
            for row in found["foundation_skills"]
            if row["name"] == "degradation-circuit-breaking"
        )
        rel_selected = vu.layer3_selector_runtime_selection(
            rel_proj,
            evidence_signals=[obs_trigger, deg_anti],
            build_identity=build_id,
        )
        self.assertEqual(["observability"], rel_selected)
        rel_capsule = validate_and_render_fixture_capsule(
            dict(
                profile="task-agent",
                primary_skill="reliability-observability-gate",
                goal="Update alert rule and prove alert delivery; circuit breaking unchanged.",
                layer3_skills=rel_selected,
                professional_references=[],
                layer3_references=[
                    "references/layer3/observability/references/evidence-patterns.md"
                ],
            )
        )
        self.assertIn("observability/references/evidence-patterns.md", rel_capsule)
        self.assertNotIn("degradation-circuit-breaking", rel_capsule)

        # (d) Retry failure discovering concurrent writes & transaction boundary
        # mid-diagnosis: incrementally adds guidance while keeping diagnosis-only mode.
        eca_proj = vu.layer3_selector_runtime_projection(
            auth,
            professional_skill="engineering-change-analysis",
            profile="analysis-agent",
            selection_owner="main-control-agent",
            exact_layer3=None,
        )
        fd_trigger = next(
            row["trigger_signals"][0]
            for row in found["foundation_skills"]
            if row["name"] == "failure-diagnosis"
        )
        initial_receipt = vu.layer3_selector_runtime_selection_receipt(
            eca_proj, evidence_signals=[fd_trigger], build_identity=build_id
        )
        self.assertEqual(["failure-diagnosis"], initial_receipt["selected_layer3"])
        updated_receipt = vu.layer3_selector_runtime_selection_receipt(
            eca_proj,
            evidence_signals=[
                fd_trigger,
                "retry-replay-or-duplicate-side-effect",
                "cache-stampede-or-lease-stale-ownership",
                "distributed-effect-change",
            ],
            build_identity=build_id,
        )
        self.assertEqual(
            {
                "failure-diagnosis",
                "idempotency-retry-design",
                "concurrency-control",
                "transaction-consistency",
            },
            set(updated_receipt["selected_layer3"]),
        )
        # Prior receipt cannot validate against revised Layer 3 selection
        self.assertTrue(
            vu.layer3_selector_runtime_selection_receipt_errors(
                initial_receipt,
                expected_owner="main-control-agent",
                expected_profile="analysis-agent",
                expected_professional="engineering-change-analysis",
                expected_selection_kind="analysis-risk",
                expected_selected_layer3=updated_receipt["selected_layer3"],
                expected_build_identity=build_id,
            )
        )
        self.assertEqual(
            [],
            vu.layer3_selector_runtime_selection_receipt_errors(
                updated_receipt,
                expected_owner="main-control-agent",
                expected_profile="analysis-agent",
                expected_professional="engineering-change-analysis",
                expected_selection_kind="analysis-risk",
                expected_selected_layer3=updated_receipt["selected_layer3"],
                expected_build_identity=build_id,
            ),
        )
        diag_capsule = validate_and_render_fixture_capsule(
            dict(
                profile="analysis-agent",
                primary_skill="engineering-change-analysis",
                mode="diagnosis-only",
                goal="Continue retry diagnosis after discovering concurrent writes across transaction boundary.",
                layer3_skills=updated_receipt["selected_layer3"],
                professional_references=["references/diagnosis-only.md"],
                layer3_references=[
                    "references/layer3/failure-diagnosis/references/evidence-freshness.md",
                    "references/layer3/idempotency-retry-design/references/evidence-patterns.md",
                    "references/layer3/concurrency-control/references/evidence-patterns.md",
                    "references/layer3/transaction-consistency/references/evidence-patterns.md",
                ],
            )
        )
        self.assertIn("Mode: diagnosis-only", diag_capsule)
        self.assertIn("diagnosis-only.md", diag_capsule)
        self.assertNotIn("implementation-preparation.md", diag_capsule)
        self.assertNotIn("source-backed-answer.md", diag_capsule)
        for req in (
            "idempotency-retry-design/references/evidence-patterns.md",
            "concurrency-control/references/evidence-patterns.md",
            "transaction-consistency/references/evidence-patterns.md",
        ):
            self.assertIn(req, diag_capsule)


if __name__ == '__main__':
    unittest.main()
