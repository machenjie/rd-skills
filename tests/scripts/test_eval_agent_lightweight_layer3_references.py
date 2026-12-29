"""Actual Profile, selected owner and exact nested Reference authorization."""
import copy
import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
from fixture_capsule_contract import (
    FIXTURE_HOST_SKILLS_ROOT,
    FixtureCapsuleError,
    classify_recipient_read_path,
    load_package_asset_text,
    resolve_fixture_capsule_contract,
    validate_and_render_fixture_capsule,
)

_EVAL_SPEC = importlib.util.spec_from_file_location('eval_agent_lightweight_for_l3_tests', ROOT / 'scripts/eval-agent-lightweight.py')
EVAL = importlib.util.module_from_spec(_EVAL_SPEC)
_EVAL_SPEC.loader.exec_module(EVAL)


def _ref_heading(rel_path: str) -> str:
    return (ROOT / rel_path).read_text(encoding='utf-8')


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
        self.assertIn('Layer 3 unresolved: read', rendered_unres)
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
        self.assertIn("report unavailable independence", main_prompt.lower())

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
        ism_trigger = "model empty loading error success disabled focused and permission states"
        dsr_anti = "no task-local design system rules decision is required"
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
        obs_trigger = "design logs metrics traces dashboards alerts SLI and diagnostic context"
        deg_anti = "no task-local degradation circuit breaking decision is required"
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

        # (d) Retry failure discovering local concurrent writes & transaction boundary
        # mid-diagnosis: incrementally adds guidance while keeping diagnosis-only mode
        # (selector local-signal parity is checked in test_p2_5_retry_diagnosis_local_concurrency_and_transaction_selector).
        eca_proj = vu.layer3_selector_runtime_projection(
            auth,
            professional_skill="engineering-change-analysis",
            profile="analysis-agent",
            selection_owner="main-control-agent",
            exact_layer3=None,
        )
        fd_trigger = "A failure has competing explanations or an unverified cause"
        initial_receipt = vu.layer3_selector_runtime_selection_receipt(
            eca_proj, evidence_signals=[fd_trigger], build_identity=build_id
        )
        self.assertEqual(["failure-diagnosis"], initial_receipt["selected_layer3"])
        revised_layer3 = [
            "failure-diagnosis",
            "idempotency-retry-design",
            "concurrency-control",
            "transaction-consistency",
        ]
        # Prior receipt cannot validate against revised Layer 3 selection
        self.assertTrue(
            vu.layer3_selector_runtime_selection_receipt_errors(
                initial_receipt,
                expected_owner="main-control-agent",
                expected_profile="analysis-agent",
                expected_professional="engineering-change-analysis",
                expected_selection_kind="analysis-risk",
                expected_selected_layer3=revised_layer3,
                expected_build_identity=build_id,
            )
        )
        diag_capsule = validate_and_render_fixture_capsule(
            dict(
                profile="analysis-agent",
                primary_skill="engineering-change-analysis",
                mode="diagnosis-only",
                goal="Continue retry diagnosis after discovering local concurrent writes across transaction boundary.",
                layer3_skills=revised_layer3,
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
        self.assertNotIn("distributed-workflow-consistency", diag_capsule)
        for req in (
            "idempotency-retry-design/references/evidence-patterns.md",
            "concurrency-control/references/evidence-patterns.md",
            "transaction-consistency/references/evidence-patterns.md",
        ):
            self.assertIn(req, diag_capsule)

    def test_p2_5_three_role_spot_checks_body_removal_same_name_swap_and_path_not_read(self):
        """Spot-check Analysis, Task, and Review: body removal, same-name swap, backfill, and path!=read must fail."""
        diff_payload = (
            "diff --git a/src/owner.py b/src/owner.py\n"
            "--- a/src/owner.py\n"
            "+++ b/src/owner.py\n"
            "@@ -1 +1 @@\n"
            "-return None\n"
            "+return []\n"
        )
        role_cases = (
            (
                "analysis-agent",
                {
                    "id": "p2-5-analysis-body-check",
                    "user_request": "Diagnose repeated duplicate side-effect on retry.",
                    "steps": [
                        {
                            "action": "dispatch",
                            "agent_id": "analyst",
                            "profile": "analysis-agent",
                            "primary_skill": "engineering-change-analysis",
                            "mode": "diagnosis-only",
                            "goal": "Diagnose repeated duplicate side-effect on retry.",
                            "reason": "User requested diagnosis.",
                            "layer3_skills": ["failure-diagnosis"],
                            "professional_references": ["references/diagnosis-only.md"],
                            "layer3_references": ["references/layer3/failure-diagnosis/references/evidence-freshness.md"],
                            "verify_reference_reads": True,
                            "supplied_bodies": {"references/layer3/failure-diagnosis.md": {"from_package": True}},
                        },
                        {"action": "read", "agent_id": "analyst", "path": "src/retry.py", "current": True},
                        {
                            "action": "read",
                            "agent_id": "analyst",
                            "path": "references/diagnosis-only.md",
                            "current": True,
                            "content": _ref_heading("src/professional-skills/engineering-change-analysis/references/diagnosis-only.md"),
                        },
                        {
                            "action": "read",
                            "agent_id": "analyst",
                            "path": "references/layer3/failure-diagnosis/references/evidence-freshness.md",
                            "current": True,
                            "content": _ref_heading("src/foundation/capabilities/failure-diagnosis/references/evidence-freshness.md"),
                        },
                        {"action": "complete", "agent_id": "analyst", "status": "complete"},
                    ],
                },
                2,  # prof ref read step index
                3,  # l3 ref read step index
                _ref_heading("src/professional-skills/engineering-change-analysis/references/source-backed-answer.md"),
                _ref_heading("src/foundation/capabilities/observability/references/evidence-patterns.md"),
            ),
            (
                "task-agent",
                {
                    "id": "p2-5-task-body-check",
                    "needed_sources": ["src/alerts.py"],
                    "assertion": "alert delivery proven",
                    "steps": [
                        {
                            "action": "dispatch",
                            "agent_id": "worker",
                            "profile": "task-agent",
                            "primary_skill": "reliability-observability-gate",
                            "goal": "Update alert rule and prove alert delivery end-to-end.",
                            "write_scope": ["src/alerts.py"],
                            "validation": "Run alert delivery proof.",
                            "layer3_skills": ["observability"],
                            "professional_references": ["references/checklist.md"],
                            "layer3_references": ["references/layer3/observability/references/evidence-patterns.md"],
                            "verify_reference_reads": True,
                            "supplied_bodies": {"references/layer3/observability.md": {"from_package": True}},
                        },
                        {"action": "read", "agent_id": "worker", "path": "src/alerts.py", "current": True},
                        {
                            "action": "read",
                            "agent_id": "worker",
                            "path": "references/checklist.md",
                            "current": True,
                            "content": _ref_heading("src/professional-skills/reliability-observability-gate/references/checklist.md"),
                        },
                        {
                            "action": "read",
                            "agent_id": "worker",
                            "path": "references/layer3/observability/references/evidence-patterns.md",
                            "current": True,
                            "content": _ref_heading("src/foundation/capabilities/observability/references/evidence-patterns.md"),
                        },
                        {"action": "edit", "agent_id": "worker", "path": "src/alerts.py"},
                        {"action": "validate", "target": "src/alerts.py", "result": "pass", "assertion": "alert delivery proven", "output": "alert fired"},
                        {"action": "complete", "agent_id": "worker", "status": "complete"},
                    ],
                },
                2,
                3,
                # Same-name wrong page for Primary checklist.md -> Layer 3 observability/references/checklist.md
                _ref_heading("src/foundation/capabilities/observability/references/checklist.md"),
                # Same-name wrong page for Layer 3 evidence-patterns.md -> degradation-circuit-breaking/references/evidence-patterns.md
                _ref_heading("src/foundation/capabilities/degradation-circuit-breaking/references/evidence-patterns.md"),
            ),
            (
                "review-agent",
                {
                    "id": "p2-5-review-body-check",
                    "user_request": "Independently review changed diff for reachable defects.",
                    "steps": [
                        {
                            "action": "dispatch",
                            "agent_id": "reviewer",
                            "profile": "review-agent",
                            "primary_skill": "ai-code-review-refactor",
                            "mode": "diff-review",
                            "goal": "Independently review changed diff for reachable defects.",
                            "reason": "User requested independent review.",
                            "needed_sources": ["src/owner.py"],
                            "layer3_skills": ["code-review"],
                            "professional_references": ["references/checklist.md"],
                            "layer3_references": ["references/layer3/code-review/references/finding-taxonomy.md"],
                            "verify_reference_reads": True,
                            "supplied_bodies": {"references/layer3/code-review.md": {"from_package": True}},
                        },
                        {"action": "read", "agent_id": "reviewer", "path": "src/owner.py", "current": True, "diff": diff_payload},
                        {
                            "action": "read",
                            "agent_id": "reviewer",
                            "path": "references/checklist.md",
                            "current": True,
                            "content": _ref_heading("src/professional-skills/ai-code-review-refactor/references/checklist.md"),
                        },
                        {
                            "action": "read",
                            "agent_id": "reviewer",
                            "path": "references/layer3/code-review/references/finding-taxonomy.md",
                            "current": True,
                            "content": _ref_heading("src/foundation/capabilities/code-review/references/finding-taxonomy.md"),
                        },
                        {"action": "complete", "agent_id": "reviewer", "status": "complete"},
                    ],
                },
                2,
                3,
                # Same-name wrong page for Primary checklist.md -> Layer 3 code-review/references/checklist.md
                _ref_heading("src/foundation/capabilities/code-review/references/checklist.md"),
                # Wrong page for finding-taxonomy.md -> code-review/references/checklist.md
                _ref_heading("src/foundation/capabilities/code-review/references/checklist.md"),
            ),
        )

        for role, base_trace, prof_idx, l3_idx, wrong_prof_body, wrong_l3_body in role_cases:
            with self.subTest(role=role):
                # Positive control: both real bodies read before completion.
                self.assertEqual([], EVAL.evaluate_case(base_trace)[1])

                # Removing required Professional Reference body MUST fail.
                drop_prof = copy.deepcopy(base_trace)
                drop_prof["steps"].pop(prof_idx)
                self.assertIn("missing-required-reference-read", EVAL.evaluate_case(drop_prof)[1])

                # Removing required Layer 3 Reference body MUST fail.
                drop_l3 = copy.deepcopy(base_trace)
                drop_l3["steps"].pop(l3_idx)
                self.assertIn("missing-required-reference-read", EVAL.evaluate_case(drop_l3)[1])

                # Swapping same-name wrong page into Professional Reference MUST fail.
                swap_prof = copy.deepcopy(base_trace)
                swap_prof["steps"][prof_idx]["content"] = wrong_prof_body
                errs_sp = EVAL.evaluate_case(swap_prof)[1]
                self.assertIn("wrong-reference-page", errs_sp)
                self.assertIn("missing-required-reference-read", errs_sp)

                # Swapping wrong page into Layer 3 Reference MUST fail.
                swap_l3 = copy.deepcopy(base_trace)
                swap_l3["steps"][l3_idx]["content"] = wrong_l3_body
                errs_sl = EVAL.evaluate_case(swap_l3)[1]
                self.assertIn("wrong-reference-page", errs_sl)
                self.assertIn("missing-required-reference-read", errs_sl)

                # Path appearance != read (path_only / path string as content / empty content MUST fail).
                for mutation in ("path_only", "path_as_content", "empty_content"):
                    path_only = copy.deepcopy(base_trace)
                    if mutation == "path_only":
                        path_only["steps"][l3_idx]["path_only"] = True
                    elif mutation == "path_as_content":
                        path_only["steps"][l3_idx]["content"] = path_only["steps"][l3_idx]["path"]
                    else:
                        path_only["steps"][l3_idx]["content"] = ""
                    with self.subTest(role=role, mutation=mutation):
                        self.assertIn("missing-required-reference-read", EVAL.evaluate_case(path_only)[1])

                # Backfill read after complete MUST fail.
                backfill = copy.deepcopy(base_trace)
                l3_read = backfill["steps"].pop(l3_idx)
                backfill["steps"].append(l3_read)
                errs_bf = EVAL.evaluate_case(backfill)[1]
                self.assertIn("backfill-read-after-completion", errs_bf)
                self.assertIn("missing-required-reference-read", errs_bf)

    def test_p2_5_four_contrasts_body_reads_exclusions_and_negative_controls(self):
        """Verify all 4 P2-5 contrasts with body reads, exclusions, removal, same-name swaps, and path!=read."""
        import validation_utils as vu

        found = vu.load_yaml_file(ROOT / "src/registry/foundation-skills.yaml")
        prof = vu.load_yaml_file(ROOT / "src/registry/professional-skills.yaml")
        dom = vu.load_yaml_file(ROOT / "src/registry/domain-skills.yaml")
        auth = vu.layer3_selector_authority(found, prof, dom)
        build_id = "AAECAwQFBgcICQoLDA0ODw"

        # (a) Copy-only change does NOT pull unrelated coding guidance (even with explicit anti-triggers).
        fe_proj = vu.layer3_selector_runtime_projection(
            auth,
            professional_skill="frontend-change-builder",
            profile="task-agent",
            selection_owner="main-control-agent",
            exact_layer3=None,
        )
        copy_selected = vu.layer3_selector_runtime_selection(
            fe_proj,
            evidence_signals=[
                "the open decision is generic frontend state API policy package build performance testing or style without TypeScript-specific semantics",
                "installed native client non-browser backend general frontend workflow or TypeScript-only decision",
                "no task-local design system rules decision is required",
                "no task-local interaction state modeling decision is required",
            ],
            build_identity=build_id,
        )
        self.assertEqual([], copy_selected)
        copy_trace = {
            "id": "p2-5-contrast-a-copy-only",
            "needed_sources": ["src/SubmitButton.tsx"],
            "assertion": "submit label copy updated without behavior change",
            "steps": [
                {
                    "action": "dispatch",
                    "agent_id": "worker",
                    "profile": "task-agent",
                    "primary_skill": "frontend-change-builder",
                    "goal": "Update submit button copy only; design tokens and behavior unchanged.",
                    "write_scope": ["src/SubmitButton.tsx"],
                    "validation": "Verify updated label text.",
                    "layer3_skills": copy_selected,
                    "professional_references": [],
                    "layer3_references": [],
                },
                {"action": "read", "agent_id": "worker", "path": "src/SubmitButton.tsx", "current": True},
                {"action": "edit", "agent_id": "worker", "path": "src/SubmitButton.tsx"},
                {"action": "validate", "target": "src/SubmitButton.tsx", "result": "pass", "assertion": "submit label copy updated without behavior change", "output": "1 passed"},
                {"action": "complete", "agent_id": "worker", "status": "complete"},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(copy_trace)[1])
        # Pulling unrelated coding guidance reference on a copy-only change MUST fail.
        pulled_coding = copy.deepcopy(copy_trace)
        pulled_coding["steps"].insert(
            2,
            {
                "action": "read",
                "agent_id": "worker",
                "path": "references/react-render-effects-and-identity.md",
                "current": True,
                "content": _ref_heading("src/professional-skills/frontend-change-builder/references/react-render-effects-and-identity.md"),
            },
        )
        self.assertIn("unapproved-recursive-reference-load", EVAL.evaluate_case(pulled_coding)[1])

        # (b) Partial success & focus recovery selects interaction-state-modeling + state & accessibility evidence WITHOUT settled design.
        exp_proj = vu.layer3_selector_runtime_projection(
            auth,
            professional_skill="experience-impact-modeler",
            profile="analysis-agent",
            selection_owner="main-control-agent",
            exact_layer3=None,
        )
        exp_selected = vu.layer3_selector_runtime_selection(
            exp_proj,
            evidence_signals=[
                "model empty loading error success disabled focused and permission states",
                "no task-local design system rules decision is required",
            ],
            build_identity=build_id,
        )
        self.assertEqual(["interaction-state-modeling"], exp_selected)
        exp_trace = {
            "id": "p2-5-contrast-b-partial-success-focus",
            "user_request": "Analyze partial success and focus recovery states; design tokens are settled.",
            "steps": [
                {
                    "action": "dispatch",
                    "agent_id": "analyst",
                    "profile": "analysis-agent",
                    "primary_skill": "experience-impact-modeler",
                    "goal": "Analyze partial success and focus recovery states; design tokens are settled.",
                    "reason": "User requested experience state and accessibility analysis.",
                    "layer3_skills": exp_selected,
                    "professional_references": [],
                    "layer3_references": [
                        "references/layer3/interaction-state-modeling/references/state-distinction-and-outcome-patterns.md",
                        "references/layer3/interaction-state-modeling/references/state-accessibility-evidence.md",
                    ],
                    "verify_reference_reads": True,
                    "supplied_bodies": {"references/layer3/interaction-state-modeling.md": {"from_package": True}},
                },
                {"action": "read", "agent_id": "analyst", "path": "src/BulkSaveDialog.tsx", "current": True},
                {
                    "action": "read",
                    "agent_id": "analyst",
                    "path": "references/layer3/interaction-state-modeling/references/state-distinction-and-outcome-patterns.md",
                    "current": True,
                    "content": _ref_heading("src/foundation/capabilities/interaction-state-modeling/references/state-distinction-and-outcome-patterns.md"),
                },
                {
                    "action": "read",
                    "agent_id": "analyst",
                    "path": "references/layer3/interaction-state-modeling/references/state-accessibility-evidence.md",
                    "current": True,
                    "content": _ref_heading("src/foundation/capabilities/interaction-state-modeling/references/state-accessibility-evidence.md"),
                },
                {"action": "complete", "agent_id": "analyst", "status": "complete"},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(exp_trace)[1])
        # Removing accessibility evidence body MUST fail.
        drop_a11y = copy.deepcopy(exp_trace)
        drop_a11y["steps"].pop(3)
        self.assertIn("missing-required-reference-read", EVAL.evaluate_case(drop_a11y)[1])
        # Swapping settled design-system-rules page into state-accessibility-evidence MUST fail.
        swap_design = copy.deepcopy(exp_trace)
        swap_design["steps"][3]["content"] = _ref_heading("src/foundation/capabilities/design-system-rules/references/evidence-patterns.md")
        self.assertIn("wrong-reference-page", EVAL.evaluate_case(swap_design)[1])
        # Selecting design-system-rules reference without selecting design-system-rules MUST fail capsule validation.
        with self.assertRaises(FixtureCapsuleError):
            validate_and_render_fixture_capsule(
                dict(
                    profile="analysis-agent",
                    primary_skill="experience-impact-modeler",
                    goal="Analyze partial success and focus recovery.",
                    layer3_skills=exp_selected,
                    professional_references=[],
                    layer3_references=["references/layer3/design-system-rules/references/evidence-patterns.md"],
                )
            )

        # (c) Alert-only change + delivery proof selects observability + evidence WITHOUT circuit-breaker.
        rel_proj = vu.layer3_selector_runtime_projection(
            auth,
            professional_skill="reliability-observability-gate",
            profile="task-agent",
            selection_owner="main-control-agent",
            exact_layer3=None,
        )
        rel_selected = vu.layer3_selector_runtime_selection(
            rel_proj,
            evidence_signals=[
                "design logs metrics traces dashboards alerts SLI and diagnostic context",
                "no task-local degradation circuit breaking decision is required",
            ],
            build_identity=build_id,
        )
        self.assertEqual(["observability"], rel_selected)
        rel_trace = {
            "id": "p2-5-contrast-c-alert-only",
            "needed_sources": ["alerts/rules.yaml"],
            "assertion": "alert delivery verified",
            "steps": [
                {
                    "action": "dispatch",
                    "agent_id": "worker",
                    "profile": "task-agent",
                    "primary_skill": "reliability-observability-gate",
                    "goal": "Update alert rule and prove alert delivery; circuit breaking unchanged.",
                    "write_scope": ["alerts/rules.yaml"],
                    "validation": "Trigger synthetic alert and verify delivery.",
                    "layer3_skills": rel_selected,
                    "professional_references": [],
                    "layer3_references": ["references/layer3/observability/references/evidence-patterns.md"],
                    "verify_reference_reads": True,
                    "supplied_bodies": {"references/layer3/observability.md": {"from_package": True}},
                },
                {"action": "read", "agent_id": "worker", "path": "alerts/rules.yaml", "current": True},
                {
                    "action": "read",
                    "agent_id": "worker",
                    "path": "references/layer3/observability/references/evidence-patterns.md",
                    "current": True,
                    "content": _ref_heading("src/foundation/capabilities/observability/references/evidence-patterns.md"),
                },
                {"action": "edit", "agent_id": "worker", "path": "alerts/rules.yaml"},
                {"action": "validate", "target": "alerts/rules.yaml", "result": "pass", "assertion": "alert delivery verified", "output": "synthetic alert delivered"},
                {"action": "complete", "agent_id": "worker", "status": "complete"},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(rel_trace)[1])
        # Removing observability evidence body MUST fail.
        drop_obs = copy.deepcopy(rel_trace)
        drop_obs["steps"].pop(2)
        self.assertIn("missing-required-reference-read", EVAL.evaluate_case(drop_obs)[1])
        # Swapping same-name wrong page (circuit-breaker OR primary reliability-observability-gate evidence-patterns.md) MUST fail.
        for wrong_file in (
            "src/foundation/capabilities/degradation-circuit-breaking/references/evidence-patterns.md",
            "src/professional-skills/reliability-observability-gate/references/evidence-patterns.md",
        ):
            swap_obs = copy.deepcopy(rel_trace)
            swap_obs["steps"][2]["content"] = _ref_heading(wrong_file)
            with self.subTest(wrong_file=wrong_file):
                errs_so = EVAL.evaluate_case(swap_obs)[1]
                self.assertIn("wrong-reference-page", errs_so)
                self.assertIn("missing-required-reference-read", errs_so)
        # Passing circuit-breaker nested reference when only observability selected MUST fail.
        with self.assertRaises(FixtureCapsuleError):
            validate_and_render_fixture_capsule(
                dict(
                    profile="task-agent",
                    primary_skill="reliability-observability-gate",
                    goal="Alert-only change.",
                    layer3_skills=rel_selected,
                    professional_references=[],
                    layer3_references=["references/layer3/degradation-circuit-breaking/references/evidence-patterns.md"],
                )
            )

        # (d) Retry diagnosis later discovers local concurrency & transaction (same Worker, no re-dispatch, preserves diagnosis-only).
        diag_trace = {
            "id": "p2-5-contrast-d-retry-discovers-local-concurrency-tx",
            "user_request": "Diagnose repeated duplicate side-effect on retry.",
            "steps": [
                {
                    "action": "dispatch",
                    "agent_id": "analyst",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "mode": "diagnosis-only",
                    "goal": "Diagnose repeated duplicate side-effect on retry.",
                    "reason": "User requested diagnosis.",
                    "layer3_skills": ["failure-diagnosis"],
                    "professional_references": ["references/diagnosis-only.md"],
                    "layer3_references": ["references/layer3/failure-diagnosis/references/evidence-freshness.md"],
                    "verify_reference_reads": True,
                    "supplied_bodies": {"references/layer3/failure-diagnosis.md": {"from_package": True}},
                },
                {"action": "read", "agent_id": "analyst", "path": "src/worker_retry.py", "current": True},
                {
                    "action": "read",
                    "agent_id": "analyst",
                    "path": "references/diagnosis-only.md",
                    "current": True,
                    "content": _ref_heading("src/professional-skills/engineering-change-analysis/references/diagnosis-only.md"),
                },
                {
                    "action": "read",
                    "agent_id": "analyst",
                    "path": "references/layer3/failure-diagnosis/references/evidence-freshness.md",
                    "current": True,
                    "content": _ref_heading("src/foundation/capabilities/failure-diagnosis/references/evidence-freshness.md"),
                },
                # Mid-diagnosis discovery of local concurrent writes & transaction rollback -> supplement same Worker without re-dispatch.
                {
                    "action": "notify",
                    "agent_id": "analyst",
                    "add_layer3_skills": [
                        "idempotency-retry-design",
                        "concurrency-control",
                        "transaction-consistency",
                    ],
                    "add_layer3_references": [
                        "references/layer3/idempotency-retry-design/references/evidence-patterns.md",
                        "references/layer3/concurrency-control/references/evidence-patterns.md",
                        "references/layer3/transaction-consistency/references/evidence-patterns.md",
                    ],
                    "supplied_bodies": {
                        "references/layer3/idempotency-retry-design.md": {"from_package": True},
                        "references/layer3/concurrency-control.md": {"from_package": True},
                        "references/layer3/transaction-consistency.md": {"from_package": True},
                    },
                },
                {
                    "action": "read",
                    "agent_id": "analyst",
                    "path": "references/layer3/idempotency-retry-design/references/evidence-patterns.md",
                    "current": True,
                    "content": _ref_heading("src/foundation/capabilities/idempotency-retry-design/references/evidence-patterns.md"),
                },
                {
                    "action": "read",
                    "agent_id": "analyst",
                    "path": "references/layer3/concurrency-control/references/evidence-patterns.md",
                    "current": True,
                    "content": _ref_heading("src/foundation/capabilities/concurrency-control/references/evidence-patterns.md"),
                },
                {
                    "action": "read",
                    "agent_id": "analyst",
                    "path": "references/layer3/transaction-consistency/references/evidence-patterns.md",
                    "current": True,
                    "content": _ref_heading("src/foundation/capabilities/transaction-consistency/references/evidence-patterns.md"),
                },
                {"action": "complete", "agent_id": "analyst", "status": "complete"},
            ],
        }
        metrics_d, errs_d = EVAL.evaluate_case(diag_trace)
        self.assertEqual([], errs_d)
        self.assertEqual(1, metrics_d["subagent_count"])
        self.assertEqual(0, metrics_d["duplicate_read_count"])

        # Removing ANY of the 3 added same-name evidence-patterns.md bodies MUST fail.
        for idx in (5, 6, 7):
            missing = copy.deepcopy(diag_trace)
            missing["steps"].pop(idx)
            with self.subTest(removed_step=idx):
                self.assertIn("missing-required-reference-read", EVAL.evaluate_case(missing)[1])

        # Swapping same-name evidence-patterns.md across owners MUST fail.
        swap_cc_with_tc = copy.deepcopy(diag_trace)
        swap_cc_with_tc["steps"][6]["content"] = _ref_heading("src/foundation/capabilities/transaction-consistency/references/evidence-patterns.md")
        errs_sw = EVAL.evaluate_case(swap_cc_with_tc)[1]
        self.assertIn("wrong-reference-page", errs_sw)
        self.assertIn("missing-required-reference-read", errs_sw)

        swap_tc_with_eca = copy.deepcopy(diag_trace)
        swap_tc_with_eca["steps"][7]["content"] = _ref_heading("src/professional-skills/engineering-change-analysis/references/evidence-patterns.md")
        errs_sw2 = EVAL.evaluate_case(swap_tc_with_eca)[1]
        self.assertIn("wrong-reference-page", errs_sw2)
        self.assertIn("missing-required-reference-read", errs_sw2)

        # Path appearance only without body read MUST fail.
        path_only_d = copy.deepcopy(diag_trace)
        path_only_d["steps"][6]["path_only"] = True
        self.assertIn("missing-required-reference-read", EVAL.evaluate_case(path_only_d)[1])

    def test_p2_5_retry_diagnosis_local_concurrency_and_transaction_selector(self):
        """Local concurrent write + transaction rollback must select concurrency-control & transaction-consistency without cache/lease/distributed signals."""
        import validation_utils as vu

        found = vu.load_yaml_file(ROOT / "src/registry/foundation-skills.yaml")
        prof = vu.load_yaml_file(ROOT / "src/registry/professional-skills.yaml")
        dom = vu.load_yaml_file(ROOT / "src/registry/domain-skills.yaml")
        auth = vu.layer3_selector_authority(found, prof, dom)
        build_id = "AAECAwQFBgcICQoLDA0ODw"

        eca_proj = vu.layer3_selector_runtime_projection(
            auth,
            professional_skill="engineering-change-analysis",
            profile="analysis-agent",
            selection_owner="main-control-agent",
            exact_layer3=None,
        )
        fd_signal = "A failure has competing explanations or an unverified cause"
        local_concurrency_signal = "local concurrent write failure race lock or optimistic conflict"
        local_transaction_signal = "local transaction rollback or atomic multi-step write failure boundary"
        for sig in (local_concurrency_signal, local_transaction_signal):
            for forbidden in ("cache", "lease", "distributed"):
                self.assertNotIn(forbidden, sig.casefold())

        initial_receipt = vu.layer3_selector_runtime_selection_receipt(
            eca_proj, evidence_signals=[fd_signal], build_identity=build_id
        )
        self.assertEqual(["failure-diagnosis"], initial_receipt["selected_layer3"])

        # Local concurrency & transaction signals ONLY (no cache/lease/distributed signals).
        updated_receipt = vu.layer3_selector_runtime_selection_receipt(
            eca_proj,
            evidence_signals=[
                fd_signal,
                "retry-replay-or-duplicate-side-effect",
                local_concurrency_signal,
                local_transaction_signal,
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
        self.assertNotIn("distributed-workflow-consistency", updated_receipt["selected_layer3"])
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

    def test_section2_item1_selection_consumption_tristate_updates_and_null_safety(self):
        """Item 1: data-migration 2x2 matrix, release-rollback, double-write, partial, full replace, no-inherit [], null safety."""
        import json as _json

        doc = _json.loads((ROOT / "evals/agent-light-trajectories/cases.yaml").read_text(encoding="utf-8"))
        dm_base = copy.deepcopy(next(c for c in doc["cases"] if c["id"] == "data-migration"))
        self.assertTrue(dm_base["steps"][0].get("verify_reference_reads"))
        self.assertEqual([], EVAL.evaluate_case(dm_base)[1])

        # 2x2 matrix for data-migration: (by-owner-only vs by-owner+equivalent-flat) x (actual-read vs missed-read).
        for mode_label, drop_flat in (("by-owner-only", True), ("by-owner-plus-equivalent-flat", False)):
            case_ok = copy.deepcopy(dm_base)
            if drop_flat:
                case_ok["steps"][0].pop("layer3_references", None)
            with self.subTest(matrix=f"{mode_label}:actual-read"):
                self.assertEqual([], EVAL.evaluate_case(case_ok)[1])
            case_missed = copy.deepcopy(case_ok)
            case_missed["steps"] = [
                s for s in case_missed["steps"]
                if not (s.get("action") == "read" and "evidence-patterns.md" in str(s.get("path", "")))
            ]
            with self.subTest(matrix=f"{mode_label}:missed-read"):
                self.assertIn("missing-required-reference-read", EVAL.evaluate_case(case_missed)[1])

        # release-rollback: verify_reference_reads enabled; actual-read passes and missed-read fails (both forms).
        rr_base = copy.deepcopy(next(c for c in doc["cases"] if c["id"] == "release-rollback"))
        self.assertTrue(rr_base["steps"][0].get("verify_reference_reads"))
        self.assertEqual([], EVAL.evaluate_case(rr_base)[1])
        rr_by_owner = copy.deepcopy(rr_base)
        rr_by_owner["steps"][0].pop("layer3_references", None)
        self.assertEqual([], EVAL.evaluate_case(rr_by_owner)[1])
        rr_missed = copy.deepcopy(rr_by_owner)
        rr_missed["steps"] = [
            s for s in rr_missed["steps"]
            if not (s.get("action") == "read" and "evidence-patterns.md" in str(s.get("path", "")))
        ]
        self.assertIn("missing-required-reference-read", EVAL.evaluate_case(rr_missed)[1])

        # Contradictory double-write rejected on dispatch AND notify.
        bad_dispatch = copy.deepcopy(dm_base)
        bad_dispatch["steps"][0]["layer3_references_by_owner"] = {
            "release-rollback": ["references/layer3/release-rollback/references/evidence-patterns.md"],
        }
        self.assertTrue(any(e.startswith("selection:") for e in EVAL.evaluate_case(bad_dispatch)[1]))

        bad_notify = copy.deepcopy(dm_base)
        bad_notify["steps"].insert(2, {
            "action": "notify",
            "agent_id": "worker",
            "layer3_references": ["references/layer3/transaction-consistency/references/evidence-patterns.md"],
            "layer3_references_by_owner": {
                "release-rollback": ["references/layer3/release-rollback/references/evidence-patterns.md"],
            },
        })
        self.assertTrue(any(e.startswith("selection:") for e in EVAL.evaluate_case(bad_notify)[1]))

        # Partial settled allows handoff first, MUST NOT report completed.
        partial_handoff = {
            "id": "partial-handoff",
            "steps": [
                {
                    "action": "dispatch",
                    "agent_id": "worker",
                    "profile": "task-agent",
                    "primary_skill": "data-middleware-change-builder",
                    "layer3_skills": ["data-migration-design", "transaction-consistency", "release-rollback"],
                    "professional_references": [],
                    "layer3_references_by_owner": {
                        "data-migration-design": [],
                        "transaction-consistency": ["references/layer3/transaction-consistency/references/evidence-patterns.md"],
                        "release-rollback": None,
                    },
                    "goal": "Migrate schema.",
                    "write_scope": ["src/owner.py"],
                    "validation": "Run test.",
                },
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(partial_handoff)[1])
        partial_complete = copy.deepcopy(partial_handoff)
        partial_complete["steps"].extend([
            {"action": "read", "agent_id": "worker", "path": "src/owner.py", "current": True},
            {"action": "edit", "agent_id": "worker", "path": "src/owner.py"},
            {"action": "validate", "target": "src/owner.py", "result": "pass", "output": "ok"},
            {"action": "complete", "agent_id": "worker", "status": "complete"},
        ])
        self.assertIn("unresolved-selection-completed", EVAL.evaluate_case(partial_complete)[1])

        # Full replacement clears old required reference read and drops removed Layer 3 owner cleanly.
        full_replace = {
            "id": "full-replace-notify",
            "needed_sources": ["src/alerts.py"],
            "assertion": "ok",
            "steps": [
                {
                    "action": "dispatch",
                    "agent_id": "worker",
                    "profile": "task-agent",
                    "primary_skill": "reliability-observability-gate",
                    "layer3_skills": ["observability"],
                    "professional_references": ["references/checklist.md"],
                    "layer3_references": [],
                    "verify_reference_reads": True,
                    "supplied_bodies": {"references/layer3/observability.md": {"from_package": True}},
                    "goal": "Update alert.",
                    "write_scope": ["src/alerts.py"],
                    "validation": "Run test.",
                },
                {"action": "read", "agent_id": "worker", "path": "src/alerts.py", "current": True},
                {"action": "notify", "agent_id": "worker", "professional_references": ["references/reliability-output-and-gates.md"]},
                {"action": "read", "agent_id": "worker", "path": "references/reliability-output-and-gates.md", "current": True, "from_package": True},
                {"action": "edit", "agent_id": "worker", "path": "src/alerts.py"},
                {"action": "validate", "target": "src/alerts.py", "result": "pass", "assertion": "ok", "output": "ok"},
                {"action": "complete", "agent_id": "worker", "status": "complete"},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(full_replace)[1])

        # Omission in notify preserves original tri-state; newly added owner must NOT inherit old [].
        no_inherit_empty = {
            "id": "new-owner-no-inherit-empty",
            "needed_sources": ["src/alerts.py"],
            "assertion": "ok",
            "steps": [
                {
                    "action": "dispatch",
                    "agent_id": "worker",
                    "profile": "task-agent",
                    "primary_skill": "reliability-observability-gate",
                    "layer3_skills": ["observability"],
                    "professional_references": [],
                    "layer3_references": [],
                    "goal": "Update alert.",
                    "write_scope": ["src/alerts.py"],
                    "validation": "Run test.",
                },
                {"action": "read", "agent_id": "worker", "path": "src/alerts.py", "current": True},
                {"action": "notify", "agent_id": "worker", "add_layer3_skills": ["degradation-circuit-breaking"]},
                {"action": "edit", "agent_id": "worker", "path": "src/alerts.py"},
                {"action": "validate", "target": "src/alerts.py", "result": "pass", "assertion": "ok", "output": "ok"},
                {"action": "complete", "agent_id": "worker", "status": "complete"},
            ],
        }
        self.assertIn("unresolved-selection-completed", EVAL.evaluate_case(no_inherit_empty)[1])

        # Omitting professional_references in notify when originally None keeps it unresolved!
        preserve_none = {
            "id": "omission-preserves-unresolved",
            "needed_sources": ["src/alerts.py"],
            "assertion": "ok",
            "steps": [
                {
                    "action": "dispatch",
                    "agent_id": "worker",
                    "profile": "task-agent",
                    "primary_skill": "reliability-observability-gate",
                    "layer3_skills": ["observability"],
                    "professional_references": None,
                    "layer3_references": [],
                    "goal": "Update alert.",
                    "write_scope": ["src/alerts.py"],
                    "validation": "Run test.",
                },
                {"action": "read", "agent_id": "worker", "path": "src/alerts.py", "current": True},
                {"action": "notify", "agent_id": "worker", "add_layer3_references": ["references/layer3/observability/references/evidence-patterns.md"]},
                {"action": "read", "agent_id": "worker", "path": "references/layer3/observability/references/evidence-patterns.md", "current": True, "from_package": True},
                {"action": "edit", "agent_id": "worker", "path": "src/alerts.py"},
                {"action": "validate", "target": "src/alerts.py", "result": "pass", "assertion": "ok", "output": "ok"},
                {"action": "complete", "agent_id": "worker", "status": "complete"},
            ],
        }
        self.assertIn("unresolved-selection-completed", EVAL.evaluate_case(preserve_none)[1])

        # Legal null and omission MUST NOT crash evaluate_case or evaluate aggregations.
        legal_null_case = {
            "id": "legal-null-handoff",
            "needed_sources": None,
            "deliverables": None,
            "steps": [
                {
                    "action": "dispatch",
                    "agent_id": "worker",
                    "profile": "task-agent",
                    "primary_skill": "repository-tooling-change-builder",
                    "layer3_skills": None,
                    "professional_references": None,
                    "layer3_references": None,
                    "goal": "Inspect local repo.",
                    "write_scope": ["src/owner.py"],
                    "validation": "Run test.",
                },
            ],
        }
        metrics_null, errs_null = EVAL.evaluate_case(legal_null_case)
        self.assertEqual([], errs_null)
        self.assertIsNone(metrics_null["loaded_skill_count"])
        agg_doc = {
            "schema_version": 2,
            "cases": [legal_null_case],
            "negative_cases": [{**copy.deepcopy(legal_null_case), "id": "legal-null-complete", "steps": [
                *copy.deepcopy(legal_null_case["steps"]),
                {"action": "complete", "agent_id": "worker", "status": "complete"},
            ], "expected_errors": ["unresolved-selection-completed"]}],
        }
        self.assertEqual("pass", EVAL.evaluate(agg_doc)["status"])

    def test_section2_item2_unresolved_to_settled_and_mode_changes(self):
        """Item 2: ECA source-backed-answer omitted primary list -> worker reads own index + mode page, contrasts, exact skip, mode changes."""
        eca_ok = {
            "id": "eca-sba-worker-resolves",
            "user_request": "Analyze which module owns the retry invariant.",
            "steps": [
                {
                    "action": "dispatch",
                    "agent_id": "analyst",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "mode": "source-backed-answer",
                    "layer3_skills": [],
                    "layer3_references": [],
                    "goal": "Answer which module owns retry invariant.",
                    "reason": "User asked a source-backed question.",
                },
                {
                    "action": "read",
                    "agent_id": "analyst",
                    "path": "references/runtime/reference-records/engineering-change-analysis.json",
                    "current": True,
                    "from_package": True,
                },
                {
                    "action": "read",
                    "agent_id": "analyst",
                    "path": "references/source-backed-answer.md",
                    "current": True,
                    "from_package": True,
                },
                {"action": "read", "agent_id": "analyst", "path": "src/retry.py", "current": True},
                {"action": "complete", "agent_id": "analyst", "status": "complete"},
            ],
        }
        metrics, errs = EVAL.evaluate_case(eca_ok)
        self.assertEqual([], errs)
        self.assertEqual(1, metrics["subagent_count"])
        self.assertEqual(1, metrics["source_read_count"])

        # Contrast 1: Missing index basis (reads mode page directly while primary unresolved).
        no_index = copy.deepcopy(eca_ok)
        no_index["steps"].pop(1)
        self.assertIn("missing-index-basis", EVAL.evaluate_case(no_index)[1])

        # Contrast 2: Missing required mode body (reads index only, then completes).
        no_body = copy.deepcopy(eca_ok)
        no_body["steps"].pop(2)
        errs_nb = EVAL.evaluate_case(no_body)[1]
        self.assertIn("unresolved-selection-completed", errs_nb)
        self.assertIn("missing-required-reference-read", errs_nb)

        # Contrast 3: Wrong mode body (mode=source-backed-answer but reads diagnosis-only.md).
        wrong_mode = copy.deepcopy(eca_ok)
        wrong_mode["steps"][2]["path"] = "references/diagnosis-only.md"
        errs_wm = EVAL.evaluate_case(wrong_mode)[1]
        self.assertIn("wrong-mode-reference", errs_wm)
        self.assertIn("unresolved-selection-completed", errs_wm)

        # Contrast 4: Explicit empty [] rejected by contract for source-backed-answer.
        explicit_empty = copy.deepcopy(eca_ok)
        explicit_empty["steps"][0]["professional_references"] = []
        self.assertTrue(any(e.startswith("selection:") for e in EVAL.evaluate_case(explicit_empty)[1]))

        # Exact selection skips ONLY that corresponding selection (reading index for already-exact owner fails,
        # while reading index for unresolved sibling owner succeeds).
        exact_skip_bad = copy.deepcopy(eca_ok)
        exact_skip_bad["steps"][0]["professional_references"] = ["references/source-backed-answer.md"]
        self.assertIn("unnecessary-selection-read", EVAL.evaluate_case(exact_skip_bad)[1])

        exact_l3_skip_bad = copy.deepcopy(eca_ok)
        exact_l3_skip_bad["steps"].insert(1, {
            "action": "read",
            "agent_id": "analyst",
            "path": "references/runtime/selector.json",
            "current": True,
            "from_package": True,
        })
        self.assertIn("unnecessary-selection-read", EVAL.evaluate_case(exact_l3_skip_bad)[1])

        # Genuine routing-asset-read preserved.
        rar_case = {
            "id": "genuine-routing-asset-read",
            "routing_assets": {"references/professional-skill-router.md": "router content"},
            "steps": [
                {
                    "action": "dispatch",
                    "agent_id": "asset-reader",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "purpose": "routing-asset-read",
                    "asset_paths": ["references/professional-skill-router.md"],
                    "layer3_skills": [],
                    "professional_references": [],
                    "layer3_references": [],
                    "goal": "Return routing asset.",
                    "reason": "Host needs router.",
                },
                {
                    "action": "read",
                    "agent_id": "asset-reader",
                    "path": "references/professional-skill-router.md",
                    "current": True,
                    "content": "router content",
                },
                {"action": "complete", "agent_id": "asset-reader", "status": "complete"},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(rar_case)[1])

        # Mode change along usable handoff: ECA source-backed-answer -> diagnosis-only via notify.
        mode_switch_ok = {
            "id": "eca-mode-switch-in-place",
            "user_request": "Analyze retry semantics.",
            "steps": [
                {
                    "action": "dispatch",
                    "agent_id": "analyst",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "mode": "source-backed-answer",
                    "layer3_skills": [],
                    "professional_references": ["references/source-backed-answer.md"],
                    "layer3_references": [],
                    "verify_reference_reads": True,
                    "goal": "Answer retry ownership.",
                    "reason": "User asked question.",
                },
                {"action": "read", "agent_id": "analyst", "path": "src/retry.py", "current": True},
                {"action": "read", "agent_id": "analyst", "path": "references/source-backed-answer.md", "current": True, "from_package": True},
                {
                    "action": "user-update",
                    "request": "Switch to diagnosis-only for duplicate charge root cause.",
                    "mode": "diagnosis-only",
                },
                {
                    "action": "notify",
                    "agent_id": "analyst",
                    "request": "Switch to diagnosis-only for duplicate charge root cause.",
                    "mode": "diagnosis-only",
                    "professional_references": ["references/diagnosis-only.md"],
                },
                {"action": "read", "agent_id": "analyst", "path": "references/diagnosis-only.md", "current": True, "from_package": True},
                {"action": "complete", "agent_id": "analyst", "status": "complete"},
            ],
        }
        m_ms, errs_ms = EVAL.evaluate_case(mode_switch_ok)
        self.assertEqual([], errs_ms)
        self.assertEqual(1, m_ms["subagent_count"])

        # Mixing old + new mode bodies MUST fail.
        mixed_modes = copy.deepcopy(mode_switch_ok)
        mixed_modes["steps"][4]["professional_references"] = [
            "references/source-backed-answer.md",
            "references/diagnosis-only.md",
        ]
        self.assertTrue(any(e.startswith("selection:") for e in EVAL.evaluate_case(mixed_modes)[1]))

        # Changing mode WITHOUT updating old mode-contract body MUST fail (never silently retain old mode!).
        silent_old_mode = copy.deepcopy(mode_switch_ok)
        silent_old_mode["steps"][4].pop("professional_references")
        silent_old_mode["steps"].pop(5)
        self.assertTrue(any(e.startswith("selection:") for e in EVAL.evaluate_case(silent_old_mode)[1]))

        # Incompatible carrier (routing-asset-read -> business mode) MUST reject in-place mutation
        # and require rebuilding ONLY the affected handoff.
        rar_mutate = copy.deepcopy(rar_case)
        rar_mutate["steps"].insert(2, {
            "action": "notify",
            "agent_id": "asset-reader",
            "mode": "diagnosis-only",
            "professional_references": ["references/diagnosis-only.md"],
        })
        self.assertIn("handoff-rebuild-required", EVAL.evaluate_case(rar_mutate)[1])

        # Rebuilding ONLY the affected handoff (stopping asset-reader, dispatching fresh analyst) passes.
        rar_rebuilt = {
            "id": "rar-rebuild-only-affected",
            "user_request": "Diagnose failure after reading router.",
            "routing_assets": {"references/professional-skill-router.md": "router content"},
            "steps": [
                *copy.deepcopy(rar_case["steps"][:2]),
                {"action": "stop", "agent_id": "asset-reader"},
                {
                    "action": "dispatch",
                    "agent_id": "analyst",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "mode": "diagnosis-only",
                    "layer3_skills": ["failure-diagnosis"],
                    "professional_references": ["references/diagnosis-only.md"],
                    "layer3_references": [],
                    "layer3_references_by_owner": {"failure-diagnosis": []},
                    "verify_reference_reads": True,
                    "goal": "Diagnose failure.",
                    "reason": "User requested diagnosis.",
                },
                {"action": "read", "agent_id": "analyst", "path": "references/layer3/failure-diagnosis.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "analyst", "path": "references/diagnosis-only.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "analyst", "path": "src/retry.py", "current": True},
                {"action": "complete", "agent_id": "analyst", "status": "complete"},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(rar_rebuilt)[1])

    def test_section2_item3_six_way_read_classification_root_binding_and_context_reuse(self):
        """Item 3: 6 read kinds, Layer 3 body, recipient-root binding, project impersonation guard, ref!=source, context reuse vs title/index/summary/path/other-agent."""
        custom_root = Path("/custom-host/skills/reliability-observability-gate")
        # 1. Direct 6-way classification check on classify_recipient_read_path.
        expected_kinds = (
            ("src/alerts.py", "project"),
            (f"{custom_root}/SKILL.md", "entry_or_role"),
            (f"{custom_root}/references/task-agent.md", "entry_or_role"),
            (f"{custom_root}/references/runtime/selector.json", "selector_or_index"),
            (f"{custom_root}/references/runtime/reference-records/observability.json", "selector_or_index"),
            (f"{custom_root}/references/layer3/observability.md", "layer3_body"),
            (f"{custom_root}/references/reliability-output-and-gates.md", "primary_reference"),
            (f"{custom_root}/references/layer3/observability/references/evidence-patterns.md", "layer3_reference"),
            # Project files with identical dir/filename MUST remain project, never Skill material!
            ("/repo/references/reliability-output-and-gates.md", "project"),
            ("vendor/fake/references/reliability-output-and-gates.md", "project"),
            ("checklist.md", "project"),
            # Cross-Primary Skill root MUST be rejected!
            ("/custom-host/skills/quality-test-gate/references/checklist.md", "invalid_skill_path"),
        )
        for raw_p, expected_k in expected_kinds:
            with self.subTest(path=raw_p):
                info = classify_recipient_read_path(
                    raw_p,
                    primary_skill="reliability-observability-gate",
                    profile="task-agent",
                    professional_root=custom_root,
                )
                self.assertEqual(expected_k, info["kind"])

        # Tail/basename explicitly claiming Skill provenance MUST be rejected!
        for spoof in ("checklist.md", "evidence-patterns.md", "foo/references/checklist.md", "../quality-test-gate/references/checklist.md"):
            with self.subTest(spoof=spoof):
                info = classify_recipient_read_path(
                    spoof,
                    primary_skill="reliability-observability-gate",
                    profile="task-agent",
                    professional_root=custom_root,
                    source_kind="skill",
                )
                self.assertEqual("invalid_skill_path", info["kind"])

        # 2. End-to-end trace exercising all 6 categories under custom recipient professional_root.
        all_six_trace = {
            "id": "all-six-read-kinds",
            "needed_sources": ["src/alerts.py"],
            "assertion": "alert ok",
            "steps": [
                {
                    "action": "dispatch",
                    "agent_id": "worker",
                    "profile": "task-agent",
                    "primary_skill": "reliability-observability-gate",
                    "professional_root": str(custom_root),
                    "layer3_skills": ["observability"],
                    "professional_references": ["references/reliability-output-and-gates.md"],
                    "layer3_references": ["references/layer3/observability/references/evidence-patterns.md"],
                    "verify_reference_reads": True,
                    "goal": "Update alerts.",
                    "write_scope": ["src/alerts.py"],
                    "validation": "Verify alert.",
                },
                {"action": "read", "agent_id": "worker", "path": f"{custom_root}/SKILL.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "worker", "path": f"{custom_root}/references/task-agent.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "worker", "path": f"{custom_root}/references/layer3/observability.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "worker", "path": f"{custom_root}/references/reliability-output-and-gates.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "worker", "path": f"{custom_root}/references/layer3/observability/references/evidence-patterns.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "worker", "path": "src/alerts.py", "current": True},
                {"action": "edit", "agent_id": "worker", "path": "src/alerts.py"},
                {"action": "validate", "target": "src/alerts.py", "result": "pass", "assertion": "alert ok", "output": "ok"},
                {"action": "complete", "agent_id": "worker", "status": "complete"},
            ],
        }
        m6, errs6 = EVAL.evaluate_case(all_six_trace)
        self.assertEqual([], errs6)
        self.assertEqual(1, m6["source_read_count"])  # ONLY src/alerts.py counts as project source!

        # Wrong role prompt read fails wrong-role-prompt.
        wrong_role = copy.deepcopy(all_six_trace)
        wrong_role["steps"][2]["path"] = f"{custom_root}/references/review-agent.md"
        self.assertIn("wrong-role-prompt", EVAL.evaluate_case(wrong_role)[1])

        # Project file with identical directory/filename references/checklist.md does NOT impersonate Skill ref!
        _, qtg_checklist_full = load_package_asset_text("quality-test-gate", "references/checklist.md")
        impersonate_proj = {
            "id": "project-file-cannot-impersonate-skill",
            "needed_sources": ["references/checklist.md"],
            "assertion": "doc updated",
            "steps": [
                {
                    "action": "dispatch",
                    "agent_id": "worker",
                    "profile": "task-agent",
                    "primary_skill": "quality-test-gate",
                    "layer3_skills": [],
                    "professional_references": ["references/checklist.md"],
                    "layer3_references": [],
                    "verify_reference_reads": True,
                    "goal": "Update project references/checklist.md.",
                    "write_scope": ["references/checklist.md"],
                    "validation": "Run test.",
                },
                # Project file read with identical path & even identical content MUST NOT satisfy Skill ref!
                {
                    "action": "read",
                    "agent_id": "worker",
                    "path": "references/checklist.md",
                    "source_kind": "project",
                    "current": True,
                    "content": qtg_checklist_full,
                },
                {"action": "edit", "agent_id": "worker", "path": "references/checklist.md"},
                {"action": "validate", "target": "references/checklist.md", "result": "pass", "assertion": "doc updated", "output": "ok"},
            ],
        }
        self.assertIn("missing-required-reference-read", EVAL.evaluate_case(impersonate_proj)[1])
        # Reading the actual Skill path under the recipient's Professional root DOES satisfy it!
        impersonate_fixed = copy.deepcopy(impersonate_proj)
        impersonate_fixed["steps"].insert(2, {
            "action": "read",
            "agent_id": "worker",
            "path": str(FIXTURE_HOST_SKILLS_ROOT / "quality-test-gate/references/checklist.md"),
            "current": True,
            "from_package": True,
        })
        self.assertEqual([], EVAL.evaluate_case(impersonate_fixed)[1])

        # Reading an instruction/reference page does NOT count as reading project source code.
        ref_not_source = {
            "id": "ref-read-not-project-source",
            "user_request": "Analyze retry ownership.",
            "steps": [
                {
                    "action": "dispatch",
                    "agent_id": "analyst",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "mode": "source-backed-answer",
                    "layer3_skills": [],
                    "professional_references": ["references/source-backed-answer.md"],
                    "layer3_references": [],
                    "verify_reference_reads": True,
                    "goal": "Analyze retry.",
                    "reason": "User asked.",
                },
                {"action": "read", "agent_id": "analyst", "path": "references/source-backed-answer.md", "current": True, "from_package": True},
                {"action": "complete", "agent_id": "analyst", "status": "complete"},
            ],
        }
        m_rns, errs_rns = EVAL.evaluate_case(ref_not_source)
        self.assertIn("analysis-missing-current-source", errs_rns)
        self.assertEqual(0, m_rns["source_read_count"])

        # Complete valid body already in current context (supplied_bodies) MAY be reused without extra read.
        _, obs_full = load_package_asset_text("reliability-observability-gate", "references/layer3/observability/references/evidence-patterns.md")
        _, rel_full = load_package_asset_text("reliability-observability-gate", "references/reliability-output-and-gates.md")
        reused_context = {
            "id": "reuse-complete-valid-context-body",
            "needed_sources": ["src/alerts.py"],
            "assertion": "alert ok",
            "steps": [
                {
                    "action": "dispatch",
                    "agent_id": "worker",
                    "profile": "task-agent",
                    "primary_skill": "reliability-observability-gate",
                    "layer3_skills": ["observability"],
                    "professional_references": ["references/reliability-output-and-gates.md"],
                    "layer3_references": ["references/layer3/observability/references/evidence-patterns.md"],
                    "verify_reference_reads": True,
                    "supplied_bodies": {
                        "references/reliability-output-and-gates.md": rel_full,
                        "references/layer3/observability.md": {"from_package": True},
                        "references/layer3/observability/references/evidence-patterns.md": obs_full,
                    },
                    "goal": "Update alerts.",
                    "write_scope": ["src/alerts.py"],
                    "validation": "Run test.",
                },
                {"action": "read", "agent_id": "worker", "path": "src/alerts.py", "current": True},
                {"action": "edit", "agent_id": "worker", "path": "src/alerts.py"},
                {"action": "validate", "target": "src/alerts.py", "result": "pass", "assertion": "alert ok", "output": "ok"},
                {"action": "complete", "agent_id": "worker", "status": "complete"},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(reused_context)[1])

        # Title, index JSON, summary, path-only, and "someone else read it" are ALL insufficient!
        _, obs_idx_json = load_package_asset_text("reliability-observability-gate", "references/runtime/reference-records/observability.json")
        base_single_ref = {
            "id": "sufficiency-base",
            "needed_sources": ["src/alerts.py"],
            "assertion": "alert ok",
            "steps": [
                {
                    "action": "dispatch",
                    "agent_id": "worker",
                    "profile": "task-agent",
                    "primary_skill": "reliability-observability-gate",
                    "layer3_skills": ["observability"],
                    "professional_references": [],
                    "layer3_references": ["references/layer3/observability/references/evidence-patterns.md"],
                    "verify_reference_reads": True,
                    "supplied_bodies": {"references/layer3/observability.md": {"from_package": True}},
                    "goal": "Update alerts.",
                    "write_scope": ["src/alerts.py"],
                    "validation": "Run test.",
                },
                {"action": "read", "agent_id": "worker", "path": "src/alerts.py", "current": True},
                {
                    "action": "read",
                    "agent_id": "worker",
                    "path": "references/layer3/observability/references/evidence-patterns.md",
                    "current": True,
                    "content": obs_full,
                },
                {"action": "edit", "agent_id": "worker", "path": "src/alerts.py"},
                {"action": "validate", "target": "src/alerts.py", "result": "pass", "assertion": "alert ok", "output": "ok"},
                {"action": "complete", "agent_id": "worker", "status": "complete"},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(base_single_ref)[1])
        for label, mutate in (
            ("title-only", lambda s: s.update(content="# Observability Evidence Patterns")),
            ("subheading-only", lambda s: s.update(content="## Freshness Rules")),
            ("index-json-only", lambda s: s.update(content=obs_idx_json)),
            ("summary-only", lambda s: s.update(content="Summary: check alert query, owner, and freshness.")),
            ("path-only", lambda s: s.update(content="references/layer3/observability/references/evidence-patterns.md")),
            ("someone-else-read-it", lambda s: s.update(agent_id="other-worker")),
        ):
            case_bad = copy.deepcopy(base_single_ref)
            mutate(case_bad["steps"][2])
            with self.subTest(insufficient=label):
                errs_bad = EVAL.evaluate_case(case_bad)[1]
                self.assertIn("missing-required-reference-read", errs_bad)

    def test_p4_verifier_hardening_notify_revoke_mode_switch_and_glob_impersonation(self):
        """Regression tests for verifier P1 #1, P1 #3, P1 #5, and P2 #8."""
        from fixture_capsule_contract import classify_recipient_read_path

        # P1 #1a: notify unselected layer3_references_by_owner keys ([] and None) MUST be rejected.
        for bad_val in ([], None):
            case_unselected = {
                "id": f"notify-unselected-{bad_val}",
                "steps": [
                    {
                        "action": "dispatch",
                        "agent_id": "w",
                        "profile": "task-agent",
                        "primary_skill": "reliability-observability-gate",
                        "mode": "implementation",
                        "goal": "Add metrics.",
                        "write_scope": ["src/a.py"],
                        "validation": "pytest",
                        "layer3_skills": ["observability"],
                        "professional_references": [],
                        "layer3_references": [],
                    },
                    {
                        "action": "notify",
                        "agent_id": "w",
                        "layer3_references_by_owner": {"unselected-owner": bad_val},
                    },
                ],
            }
            errs = EVAL.evaluate_case(case_unselected)[1]
            self.assertTrue(any("unselected owner" in e for e in errs), errs)

        # P1 #1b: notify exact layer3_references=[] or layer3_references_by_owner while layer3_skills=None MUST be rejected.
        for notify_extra in (
            {"layer3_references": []},
            {"layer3_references_by_owner": {"observability": []}},
            {"layer3_references_by_owner": {}},
        ):
            case_unres = {
                "id": "notify-exact-while-l3-unresolved",
                "steps": [
                    {
                        "action": "dispatch",
                        "agent_id": "w",
                        "profile": "task-agent",
                        "primary_skill": "reliability-observability-gate",
                        "mode": "implementation",
                        "goal": "Add metrics.",
                        "write_scope": ["src/a.py"],
                        "validation": "pytest",
                        "layer3_skills": None,
                        "professional_references": [],
                    },
                    {"action": "notify", "agent_id": "w", **notify_extra},
                ],
            }
            errs = EVAL.evaluate_case(case_unres)[1]
            self.assertTrue(any("cannot be exact while layer3_skills is unresolved" in e for e in errs), errs)

        # P1 #3 Probe 4a: revoke-after-relied-on enforced on overall complete (no per-worker complete).
        probe_4a = {
            "id": "probe-4a-overall-complete-revoke-relied",
            "needed_sources": ["src/a.py"],
            "steps": [
                {
                    "action": "dispatch",
                    "agent_id": "w",
                    "profile": "task-agent",
                    "primary_skill": "reliability-observability-gate",
                    "mode": "implementation",
                    "goal": "Add alerts.",
                    "write_scope": ["src/a.py"],
                    "validation": "pytest",
                    "layer3_skills": ["observability"],
                    "professional_references": [],
                    "layer3_references": ["references/layer3/observability/references/evidence-patterns.md"],
                    "verify_reference_reads": True,
                },
                {"action": "read", "agent_id": "w", "path": "src/a.py", "current": True},
                {"action": "read", "agent_id": "w", "path": "references/layer3/observability/references/evidence-patterns.md", "from_package": True, "current": True},
                {"action": "edit", "agent_id": "w", "path": "src/a.py"},
                {"action": "validate", "agent_id": "w", "target": "src/a.py", "result": "pass", "output": "ok"},
                {"action": "notify", "agent_id": "w", "revoke_layer3_references": ["references/layer3/observability/references/evidence-patterns.md"]},
                {"action": "complete", "status": "complete"},
            ],
        }
        self.assertIn("revoked-knowledge-relied-on", EVAL.evaluate_case(probe_4a)[1])

        # P1 #3 Probe 4b: revoke-after-relied-on tracks answer and cause reliance for analysis-agent.
        for conclusion_step in (
            {"action": "answer", "agent_id": "a", "evidence": "src/a.py"},
            {"action": "cause", "agent_id": "a", "mechanism": "race", "evidence": "src/a.py"},
        ):
            probe_4b = {
                "id": f"probe-4b-{conclusion_step['action']}",
                "user_request": "Diagnose the failure cause in src/a.py.",
                "steps": [
                    {
                        "action": "dispatch",
                        "agent_id": "a",
                        "profile": "analysis-agent",
                        "primary_skill": "engineering-change-analysis",
                        "mode": "diagnosis-only",
                        "goal": "Diagnose src/a.py.",
                        "reason": "User requested diagnosis.",
                        "layer3_skills": ["failure-diagnosis"],
                        "professional_references": ["references/diagnosis-only.md"],
                        "layer3_references": ["references/layer3/failure-diagnosis/references/evidence-freshness.md"],
                        "verify_reference_reads": True,
                    },
                    {"action": "read", "agent_id": "a", "path": "src/a.py", "current": True},
                    {"action": "read", "agent_id": "a", "path": "references/diagnosis-only.md", "from_package": True, "current": True},
                    {"action": "read", "agent_id": "a", "path": "references/layer3/failure-diagnosis/references/evidence-freshness.md", "from_package": True, "current": True},
                    conclusion_step,
                    {"action": "notify", "agent_id": "a", "revoke_layer3_references": ["references/layer3/failure-diagnosis/references/evidence-freshness.md"]},
                    {"action": "complete", "agent_id": "a", "status": "complete"},
                ],
            }
            self.assertIn("revoked-knowledge-relied-on", EVAL.evaluate_case(probe_4b)[1])

        # P1 #5 Probe 2a: ECA mode switch with reopened professional_references=None requires reading new mode body before answer.
        probe_2a = {
            "id": "probe-2a-eca-mode-reopen-answer-without-read",
            "user_request": "Analyze and explain src/a.py.",
            "steps": [
                {
                    "action": "dispatch",
                    "agent_id": "a",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "mode": "source-backed-answer",
                    "goal": "Explain src/a.py.",
                    "reason": "User requested analysis.",
                    "layer3_skills": [],
                    "professional_references": None,
                    "layer3_references": [],
                },
                {"action": "read", "agent_id": "a", "path": "references/runtime/reference-records/engineering-change-analysis.json", "from_package": True, "current": True},
                {"action": "read", "agent_id": "a", "path": "references/source-backed-answer.md", "from_package": True, "current": True},
                {"action": "read", "agent_id": "a", "path": "src/a.py", "current": True},
                {"action": "notify", "agent_id": "a", "mode": "diagnosis-only", "professional_references": None},
                {"action": "answer", "agent_id": "a", "evidence": "src/a.py"},
            ],
        }
        self.assertIn("missing-required-reference-read", EVAL.evaluate_case(probe_2a)[1])
        # Reading diagnosis-only.md before answer satisfies the switched mode cleanly.
        probe_2a_ok = copy.deepcopy(probe_2a)
        probe_2a_ok["steps"].insert(5, {"action": "read", "agent_id": "a", "path": "references/diagnosis-only.md", "from_package": True, "current": True})
        self.assertEqual([], EVAL.evaluate_case(probe_2a_ok)[1])

        # P1 #5 Probe 2b: in-place snapshot-audit -> diff-review on notify triggers handoff-rebuild-required.
        probe_2b = {
            "id": "probe-2b-snapshot-to-diff-notify",
            "user_request": "Snapshot audit src/a.py.",
            "steps": [
                {
                    "action": "dispatch",
                    "agent_id": "r",
                    "profile": "review-agent",
                    "primary_skill": "ai-code-review-refactor",
                    "mode": "snapshot-audit",
                    "goal": "Snapshot audit src/a.py.",
                    "reason": "Requested snapshot audit.",
                    "needed_sources": ["src/a.py"],
                    "layer3_skills": [],
                    "professional_references": ["references/snapshot-audit.md"],
                    "layer3_references": [],
                },
                {"action": "read", "agent_id": "r", "path": "src/a.py", "current": True},
                {"action": "notify", "agent_id": "r", "mode": "diff-review", "professional_references": []},
            ],
        }
        self.assertIn("handoff-rebuild-required", EVAL.evaluate_case(probe_2b)[1])

        # P2 #8: glob write_scope (references/**) prevents bare relative path from impersonating a Skill reference.
        self.assertEqual(
            "project",
            classify_recipient_read_path(
                "references/checklist.md",
                primary_skill="reliability-observability-gate",
                project_paths=["references/**"],
            )["kind"],
        )
        # Explicit from_package=True still resolves as primary_reference even under references/** write_scope.
        self.assertEqual(
            "primary_reference",
            classify_recipient_read_path(
                "references/checklist.md",
                primary_skill="reliability-observability-gate",
                from_package=True,
                project_paths=["references/**"],
            )["kind"],
        )

    def test_p2_layer3_body_parity_per_page_reliance_empty_relies_and_reopen_single_owner(self):
        """Regression suite for P2-1, P2-3, and P2-4 read-and-use-right invariants."""
        from fixture_capsule_contract import load_package_asset_text

        # P2-4a: Direct read and supplied_bodies for references/layer3/<name>.md are equivalent
        #        on initial dispatch and mid-task notify; missing/partial/unselected bodies fail.
        _, diag_body = load_package_asset_text("engineering-change-analysis", "references/layer3/failure-diagnosis.md")
        _, conc_body = load_package_asset_text("engineering-change-analysis", "references/layer3/concurrency-control.md")
        base_diag = {
            "id": "p2-4-l3-body-parity",
            "user_request": "Diagnose local concurrency failure.",
            "needed_sources": ["src/owner.py"],
            "steps": [
                {
                    "action": "dispatch",
                    "agent_id": "w",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "layer3_skills": ["failure-diagnosis"],
                    "professional_references": ["references/diagnosis-only.md"],
                    "layer3_references_by_owner": {"failure-diagnosis": ["references/layer3/failure-diagnosis/references/evidence-freshness.md"]},
                    "mode": "diagnosis-only",
                    "goal": "Diagnose concurrency failure.",
                    "reason": "Diagnosis requested.",
                    "verify_reference_reads": True,
                    "supplied_bodies": {
                        "references/diagnosis-only.md": {"from_package": True},
                        "references/layer3/failure-diagnosis.md": diag_body,
                        "references/layer3/failure-diagnosis/references/evidence-freshness.md": {"from_package": True},
                    },
                },
                {"action": "read", "agent_id": "w", "path": "src/owner.py", "current": True},
                {
                    "action": "notify",
                    "agent_id": "w",
                    "request": "Concurrency risk surfaced; add concurrency-control.",
                    "add_layer3_skills": ["concurrency-control"],
                    "layer3_references_by_owner": {
                        "concurrency-control": [
                            "references/layer3/concurrency-control/references/evidence-patterns.md"
                        ]
                    },
                    "supplied_bodies": {
                        "references/layer3/concurrency-control.md": conc_body,
                        "references/layer3/concurrency-control/references/evidence-patterns.md": {"from_package": True},
                    },
                },
                {
                    "action": "answer",
                    "agent_id": "w",
                    "evidence": "Optimistic lock race under shared process state.",
                    "relies_on": [
                        "references/layer3/failure-diagnosis.md",
                        "references/layer3/failure-diagnosis/references/evidence-freshness.md",
                        "references/layer3/concurrency-control.md",
                        "references/layer3/concurrency-control/references/evidence-patterns.md",
                    ],
                },
                {"action": "complete", "agent_id": "w", "status": "complete"},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(base_diag)[1])

        # Omitting failure-diagnosis/references/evidence-freshness.md when causal root-cause depends on current source fails.
        missing_freshness_diag = copy.deepcopy(base_diag)
        missing_freshness_diag["steps"][0]["layer3_references_by_owner"]["failure-diagnosis"] = []
        missing_freshness_diag["steps"][0]["supplied_bodies"].pop("references/layer3/failure-diagnosis/references/evidence-freshness.md")
        missing_freshness_diag["steps"][3]["relies_on"] = [
            "references/layer3/failure-diagnosis.md",
            "references/layer3/concurrency-control.md",
        ]
        self.assertIn("missing-required-reference-read", EVAL.evaluate_case(missing_freshness_diag)[1])

        # Equivalent direct-read trajectory passes identically.
        direct_diag = copy.deepcopy(base_diag)
        direct_diag["steps"][0]["supplied_bodies"].pop("references/layer3/failure-diagnosis.md")
        direct_diag["steps"][2].pop("supplied_bodies")
        direct_diag["steps"].insert(1, {"action": "read", "agent_id": "w", "path": "references/layer3/failure-diagnosis.md", "current": True, "from_package": True})
        direct_diag["steps"].insert(4, {"action": "read", "agent_id": "w", "path": "references/layer3/concurrency-control.md", "current": True, "from_package": True})
        direct_diag["steps"].insert(5, {"action": "read", "agent_id": "w", "path": "references/layer3/concurrency-control/references/evidence-patterns.md", "current": True, "from_package": True})
        self.assertEqual([], EVAL.evaluate_case(direct_diag)[1])

        # Missing mid-task body before dependent judgment fails missing-required-reference-read.
        missing_mid_body = copy.deepcopy(base_diag)
        missing_mid_body["steps"][2].pop("supplied_bodies")
        self.assertIn("missing-required-reference-read", EVAL.evaluate_case(missing_mid_body)[1])

        # Partial excerpt in supplied_bodies fails insufficient-reference-content;
        # synthetic summary fails wrong-reference-page + missing-required-reference-read.
        partial_body = copy.deepcopy(base_diag)
        partial_body["steps"][2]["supplied_bodies"]["references/layer3/concurrency-control.md"] = "\n".join(conc_body.splitlines()[:3])
        self.assertIn("insufficient-reference-content", EVAL.evaluate_case(partial_body)[1])
        summary_body = copy.deepcopy(base_diag)
        summary_body["steps"][2]["supplied_bodies"]["references/layer3/concurrency-control.md"] = "Summary of concurrency rules."
        errs_sum = EVAL.evaluate_case(summary_body)[1]
        self.assertIn("wrong-reference-page", errs_sum)
        self.assertIn("missing-required-reference-read", errs_sum)

        # P2-4b: Per-page first-use cutoff: read A -> judge on A -> read B -> judge on B passes;
        #        rely on B before reading B fails; relies_on=[] does NOT exempt required ref.
        ref_a = "references/layer3/data-migration-design/references/evidence-patterns.md"
        ref_b = "references/layer3/release-rollback/references/evidence-patterns.md"
        per_page = {
            "id": "p2-4-per-page-first-use",
            "needed_sources": ["src/owner.py"],
            "steps": [
                {
                    "action": "dispatch",
                    "agent_id": "w",
                    "profile": "task-agent",
                    "primary_skill": "data-middleware-change-builder",
                    "layer3_skills": ["data-migration-design", "release-rollback"],
                    "professional_references": [],
                    "layer3_references_by_owner": {
                        "data-migration-design": [ref_a],
                        "release-rollback": [ref_b],
                    },
                    "mode": "implementation",
                    "goal": "Prepare migration and rollback.",
                    "write_scope": ["src/owner.py"],
                    "validation": "Run migration test.",
                    "verify_reference_reads": True,
                },
                {"action": "read", "agent_id": "w", "path": "src/owner.py", "current": True},
                {"action": "read", "agent_id": "w", "path": "references/layer3/data-migration-design.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "w", "path": ref_a, "current": True, "from_package": True},
                {"action": "answer", "agent_id": "w", "evidence": "Migration step planned.", "relies_on": [ref_a]},
                {"action": "read", "agent_id": "w", "path": "references/layer3/release-rollback.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "w", "path": ref_b, "current": True, "from_package": True},
                {"action": "edit", "agent_id": "w", "path": "src/owner.py", "relies_on": [ref_b]},
                {"action": "validate", "agent_id": "w", "target": "src/owner.py", "result": "pass", "output": "ok"},
                {"action": "complete", "agent_id": "w", "status": "complete"},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(per_page)[1])

        rely_b_early = copy.deepcopy(per_page)
        rely_b_early["steps"][4]["relies_on"] = [ref_b]
        errs_early = EVAL.evaluate_case(rely_b_early)[1]
        self.assertIn("missing-required-reference-read", errs_early)
        self.assertIn("backfill-read-after-completion", errs_early)

        empty_relies_evade = copy.deepcopy(per_page)
        empty_relies_evade["steps"][4]["relies_on"] = []
        errs_evade = EVAL.evaluate_case(empty_relies_evade)[1]
        self.assertIn("missing-required-reference-read", errs_evade)

        # Revocation does NOT erase a pre-revocation missed read on B.
        revoke_after_miss = copy.deepcopy(rely_b_early)
        revoke_after_miss["steps"][5:7] = [{"action": "notify", "agent_id": "w", "revoke_layer3_skills": ["release-rollback"], "revoke_layer3_references": [ref_b]}]
        revoke_after_miss["steps"][6]["relies_on"] = [ref_a]
        self.assertIn("missing-required-reference-read", EVAL.evaluate_case(revoke_after_miss)[1])

        # P2-3: Reopening ONLY release-rollback on data-migration keeps other settled owners closed.
        reopen_rr = {
            "id": "p2-3-reopen-release-rollback-only",
            "needed_sources": ["src/deploy.py"],
            "steps": [
                {
                    "action": "dispatch",
                    "agent_id": "w",
                    "profile": "task-agent",
                    "primary_skill": "data-middleware-change-builder",
                    "layer3_skills": ["data-migration-design", "transaction-consistency", "release-rollback"],
                    "professional_references": [],
                    "layer3_references_by_owner": {
                        "data-migration-design": [],
                        "transaction-consistency": ["references/layer3/transaction-consistency/references/evidence-patterns.md"],
                        "release-rollback": [],
                    },
                    "supplied_bodies": {
                        "references/layer3/data-migration-design.md": {"from_package": True},
                        "references/layer3/transaction-consistency.md": {"from_package": True},
                        "references/layer3/release-rollback.md": {"from_package": True},
                        "references/layer3/transaction-consistency/references/evidence-patterns.md": {"from_package": True},
                    },
                    "mode": "implementation",
                    "goal": "Prepare migration.",
                    "write_scope": ["src/deploy.py"],
                    "validation": "Run deploy check.",
                },
                {"action": "read", "agent_id": "w", "path": "src/deploy.py", "current": True},
                {
                    "action": "notify",
                    "agent_id": "w",
                    "request": "Reopen release-rollback references only.",
                    "layer3_references_by_owner": {"release-rollback": None},
                },
                {"action": "read", "agent_id": "w", "path": "references/runtime/reference-records/release-rollback.json", "current": True, "from_package": True},
                {"action": "read", "agent_id": "w", "path": ref_b, "current": True, "from_package": True},
                {"action": "edit", "agent_id": "w", "path": "src/deploy.py"},
                {"action": "validate", "agent_id": "w", "target": "src/deploy.py", "result": "pass", "output": "ok"},
                {"action": "complete", "agent_id": "w", "status": "complete"},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(reopen_rr)[1])
        reopen_rr_extra_idx = copy.deepcopy(reopen_rr)
        reopen_rr_extra_idx["steps"].insert(
            4,
            {"action": "read", "agent_id": "w", "path": "references/runtime/reference-records/data-migration-design.json", "current": True, "from_package": True},
        )
        self.assertIn("unnecessary-selection-read", EVAL.evaluate_case(reopen_rr_extra_idx)[1])

        # Rev-P1-5: Revoking a Layer 3 skill invalidates prior layer3_body reliance and blocks post-revoke citation.
        l3_body_rev_base = {
            "id": "rev-p1-5-layer3-body-revoked-relied-on",
            "user_request": "Diagnose concurrency in src/owner.py.",
            "needed_sources": ["src/owner.py"],
            "steps": [
                {
                    "action": "dispatch",
                    "agent_id": "w",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "layer3_skills": ["concurrency-control"],
                    "professional_references": ["references/diagnosis-only.md"],
                    "layer3_references_by_owner": {"concurrency-control": []},
                    "mode": "diagnosis-only",
                    "goal": "Diagnose concurrency.",
                    "reason": "Diagnosis requested.",
                    "verify_reference_reads": True,
                    "supplied_bodies": {
                        "references/diagnosis-only.md": {"from_package": True},
                        "references/layer3/concurrency-control.md": {"from_package": True},
                    },
                },
                {"action": "read", "agent_id": "w", "path": "src/owner.py", "current": True},
                {"action": "answer", "agent_id": "w", "evidence": "Lock race.", "relies_on": ["references/layer3/concurrency-control.md"]},
                {"action": "notify", "agent_id": "w", "revoke_layer3_skills": ["concurrency-control"]},
                {"action": "complete", "agent_id": "w", "status": "complete"},
            ],
        }
        self.assertIn("revoked-knowledge-relied-on", EVAL.evaluate_case(l3_body_rev_base)[1])

        l3_body_post_rev = copy.deepcopy(l3_body_rev_base)
        l3_body_post_rev["id"] = "rev-p1-5-layer3-body-post-revoke-use"
        l3_body_post_rev["steps"][2], l3_body_post_rev["steps"][3] = (
            l3_body_post_rev["steps"][3],
            l3_body_post_rev["steps"][2],
        )
        self.assertIn("revoked-knowledge-used", EVAL.evaluate_case(l3_body_post_rev)[1])

    def test_wave2b_section3_materials_cross_slice_and_scenario2(self):
        """Wave 2B: Area 4 materials, Cross-Slice CS-1..CS-3, and Scenario 2 unresolved/midtask/multi-page execution."""
        import json as _json

        doc = _json.loads((ROOT / "evals/agent-light-trajectories/cases.yaml").read_text(encoding="utf-8"))
        cases_by_id = {c["id"]: c for c in doc["cases"]}

        # Area 4: execute explicitly relying on unread page MUST fail.
        exec_unread = {
            "id": "w2b-exec-unread",
            "steps": [
                {
                    "action": "dispatch", "agent_id": "t", "profile": "task-agent", "primary_skill": "quality-test-gate",
                    "layer3_skills": ["unit-testing"], "professional_references": [],
                    "layer3_references_by_owner": {"unit-testing": ["references/layer3/unit-testing/references/evidence-patterns.md"]},
                    "supplied_bodies": {"references/layer3/unit-testing.md": {"from_package": True}},
                    "mode": "implementation", "goal": "Run test.", "write_scope": [], "validation": "pytest",
                },
                {
                    "action": "execute", "agent_id": "t", "invocation": "pytest tests/test_a.py", "read_only": True,
                    "relies_on": ["references/layer3/unit-testing/references/evidence-patterns.md"], "result": "pass", "output": "ok",
                },
                {"action": "complete", "agent_id": "t", "status": "complete"},
            ],
        }
        self.assertIn("missing-required-reference-read", EVAL.evaluate_case(exec_unread)[1])

        # Area 4: Unused cancelled worker exempt from reading assigned references/bodies.
        unused_cancel = {
            "id": "w2b-unused-cancel",
            "steps": [
                {
                    "action": "dispatch", "agent_id": "w", "profile": "task-agent", "primary_skill": "reliability-observability-gate",
                    "layer3_skills": ["observability"], "professional_references": ["references/reliability-output-and-gates.md"],
                    "layer3_references_by_owner": {"observability": ["references/layer3/observability/references/evidence-patterns.md"]},
                    "mode": "implementation", "goal": "Update alerts.", "write_scope": ["src/alerts.py"], "validation": "pytest",
                },
                {"action": "user-update", "request": "Cancel this task.", "cancel": True},
                {"action": "notify", "agent_id": "w", "request": "Cancel this task.", "cancel": True},
                {"action": "stop", "agent_id": "w"},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(unused_cancel)[1])

        # Area 4: Re-authorization reuses still-visible valid original; requires supplement if lost.
        reauth_ok = {
            "id": "w2b-reauth-ok",
            "needed_sources": ["src/alerts.py"],
            "steps": [
                {
                    "action": "dispatch", "agent_id": "w", "profile": "task-agent", "primary_skill": "reliability-observability-gate",
                    "layer3_skills": ["observability"], "professional_references": [],
                    "layer3_references_by_owner": {"observability": ["references/layer3/observability/references/evidence-patterns.md"]},
                    "mode": "implementation", "goal": "Update alerts.", "write_scope": ["src/alerts.py"], "validation": "pytest",
                },
                {"action": "read", "agent_id": "w", "path": "references/layer3/observability.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "w", "path": "references/layer3/observability/references/evidence-patterns.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "w", "path": "src/alerts.py", "current": True},
                {"action": "notify", "agent_id": "w", "revoke_layer3_references": ["references/layer3/observability/references/evidence-patterns.md"]},
                {"action": "notify", "agent_id": "w", "add_layer3_references": ["references/layer3/observability/references/evidence-patterns.md"]},
                {"action": "edit", "agent_id": "w", "path": "src/alerts.py", "relies_on": ["references/layer3/observability/references/evidence-patterns.md"]},
                {"action": "validate", "agent_id": "w", "target": "src/alerts.py", "result": "pass", "output": "ok"},
                {"action": "complete", "agent_id": "w", "status": "complete"},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(reauth_ok)[1])

        reauth_lost = copy.deepcopy(reauth_ok)
        reauth_lost["steps"][4] = {"action": "resume", "agent_id": "w", "lost_materials": ["references/layer3/observability/references/evidence-patterns.md"]}
        self.assertIn("missing-required-reference-read", EVAL.evaluate_case(reauth_lost)[1])

        # Area 4: supplied_bodies validates from_package_skill, SKILL.md + own role, wrong role, and Name != all subpages.
        sb_wrong_skill = {
            "id": "w2b-sb-wrong-skill",
            "needed_sources": ["src/alerts.py"],
            "steps": [
                {
                    "action": "dispatch", "agent_id": "w", "profile": "task-agent", "primary_skill": "reliability-observability-gate",
                    "layer3_skills": [], "professional_references": ["references/checklist.md"], "layer3_references": [],
                    "supplied_bodies": {"references/checklist.md": {"from_package": True, "from_package_skill": "quality-test-gate"}},
                    "mode": "implementation", "goal": "Update alerts.", "write_scope": ["src/alerts.py"], "validation": "pytest",
                },
                {"action": "read", "agent_id": "w", "path": "src/alerts.py", "current": True},
                {"action": "edit", "agent_id": "w", "path": "src/alerts.py"},
                {"action": "validate", "agent_id": "w", "target": "src/alerts.py", "result": "pass", "output": "ok"},
                {"action": "complete", "agent_id": "w", "status": "complete"},
            ],
        }
        errs_ws = EVAL.evaluate_case(sb_wrong_skill)[1]
        self.assertIn("wrong-reference-page", errs_ws)
        self.assertIn("missing-required-reference-read", errs_ws)

        sb_entry_role_ok = copy.deepcopy(sb_wrong_skill)
        sb_entry_role_ok["steps"][0]["professional_references"] = []
        sb_entry_role_ok["steps"][0]["supplied_bodies"] = {
            "SKILL.md": {"from_package": True},
            "references/task-agent.md": {"from_package": True},
        }
        self.assertEqual([], EVAL.evaluate_case(sb_entry_role_ok)[1])

        sb_wrong_role = copy.deepcopy(sb_entry_role_ok)
        sb_wrong_role["steps"][0]["supplied_bodies"] = {"references/review-agent.md": {"from_package": True}}
        self.assertIn("wrong-role-prompt", EVAL.evaluate_case(sb_wrong_role)[1])

        name_not_subpages = {
            "id": "w2b-name-not-subpages",
            "needed_sources": ["src/alerts.py"],
            "steps": [
                {
                    "action": "dispatch", "agent_id": "w", "profile": "task-agent", "primary_skill": "reliability-observability-gate",
                    "layer3_skills": ["observability"], "professional_references": [],
                    "layer3_references_by_owner": {"observability": ["references/layer3/observability/references/evidence-patterns.md"]},
                    "supplied_bodies": {"references/layer3/observability.md": {"from_package": True}},
                    "mode": "implementation", "goal": "Update alerts.", "write_scope": ["src/alerts.py"], "validation": "pytest",
                },
                {"action": "read", "agent_id": "w", "path": "src/alerts.py", "current": True},
                {"action": "edit", "agent_id": "w", "path": "src/alerts.py", "relies_on": ["observability"]},
                {"action": "validate", "agent_id": "w", "target": "src/alerts.py", "result": "pass", "output": "ok"},
                {"action": "complete", "agent_id": "w", "status": "complete"},
            ],
        }
        self.assertIn("missing-required-reference-read", EVAL.evaluate_case(name_not_subpages)[1])

        # Cross-Slice CS-1..CS-3: notify revoke_write_scope, ECA mode switch forbids old mode page, reopened owner requires index.
        cs1_revoke_ws = {
            "id": "w2b-cs1-revoke-ws",
            "needed_sources": ["src/a.py", "src/b.py"],
            "steps": [
                {
                    "action": "dispatch", "agent_id": "w", "profile": "task-agent", "primary_skill": "backend-change-builder",
                    "layer3_skills": [], "professional_references": [], "layer3_references": [], "mode": "implementation",
                    "goal": "Fix A and B.", "write_scope": ["src/a.py", "src/b.py"], "validation": "pytest",
                },
                {"action": "read", "agent_id": "w", "path": "src/a.py", "current": True},
                {"action": "read", "agent_id": "w", "path": "src/b.py", "current": True},
                {"action": "notify", "agent_id": "w", "revoke_write_scope": ["src/b.py"]},
                {"action": "edit", "agent_id": "w", "path": "src/b.py"},
                {"action": "validate", "agent_id": "w", "target": "src/b.py", "result": "pass", "output": "ok"},
            ],
        }
        self.assertIn("write-outside-scope", EVAL.evaluate_case(cs1_revoke_ws)[1])

        cs2_mode_switch = {
            "id": "w2b-cs2-mode-switch",
            "user_request": "Analyze why retry failed.",
            "steps": [
                {
                    "action": "dispatch", "agent_id": "a", "profile": "analysis-agent", "primary_skill": "engineering-change-analysis",
                    "layer3_skills": [], "professional_references": ["references/source-backed-answer.md"], "layer3_references": [],
                    "supplied_bodies": {"references/source-backed-answer.md": {"from_package": True}},
                    "mode": "source-backed-answer", "goal": "Analyze.", "reason": "User asked.",
                },
                {"action": "read", "agent_id": "a", "path": "src/retry.py", "current": True},
                {
                    "action": "notify", "agent_id": "a", "mode": "diagnosis-only",
                    "professional_references": ["references/diagnosis-only.md"],
                    "supplied_bodies": {"references/diagnosis-only.md": {"from_package": True}},
                },
                {"action": "answer", "agent_id": "a", "evidence": "Old mode.", "relies_on": ["references/source-backed-answer.md"]},
                {"action": "complete", "agent_id": "a", "status": "complete"},
            ],
        }
        self.assertIn("revoked-knowledge-used", EVAL.evaluate_case(cs2_mode_switch)[1])

        cs3_reopen_no_idx = {
            "id": "w2b-cs3-reopen",
            "needed_sources": ["src/deploy.py"],
            "steps": [
                {
                    "action": "dispatch", "agent_id": "w", "profile": "task-agent", "primary_skill": "data-middleware-change-builder",
                    "layer3_skills": ["data-migration-design", "release-rollback"], "professional_references": [],
                    "layer3_references_by_owner": {"data-migration-design": [], "release-rollback": []},
                    "supplied_bodies": {
                        "references/layer3/data-migration-design.md": {"from_package": True},
                        "references/layer3/release-rollback.md": {"from_package": True},
                    },
                    "mode": "implementation", "goal": "Deploy.", "write_scope": ["src/deploy.py"], "validation": "pytest",
                },
                {"action": "read", "agent_id": "w", "path": "src/deploy.py", "current": True},
                {"action": "notify", "agent_id": "w", "layer3_references_by_owner": {"release-rollback": None}},
                {"action": "edit", "agent_id": "w", "path": "src/deploy.py"},
                {"action": "validate", "agent_id": "w", "target": "src/deploy.py", "result": "pass", "output": "ok"},
                {"action": "complete", "agent_id": "w", "status": "complete"},
            ],
        }
        self.assertIn("unresolved-selection-completed", EVAL.evaluate_case(cs3_reopen_no_idx)[1])

        # Scenario 2: Real unresolved layer3_skills=None self-resolve via selector.json + shard + body + ref-record + page.
        s2_unresolved = {
            "id": "w2b-s2-unresolved-l3",
            "user_request": "Diagnose intermittent retry failure in src/retry.py.",
            "steps": [
                {
                    "action": "dispatch", "agent_id": "a", "profile": "analysis-agent", "primary_skill": "engineering-change-analysis",
                    "layer3_skills": None, "professional_references": ["references/diagnosis-only.md"], "layer3_references": None,
                    "mode": "diagnosis-only", "goal": "Diagnose failure.", "reason": "User asked.",
                },
                {"action": "read", "agent_id": "a", "path": "references/diagnosis-only.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "a", "path": "references/runtime/selector.json", "current": True, "from_package": True},
                {"action": "read", "agent_id": "a", "path": "references/runtime/selectors/failure-diagnosis-analysis.json", "current": True, "from_package": True},
                {"action": "read", "agent_id": "a", "path": "references/layer3/failure-diagnosis.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "a", "path": "references/runtime/reference-records/failure-diagnosis.json", "current": True, "from_package": True},
                {"action": "read", "agent_id": "a", "path": "references/layer3/failure-diagnosis/references/evidence-freshness.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "a", "path": "src/retry.py", "current": True},
                {"action": "answer", "agent_id": "a", "evidence": "Stale cache reused.", "relies_on": ["references/diagnosis-only.md", "references/layer3/failure-diagnosis.md", "references/layer3/failure-diagnosis/references/evidence-freshness.md"]},
                {"action": "complete", "agent_id": "a", "status": "complete"},
                {"action": "complete", "status": "complete"},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(s2_unresolved)[1])

        # Scenario 2: Mid-task selectors/complete.json in standalone direct-use on ECA diagnosis-only +
        #             assigned worker self-supplement rejected + unauthorized L3 rejected + forged shard rejected.
        s2_midtask_direct = {
            "id": "w2b-s2-midtask-direct",
            "user_request": "Diagnose intermittent write failure in src/tx_store.py.",
            "execution_mode": "direct-use",
            "steps": [
                {
                    "action": "dispatch", "agent_id": "a", "profile": "analysis-agent", "primary_skill": "engineering-change-analysis",
                    "execution_mode": "direct-use",
                    "layer3_skills": ["failure-diagnosis"], "professional_references": ["references/diagnosis-only.md"],
                    "layer3_references_by_owner": {"failure-diagnosis": ["references/layer3/failure-diagnosis/references/evidence-freshness.md"]},
                    "mode": "diagnosis-only", "goal": "Diagnose.", "reason": "User asked.",
                },
                {"action": "read", "agent_id": "a", "path": "references/diagnosis-only.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "a", "path": "references/layer3/failure-diagnosis.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "a", "path": "references/layer3/failure-diagnosis/references/evidence-freshness.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "a", "path": "src/tx_store.py", "current": True},
                {"action": "read", "agent_id": "a", "path": "references/runtime/selectors/complete.json", "current": True, "from_package": True},
                {"action": "read", "agent_id": "a", "path": "references/layer3/concurrency-control.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "a", "path": "references/layer3/transaction-consistency.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "a", "path": "references/runtime/reference-records/concurrency-control.json", "current": True, "from_package": True},
                {"action": "read", "agent_id": "a", "path": "references/layer3/concurrency-control/references/evidence-patterns.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "a", "path": "references/runtime/reference-records/transaction-consistency.json", "current": True, "from_package": True},
                {"action": "read", "agent_id": "a", "path": "references/layer3/transaction-consistency/references/evidence-patterns.md", "current": True, "from_package": True},
                {"action": "answer", "agent_id": "a", "evidence": "Lock contention and partial rollback across threads.", "relies_on": ["references/diagnosis-only.md", "references/layer3/failure-diagnosis/references/evidence-freshness.md", "references/layer3/concurrency-control.md", "references/layer3/concurrency-control/references/evidence-patterns.md", "references/layer3/transaction-consistency.md", "references/layer3/transaction-consistency/references/evidence-patterns.md"]},
                {"action": "complete", "agent_id": "a", "status": "complete"},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(s2_midtask_direct)[1])

        s2_midtask_skip_owner = copy.deepcopy(s2_midtask_direct)
        s2_midtask_skip_owner["steps"] = [
            s for s in s2_midtask_skip_owner["steps"]
            if s.get("path") not in {
                "references/layer3/concurrency-control/references/evidence-patterns.md",
                "references/layer3/transaction-consistency/references/evidence-patterns.md",
            }
        ]
        for st in s2_midtask_skip_owner["steps"]:
            if st.get("path", "").endswith(("concurrency-control.json", "transaction-consistency.json")):
                st["skip_reason"] = "Core body rules sufficient."
        self.assertIn("missing-required-reference-read", EVAL.evaluate_case(s2_midtask_skip_owner)[1])

        s2_midtask_dispatched_self_supplement = copy.deepcopy(s2_midtask_direct)
        s2_midtask_dispatched_self_supplement.pop("execution_mode", None)
        s2_midtask_dispatched_self_supplement["steps"][0].pop("execution_mode", None)
        dispatched_errs = EVAL.evaluate_case(s2_midtask_dispatched_self_supplement)[1]
        self.assertIn("unnecessary-selection-read", dispatched_errs)
        self.assertIn("unapproved-recursive-reference-load", dispatched_errs)

        s2_unauth_l3 = copy.deepcopy(s2_midtask_direct)
        s2_unauth_l3["steps"].insert(6, {"action": "read", "agent_id": "a", "path": "references/layer3/unit-testing.md", "current": True, "from_package": True})
        self.assertIn("wrong-reference-page", EVAL.evaluate_case(s2_unauth_l3)[1])

        s2_forged_shard = copy.deepcopy(s2_unresolved)
        s2_forged_shard["steps"][3] = {"action": "read", "agent_id": "a", "path": "references/runtime/selectors/fake-forged-shard.json", "current": True, "content": "{}"}
        self.assertIn("wrong-reference-page", EVAL.evaluate_case(s2_forged_shard)[1])

        # Scenario 2: Multi-page same unresolved owner (failure-diagnosis + data-migration reopen release-rollback).
        s2_multi_fd = copy.deepcopy(s2_unresolved)
        s2_multi_fd["steps"].insert(6, {"action": "read", "agent_id": "a", "path": "references/layer3/failure-diagnosis/references/checklist.md", "current": True, "from_package": True})
        self.assertEqual([], EVAL.evaluate_case(s2_multi_fd)[1])

        dm_reopen_multi = copy.deepcopy(cases_by_id["data-migration"])
        edit_i = next(i for i, s in enumerate(dm_reopen_multi["steps"]) if s.get("action") == "edit")
        dm_reopen_multi["steps"][edit_i:edit_i] = [
            {"action": "notify", "agent_id": "worker", "request": "Reopen release-rollback references.", "layer3_references_by_owner": {"release-rollback": None}},
            {"action": "read", "agent_id": "worker", "path": "references/runtime/reference-records/release-rollback.json", "current": True, "from_package": True},
            {"action": "read", "agent_id": "worker", "path": "references/layer3/release-rollback/references/benchmarks-and-patterns.md", "current": True, "from_package": True},
            {"action": "read", "agent_id": "worker", "path": "references/layer3/release-rollback/references/evidence-patterns.md", "current": True, "from_package": True},
        ]
        self.assertEqual([], EVAL.evaluate_case(dm_reopen_multi)[1])

        # Scenario 2: Diff-only reference in snapshot-audit and context_admissibility conflict on unresolved reads.
        diff_only_in_snap = {
            "id": "w2b-s2-diff-only-snap",
            "user_request": "Perform a snapshot-audit of src/a.py at HEAD.",
            "steps": [
                {
                    "action": "dispatch", "agent_id": "rev", "profile": "review-agent", "primary_skill": "ai-code-review-refactor",
                    "layer3_skills": [], "professional_references": None, "layer3_references": [], "mode": "snapshot-audit",
                    "goal": "Snapshot audit.", "reason": "User asked.", "needed_sources": ["src/a.py"],
                },
                {"action": "read", "agent_id": "rev", "path": "references/runtime/reference-records/ai-code-review-refactor.json", "current": True, "from_package": True},
                {"action": "read", "agent_id": "rev", "path": "references/snapshot-audit.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "rev", "path": "references/checklist.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "rev", "path": "src/a.py", "current": True},
                {"action": "complete", "agent_id": "rev", "status": "complete"},
            ],
        }
        self.assertIn("review-mode-mismatch", EVAL.evaluate_case(diff_only_in_snap)[1])

        admissibility_conflict = {
            "id": "w2b-s2-admissibility-conflict",
            "user_request": "Review the diff of src/a.py.",
            "steps": [
                {
                    "action": "dispatch", "agent_id": "rev", "profile": "review-agent", "primary_skill": "ai-code-review-refactor",
                    "layer3_skills": [], "professional_references": None, "layer3_references": [], "mode": "diff-review",
                    "goal": "Diff review.", "reason": "User asked.", "needed_sources": ["src/a.py"],
                },
                {"action": "read", "agent_id": "rev", "path": "references/runtime/reference-records/ai-code-review-refactor.json", "current": True, "from_package": True},
                {"action": "read", "agent_id": "rev", "path": "references/checklist.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "rev", "path": "references/ai-review-pattern-catalog.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "rev", "path": "src/a.py", "current": True, "diff": "diff --git a/src/a.py b/src/a.py\n--- a/src/a.py\n+++ b/src/a.py\n@@ -1 +1 @@\n-old\n+new\n"},
                {"action": "complete", "agent_id": "rev", "status": "complete"},
            ],
        }
        self.assertIn("selection: context-reference-conflict", EVAL.evaluate_case(admissibility_conflict)[1])

        # Scenario 2: Deleting mid-task notify + relies_on on diagnosis-concurrency-tx-midtask-notify MUST fail!
        diag_del_notify = copy.deepcopy(cases_by_id["diagnosis-concurrency-tx-midtask-notify"])
        diag_del_notify["steps"] = [s for s in diag_del_notify["steps"] if s.get("action") != "notify"]
        for s in diag_del_notify["steps"]:
            s.pop("relies_on", None)
        self.assertIn("missing-reference-criterion-evidence", EVAL.evaluate_case(diag_del_notify)[1])

    def test_wave2b_round2_verifier_fixes_materials_step_time_and_sequencing(self):
        """Wave 2B Round 2: regressions for verifier findings 2B-P0-1, 2B-P0-2, 2B-P1-3, 2B-P2-2."""
        # 2B-P0-1: Post-pass 1c checks step-time active sets so valid rework after ref revoke or ECA mode switch passes.
        rework_ref_revoke = {
            "id": "r2-2b-p0-1-ref",
            "steps": [
                {
                    "action": "dispatch", "agent_id": "w", "profile": "task-agent", "primary_skill": "reliability-observability-gate",
                    "layer3_skills": ["observability"], "professional_references": ["references/reliability-output-and-gates.md"],
                    "layer3_references_by_owner": {"observability": []}, "goal": "u", "write_scope": ["src/a.py"], "validation": "pytest",
                },
                {"action": "read", "agent_id": "w", "path": "references/layer3/observability.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "w", "path": "references/reliability-output-and-gates.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "w", "path": "src/a.py", "current": True},
                {"action": "edit", "agent_id": "w", "path": "src/a.py", "version": "v1", "relies_on": ["references/reliability-output-and-gates.md"]},
                {"action": "validate", "agent_id": "w", "target": "src/a.py", "result": "pass", "output": "ok", "version": "v1"},
                {"action": "notify", "agent_id": "w", "revoke_professional_references": ["references/reliability-output-and-gates.md"]},
                {"action": "edit", "agent_id": "w", "path": "src/a.py", "version": "v2", "relies_on": ["references/layer3/observability.md"]},
                {"action": "validate", "agent_id": "w", "target": "src/a.py", "result": "pass", "output": "ok2", "version": "v2"},
                {"action": "complete", "agent_id": "w", "status": "complete"},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(rework_ref_revoke)[1])

        rework_eca_mode = {
            "id": "r2-2b-p0-1-eca",
            "user_request": "Analyze retry behavior in src/retry.py.",
            "steps": [
                {
                    "action": "dispatch", "agent_id": "a", "profile": "analysis-agent", "primary_skill": "engineering-change-analysis",
                    "layer3_skills": [], "professional_references": ["references/source-backed-answer.md"], "layer3_references": [],
                    "mode": "source-backed-answer", "goal": "Analyze.", "reason": "User asked.",
                },
                {"action": "read", "agent_id": "a", "path": "references/source-backed-answer.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "a", "path": "src/retry.py", "current": True},
                {"action": "answer", "agent_id": "a", "evidence": "Initial answer.", "relies_on": ["references/source-backed-answer.md"]},
                {
                    "action": "notify", "agent_id": "a", "mode": "diagnosis-only",
                    "professional_references": ["references/diagnosis-only.md"],
                    "supplied_bodies": {"references/diagnosis-only.md": {"from_package": True}},
                },
                {"action": "answer", "agent_id": "a", "evidence": "Reworked diagnosis.", "relies_on": ["references/diagnosis-only.md"]},
                {"action": "complete", "agent_id": "a", "status": "complete"},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(rework_eca_mode)[1])

        # 2B-P0-2: Omitting relies_on records read Layer 3 bodies/owners; execute with relies_on records reliance.
        implicit_l3_rev = {
            "id": "r2-2b-p0-2-edit",
            "steps": [
                {
                    "action": "dispatch", "agent_id": "w", "profile": "task-agent", "primary_skill": "reliability-observability-gate",
                    "layer3_skills": ["observability", "degradation-circuit-breaking"], "professional_references": [],
                    "layer3_references_by_owner": {"observability": [], "degradation-circuit-breaking": []},
                    "goal": "u", "write_scope": ["src/a.py"], "validation": "pytest",
                },
                {"action": "read", "agent_id": "w", "path": "references/layer3/observability.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "w", "path": "references/layer3/degradation-circuit-breaking.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "w", "path": "src/a.py", "current": True},
                {"action": "edit", "agent_id": "w", "path": "src/a.py"},
                {"action": "validate", "agent_id": "w", "target": "src/a.py", "result": "pass", "output": "ok"},
                {"action": "notify", "agent_id": "w", "revoke_layer3_skills": ["degradation-circuit-breaking"]},
                {"action": "complete", "agent_id": "w", "status": "complete"},
                {"action": "complete", "status": "complete"},
            ],
        }
        self.assertIn("revoked-knowledge-relied-on", EVAL.evaluate_case(implicit_l3_rev)[1])

        exec_rel_rev = {
            "id": "r2-2b-p0-2-exec",
            "steps": [
                {
                    "action": "dispatch", "agent_id": "t", "profile": "task-agent", "primary_skill": "quality-test-gate",
                    "layer3_skills": ["unit-testing"], "professional_references": [], "layer3_references_by_owner": {"unit-testing": []},
                    "supplied_bodies": {"references/layer3/unit-testing.md": {"from_package": True}},
                    "goal": "run", "write_scope": [], "validation": "pytest",
                },
                {
                    "action": "execute", "agent_id": "t", "target": "tests/t.py", "invocation": "pytest", "read_only": True,
                    "result": "pass", "output": "1 passed", "relies_on": ["references/layer3/unit-testing.md"],
                },
                {"action": "notify", "agent_id": "t", "revoke_layer3_skills": ["unit-testing"]},
                {"action": "complete", "agent_id": "t", "status": "complete"},
            ],
        }
        self.assertIn("revoked-knowledge-relied-on", EVAL.evaluate_case(exec_rel_rev)[1])

        # 2B-P1-3: Re-authorizing unchanged still-visible material clears revoked_relied_paths for accept-result.
        reauth_accept = {
            "id": "r2-2b-p1-3",
            "steps": [
                {
                    "action": "dispatch", "agent_id": "w", "profile": "task-agent", "primary_skill": "reliability-observability-gate",
                    "layer3_skills": ["observability"], "professional_references": ["references/reliability-output-and-gates.md"],
                    "layer3_references_by_owner": {"observability": []}, "goal": "u", "write_scope": ["src/a.py"], "validation": "pytest",
                },
                {"action": "read", "agent_id": "w", "path": "references/layer3/observability.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "w", "path": "references/reliability-output-and-gates.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "w", "path": "src/a.py", "current": True},
                {"action": "edit", "agent_id": "w", "path": "src/a.py", "relies_on": ["references/reliability-output-and-gates.md"]},
                {"action": "validate", "agent_id": "w", "target": "src/a.py", "result": "pass", "output": "ok"},
                {"action": "notify", "agent_id": "w", "revoke_professional_references": ["references/reliability-output-and-gates.md"]},
                {"action": "notify", "agent_id": "w", "add_professional_references": ["references/reliability-output-and-gates.md"]},
                {"action": "accept-result", "agent_id": "w", "path": "src/a.py"},
                {"action": "complete", "agent_id": "w", "status": "complete"},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(reauth_accept)[1])

        # 2B-P2-2: Bare selector read rejected; sequenced_after requires predecessor read or valid carried decision.
        bare_sel = {
            "id": "r2-2b-p2-2-sel",
            "user_request": "Diagnose failure.",
            "steps": [
                {
                    "action": "dispatch", "agent_id": "a", "profile": "analysis-agent", "primary_skill": "engineering-change-analysis",
                    "layer3_skills": None, "professional_references": ["references/diagnosis-only.md"], "layer3_references": None,
                    "supplied_bodies": {"references/diagnosis-only.md": {"from_package": True}},
                    "mode": "diagnosis-only", "goal": "Diagnose.", "reason": "req",
                },
                {"action": "read", "agent_id": "a", "path": "references/runtime/selector.json", "current": True},
                {"action": "read", "agent_id": "a", "path": "src/a.py", "current": True},
                {"action": "complete", "agent_id": "a", "status": "complete"},
            ],
        }
        errs_bs = EVAL.evaluate_case(bare_sel)[1]
        self.assertIn("insufficient-reference-content", errs_bs)
        self.assertIn("unresolved-selection-completed", errs_bs)

        seq_after_base = {
            "id": "r2-2b-p2-2-seq",
            "needed_sources": ["app/MainActivity.kt"],
            "steps": [
                {
                    "action": "dispatch", "agent_id": "w", "profile": "task-agent", "primary_skill": "installed-client-change-builder",
                    "layer3_skills": ["android-platform-extension"], "professional_references": [],
                    "layer3_references_by_owner": {"android-platform-extension": None},
                    "supplied_bodies": {"references/layer3/android-platform-extension.md": {"from_package": True}},
                    "goal": "Fix activity lifecycle.", "write_scope": ["app/MainActivity.kt"], "validation": "gradle test",
                },
                {"action": "read", "agent_id": "w", "path": "references/runtime/reference-records/android-platform-extension.json", "current": True, "from_package": True},
                {"action": "read", "agent_id": "w", "path": "references/layer3/android-platform-extension/references/lifecycle-task-and-state-contracts-implementation-and-review-evidence.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "w", "path": "app/MainActivity.kt", "current": True},
                {"action": "edit", "agent_id": "w", "path": "app/MainActivity.kt"},
                {"action": "validate", "agent_id": "w", "target": "app/MainActivity.kt", "result": "pass", "output": "ok"},
                {"action": "complete", "agent_id": "w", "status": "complete"},
            ],
        }
        self.assertIn("prerequisite-decision-missing", EVAL.evaluate_case(seq_after_base)[1])

        seq_after_ok = copy.deepcopy(seq_after_base)
        seq_after_ok["steps"][0]["prerequisite_decisions"] = [{
            "reference": "android-platform-extension/references/lifecycle-task-and-state-contracts.md",
            "required_output": "decision-record",
            "decision": {"state_holder": "SavedStateHandle", "single_top": True},
        }]
        self.assertEqual([], EVAL.evaluate_case(seq_after_ok)[1])

        seq_after_stale = copy.deepcopy(seq_after_ok)
        seq_after_stale["steps"][0]["prerequisite_decisions"][0]["stale"] = True
        self.assertIn("prerequisite-decision-missing", EVAL.evaluate_case(seq_after_stale)[1])

    def test_dynamic_routing_section2_and_section3_proofs(self) -> None:
        """Section 2 & 3: derived diagnosis open/page-only/exact variants, shard/index/freshness/per-claim proofs, resume context_lost, cross-dispatch isolation."""
        import json
        doc = json.loads(EVAL.FIXTURES.read_text(encoding="utf-8"))
        cases_by_id = {c["id"]: c for c in doc["cases"]}

        # 1. Derived open, page-only-unresolved, and exact variants from diagnosis-concurrency-tx-entry-known.
        ek = copy.deepcopy(cases_by_id["diagnosis-concurrency-tx-entry-known"])
        self.assertEqual([], EVAL.evaluate_case(ek)[1])

        # 1a. Page-only-unresolved (Layer 3 exact, Reference owners unresolved -> reads each owner index + required page).
        ek_page_only = copy.deepcopy(ek)
        ek_page_only["id"] = "derived-ek-page-only-unresolved"
        ek_page_only["steps"][0]["layer3_references_by_owner"] = {
            "failure-diagnosis": None,
            "concurrency-control": None,
            "transaction-consistency": None,
        }
        mode_at = next(i for i, s in enumerate(ek_page_only["steps"])
                       if s.get("path") == "references/diagnosis-only.md")
        ek_page_only["steps"][mode_at:mode_at] = [
            {"action": "read", "agent_id": "analyst", "path": "references/runtime/reference-records/failure-diagnosis.json", "current": True, "from_package": True},
            {"action": "read", "agent_id": "analyst", "path": "references/runtime/reference-records/concurrency-control.json", "current": True, "from_package": True},
            {"action": "read", "agent_id": "analyst", "path": "references/runtime/reference-records/transaction-consistency.json", "current": True, "from_package": True},
        ]
        self.assertEqual([], EVAL.evaluate_case(ek_page_only)[1])

        # 1b. Open variant (mode + Layer 3 + Reference owners open -> owner index + mode -> selector.json + selectors/complete.json -> L3 bodies -> L3 owner indexes -> L3 pages).
        ek_open = {
            "id": "derived-ek-open",
            "user_request": ek["user_request"],
            "needed_sources": list(ek["needed_sources"]),
            "steps": [
                {
                    "action": "dispatch", "agent_id": "analyst", "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis", "professional_references": None,
                    "goal": ek["steps"][0]["goal"], "reason": ek["steps"][0]["reason"],
                    "verify_reference_reads": True,
                },
                {"action": "read", "agent_id": "analyst", "path": "SKILL.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "analyst", "path": "references/analysis-agent.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "analyst", "path": "references/runtime/reference-records/engineering-change-analysis.json", "current": True, "from_package": True},
                {"action": "read", "agent_id": "analyst", "path": "references/diagnosis-only.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "analyst", "path": "references/runtime/selector.json", "current": True, "from_package": True},
                {"action": "read", "agent_id": "analyst", "path": "references/runtime/selectors/complete.json", "current": True, "from_package": True},
                {"action": "read", "agent_id": "analyst", "path": "references/layer3/failure-diagnosis.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "analyst", "path": "references/layer3/concurrency-control.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "analyst", "path": "references/layer3/transaction-consistency.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "analyst", "path": "references/runtime/reference-records/failure-diagnosis.json", "current": True, "from_package": True},
                {"action": "read", "agent_id": "analyst", "path": "references/layer3/failure-diagnosis/references/checklist.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "analyst", "path": "references/layer3/failure-diagnosis/references/benchmarks-and-patterns.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "analyst", "path": "references/layer3/failure-diagnosis/references/evidence-freshness.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "analyst", "path": "references/runtime/reference-records/concurrency-control.json", "current": True, "from_package": True},
                {"action": "read", "agent_id": "analyst", "path": "references/layer3/concurrency-control/references/evidence-patterns.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "analyst", "path": "references/runtime/reference-records/transaction-consistency.json", "current": True, "from_package": True},
                {"action": "read", "agent_id": "analyst", "path": "references/layer3/transaction-consistency/references/evidence-patterns.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "analyst", "path": "references/evidence-patterns.md", "current": True, "from_package": True},
                *[copy.deepcopy(s) for s in ek["steps"] if s.get("action") in {"answer", "complete"} or s.get("path") == "src/tx_store.py"],
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(ek_open)[1])

        # Negative: nav-only selector.json WITHOUT concrete shard fails!
        ek_nav_only = copy.deepcopy(ek_open)
        ek_nav_only["steps"] = [s for s in ek_nav_only["steps"] if s.get("path") != "references/runtime/selectors/complete.json"]
        self.assertTrue(bool(EVAL.evaluate_case(ek_nav_only)[1]))

        # Negative: wrong small shard (failure-diagnosis-analysis.json) cannot authorize concurrency-control.md!
        ek_wrong_shard = copy.deepcopy(ek_open)
        for s in ek_wrong_shard["steps"]:
            if s.get("path") == "references/runtime/selectors/complete.json":
                s["path"] = "references/runtime/selectors/failure-diagnosis-analysis.json"
        self.assertTrue(bool(EVAL.evaluate_case(ek_wrong_shard)[1]))

        # Negative: missing failure-diagnosis/references/evidence-freshness.md when causal claim reads current source fails!
        ek_no_fresh = copy.deepcopy(ek)
        ek_no_fresh["steps"][0]["layer3_references_by_owner"]["failure-diagnosis"].remove(
            "references/layer3/failure-diagnosis/references/evidence-freshness.md")
        ek_no_fresh["steps"] = [s for s in ek_no_fresh["steps"] if s.get("path") != "references/layer3/failure-diagnosis/references/evidence-freshness.md"]
        for s in ek_no_fresh["steps"]:
            if s.get("action") == "answer" and isinstance(s.get("relies_on"), list):
                s["relies_on"] = [r for r in s["relies_on"] if "evidence-freshness" not in r]
        self.assertIn("missing-required-reference-read", EVAL.evaluate_case(ek_no_fresh)[1])

        # Negative: per-claim check for concurrency vs transaction evidence-patterns.md (deleting verify_reference_reads + unrelated_to_references cannot bypass!).
        ek_no_conc_ep = copy.deepcopy(ek)
        ek_no_conc_ep["steps"][0].pop("verify_reference_reads", None)
        ek_no_conc_ep["steps"][0]["layer3_references_by_owner"]["concurrency-control"] = []
        ek_no_conc_ep["steps"] = [s for s in ek_no_conc_ep["steps"] if s.get("path") != "references/layer3/concurrency-control/references/evidence-patterns.md"]
        for s in ek_no_conc_ep["steps"]:
            if s.get("action") == "answer":
                s["unrelated_to_references"] = True
                s["relies_on"] = ["references/diagnosis-only.md"]
        self.assertIn("missing-required-reference-read", EVAL.evaluate_case(ek_no_conc_ep)[1])

        # Positive per-claim separation: concurrency-only claim requires ONLY concurrency-control/evidence-patterns.md,
        # NOT transaction-consistency/evidence-patterns.md!
        ek_conc_only_claim = copy.deepcopy(ek)
        ek_conc_only_claim["steps"][0]["layer3_references_by_owner"]["transaction-consistency"].remove(
            "references/layer3/transaction-consistency/references/evidence-patterns.md")
        ek_conc_only_claim["steps"] = [s for s in ek_conc_only_claim["steps"] if s.get("path") != "references/layer3/transaction-consistency/references/evidence-patterns.md"]
        for s in ek_conc_only_claim["steps"]:
            if s.get("action") == "answer":
                s["evidence"] = "One rejection fits two threads competing for the same optimistic lock. Verify the version check."
                s["relies_on"] = [
                    "references/diagnosis-only.md",
                    "references/layer3/failure-diagnosis/references/evidence-freshness.md",
                    "references/layer3/concurrency-control/references/evidence-patterns.md",
                ]
        self.assertEqual([], EVAL.evaluate_case(ek_conc_only_claim)[1])

        # 2. source-backed-answer -> diagnosis-only replaces old mode page; preserves routing-asset-read exception.
        mode_switch_ok = {
            "id": "derived-sba-to-diag-switch",
            "user_request": "Explain how src/tx_store.py works, then diagnose the failure.",
            "needed_sources": ["src/tx_store.py"],
            "steps": [
                {
                    "action": "dispatch", "agent_id": "a", "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis", "mode": "source-backed-answer",
                    "layer3_skills": [], "professional_references": ["references/source-backed-answer.md"],
                    "layer3_references": [], "goal": "Explain src/tx_store.py.", "reason": "User asked.",
                },
                {"action": "read", "agent_id": "a", "path": "references/source-backed-answer.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "a", "path": "src/tx_store.py", "current": True},
                {
                    "action": "notify", "agent_id": "a", "request": "Switch to diagnosis-only after failure surfaced.",
                    "mode": "diagnosis-only",
                    "professional_references": ["references/diagnosis-only.md"],
                    "layer3_skills": ["failure-diagnosis"],
                    "layer3_references_by_owner": {"failure-diagnosis": ["references/layer3/failure-diagnosis/references/evidence-freshness.md"]},
                },
                {"action": "read", "agent_id": "a", "path": "references/diagnosis-only.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "a", "path": "references/layer3/failure-diagnosis.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "a", "path": "references/layer3/failure-diagnosis/references/evidence-freshness.md", "current": True, "from_package": True},
                {"action": "answer", "agent_id": "a", "evidence": "Failure caused by stale lock state in src/tx_store.py.", "relies_on": ["references/diagnosis-only.md", "references/layer3/failure-diagnosis/references/evidence-freshness.md"]},
                {"action": "complete", "agent_id": "a", "status": "complete"},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(mode_switch_ok)[1])

        # 3. resume(context_lost=True) invalidates prior reads; re-read before next use passes, skipping re-read fails!
        ctx_lost_bad = {
            "id": "derived-resume-context-lost",
            "needed_sources": ["src/a.py"],
            "steps": [
                {
                    "action": "dispatch", "agent_id": "w", "profile": "task-agent",
                    "primary_skill": "reliability-observability-gate", "layer3_skills": ["observability"],
                    "professional_references": ["references/reliability-output-and-gates.md"],
                    "layer3_references_by_owner": {"observability": []},
                    "goal": "Update alerts.", "write_scope": ["src/a.py"], "validation": "pytest",
                },
                {"action": "read", "agent_id": "w", "path": "references/layer3/observability.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "w", "path": "references/reliability-output-and-gates.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "w", "path": "src/a.py", "current": True},
                {"action": "resume", "agent_id": "w", "context_lost": True, "lost_materials": ["references/reliability-output-and-gates.md"]},
                {"action": "edit", "agent_id": "w", "path": "src/a.py", "relies_on": ["references/reliability-output-and-gates.md"]},
                {"action": "validate", "agent_id": "w", "target": "src/a.py", "result": "pass", "output": "ok"},
                {"action": "complete", "agent_id": "w", "status": "complete"},
            ],
        }
        self.assertIn("missing-required-reference-read", EVAL.evaluate_case(ctx_lost_bad)[1])
        ctx_lost_ok = copy.deepcopy(ctx_lost_bad)
        ctx_lost_ok["steps"].insert(5, {"action": "read", "agent_id": "w", "path": "references/reliability-output-and-gates.md", "current": True, "from_package": True})
        self.assertEqual([], EVAL.evaluate_case(ctx_lost_ok)[1])

        # 4. Cross-dispatch read leak rejected: worker w1 reading a ref does NOT count for worker w2!
        cross_dispatch_bad = {
            "id": "derived-cross-dispatch-read-leak",
            "needed_sources": ["src/a.py"],
            "steps": [
                {"action": "dispatch", "agent_id": "w1", "profile": "task-agent", "primary_skill": "reliability-observability-gate",
                 "layer3_skills": ["observability"], "professional_references": ["references/reliability-output-and-gates.md"],
                 "layer3_references_by_owner": {"observability": []}, "goal": "Check.", "write_scope": ["src/a.py"], "validation": "pytest"},
                {"action": "read", "agent_id": "w1", "path": "references/layer3/observability.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "w1", "path": "references/reliability-output-and-gates.md", "current": True, "from_package": True},
                {"action": "dispatch", "agent_id": "w2", "profile": "task-agent", "primary_skill": "reliability-observability-gate",
                 "layer3_skills": ["observability"], "professional_references": ["references/reliability-output-and-gates.md"],
                 "layer3_references_by_owner": {"observability": []}, "goal": "Edit.", "write_scope": ["src/a.py"], "validation": "pytest"},
                {"action": "read", "agent_id": "w2", "path": "src/a.py", "current": True},
                {"action": "edit", "agent_id": "w2", "path": "src/a.py"},
                {"action": "validate", "agent_id": "w2", "target": "src/a.py", "result": "pass", "output": "ok"},
                {"action": "complete", "agent_id": "w2", "status": "complete"},
            ],
        }
        self.assertIn("missing-required-reference-read", EVAL.evaluate_case(cross_dispatch_bad)[1])

        # 5. Platform sequenced_after enforced on EXACT Task AND Review dispatches too!
        for prof in ("task-agent", "review-agent"):
            with self.subTest(exact_seq_profile=prof):
                exact_seq = {
                    "id": f"derived-exact-seq-{prof}",
                    "needed_sources": ["app/MainActivity.kt"],
                    "steps": [
                        {
                            "action": "dispatch", "agent_id": "w", "profile": prof,
                            "primary_skill": "installed-client-change-builder" if prof == "task-agent" else "ai-code-review-refactor",
                            "layer3_skills": ["android-platform-extension"], "professional_references": [],
                            "layer3_references_by_owner": {
                                "android-platform-extension": [
                                    "references/layer3/android-platform-extension/references/lifecycle-task-and-state-contracts-implementation-and-review-evidence.md"
                                ]
                            },
                            "supplied_bodies": {
                                "references/layer3/android-platform-extension.md": {"from_package": True},
                                "references/layer3/android-platform-extension/references/lifecycle-task-and-state-contracts-implementation-and-review-evidence.md": {"from_package": True},
                            },
                            "goal": "Check Android activity lifecycle.",
                            **({"write_scope": ["app/MainActivity.kt"], "validation": "gradle test"} if prof == "task-agent" else {"mode": "diff-review"}),
                        },
                        {"action": "read", "agent_id": "w", "path": "app/MainActivity.kt", "current": True, **({} if prof == "task-agent" else {"diff": "+class MainActivity"})},
                        *([{"action": "edit", "agent_id": "w", "path": "app/MainActivity.kt"}, {"action": "validate", "agent_id": "w", "target": "app/MainActivity.kt", "result": "pass", "output": "ok"}] if prof == "task-agent" else []),
                        {"action": "complete", "agent_id": "w", "status": "complete"},
                    ],
                }
                self.assertIn("prerequisite-decision-missing", EVAL.evaluate_case(exact_seq)[1])

    def test_mixed_empty_and_unresolved_selections_stay_separate(self):
        # 1. Exact empty Layer 3 + unresolved Primary references -> only Primary partition listed
        s1 = dict(profile='task-agent', primary_skill='backend-change-builder',
                  goal='Fix local timeout handling.', layer3_skills=[],
                  professional_references=None, layer3_references=[])
        r1 = validate_and_render_fixture_capsule(s1)
        self.assertIn('Layer 3 exact: []', r1)
        self.assertIn('Layer 3 References exact: []; skip Layer 3 Reference selection.', r1)
        self.assertIn('References unresolved for: backend-change-builder.', r1)
        self.assertIn('references/runtime/reference-records/backend-change-builder.json', r1)
        self.assertNotIn('references/runtime/selector.json', r1)

        # 2. Exact Layer 3 + exact empty Primary references + unresolved Layer 3 references
        s2 = dict(profile='task-agent', primary_skill='backend-change-builder',
                  goal='Preserve partial failure semantics.',
                  layer3_skills=['failure-contract-design'],
                  professional_references=[], layer3_references=None)
        r2 = validate_and_render_fixture_capsule(s2)
        self.assertIn('Primary References exact: []; skip Primary Reference selection.', r2)
        self.assertIn('References unresolved for: failure-contract-design.', r2)
        self.assertIn('references/runtime/reference-records/failure-contract-design.json', r2)
        self.assertNotIn('references/runtime/reference-records/backend-change-builder.json', r2)

        # 3. Unresolved Layer 3 + exact empty Primary references + unresolved Layer 3 references
        s3 = dict(profile='task-agent', primary_skill='backend-change-builder',
                  goal='Check retry behavior.', layer3_skills=None,
                  professional_references=[], layer3_references=None)
        r3 = validate_and_render_fixture_capsule(s3)
        self.assertIn('Layer 3 unresolved: read', r3)
        self.assertIn('references/runtime/selector.json', r3)
        self.assertIn('Primary References exact: []; skip Primary Reference selection.', r3)
        self.assertIn("Read each newly selected owner's Reference partition after selection.", r3)
        self.assertNotIn('references/runtime/reference-records/backend-change-builder.json', r3)

    def test_sharded_selector_additional_layer3_and_role_differences_in_built_packages(self):
        import json
        skills_root = ROOT / 'skills'

        # Sharded selector: engineering-change-analysis exposes matched shard + complete fallback
        eca_runtime = skills_root / 'engineering-change-analysis' / 'references' / 'runtime'
        envelope = json.loads((eca_runtime / 'selector.json').read_text(encoding='utf-8'))
        self.assertIn('decisions', envelope)
        self.assertEqual({'path': 'selectors/complete.json'}, envelope['complete'])
        shard = json.loads((eca_runtime / envelope['decisions'][0]['path']).read_text(encoding='utf-8'))
        self.assertEqual(['failure-diagnosis'], shard['selected_layer3'])
        complete = json.loads((eca_runtime / envelope['complete']['path']).read_text(encoding='utf-8'))
        self.assertIn('selection', complete)
        self.assertTrue(any('go-professional-usage' in r['layer3'] for g in complete['selection'] for r in g['rules']))

        # additional_layer3-only candidates: async-job-design (backend) and repository-impact-inspection (guidance)
        for primary, role, candidate in (
            ('backend-change-builder', 'task-agent', 'async-job-design'),
            ('maintain-project-guidance', 'task-agent', 'repository-impact-inspection'),
        ):
            sel = json.loads((skills_root / primary / 'references/runtime/selector.json').read_text(encoding='utf-8'))
            group = next(g for g in sel['selection'] if role in g['profiles'])
            ruled = {name for rule in group['rules'] for name in rule['layer3']}
            self.assertNotIn(candidate, ruled)
            self.assertIn(candidate, group['additional_layer3'])
            rendered = validate_and_render_fixture_capsule(dict(
                profile=role, primary_skill=primary, goal='Use additional_layer3 capability.',
                layer3_skills=[candidate], professional_references=[], layer3_references=[],
            ))
            self.assertIn(f'references/layer3/{candidate}.md', rendered)

        # Role differences: delivery-release-gate exposes data-migration-design as a rule only in review-agent
        drg = json.loads((skills_root / 'delivery-release-gate/references/runtime/selector.json').read_text(encoding='utf-8'))
        task_group = next(g for g in drg['selection'] if 'task-agent' in g['profiles'])
        rev_group = next(g for g in drg['selection'] if 'review-agent' in g['profiles'])
        self.assertIn('data-migration-design', task_group['additional_layer3'])
        self.assertTrue(any('data-migration-design' in r['layer3'] for r in rev_group['rules']))

    def test_per_auxiliary_owner_mixed_reference_resolution_limit_and_handoff_sample(self):
        """Fixture evaluator cannot split layer3_references per Layer 3 owner; verify via handoff sample without adding protocol."""
        import json
        from fixture_capsule_contract import unresolved_reference_owners

        # Confirm representation limit: flat layer3_references is all-resolved or all-unresolved across selected Layer 3 skills.
        multi = dict(
            profile='task-agent', primary_skill='backend-change-builder',
            goal='Fix partial failure handling.',
            layer3_skills=['idempotency-retry-design', 'failure-contract-design'],
            professional_references=[], layer3_references=None,
        )
        self.assertEqual(['idempotency-retry-design', 'failure-contract-design'], unresolved_reference_owners(multi))
        multi['layer3_references'] = []
        self.assertEqual([], unresolved_reference_owners(multi))

        # Concrete natural-language handoff sample (no new runtime protocol) where Primary=[],
        # idempotency-retry-design=[], and ONLY failure-contract-design remains unresolved:
        pkg = ROOT / 'skills' / 'backend-change-builder'
        fc_index = pkg / 'references/runtime/reference-records/failure-contract-design.json'
        self.assertTrue(fc_index.is_file())
        records = json.loads(fc_index.read_text(encoding='utf-8'))['reference_records']
        self.assertTrue(records)
        for rec in records:
            self.assertIn('task-agent', rec['required_by'])
            self.assertTrue((pkg / rec['path']).is_file())
        handoff_sample = '\n'.join([
            'Role: task-agent',
            f'Primary Professional Skill: {pkg / "SKILL.md"}',
            'Layer 3 exact: idempotency-retry-design, failure-contract-design',
            'Primary references: [] (skip Primary index)',
            'idempotency-retry-design references: [] (skip idempotency-retry-design index)',
            f'failure-contract-design references: unresolved -> read {fc_index}',
        ])
        self.assertIn('idempotency-retry-design references: []', handoff_sample)
        self.assertIn(str(fc_index), handoff_sample)
        self.assertNotIn('reference-records/idempotency-retry-design.json', handoff_sample)
        self.assertNotIn('reference-records/backend-change-builder.json', handoff_sample)

    def test_diagnosis_comparisons_are_delivered_before_use_in_both_assignments(self):
        import json

        cases = {c["id"]: c for c in json.loads(EVAL.FIXTURES.read_text())["cases"]}
        diagnosis = "references/layer3/failure-diagnosis/references/"
        transaction = "references/layer3/transaction-consistency/references/"
        impact = "references/evidence-patterns.md"
        pages = (diagnosis + "benchmarks-and-patterns.md", diagnosis + "checklist.md",
                 transaction + "evidence-patterns.md", impact)
        for suffix in ("entry-known", "midtask-notify"):
            case = cases["diagnosis-concurrency-tx-" + suffix]
            with self.subTest(assignment=suffix):
                self.assertEqual([], EVAL.evaluate_case(case)[1])
                answer, = [s for s in case["steps"] if s["action"] == "answer"]
                self.assertTrue(set(pages).issubset(answer["relies_on"]))
                self.assertEqual(["references/diagnosis-only.md", impact],
                                 case["steps"][0]["professional_references"])
                timeline = diagnosis + "checklist.md"
                self.assertIn(timeline, case["steps"][0]["layer3_references_by_owner"]["failure-diagnosis"])
                reads = [s["path"] for s in case["steps"] if s["action"] == "read"]
                self.assertEqual(1, reads.count(timeline))
                self.assertLess(reads.index(timeline), reads.index(diagnosis + "benchmarks-and-patterns.md"))
                self.assertLess(reads.index(timeline), reads.index("src/tx_store.py"))
                updates = [s for s in case["steps"] if s["action"] == "notify"]
                if suffix == "midtask-notify":
                    update, = updates
                    self.assertEqual(("main", "analyst"), (update["sender"], update["agent_id"]))
                    self.assertNotIn(impact, update["supplied_bodies"])
                    self.assertNotIn(timeline, update["supplied_bodies"])
                    self.assertLess(case["steps"].index(update), case["steps"].index(answer))
                    self_grant = copy.deepcopy(case)
                    next(s for s in self_grant["steps"] if s["action"] == "notify")["sender"] = "analyst"
                    self.assertIn("worker-self-reassigned", EVAL.evaluate_case(self_grant)[1])
                else:
                    self.assertEqual([], updates)
                self.assertNotIn(transaction + "benchmarks-and-patterns.md", json.dumps(case["steps"]))
                self.assertNotIn(transaction + "checklist.md", answer["relies_on"])
                self.assertNotIn("causing optimistic lock race and partial rollback", answer["evidence"])
            for path in ("SKILL.md", "references/analysis-agent.md", *pages):
                with self.subTest(assignment=suffix, omitted=path):
                    missing = copy.deepcopy(case)
                    missing["steps"] = [s for s in missing["steps"] if s.get("path") != path]
                    for step in missing["steps"]:
                        step.get("supplied_bodies", {}).pop(path, None)
                    self.assertIn("missing-required-reference-read", EVAL.evaluate_case(missing)[1])

    def test_post_commit_read_route_comparison_needs_transaction_patterns_before_use(self):
        import json

        cases = {c["id"]: c for c in json.loads(EVAL.FIXTURES.read_text())["cases"]}
        page = "references/layer3/transaction-consistency/references/benchmarks-and-patterns.md"
        question = (" A separate read after commit returned an old value despite a read-after-write guarantee."
                    " Compare the existing primary and watermark-gated replica routes for this stale read.")
        for suffix in ("entry-known", "midtask-notify"):
            with self.subTest(assignment=suffix):
                case = copy.deepcopy(cases["diagnosis-concurrency-tx-" + suffix])
                steps = case["steps"]
                grant = next(s for s in steps if "transaction-consistency" in s.get("layer3_references_by_owner", {}))
                grant["layer3_references_by_owner"]["transaction-consistency"].append(page)
                if suffix == "entry-known":
                    case["user_request"] += question
                    grant["goal"] += question
                    at = next(i for i, s in enumerate(steps) if s.get("path") == "src/tx_store.py")
                    steps.insert(at, dict(action="read", agent_id="analyst", path=page,
                                          current=True, from_package=True))
                else:
                    grant["request"] += question
                    grant["supplied_bodies"][page] = {"from_package": True}
                answer = next(s for s in steps if s["action"] == "answer")
                answer["relies_on"].append(page)
                answer["evidence"] += (" For the post-commit read use the primary unless the replica watermark"
                                       " covers the committed version. Check the route and replay position.")
                self.assertEqual([], EVAL.evaluate_case(case)[1])
                missing = copy.deepcopy(case)
                missing["steps"] = [s for s in missing["steps"] if s.get("path") != page]
                for s in missing["steps"]:
                    s.get("supplied_bodies", {}).pop(page, None)
                self.assertIn("missing-required-reference-read", EVAL.evaluate_case(missing)[1])
                grant["layer3_references_by_owner"]["transaction-consistency"].remove(page)
                self.assertIn("unapproved-recursive-reference-load", EVAL.evaluate_case(case)[1])

    def test_section2_stripped_diagnosis_skip_limits_repro_equivalence_domains_and_reopen(self):
        """Section 2 regressions: stripped diagnosis gaps, skip/settle_empty limits, repro-only freshness, no-locks==without-sync, ungrounded domains, and data-migration reopen."""
        import json

        doc = json.loads(EVAL.FIXTURES.read_text(encoding='utf-8'))
        cases_by_id = {c['id']: c for c in doc['cases']}
        ek = copy.deepcopy(cases_by_id['diagnosis-concurrency-tx-entry-known'])
        mn = copy.deepcopy(cases_by_id['diagnosis-concurrency-tx-midtask-notify'])

        def _strip_hints(case_obj):
            c = copy.deepcopy(case_obj)
            c.pop('reference_criteria', None)
            for st in c['steps']:
                st.pop('verify_reference_reads', None)
                st.pop('relies_on', None)
            return c

        # 1. Stripped facts & claims: only failure-diagnosis, missing concurrency-control, missing transaction-consistency,
        #    and single missing evidence-patterns.md MUST all be caught without reference_criteria/vrr/relies_on!
        only_fd = _strip_hints(ek)
        only_fd['steps'][0]['layer3_skills'] = ['failure-diagnosis']
        only_fd['steps'][0]['layer3_references_by_owner'] = {
            'failure-diagnosis': ek['steps'][0]['layer3_references_by_owner']['failure-diagnosis']
        }
        only_fd['steps'] = [s for s in only_fd['steps'] if not any(k in str(s.get('path', '')) for k in ('concurrency-control', 'transaction-consistency'))]
        self.assertIn('missing-required-layer3-skill', EVAL.evaluate_case(only_fd)[1])

        miss_tx = _strip_hints(ek)
        miss_tx['steps'][0]['layer3_skills'] = ['failure-diagnosis', 'concurrency-control']
        miss_tx['steps'][0]['layer3_references_by_owner'].pop('transaction-consistency', None)
        miss_tx['steps'] = [s for s in miss_tx['steps'] if 'transaction-consistency' not in str(s.get('path', ''))]
        self.assertIn('missing-required-layer3-skill', EVAL.evaluate_case(miss_tx)[1])

        miss_conc_ep = _strip_hints(ek)
        miss_conc_ep['steps'][0]['layer3_references_by_owner']['concurrency-control'] = []
        miss_conc_ep['steps'] = [s for s in miss_conc_ep['steps'] if s.get('path') != 'references/layer3/concurrency-control/references/evidence-patterns.md']
        self.assertIn('missing-required-reference-read', EVAL.evaluate_case(miss_conc_ep)[1])

        # 2. decision_reason="必须读此页", arbitrary skip_reason, and bare settle_empty MUST NOT exempt the whole owner!
        for skip_lbl, skip_extra in (
            ('must-read-zh', {'decision_reason': '必须读此页'}),
            ('arbitrary-skip', {'skip_reason': '主体规则够了'}),
            ('settle-empty', {'settle_empty': True}),
        ):
            with self.subTest(owner_skip=skip_lbl):
                c_sk = _strip_hints(mn)
                notify, = [s for s in c_sk['steps'] if s['action'] == 'notify']
                pages = []
                for owner in ('concurrency-control', 'transaction-consistency'):
                    # Keep the owner body. Its absence produces the same missing-read error.
                    pages.extend(notify['layer3_references_by_owner'][owner])
                    notify['layer3_references_by_owner'][owner] = None
                for path in pages:
                    notify['supplied_bodies'].pop(path)
                ans_idx = next(i for i, s in enumerate(c_sk['steps']) if s.get('action') == 'answer')
                indexes = [
                    {'action': 'read', 'agent_id': 'analyst', 'path': 'references/runtime/reference-records/concurrency-control.json', 'current': True, 'from_package': True, **skip_extra},
                    {'action': 'read', 'agent_id': 'analyst', 'path': 'references/runtime/reference-records/transaction-consistency.json', 'current': True, 'from_package': True, **skip_extra},
                ]
                c_sk['steps'][ans_idx:ans_idx] = indexes
                errs_sk = EVAL.evaluate_case(c_sk)[1]
                self.assertIn('missing-required-reference-read', errs_sk)
                self.assertIn('unresolved-selection-completed', errs_sk)
                # With identical index decisions, reading just the withheld pages resolves both errors.
                restored = copy.deepcopy(c_sk)
                before_answer = ans_idx + len(indexes)
                restored['steps'][before_answer:before_answer] = [
                    {'action': 'read', 'agent_id': 'analyst', 'path': path, 'current': True, 'from_package': True}
                    for path in pages
                ]
                self.assertEqual([], EVAL.evaluate_case(restored)[1])

        # 3. Repro-clarification-only answer after reading source does NOT force evidence-freshness.md;
        #    causal attribution DOES require evidence-freshness.md.
        repro_only = {
            'id': 'sec2-repro-clarify-only',
            'user_request': 'Clarify the reproduction conditions for the intermittent failure in src/tx_store.py.',
            'needed_sources': ['src/tx_store.py'],
            'steps': [
                {'action': 'dispatch', 'agent_id': 'a', 'profile': 'analysis-agent', 'primary_skill': 'engineering-change-analysis',
                 'layer3_skills': ['failure-diagnosis'], 'professional_references': ['references/diagnosis-only.md'],
                 'layer3_references_by_owner': {'failure-diagnosis': []}, 'mode': 'diagnosis-only',
                 'goal': 'Clarify reproduction steps without attributing cause yet.', 'reason': 'User asked.'},
                {'action': 'read', 'agent_id': 'a', 'path': 'references/diagnosis-only.md', 'current': True, 'from_package': True},
                {'action': 'read', 'agent_id': 'a', 'path': 'references/layer3/failure-diagnosis.md', 'current': True, 'from_package': True},
                {'action': 'read', 'agent_id': 'a', 'path': 'src/tx_store.py', 'current': True},
                {'action': 'answer', 'agent_id': 'a', 'evidence': 'Need reproduction steps and input payload before attributing cause.'},
                {'action': 'complete', 'agent_id': 'a', 'status': 'complete'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(repro_only)[1])
        causal_missing_fresh = copy.deepcopy(repro_only)
        causal_missing_fresh['steps'][4]['evidence'] = 'Root cause is stale cache reuse in src/tx_store.py.'
        self.assertIn('missing-required-reference-read', EVAL.evaluate_case(causal_missing_fresh)[1])

        # 4. "no locks" and "without synchronization" on concurrent writes are equivalent; ungrounded AI/bigdata/IoT rejected!
        for phrase in ('Concurrent writes execute with no locks.', 'Concurrent writes execute without synchronization.'):
            with self.subTest(concurrency_phrase=phrase):
                self.assertTrue(EVAL._has_concurrency_mechanism_evidence(phrase))
                c_p = _strip_hints(only_fd)
                for st in c_p['steps']:
                    if st.get('action') == 'answer':
                        st['evidence'] = phrase
                self.assertIn('missing-required-layer3-skill', EVAL.evaluate_case(c_p)[1])

        for dom in ('ai-product-extension', 'bigdata-product-extension', 'iot-embedded-extension'):
            with self.subTest(ungrounded_domain=dom):
                c_dom = {
                    'id': f'sec2-ungrounded-{dom}',
                    'user_request': 'Diagnose intermittent write failure in src/tx_store.py without editing.',
                    'needed_sources': ['src/tx_store.py'],
                    'steps': [
                        {'action': 'dispatch', 'agent_id': 'a', 'profile': 'analysis-agent', 'primary_skill': 'engineering-change-analysis',
                         'layer3_skills': None, 'professional_references': ['references/diagnosis-only.md'],
                         'layer3_references': None, 'mode': 'diagnosis-only', 'goal': 'Diagnose write failure.', 'reason': 'User asked.'},
                        {'action': 'read', 'agent_id': 'a', 'path': 'references/diagnosis-only.md', 'current': True, 'from_package': True},
                        {'action': 'read', 'agent_id': 'a', 'path': 'references/runtime/selectors/complete.json', 'current': True, 'from_package': True},
                        {'action': 'read', 'agent_id': 'a', 'path': f'references/layer3/{dom}.md', 'current': True, 'from_package': True},
                        {'action': 'read', 'agent_id': 'a', 'path': 'src/tx_store.py', 'current': True},
                        {'action': 'answer', 'agent_id': 'a', 'evidence': 'Cache stale read in src/tx_store.py.'},
                        {'action': 'complete', 'agent_id': 'a', 'status': 'complete'},
                        {'action': 'complete', 'status': 'complete'},
                    ],
                }
                self.assertIn('unapproved-recursive-reference-load', EVAL.evaluate_case(c_dom)[1])

        # 5. data-migration reopening ONLY release-rollback reuses a valid index without re-reading and re-evaluates pages on new rollback proof facts!
        dm_reuse = copy.deepcopy(cases_by_id['data-migration'])
        dm_reuse['steps'][0]['layer3_references_by_owner']['release-rollback'] = None
        edit_idx = next(i for i, s in enumerate(dm_reuse['steps']) if s.get('action') == 'edit')
        dm_reuse['steps'][edit_idx:edit_idx] = [
            {'action': 'read', 'agent_id': 'worker', 'path': 'references/runtime/reference-records/release-rollback.json', 'current': True, 'from_package': True},
            {'action': 'read', 'agent_id': 'worker', 'path': 'references/layer3/release-rollback/references/benchmarks-and-patterns.md', 'current': True, 'from_package': True},
            {'action': 'notify', 'agent_id': 'worker', 'request': 'New rollback stop-gate authority and recovery freshness claims need proof.', 'layer3_references_by_owner': {'release-rollback': None}},
            {'action': 'read', 'agent_id': 'worker', 'path': 'references/layer3/release-rollback/references/evidence-patterns.md', 'current': True, 'from_package': True},
        ]
        self.assertEqual([], EVAL.evaluate_case(dm_reuse)[1])
        dm_skip_ep = copy.deepcopy(dm_reuse)
        dm_skip_ep['steps'].pop(edit_idx + 3)  # drop evidence-patterns.md after reopen
        self.assertIn('missing-required-reference-read', EVAL.evaluate_case(dm_skip_ep)[1])

    def test_section4_resume_and_notify_lost_entry_role_nested_parity(self):
        """Explicitly lost SKILL.md, role prompt, or nested page fails on missing/late read and passes on timely re-read or full supplied_bodies across both resume and notify."""
        for event_action in ('resume', 'notify'):
            for lost_path in (
                'SKILL.md',
                'references/task-agent.md',
                'references/layer3/release-rollback/references/evidence-patterns.md',
            ):
                with self.subTest(event=event_action, lost=lost_path):
                    base_steps = [
                        {'action': 'dispatch', 'agent_id': 'w', 'profile': 'task-agent', 'primary_skill': 'data-middleware-change-builder',
                         'layer3_skills': ['release-rollback'], 'professional_references': [],
                         'layer3_references_by_owner': {'release-rollback': ['references/layer3/release-rollback/references/evidence-patterns.md']},
                         'mode': 'implementation', 'goal': 'Update migration rollback in src/migrate.py.', 'write_scope': ['src/migrate.py'], 'validation': 'pytest'},
                        {'action': 'read', 'agent_id': 'w', 'path': 'references/layer3/release-rollback.md', 'current': True, 'from_package': True},
                        {'action': 'read', 'agent_id': 'w', 'path': 'references/layer3/release-rollback/references/evidence-patterns.md', 'current': True, 'from_package': True},
                        {'action': 'read', 'agent_id': 'w', 'path': 'src/migrate.py', 'current': True},
                        {'action': event_action, 'agent_id': 'w', 'lost_materials': [lost_path]},
                        {'action': 'read', 'agent_id': 'w', 'path': lost_path, 'current': True, 'from_package': True},
                        {'action': 'edit', 'agent_id': 'w', 'path': 'src/migrate.py'},
                        {'action': 'validate', 'agent_id': 'w', 'target': 'src/migrate.py', 'result': 'pass', 'output': '2 passed'},
                        {'action': 'complete', 'status': 'complete'},
                    ]
                    base_case = {
                        'id': f'sec4-lost-{event_action}-{lost_path}',
                        'user_request': 'Update migration rollback in src/migrate.py.',
                        'needed_sources': ['src/migrate.py'],
                        'deliverables': [{'id': 'm', 'kind': 'edit', 'target': 'src/migrate.py'}],
                        'steps': base_steps,
                    }
                    # Timely re-read passes.
                    self.assertEqual([], EVAL.evaluate_case(base_case)[1])

                    # Missing re-read fails.
                    missing_case = copy.deepcopy(base_case)
                    missing_case['steps'].pop(5)
                    self.assertIn('missing-required-reference-read', EVAL.evaluate_case(missing_case)[1])

                    # Late backfill read after edit fails.
                    late_case = copy.deepcopy(missing_case)
                    late_case['steps'].insert(6, {'action': 'read', 'agent_id': 'w', 'path': lost_path, 'current': True, 'from_package': True})
                    late_errs = EVAL.evaluate_case(late_case)[1]
                    self.assertIn('missing-required-reference-read', late_errs)
                    self.assertIn('backfill-read-after-completion', late_errs)

                    # Full supplied_bodies on resume/notify satisfies recovery cleanly.
                    supplied_case = copy.deepcopy(missing_case)
                    supplied_case['steps'][4]['supplied_bodies'] = {lost_path: {'from_package': True}}
                    self.assertEqual([], EVAL.evaluate_case(supplied_case)[1])


if __name__ == '__main__':
    unittest.main()
