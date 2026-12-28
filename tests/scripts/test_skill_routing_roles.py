from __future__ import annotations

import importlib.util
import copy
import hashlib
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = str(ROOT / "scripts")
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

from fixture_capsule_contract import (
    validate_and_render_fixture_capsule,
)
from deterministic_route_oracle import (
    ALL_DOMAIN_ROUTE_SPECS,
    DOMAIN_ROUTE_SPECS,
    RoutingIntegrityError,
    _domain_clauses,
    compose_domain_extensions,
    domain_route_family,
    domain_route_families,
    domain_route_specs,
    route as canonical_route,
)
from validation_utils import ValidationProblem, load_yaml_file


def _main_execution(task_id: str) -> dict[str, object]:
    return {"producer": "main-control-agent", "task_id": task_id}


def _route(prompt: str, *, task_id: str) -> dict[str, object]:
    decision = canonical_route(
        prompt,
        main_execution=_main_execution(task_id),
    )
    result = decision["route_result"]
    return {
        "path": decision["path"],
        "profile": result["start_profile"],
        "primary_skill": result["primary_skill"],
        "layer3_skills": result["layer3_skills"],
        "review_skill": result["review_skill"],
    }


def _load(script: str, module_name: str):
    scripts_dir = str(ROOT / "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    spec = importlib.util.spec_from_file_location(module_name, ROOT / "scripts" / script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class SkillRoutingRoleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.routing = _load("validate-skill-routing.py", "validate_skill_routing")
        cls.trajectory = _load("eval-agent-lightweight.py", "eval_agent_lightweight")

    def test_expanded_mechanisms_preserve_owner_and_anti_triggers(self) -> None:
        cases = load_yaml_file(ROOT / "evals/routing/cases.yaml")["cases"]
        selected = [row for row in cases if row["id"].startswith("expansion-")]
        self.assertEqual(len(selected), 60)
        self.assertEqual(len({row["id"] for row in selected}), 60)
        for row in selected:
            with self.subTest(case=row["id"]):
                self.assertEqual(_route(row["prompt"], task_id=row["id"]), row["expected"])

    def test_task_modifiers_use_active_scope_evidence(self) -> None:
        cases = [
            ("Implement a backend PHP repair with autoload comparison behavior.", ["php-professional-usage"]),
            ("Implement a backend PHP repair with autoload comparison behavior with build graph unchanged.", ["php-professional-usage"]),
            ("Implement a backend Dart Future cancellation handler.", ["dart-professional-usage"]),
            ("Implement a backend label correction with Dart Future cancellation unchanged.", []),
            ("Implement an accepted backend label correction with the initialization contract, build graph, and dependency graph unchanged.", []),
            ("Implement a backend label correction with no structural refactor.", []),
            ("Implement a backend dependency graph compatibility change while build configuration remains unchanged.", ["package-dependency-management"]),
            ("Implement a backend label correction; initialization contract, build graph, and dependency graph remain unchanged.", []),
            ("Implement a backend dependency graph compatibility change and keep the build configuration unchanged.", ["package-dependency-management"]),
            ("Implement a backend repair from PR review feedback without changing Git history.", ["git-professional-usage"]),
            ("Implement a backend label correction with no PR review feedback or Git history change.", []),
        ]
        for index, (prompt, expected) in enumerate(cases):
            with self.subTest(prompt=prompt):
                actual = _route(prompt, task_id=f"active-modifier-{index}")
                self.assertEqual("backend-change-builder", actual["primary_skill"])
                self.assertEqual(expected, actual["layer3_skills"])
                self.assertIsNone(actual["review_skill"])

    def test_mixed_mechanism_clauses_preserve_active_with_and_unchanged_tail(self) -> None:
        cases = [
            ("Implement a backend numerical repair with floating point error tolerance with codec behavior unchanged.", "backend-change-builder", ["numerical-correctness"]),
            ("Implement a backend label repair with floating point error tolerance unchanged.", "backend-change-builder", []),
            ("Implement a backend incremental codec repair with a partial varint prefix and maximum frame length with floating point arithmetic unchanged.", "backend-change-builder", ["data-format-contract-usage"]),
            ("Implement a backend label repair with the incremental codec and partial varint prefix behavior unchanged.", "backend-change-builder", []),
            ("Using repository source evidence explain the experiment with sequential peeking and confidence interval corrections with codec behavior unchanged.", "engineering-change-analysis", ["search-analytics-design"]),
            ("Using repository source evidence explain an experiment with sequential peeking and confidence interval rules unchanged.", "engineering-change-analysis", ["repository-context-map"]),
        ]
        for index, (prompt, primary, expected) in enumerate(cases):
            with self.subTest(prompt=prompt):
                actual = _route(prompt, task_id=f"mixed-mechanism-{index}")
                self.assertEqual(primary, actual["primary_skill"])
                self.assertEqual(expected, actual["layer3_skills"])

    def test_daily_development_modes_preserve_implementation_ownership(self) -> None:
        cases = load_yaml_file(ROOT / "evals/routing/cases.yaml")["cases"]
        selected = [case for case in cases if case["id"].startswith("daily-")]
        self.assertTrue(selected)
        for case in selected:
            with self.subTest(case=case["id"]):
                actual = _route(case["prompt"], task_id=case["id"])
                self.assertEqual(case["expected"], actual)
                names = {actual["primary_skill"], *actual["layer3_skills"]}
                self.assertFalse(names.intersection(case["excluded_skills"]))

    def test_global_router_has_no_layer3_payload(self) -> None:
        router = (
            ROOT
            / "src/control-skills/engineering-control-plane/references/professional-skill-router.md"
        ).read_text(encoding="utf-8")
        table_lines = [line for line in router.splitlines() if line.startswith("|")]
        header_index = next(
            index for index, line in enumerate(table_lines) if "Task signal" in line
        )
        rows = table_lines[header_index:next(i for i, line in enumerate(table_lines) if "Active mechanism" in line)]
        self.assertEqual(
            ["Task signal", "Start role", "Primary Professional Skill", "Review expertise when selected"],
            [cell.strip() for cell in rows[0].strip("|").split("|")],
        )
        self.assertNotIn("Optional Layer 3 Skills", router)
        self.assertIn(
            "Validate each selected item against the Professional, selected role, and reciprocal Domain authorization",
            router,
        )
        self.assertIn(
            "It creates no review obligation.",
            router,
        )
        for row in rows[2:]:
            with self.subTest(row=row[:80]):
                self.assertEqual(4, len(row.strip("|").split("|")))

        errors = self.routing.validate_router_row(
            ["signal", "analysis-agent", "quality-test-gate", "test-strategy", "quality-test-gate"],
            {
                "quality-test-gate": {
                    "task_routable": True,
                    "role_support": ["analysis-agent", "review-agent"],
                }
            },
            {},
            source="test row",
        )
        self.assertTrue(any("four columns" in error for error in errors), errors)

    def test_structure_responsibility_routes_use_semantic_forces_and_negation(self) -> None:
        cases = {
            "explicit-architecture-tradeoff": (
                "Analyze an explicit architecture tradeoff between two feasible module "
                "topologies; ownership and dependency boundaries are already established.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "architecture-impact-reviewer",
                    "layer3_skills": ["architecture-tradeoff-analysis"],
                    "review_skill": None,
                },
            ),
            "explicit-test-data-analysis": (
                "Analyze an explicit test-data decision for deterministic fixtures, isolation, "
                "cleanup, and sensitive-data controls.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "quality-test-gate",
                    "layer3_skills": ["test-data-management"],
                    "review_skill": None,
                },
            ),
            "explicit-authentication-authorization-analysis": (
                "Analyze an explicit authentication and authorization handoff decision for "
                "subject authority, provenance, propagation, and downstream freshness.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "security-privacy-gate",
                    "layer3_skills": ["authentication-authorization"],
                    "review_skill": None,
                },
            ),
            "explicit-test-strategy-analysis": (
                "Analyze which proof portfolio should cover several material failure "
                "mechanisms. Select the test levels, observable failure oracles, and "
                "justified omissions because no single command has been fixed.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "quality-test-gate",
                    "layer3_skills": ["test-strategy"],
                    "review_skill": None,
                },
            ),
            "owner-internal-placement": (
                "Implement a backend service change by deciding whether an owner-private "
                "helper stays as a method, private class, or same-file function; module "
                "ownership, exports, and public API remain unchanged.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "layer3_skills": ["repository-context-map"],
                    "review_skill": None,
                },
            ),
            "known-generator-authority": (
                "Implement an accepted repository-owned generator source change. The editable "
                "template, generator, derived artifact, committed policy, and freshness check "
                "are known. The owner-private generator method and file placement were already "
                "fixed.",
                {
                    "path": "direct",
                    "profile": "task-agent",
                    "primary_skill": "repository-tooling-change-builder",
                    "layer3_skills": [
                        "build-tool-professional-usage",
                        "targeted-validation-selection",
                    ],
                    "review_skill": None,
                },
            ),
            "resolved-backend-placement": (
                "Implement an accepted backend service change. The owner-private helper was "
                "already selected as a same-file function, and its placement is fixed.",
                {
                    "path": "direct",
                    "profile": "task-agent",
                    "primary_skill": "backend-change-builder",
                    "layer3_skills": [],
                    "review_skill": None,
                },
            ),
            "business-predicate-not-placement": (
                "Implement the owner-private helper as a same-file function that determines "
                "whether an order is eligible.",
                {
                    "path": "direct",
                    "profile": "task-agent",
                    "primary_skill": "backend-change-builder",
                    "layer3_skills": [],
                    "review_skill": None,
                },
            ),
            "runtime-selection-not-placement": (
                "Implement the owner-private helper as a same-file function that selects a "
                "retry strategy.",
                {
                    "path": "direct",
                    "profile": "task-agent",
                    "primary_skill": "backend-change-builder",
                    "layer3_skills": [],
                    "review_skill": None,
                },
            ),
            "runtime-delay-not-placement": (
                "Implement the owner-private helper as a same-file function that determines "
                "retry delay.",
                {
                    "path": "direct",
                    "profile": "task-agent",
                    "primary_skill": "backend-change-builder",
                    "layer3_skills": [],
                    "review_skill": None,
                },
            ),
            "put-selected-file-placement": (
                "Put the private helper into the already selected same file.",
                {
                    "path": "direct",
                    "profile": "task-agent",
                    "primary_skill": "backend-change-builder",
                    "layer3_skills": ["implementation-structure-design"],
                    "review_skill": None,
                },
            ),
            "move-selected-file-placement": (
                "Move the private helper into the already selected same file.",
                {
                    "path": "direct",
                    "profile": "task-agent",
                    "primary_skill": "backend-change-builder",
                    "layer3_skills": ["implementation-structure-design"],
                    "review_skill": None,
                },
            ),
            "place-invariant-method": (
                "Place the invariant method inside the accepted owner.",
                {
                    "path": "direct",
                    "profile": "task-agent",
                    "primary_skill": "backend-change-builder",
                    "layer3_skills": ["implementation-structure-design"],
                    "review_skill": None,
                },
            ),
            "actual-diff-private-move": (
                "Review the actual diff where a duplicate owner-private helper was consolidated "
                "and a private class moved inside the same module with behavior preserved.",
                {
                    "path": "direct",
                    "profile": "review-agent",
                    "primary_skill": "ai-code-review-refactor",
                    "layer3_skills": [
                        "implementation-structure-design",
                        "refactoring",
                    ],
                    "review_skill": "ai-code-review-refactor",
                },
            ),
            "domain-object-classification": (
                "Analyze whether Order is an entity, Money is an immutable value with "
                "replacement semantics, and Order is the aggregate update and invariant entry "
                "point; identify lifecycle and writer authority.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "domain-impact-modeler",
                    "layer3_skills": ["domain-object-identification"],
                    "review_skill": None,
                },
            ),
            "windows-domain-object-analysis": (
                "Analyze a Windows MSIX protocol-handler change whose application identity "
                "controls registration; identify domain object identity and writer authority.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "domain-impact-modeler",
                    "layer3_skills": [
                        "windows-platform-extension",
                        "domain-object-identification",
                    ],
                    "review_skill": None,
                },
            ),
            "windows-packaged-desktop-implementation": (
                "Implement a Windows packaged desktop application protocol handler whose "
                "application identity controls registration.",
                {
                    "path": "direct",
                    "profile": "task-agent",
                    "primary_skill": "installed-client-change-builder",
                    "layer3_skills": ["windows-platform-extension"],
                    "review_skill": None,
                },
            ),
            "real-pattern-force": (
                "Implement backend provider variants with a current substitution contract plus "
                "singleton initialization, synchronization, reset, teardown, and concurrent "
                "caller ownership.",
                {
                    "path": "direct",
                    "profile": "task-agent",
                    "primary_skill": "backend-change-builder",
                    "layer3_skills": [
                        "design-pattern-selection",
                        "concurrency-control",
                    ],
                    "review_skill": None,
                },
            ),
            "pattern-analysis": (
                "Analyze whether backend provider variants have a current substitution "
                "contract, lifecycle, and extension force that justify a design pattern.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "architecture-impact-reviewer",
                    "layer3_skills": ["design-pattern-selection"],
                    "review_skill": None,
                },
            ),
            "known-generator-pattern": (
                "Implement an accepted repository-owned generator source change. The editable "
                "template, derived artifact, committed policy, and freshness check are known; "
                "choose a pattern for provider variants with a current substitution contract.",
                {
                    "path": "direct",
                    "profile": "task-agent",
                    "primary_skill": "repository-tooling-change-builder",
                    "layer3_skills": [
                        "build-tool-professional-usage",
                        "design-pattern-selection",
                        "targeted-validation-selection",
                    ],
                    "review_skill": None,
                },
            ),
            "actual-diff-pattern": (
                "Review the actual diff that implements backend provider variants with a "
                "current substitution contract, lifecycle, and extension force.",
                {
                    "path": "direct",
                    "profile": "review-agent",
                    "primary_skill": "ai-code-review-refactor",
                    "layer3_skills": ["design-pattern-selection"],
                    "review_skill": "ai-code-review-refactor",
                },
            ),
            "actual-diff-domain-object": (
                "Review the actual diff that classifies Order as an entity and aggregate root, "
                "Money as an immutable value object, and Order as the writer authority.",
                {
                    "path": "direct",
                    "profile": "review-agent",
                    "primary_skill": "ai-code-review-refactor",
                    "layer3_skills": ["domain-object-identification"],
                    "review_skill": "ai-code-review-refactor",
                },
            ),
            "minimal-delete-list": (
                "Review the actual diff's complexity delete list and a new pass-through wrapper "
                "that has no current variation, lifecycle, protocol, or extension force.",
                {
                    "path": "direct",
                    "profile": "review-agent",
                    "primary_skill": "ai-code-review-refactor",
                    "layer3_skills": ["minimal-correct-implementation"],
                    "review_skill": "ai-code-review-refactor",
                },
            ),
            "minimal-analysis": (
                "Analyze whether a new pass-through wrapper is needed for accepted behavior; "
                "it has no current variation, lifecycle, protocol, or extension force.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "layer3_skills": ["minimal-correct-implementation"],
                    "review_skill": None,
                },
            ),
            "minimal-backend": (
                "Implement accepted backend service behavior while deciding whether a new "
                "pass-through wrapper is needed; it has no current variation, lifecycle, "
                "protocol, or extension force.",
                {
                    "path": "direct",
                    "profile": "task-agent",
                    "primary_skill": "backend-change-builder",
                    "layer3_skills": ["minimal-correct-implementation"],
                    "review_skill": None,
                },
            ),
            "minimal-generator": (
                "Implement an accepted repository-owned generator source change. The editable "
                "template, derived artifact, committed policy, and freshness check are known; "
                "decide whether a new pass-through wrapper is needed with no current variation, "
                "lifecycle, protocol, or extension force.",
                {
                    "path": "direct",
                    "profile": "task-agent",
                    "primary_skill": "repository-tooling-change-builder",
                    "layer3_skills": [
                        "build-tool-professional-usage",
                        "minimal-correct-implementation",
                        "targeted-validation-selection",
                    ],
                    "review_skill": None,
                },
            ),
            "classification-plus-method-placement": (
                "Implement the backend order rule after classifying entity, immutable value "
                "object, aggregate root, and writer authority, then place the invariant method "
                "inside the accepted owner without changing module exports.",
                {
                    "path": "direct",
                    "profile": "task-agent",
                    "primary_skill": "backend-change-builder",
                    "layer3_skills": [
                        "domain-object-identification",
                        "implementation-structure-design",
                    ],
                    "review_skill": None,
                },
            ),
            "ef-mapping-domain-facts-unchanged": (
                "Implement EF entity, relational table, and DTO mapping in the backend; domain "
                "identity, lifecycle, aggregate, invariant, and writer authority remain "
                "unchanged.",
                {
                    "path": "direct",
                    "profile": "task-agent",
                    "primary_skill": "backend-change-builder",
                    "layer3_skills": [],
                    "review_skill": None,
                },
            ),
            "deliberate-separate-owner-implementations": (
                "Implement within one accepted backend owner and deliberately keep separate "
                "implementations because their failure behavior, lifecycle, and evolution "
                "differ; module exports remain unchanged.",
                {
                    "path": "direct",
                    "profile": "task-agent",
                    "primary_skill": "backend-change-builder",
                    "layer3_skills": ["implementation-structure-design"],
                    "review_skill": None,
                },
            ),
            "unknown-generated-authority": (
                "Implement a repository-owned generator change, but it is unknown whether the "
                "template, generated file, or checked-in artifact is authoritative.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "layer3_skills": ["repository-context-map"],
                    "review_skill": None,
                },
            ),
            "cross-module-public-edge": (
                "Analyze a cross-module public export and dependency edge change; method and "
                "file placement inside each owner is already fixed.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "architecture-impact-reviewer",
                    "layer3_skills": ["module-boundary-design"],
                    "review_skill": None,
                },
            ),
            "owner-internal-structure-analysis": (
                "The accepted owner is PaymentsService. Analyze because owner-internal "
                "implementation structure reuse or deliberate separation remains unresolved.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "architecture-impact-reviewer",
                    "layer3_skills": ["implementation-structure-design"],
                    "review_skill": None,
                },
            ),
            "owner-internal-structure-analysis-reversed": (
                "Analyze because owner-internal implementation structure reuse or deliberate "
                "separation remains unresolved. The accepted owner is PaymentsService.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "architecture-impact-reviewer",
                    "layer3_skills": ["implementation-structure-design"],
                    "review_skill": None,
                },
            ),
            "owner-internal-structure-reviewer-a": (
                "The established owner is PaymentsService. Analyze the unresolved owner-private "
                "implementation structure choice between reusing the existing helper and "
                "retaining a deliberately separate implementation.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "architecture-impact-reviewer",
                    "layer3_skills": ["implementation-structure-design"],
                    "review_skill": None,
                },
            ),
            "owner-internal-structure-reviewer-b": (
                "For the known owner BillingService, analyze an undecided owner-internal "
                "implementation structure tradeoff: keep an intentionally separate private "
                "implementation or reuse the compatible serializer.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "architecture-impact-reviewer",
                    "layer3_skills": ["implementation-structure-design"],
                    "review_skill": None,
                },
            ),
            "owner-internal-structure-reviewer-c": (
                "Analyze the owner-private implementation structure alternatives: retain a "
                "deliberately separate copy or reuse the current validator. That structure "
                "decision remains unresolved. The owner is accepted.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "architecture-impact-reviewer",
                    "layer3_skills": ["implementation-structure-design"],
                    "review_skill": None,
                },
            ),
            "owner-internal-structure-source-order": (
                "The owner is known. The owner-internal implementation structure decision is "
                "unresolved: reuse the current mapper or keep a deliberately separate "
                "implementation. Analyze it.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "architecture-impact-reviewer",
                    "layer3_skills": ["implementation-structure-design"],
                    "review_skill": None,
                },
            ),
            "owner-internal-with-public-boundary-unknown": (
                "The established owner is PaymentsService. Analyze the unresolved owner-private "
                "implementation structure choice between reusing the existing helper and "
                "retaining a deliberately separate implementation. The cross-module public "
                "export change remains unresolved.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "layer3_skills": ["repository-context-map"],
                    "review_skill": None,
                },
            ),
            "owner-internal-with-dependency-boundary-unknown-first": (
                "The dependency edge change remains undecided. The established owner is "
                "PaymentsService. Analyze the unresolved owner-private implementation structure "
                "choice between reusing the existing helper and retaining a deliberately "
                "separate implementation.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "layer3_skills": ["repository-context-map"],
                    "review_skill": None,
                },
            ),
            "standalone-cross-module-boundary-unknown": (
                "Analyze a cross-module public export change that remains unresolved.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "layer3_skills": ["repository-context-map"],
                    "review_skill": None,
                },
            ),
            "fixed-owner-internal-structure": (
                "The accepted owner is PaymentsService. Analyze owner-internal implementation "
                "structure; reuse and deliberate separation are already fixed.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "layer3_skills": ["repository-context-map"],
                    "review_skill": None,
                },
            ),
            "fixed-placement-refactor": (
                "Review the actual diff for a behavior-preserving move whose owner and final "
                "placement were already accepted.",
                {
                    "path": "direct",
                    "profile": "review-agent",
                    "primary_skill": "ai-code-review-refactor",
                    "layer3_skills": ["refactoring"],
                    "review_skill": "ai-code-review-refactor",
                },
            ),
            "fixed-placement-refactor-analysis": (
                "Analyze a behavior-preserving move whose destination owner and final placement "
                "are already fixed.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "layer3_skills": ["refactoring"],
                    "review_skill": None,
                },
            ),
            "unresolved-placement-is-not-refactoring": (
                "Analyze a behavior-preserving move whose destination owner and final placement "
                "are unresolved.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "layer3_skills": ["repository-context-map"],
                    "review_skill": None,
                },
            ),
            "guard-naming-only": (
                "Review the actual diff for guard-clause readability and local naming only; "
                "placement, behavior, ownership, and public surface remain unchanged.",
                {
                    "path": "direct",
                    "profile": "review-agent",
                    "primary_skill": "ai-code-review-refactor",
                    "layer3_skills": ["code-clarity-maintainability"],
                    "review_skill": "ai-code-review-refactor",
                },
            ),
            "dto-table-ui-not-domain": (
                "With an accepted Engineering Brief, analyze only DTO, relational table, and UI "
                "label mapping; there is no domain identity, lifecycle, aggregate, invariant, or "
                "writer-authority decision.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "data-api-contract-changer",
                    "layer3_skills": ["model-boundary-mapping"],
                    "review_skill": None,
                },
            ),
            "pattern-word-comment-only": (
                "Update a source comment that mentions the provider pattern; runtime behavior, "
                "variation, lifecycle, protocol, concurrency, and extension forces are unchanged.",
                {
                    "path": "direct",
                    "profile": "task-agent",
                    "primary_skill": "change-documentation-gate",
                    "layer3_skills": ["documentation-generation"],
                    "review_skill": None,
                },
            ),
            "documentation-only-module-wording": (
                "Update documentation wording for module ownership and dependency direction; "
                "runtime behavior and architecture remain unchanged.",
                {
                    "path": "direct",
                    "profile": "task-agent",
                    "primary_skill": "change-documentation-gate",
                    "layer3_skills": ["documentation-generation"],
                    "review_skill": None,
                },
            ),
            "documentation-with-runtime-architecture-change": (
                "Update documentation wording for module ownership and dependency direction, "
                "and change runtime behavior and architecture.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "architecture-impact-reviewer",
                    "layer3_skills": ["module-boundary-design"],
                    "review_skill": None,
                },
            ),
            "unchanged-module-and-api": (
                "Implement an owner-private backend helper placement. Module ownership remains "
                "unchanged and there is no public API change.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "layer3_skills": ["repository-context-map"],
                    "review_skill": None,
                },
            ),
            "mixed-placement-open-first": (
                "Implement an accepted backend service change. The owner-private alpha helper "
                "placement has a method option and remains to be selected. The owner-private "
                "beta helper placement is already fixed as a same-file function.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "layer3_skills": ["repository-context-map"],
                    "review_skill": None,
                },
            ),
            "mixed-placement-fixed-first": (
                "Implement an accepted backend service change. The owner-private beta helper "
                "placement is already fixed as a same-file function. The owner-private alpha "
                "helper placement has a method option and remains to be selected.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "layer3_skills": ["repository-context-map"],
                    "review_skill": None,
                },
            ),
            "contradictory-placement-decision": (
                "Implement an accepted backend service change. Choose between a method and a "
                "private class for the owner-private helper placement, although that placement "
                "is already fixed as a same-file function.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "layer3_skills": ["repository-context-map"],
                    "review_skill": None,
                },
            ),
            "filesystem-safety": (
                "Implement a backend utility that atomically replaces a local file while "
                "checking path containment and symlink behavior; no object placement decision "
                "changes.",
                {
                    "path": "direct",
                    "profile": "task-agent",
                    "primary_skill": "backend-change-builder",
                    "layer3_skills": ["filesystem-process-safety"],
                    "review_skill": None,
                },
            ),
            "sdk-contract": (
                "With an accepted Engineering Brief, analyze only a distributable SDK public "
                "contract and compatibility change; owner-private reuse placement is fixed.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "data-api-contract-changer",
                    "layer3_skills": ["sdk-library-contract-design"],
                    "review_skill": None,
                },
            ),
            "package-supply-chain": (
                "Analyze whether to install a new package because of a current capability gap, "
                "including version, license, vulnerability, and supply-chain ownership; local "
                "reuse placement is fixed.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "layer3_skills": ["package-dependency-management"],
                    "review_skill": None,
                },
            ),
        }
        for label, (prompt, expected) in cases.items():
            with self.subTest(label=label):
                actual = _route(prompt, task_id=self._testMethodName)
                self.assertEqual(expected, actual)
                if label == "package-supply-chain":
                    self.assertNotIn(
                        "dependency-vulnerability-scanning",
                        actual["layer3_skills"],
                    )

        unrelated_predicates = {
            "business-whether": "The service determines whether an order is eligible",
            "runtime-selects": "The runtime selects a retry strategy",
            "runtime-determines": "The runtime determines retry delay",
        }
        placement_owners = {
            "backend": (
                "Implement an accepted backend service change. ",
                "The owner-private helper placement was already selected as a "
                "same-file function",
                {
                    "path": "direct",
                    "profile": "task-agent",
                    "primary_skill": "backend-change-builder",
                    "layer3_skills": [],
                    "review_skill": None,
                },
            ),
            "repository-tooling": (
                "Implement an accepted repository-owned generator source change. The editable "
                "template, generator, derived artifact, committed policy, and freshness check "
                "are known. ",
                "The owner-private method placement was already selected as a "
                "same-file function",
                {
                    "path": "direct",
                    "profile": "task-agent",
                    "primary_skill": "repository-tooling-change-builder",
                    "layer3_skills": [
                        "build-tool-professional-usage",
                        "targeted-validation-selection",
                    ],
                    "review_skill": None,
                },
            ),
        }
        for owner_kind, (prefix, fixed_placement, expected) in (
            placement_owners.items()
        ):
            for predicate_kind, predicate in unrelated_predicates.items():
                for order, clauses in (
                    (
                        "predicate-first",
                        (predicate, fixed_placement),
                    ),
                    (
                        "placement-first",
                        (fixed_placement, predicate),
                    ),
                ):
                    with self.subTest(
                        owner_kind=owner_kind,
                        predicate_kind=predicate_kind,
                        clause_order=order,
                    ):
                        prompt = f"{prefix}{clauses[0]}, and {clauses[1].lower()}."
                        actual = _route(
                            prompt,
                            task_id=(
                                f"{self._testMethodName}-{owner_kind}-"
                                f"{predicate_kind}-{order}"
                            ),
                        )
                        self.assertEqual(expected, actual)

        placement_selection_phrases = {
            "decide": "decide between a private helper method and same-file function placement",
            "deciding-whether": "deciding whether the private helper placement is a method or same-file function",
            "choose": "choose between a private helper method and same-file function placement",
            "select": "select a private helper method or same-file function placement",
            "determine": "determine the private helper method or same-file function placement",
            "whether": "whether the private helper placement is a method or same-file function must be established",
            "between": "the private helper placement is between a method and a same-file function",
            "one-of": "the private helper placement must be one of a method or a same-file function",
            "alternative": "the private helper placement has method and same-file function alternatives",
            "option": "the private helper placement has a method option and a same-file function option",
        }
        unresolved_expected = {
            "path": "analyzed",
            "profile": "analysis-agent",
            "primary_skill": "engineering-change-analysis",
            "layer3_skills": ["repository-context-map"],
            "review_skill": None,
        }
        for owner_kind, stem in (
            ("backend", "Implement an accepted backend service change while "),
            (
                "repository",
                "Implement an accepted repository-owned generator source change. The editable "
                "template, generator, derived artifact, committed policy, and freshness check "
                "are known while ",
            ),
        ):
            for cue, phrase in placement_selection_phrases.items():
                with self.subTest(owner_kind=owner_kind, placement_cue=cue):
                    decision = canonical_route(
                        f"{stem}{phrase}.",
                        main_execution=_main_execution(
                            f"{self._testMethodName}-{owner_kind}-{cue}"
                        ),
                    )
                    result = decision["route_result"]
                    actual = {
                        "path": decision["path"],
                        "profile": result["start_profile"],
                        "primary_skill": result["primary_skill"],
                        "layer3_skills": result["layer3_skills"],
                        "review_skill": result["review_skill"],
                    }
                    self.assertEqual(unresolved_expected, actual)
                    pass
                    pass
                    self.assertIsNone(
                        decision["main_execution_provenance"]
                    )

        resolved_placement_phrases = {
            "past": "was previously selected as a same-file function",
            "resolved": "is resolved as a same-file function",
            "accepted": "was accepted as a same-file function",
            "fixed": "is fixed as a same-file function",
        }
        for status, phrase in resolved_placement_phrases.items():
            with self.subTest(resolved_placement=status):
                actual = _route(
                    "Implement an accepted backend service change. The owner-private helper "
                    f"placement {phrase}.",
                    task_id=f"{self._testMethodName}-resolved-{status}",
                )
                self.assertEqual("direct", actual["path"])
                self.assertEqual("task-agent", actual["profile"])
                self.assertEqual("backend-change-builder", actual["primary_skill"])

    def test_owner_placement_finite_grammar_metamorphic_contract(self) -> None:
        analyzed = {
            "path": "analyzed",
            "profile": "analysis-agent",
            "primary_skill": "engineering-change-analysis",
            "layer3_skills": ["repository-context-map"],
            "review_skill": None,
        }
        backend_direct = {
            "path": "direct",
            "profile": "task-agent",
            "primary_skill": "backend-change-builder",
            "layer3_skills": [],
            "review_skill": None,
        }
        backend_structure = {
            **backend_direct,
            "layer3_skills": ["implementation-structure-design"],
        }
        tooling_direct = {
            "path": "direct",
            "profile": "task-agent",
            "primary_skill": "repository-tooling-change-builder",
            "layer3_skills": [
                "build-tool-professional-usage",
                "targeted-validation-selection",
            ],
            "review_skill": None,
        }
        tooling_structure = {
            **tooling_direct,
            "layer3_skills": [
                "build-tool-professional-usage",
                "implementation-structure-design",
                "targeted-validation-selection",
            ],
        }
        owner_contexts = {
            "backend": (
                "Implement an accepted backend service change. ",
                "the owner-private helper placement",
                backend_direct,
                backend_structure,
                "the private helper",
            ),
            "repository-tooling": (
                "Implement an accepted repository-owned generator source change. The editable "
                "template, generator, derived artifact, committed policy, and freshness check "
                "are known. ",
                "the owner-private method placement",
                tooling_direct,
                tooling_structure,
                "the owner-private generator method",
            ),
        }
        open_forms = {
            "if": "decide if {subject} should stay as a method or same-file function",
            "whether": "decide whether {subject} should stay as a method or same-file function",
            "which": "establish which location {subject} should use",
            "where": "determine where {subject} should stay",
            "between": "choose between a method and same-file function for {subject}",
            "one-of": "establish whether {subject} should be one of a method or same-file function",
            "to-keep": "decide whether to keep {subject} as a method or same-file function",
            "alternative": "{subject} has method and same-file function alternatives",
            "option": "{subject} has a method option and same-file function option",
            "choice": "{subject} has a choice between a method and same-file function",
            "tradeoff": "{subject} has a method-versus-function tradeoff",
        }
        for owner, (prefix, subject, _direct, _structure, _object) in (
            owner_contexts.items()
        ):
            for operator, template in open_forms.items():
                with self.subTest(owner=owner, open_operator=operator):
                    self.assertEqual(
                        analyzed,
                        _route(
                            f"{prefix}{template.format(subject=subject)}.",
                            task_id=f"{self._testMethodName}-{owner}-open-{operator}",
                        ),
                    )

        destination_forms = {
            "to": "to the already selected same file",
            "in": "in the already selected same file",
            "within": "within the already selected same file",
            "inside": "inside the already selected same file",
            "into": "into the already selected same file",
            "as": "as the already selected same-file function",
        }
        for owner, (prefix, _subject, _direct, structure, object_name) in (
            owner_contexts.items()
        ):
            for relation, destination in destination_forms.items():
                with self.subTest(owner=owner, destination_relation=relation):
                    self.assertEqual(
                        structure,
                        _route(
                            f"{prefix}Move {object_name} {destination}.",
                            task_id=(
                                f"{self._testMethodName}-{owner}-destination-"
                                f"{relation}"
                            ),
                        ),
                    )

        resolution_predicates = (
            "fixed",
            "resolved",
            "accepted",
            "selected",
            "decided",
            "chosen",
            "determined",
            "known",
        )
        for owner, (prefix, subject, direct, _structure, _object) in (
            owner_contexts.items()
        ):
            for predicate in resolution_predicates:
                with self.subTest(owner=owner, resolution=predicate):
                    self.assertEqual(
                        direct,
                        _route(
                            f"{prefix}{subject.capitalize()} is already {predicate} "
                            "as a same-file function.",
                            task_id=(
                                f"{self._testMethodName}-{owner}-resolution-"
                                f"{predicate}"
                            ),
                        ),
                    )

        for owner, (prefix, subject, direct, _structure, _object) in (
            owner_contexts.items()
        ):
            fixed = f"{subject.capitalize()} was already selected as a same-file function"
            predicate = "The runtime selects a retry strategy"
            for order, clauses in (
                ("predicate-first", (predicate, fixed)),
                ("placement-first", (fixed, predicate)),
            ):
                with self.subTest(owner=owner, unrelated_predicate_order=order):
                    self.assertEqual(
                        direct,
                        _route(
                            f"{prefix}{clauses[0]}, and {clauses[1].lower()}.",
                            task_id=(
                                f"{self._testMethodName}-{owner}-unrelated-{order}"
                            ),
                        ),
                    )

        boundary_cases = {
            "independent-mixed-decisions": (
                "Implement an accepted backend service change. The owner-private alpha helper "
                "placement has a method option and remains to be selected. The owner-private "
                "beta helper placement is fixed as a same-file function.",
                analyzed,
            ),
            "mutation-unchanged-conflict": (
                "Implement an accepted backend service change. Move the owner-private alpha "
                "helper into the selected same file, but the owner-private alpha helper "
                "placement remains unchanged.",
                analyzed,
            ),
            "incompatible-destinations": (
                "Implement an accepted backend service change. Move the owner-private alpha "
                "helper into the selected same file and place the owner-private alpha helper "
                "inside the selected private class.",
                analyzed,
            ),
            "open-resolution-conflict": (
                "Implement an accepted backend service change. Choose between a method and a "
                "private class for the owner-private alpha helper placement, although that "
                "placement is fixed as a same-file function.",
                analyzed,
            ),
            "relative-runtime-function-homonym": (
                "Implement the owner-private helper as a same-file function that selects "
                "which function handles retry.",
                backend_direct,
            ),
            "fixed-then-runtime-homonym": (
                "Implement the backend change with the owner-private helper placement already "
                "fixed as a same-file function, and let runtime determine whether a method is "
                "eligible.",
                backend_direct,
            ),
            "tooling-fixed-then-function-homonym": (
                "Implement the repository generator change with its owner-private placement "
                "already fixed as a same-file function, and let runtime select which function "
                "handles retry.",
                tooling_direct,
            ),
            "named-generic-anaphora": (
                "Implement the backend change with the alpha helper placement already selected "
                "as a same-file function and the owner-private helper placement fixed as a "
                "method; that placement is fixed as a same-file function.",
                analyzed,
            ),
            "generic-named-anaphora": (
                "Implement the backend change with the owner-private helper placement fixed as "
                "a method and the alpha helper placement already selected as a same-file "
                "function; that placement is fixed as a same-file function.",
                analyzed,
            ),
            "same-named-repeat-anaphora": (
                "Implement the backend change with the alpha helper placement already selected "
                "as a same-file function and the alpha helper placement already fixed as the "
                "same-file function; that placement is fixed as the same-file function.",
                backend_direct,
            ),
            "unique-generic-anaphora": (
                "Implement the backend change with the owner-private helper placement fixed as "
                "a method; that placement is fixed as a method.",
                backend_direct,
            ),
            "unique-anaphora": (
                "Implement an accepted backend service change. Move the owner-private alpha "
                "helper into the selected same file. That placement is already selected as a "
                "same-file function.",
                backend_structure,
            ),
            "missing-anaphora": (
                "Implement an accepted backend service change. That placement is fixed as a "
                "same-file function.",
                analyzed,
            ),
            "multiple-anaphora": (
                "Implement an accepted backend service change. The owner-private alpha helper "
                "placement is fixed as a method and the owner-private beta helper placement is "
                "fixed as a same-file function. That placement is fixed as a same-file "
                "function.",
                analyzed,
            ),
            "named-generic-anaphora-ambiguous-mutation": (
                "Implement an accepted backend service change. Move the owner-private alpha "
                "helper into the selected same file and the owner-private helper placement is "
                "fixed as a method. That placement is fixed as a same-file function.",
                analyzed,
            ),
            "underspecified": (
                "Implement an owner-private backend helper placement. Module ownership and "
                "public API remain unchanged.",
                analyzed,
            ),
            "fixed-refactor": (
                "Review the actual diff for a behavior-preserving move whose owner and final "
                "placement were already accepted.",
                {
                    "path": "direct",
                    "profile": "review-agent",
                    "primary_skill": "ai-code-review-refactor",
                    "layer3_skills": ["refactoring"],
                    "review_skill": "ai-code-review-refactor",
                },
            ),
            "actual-mutation-review": (
                "Review the actual diff where a duplicate owner-private helper was consolidated "
                "and a private class moved inside the same module with behavior preserved.",
                {
                    "path": "direct",
                    "profile": "review-agent",
                    "primary_skill": "ai-code-review-refactor",
                    "layer3_skills": [
                        "implementation-structure-design",
                        "refactoring",
                    ],
                    "review_skill": "ai-code-review-refactor",
                },
            ),
        }
        for label, (prompt, expected) in boundary_cases.items():
            with self.subTest(boundary=label):
                self.assertEqual(
                    expected,
                    _route(
                        prompt,
                        task_id=f"{self._testMethodName}-boundary-{label}",
                    ),
                )

    def test_owner_placement_requested_action_ssot_contract(self) -> None:
        backend_direct = {
            "path": "direct",
            "profile": "task-agent",
            "primary_skill": "backend-change-builder",
            "layer3_skills": [],
            "review_skill": None,
        }
        backend_structure = {
            **backend_direct,
            "layer3_skills": ["implementation-structure-design"],
        }
        tooling_direct = {
            "path": "direct",
            "profile": "task-agent",
            "primary_skill": "repository-tooling-change-builder",
            "layer3_skills": [
                "build-tool-professional-usage",
                "targeted-validation-selection",
            ],
            "review_skill": None,
        }
        repository_first = {
            "path": "analyzed",
            "profile": "analysis-agent",
            "primary_skill": "engineering-change-analysis",
            "layer3_skills": ["repository-context-map"],
            "review_skill": None,
        }
        actual_diff_review = {
            "path": "direct",
            "profile": "review-agent",
            "primary_skill": "ai-code-review-refactor",
            "layer3_skills": [
                "implementation-structure-design",
                "refactoring",
            ],
            "review_skill": "ai-code-review-refactor",
        }
        cases = {
            "relative-business-method": (
                "Implement the owner-private helper as a same-file function that determines "
                "whether a method is eligible.",
                backend_direct,
            ),
            "backend-bounded-runtime-function": (
                "Implement the backend change with the owner-private helper placement already "
                "fixed as a same-file function, and let runtime select which function handles "
                "retry.",
                backend_direct,
            ),
            "tooling-bounded-runtime-function": (
                "Implement the repository generator change with its owner-private placement "
                "already fixed as a same-file function, and let runtime select which function "
                "handles retry.",
                tooling_direct,
            ),
            "passive-move": (
                "The private helper was moved inside the accepted owner.",
                repository_first,
            ),
            "imperative-move": (
                "Move the private helper inside the accepted owner.",
                backend_structure,
            ),
            "actual-diff-passive-review": (
                "Review the actual diff where the private helper was moved inside the accepted "
                "owner and the duplicate helper was removed.",
                actual_diff_review,
            ),
            "fixed-declaration": (
                "The helper placement is fixed as a function.",
                repository_first,
            ),
            "explicit-implement-fixed": (
                "Implement the backend change. The helper placement is fixed as a function.",
                backend_direct,
            ),
        }
        for label, (prompt, expected) in cases.items():
            with self.subTest(label=label):
                self.assertEqual(
                    expected,
                    _route(
                        prompt,
                        task_id=f"{self._testMethodName}-{label}",
                    ),
                )

    def test_owner_placement_compound_subject_is_not_requested_mutation(self) -> None:
        from deterministic_route_oracle import _owner_placement_decisions

        decisions = _owner_placement_decisions(
            "Reuse placement is fixed."
        )
        self.assertEqual(1, len(decisions))
        self.assertEqual("unchanged", decisions[0].polarity)
        self.assertEqual(
            ["resolution"],
            [fact.predicate_class for fact in decisions[0].facts],
        )
        self.assertFalse(
            any(fact.requested_action for fact in decisions[0].facts)
        )

        repository_first = {
            "path": "analyzed",
            "profile": "analysis-agent",
            "primary_skill": "engineering-change-analysis",
            "layer3_skills": ["repository-context-map"],
            "review_skill": None,
        }
        package_analysis = {
            **repository_first,
            "layer3_skills": ["package-dependency-management"],
        }
        backend_structure = {
            "path": "direct",
            "profile": "task-agent",
            "primary_skill": "backend-change-builder",
            "layer3_skills": ["implementation-structure-design"],
            "review_skill": None,
        }
        cases = {
            "compound-declaration": (
                "Analyze the repository package. The reuse placement is fixed.",
                repository_first,
            ),
            "admission-compound-declaration": (
                "Analyze whether to install a new package for a current capability gap, "
                "including version, license, vulnerability, and supply-chain ownership; "
                "reuse placement is fixed.",
                package_analysis,
            ),
            "imperative-reuse": (
                "Reuse the private helper inside the accepted owner.",
                backend_structure,
            ),
            "imperative-move": (
                "Move the private helper inside the accepted owner.",
                backend_structure,
            ),
            "open-reuse-separation-analysis": (
                "The established owner is PaymentsService. Analyze the unresolved owner-private "
                "implementation structure choice between reusing the existing helper and "
                "retaining a deliberately separate implementation.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "architecture-impact-reviewer",
                    "layer3_skills": ["implementation-structure-design"],
                    "review_skill": None,
                },
            ),
        }
        for label, (prompt, expected) in cases.items():
            with self.subTest(label=label):
                self.assertEqual(
                    expected,
                    _route(
                        prompt,
                        task_id=f"{self._testMethodName}-{label}",
                    ),
                )

    def test_experience_analysis_routes_declared_member_subsets_only(
        self,
    ) -> None:
        experience_route = {
            "path": "analyzed",
            "profile": "analysis-agent",
            "primary_skill": "experience-impact-modeler",
            "review_skill": None,
        }
        cases = {
            "interaction-only": (
                "Analyze a user flow's loading and error interaction states "
                "and state transitions; no design token or component "
                "decision is requested.",
                {
                    **experience_route,
                    "layer3_skills": ["interaction-state-modeling"],
                },
            ),
            "design-only": (
                "Analyze a user flow's design tokens, components, spacing, "
                "and typography; no interaction state or transition decision "
                "is requested.",
                {
                    **experience_route,
                    "layer3_skills": ["design-system-rules"],
                },
            ),
            "combined": (
                "Analyze a user flow's loading and error interaction states "
                "and transitions together with design tokens, components, "
                "spacing, and typography.",
                {
                    **experience_route,
                    "layer3_skills": [
                        "interaction-state-modeling",
                        "design-system-rules",
                    ],
                },
            ),
            "interaction-with-design-unchanged": (
                "Analyze a user flow's loading and error states and "
                "transitions; design tokens, components, spacing, and "
                "typography remain unchanged.",
                {
                    **experience_route,
                    "layer3_skills": ["interaction-state-modeling"],
                },
            ),
            "design-with-interaction-unchanged": (
                "Analyze a user flow's design tokens, components, spacing, "
                "and typography; interaction states and transitions remain "
                "unchanged.",
                {
                    **experience_route,
                    "layer3_skills": ["design-system-rules"],
                },
            ),
            "interaction-mention-only": (
                "Analyze a user flow glossary report that merely mentions "
                "interaction states; do not decide or change any state or "
                "transition behavior.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "layer3_skills": ["repository-context-map"],
                    "review_skill": None,
                },
            ),
            "design-mention-only": (
                "Analyze a user flow report that merely lists design tokens "
                "and components; no design-system decision is requested and "
                "no token or component behavior changes.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "layer3_skills": ["repository-context-map"],
                    "review_skill": None,
                },
            ),
            "interaction-full-vocabulary-reference-only": (
                "Analyze a user flow report that lists loading and error "
                "states, state transitions, and recovery for documentation/"
                "reference only.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "layer3_skills": ["repository-context-map"],
                    "review_skill": None,
                },
            ),
            "interaction-full-vocabulary-decision": (
                "Analyze a user flow report that lists loading and error "
                "states, state transitions, and recovery for documentation/"
                "reference only, and explicitly decide, model, and change "
                "those state transitions and recovery.",
                {
                    **experience_route,
                    "layer3_skills": ["interaction-state-modeling"],
                },
            ),
            "design-full-vocabulary-reference-only": (
                "Analyze a user flow report that lists design tokens, "
                "components, spacing, typography, and variants for "
                "documentation/reference only.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "layer3_skills": ["repository-context-map"],
                    "review_skill": None,
                },
            ),
            "design-full-vocabulary-decision": (
                "Analyze a user flow report that lists design tokens, "
                "components, spacing, typography, and variants for "
                "documentation/reference only, and explicitly choose, "
                "define, and apply a design-system token and component "
                "variant decision.",
                {
                    **experience_route,
                    "layer3_skills": ["design-system-rules"],
                },
            ),
            "interaction-unrelated-subject-unchanged": (
                "Analyze the checkout user flow's decision to model loading "
                "state transitions and error recovery; the legacy onboarding "
                "interaction state remains unchanged.",
                {
                    **experience_route,
                    "layer3_skills": ["interaction-state-modeling"],
                },
            ),
            "design-unrelated-subject-unchanged": (
                "Analyze the checkout user flow's design-system decision to "
                "define design tokens, components, spacing, typography, and "
                "variants; the legacy marketing component remains unchanged.",
                {
                    **experience_route,
                    "layer3_skills": ["design-system-rules"],
                },
            ),
            "interaction-target-subject-unchanged": (
                "Analyze the checkout user flow's loading and error "
                "interaction states and state transitions that remain "
                "unchanged.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "layer3_skills": ["repository-context-map"],
                    "review_skill": None,
                },
            ),
            "design-target-subject-unchanged": (
                "Analyze the checkout user flow's design tokens, components, "
                "spacing, and typography that remain unchanged.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "layer3_skills": ["repository-context-map"],
                    "review_skill": None,
                },
            ),
            "interaction-coordinated-child-conjunction": (
                "Analyze the checkout user flow report for documentation/"
                "reference only, and change that user flow's loading and "
                "error transitions.",
                {
                    **experience_route,
                    "layer3_skills": ["interaction-state-modeling"],
                },
            ),
            "design-coordinated-child-conjunction": (
                "Analyze the checkout user flow report for documentation/"
                "reference only, and change that user flow's design tokens "
                "and component variant decision.",
                {
                    **experience_route,
                    "layer3_skills": ["design-system-rules"],
                },
            ),
            "interaction-coordinated-child-update": (
                "Analyze the checkout user flow report for documentation/"
                "reference only, and update that user flow's loading and "
                "error transitions.",
                {
                    **experience_route,
                    "layer3_skills": ["interaction-state-modeling"],
                },
            ),
            "interaction-coordinated-child-update-negative": (
                "Analyze the checkout user flow report for documentation/"
                "reference only, and do not update that user flow's loading "
                "and error transitions.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "layer3_skills": ["repository-context-map"],
                    "review_skill": None,
                },
            ),
            "interaction-coordinated-child-implement": (
                "Analyze the checkout user flow report for documentation/"
                "reference only, and implement that user flow's loading and "
                "error transitions.",
                {
                    **experience_route,
                    "layer3_skills": ["interaction-state-modeling"],
                },
            ),
            "interaction-coordinated-child-implement-negative": (
                "Analyze the checkout user flow report for documentation/"
                "reference only, and do not implement that user flow's "
                "loading and error transitions.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "layer3_skills": ["repository-context-map"],
                    "review_skill": None,
                },
            ),
            "interaction-coordinated-child-fix": (
                "Analyze the checkout user flow report for documentation/"
                "reference only, and fix that user flow's loading and error "
                "transitions.",
                {
                    **experience_route,
                    "layer3_skills": ["interaction-state-modeling"],
                },
            ),
            "interaction-coordinated-child-fix-unchanged": (
                "Analyze the checkout user flow report for documentation/"
                "reference only, and fix that user flow's loading and error "
                "transitions that remain unchanged.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "layer3_skills": ["repository-context-map"],
                    "review_skill": None,
                },
            ),
            "design-coordinated-child-update": (
                "Analyze the checkout user flow report for documentation/"
                "reference only, and update that user flow's design tokens "
                "and component variants.",
                {
                    **experience_route,
                    "layer3_skills": ["design-system-rules"],
                },
            ),
            "design-coordinated-child-update-negative": (
                "Analyze the checkout user flow report for documentation/"
                "reference only, and do not update that user flow's design "
                "tokens and component variants.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "layer3_skills": ["repository-context-map"],
                    "review_skill": None,
                },
            ),
            "design-coordinated-child-implement": (
                "Analyze the checkout user flow report for documentation/"
                "reference only, and implement that user flow's design tokens "
                "and component variants.",
                {
                    **experience_route,
                    "layer3_skills": ["design-system-rules"],
                },
            ),
            "design-coordinated-child-implement-negative": (
                "Analyze the checkout user flow report for documentation/"
                "reference only, and do not implement that user flow's design "
                "tokens and component variants.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "layer3_skills": ["repository-context-map"],
                    "review_skill": None,
                },
            ),
            "design-coordinated-child-fix": (
                "Analyze the checkout user flow report for documentation/"
                "reference only, and fix that user flow's design tokens and "
                "component variants.",
                {
                    **experience_route,
                    "layer3_skills": ["design-system-rules"],
                },
            ),
            "design-coordinated-child-fix-unchanged": (
                "Analyze the checkout user flow report for documentation/"
                "reference only, and fix that user flow's design tokens and "
                "component variants that remain unchanged.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "layer3_skills": ["repository-context-map"],
                    "review_skill": None,
                },
            ),
            "generic-user-flow": (
                "Analyze a user flow.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "layer3_skills": ["repository-context-map"],
                    "review_skill": None,
                },
            ),
        }
        observed = {
            label: _route(
                prompt,
                task_id=f"{self._testMethodName}:{label}",
            )
            for label, (prompt, _expected) in cases.items()
        }
        expected = {
            label: route
            for label, (_prompt, route) in cases.items()
        }
        self.assertEqual(
            expected,
            observed,
            "experience routing must project only the declared member "
            "subset; a generic user-flow label is insufficient",
        )

    def test_external_integration_analysis_routes_exact_changed_members(
        self,
    ) -> None:
        external_route = {
            "path": "analyzed",
            "profile": "analysis-agent",
            "primary_skill": "engineering-change-analysis",
            "review_skill": None,
        }
        reliability_route = {
            "path": "analyzed",
            "profile": "analysis-agent",
            "primary_skill": "reliability-observability-gate",
            "layer3_skills": [
                "degradation-circuit-breaking",
                "observability",
            ],
            "review_skill": None,
        }
        fail_closed_route = {
            "path": "analyzed",
            "profile": "analysis-agent",
            "primary_skill": "engineering-change-analysis",
            "layer3_skills": ["repository-context-map"],
            "review_skill": None,
        }
        cases = {
            "consumer-only": (
                "Analyze an external integration downstream consumer "
                "compatibility change; retryable versus terminal outcomes "
                "and timeout cancellation meaning remain unchanged.",
                {
                    **external_route,
                    "layer3_skills": ["consumer-impact-analysis"],
                },
            ),
            "failure-only": (
                "Analyze an external integration retryable versus terminal "
                "outcome and timeout cancellation meaning change; downstream "
                "consumer compatibility remains unchanged.",
                {
                    **external_route,
                    "layer3_skills": ["failure-contract-design"],
                },
            ),
            "combined": (
                "Implement an external integration timeout and contract "
                "change.",
                {
                    "path": "direct",
                    "profile": "task-agent",
                    "primary_skill": "integration-change-builder",
                    "review_skill": None,
                    "layer3_skills": ["contract-testing"],
                },
            ),
            "both-unchanged": (
                "Analyze an external integration where downstream consumer "
                "compatibility remains unchanged; timeout and cancellation "
                "meaning remain unchanged.",
                fail_closed_route,
            ),
            "negated": (
                "Analyze an external integration without a downstream "
                "consumer compatibility or failure contract change.",
                fail_closed_route,
            ),
            "ambiguous-subject": (
                "Analyze an external integration whose provider subject is "
                "ambiguous; downstream consumer compatibility changes.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "change-intake-compiler",
                    "layer3_skills": ["requirement-clarification"],
                    "review_skill": None,
                },
            ),
            "unknown-owner": (
                "Analyze an external integration whose contract owner is "
                "unknown; downstream consumer compatibility changes.",
                fail_closed_route,
            ),
            "adjacent-reference": (
                "Analyze a reference to an external integration consumer "
                "contract; consumer behavior remains unchanged.",
                fail_closed_route,
            ),
            "timeout-meaning": (
                "Analyze an external integration timeout classification "
                "meaning change; downstream consumer behavior remains "
                "unchanged.",
                {
                    **external_route,
                    "layer3_skills": ["failure-contract-design"],
                },
            ),
            "safe-error-representation": (
                "Analyze an external integration safe error representation "
                "change; downstream consumer behavior remains unchanged.",
                {
                    **external_route,
                    "layer3_skills": ["failure-contract-design"],
                },
            ),
            "retry-mechanics": (
                "Analyze an external integration retry attempts and backoff "
                "budget change; consumer and failure contract semantics "
                "remain unchanged.",
                reliability_route,
            ),
            "fallback-degradation-mechanics": (
                "Analyze an external integration fallback and degradation "
                "mechanics change; consumer and failure contract semantics "
                "remain unchanged.",
                reliability_route,
            ),
            "unrelated-reliability-conflict": (
                "Analyze an external integration downstream consumer "
                "compatibility change; an unrelated service outage "
                "degradation behavior changes.",
                fail_closed_route,
            ),
        }
        observed = {
            label: _route(
                prompt,
                task_id=f"{self._testMethodName}:{label}",
            )
            for label, (prompt, _expected) in cases.items()
        }
        expected = {
            label: route
            for label, (_prompt, route) in cases.items()
        }
        self.assertEqual(expected, observed)

    def test_analysis_specialist_precedence_is_semantic_and_action_bounded(
        self,
    ) -> None:
        specialist_cases = {
            "module-boundary-ownership-change": (
                "Analyze a module boundary ownership change for the architecture, "
                "with one topology already chosen and no tradeoff decision.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "architecture-impact-reviewer",
                    "layer3_skills": ["module-boundary-design"],
                    "review_skill": None,
                },
            ),
            "proof-portfolio-level-oracle-selection": (
                "Analyze which proof portfolio should cover several failure "
                "mechanisms and choose test levels and failure oracles; test data "
                "fixtures and cleanup are already fixed.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "quality-test-gate",
                    "layer3_skills": ["test-strategy"],
                    "review_skill": None,
                },
            ),
            "ssrf-url-fetch-threat-analysis": (
                "Analyze an SSRF URL fetch threat for an authenticated service "
                "account, with no authorization handoff or policy change.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "security-privacy-gate",
                    "layer3_skills": ["threat-modeling", "web-security"],
                    "review_skill": None,
                },
            ),
        }
        for label, (prompt, expected) in specialist_cases.items():
            with self.subTest(label=label, boundary="specialist-positive"):
                self.assertEqual(
                    expected,
                    _route(prompt, task_id=f"{self._testMethodName}:{label}"),
                )

        generic_eca = {
            "path": "analyzed",
            "profile": "analysis-agent",
            "primary_skill": "engineering-change-analysis",
            "layer3_skills": ["repository-context-map"],
            "review_skill": None,
        }
        keyword_only_cases = {
            "module-keywords": (
                "Update documentation wording that mentions a module boundary "
                "ownership change; runtime behavior and architecture remain "
                "unchanged."
            ),
            "test-strategy-keywords": (
                "Summarize the existing proof portfolio, test levels, and failure "
                "oracles; all choices are already fixed and no selection is "
                "requested."
            ),
            "ssrf-keywords": (
                "Summarize SSRF URL fetch threat terminology without analyzing an "
                "abuse path, control placement, or security behavior."
            ),
        }
        for label, prompt in keyword_only_cases.items():
            with self.subTest(label=label, boundary="keyword-only"):
                self.assertEqual(
                    generic_eca,
                    _route(prompt, task_id=f"{self._testMethodName}:{label}"),
                )

        generic_analysis_cases = {
            "module-context": (
                "Analyze an internal helper with module boundary ownership change "
                "as historical context; module ownership and dependency edges "
                "remain unchanged.",
                generic_eca,
            ),
            "fixed-proof-portfolio": (
                "Analyze the current proof portfolio report where test levels and "
                "failure oracles are already fixed; no portfolio selection is "
                "requested.",
                generic_eca,
            ),
            "ssrf-boundary": (
                "Analyze an SSRF-prone server-side URL fetch boundary including "
                "canonicalization DNS redirects and private-network denial.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "layer3_skills": ["threat-modeling", "web-security"],
                    "review_skill": None,
                },
            ),
        }
        for label, (prompt, expected) in generic_analysis_cases.items():
            with self.subTest(label=label, boundary="generic-analysis"):
                self.assertEqual(
                    expected,
                    _route(prompt, task_id=f"{self._testMethodName}:{label}"),
                )

        direct_cases = {
            "module-implementation": (
                "Implement an accepted backend service change; module ownership "
                "and dependency edges remain unchanged.",
                {
                    "path": "direct",
                    "profile": "task-agent",
                    "primary_skill": "backend-change-builder",
                    "layer3_skills": [],
                    "review_skill": None,
                },
            ),
            "test-implementation": (
                "Implement accepted regression tests using fixed test levels and "
                "failure oracles.",
                {
                    "path": "direct",
                    "profile": "task-agent",
                    "primary_skill": "quality-test-gate",
                    "layer3_skills": ["regression-testing"],
                    "review_skill": None,
                },
            ),
            "ssrf-implementation": (
                "Implement an accepted backend URL fetch control for SSRF denial "
                "and redirect validation.",
                {
                    "path": "direct",
                    "profile": "task-agent",
                    "primary_skill": "backend-change-builder",
                    "layer3_skills": [],
                    "review_skill": None,
                },
            ),
        }
        for label, (prompt, expected) in direct_cases.items():
            with self.subTest(label=label, boundary="direct-implementation"):
                self.assertEqual(
                    expected,
                    _route(prompt, task_id=f"{self._testMethodName}:{label}"),
                )

    def test_plain_scenario_output_wording_does_not_trigger_scenario_routing(
        self,
    ) -> None:
        prompt = (
            "Update migration documentation without changing runtime behavior; "
            "mention a primary scenario with trigger, pre-state, decision, and "
            "observable postcondition."
        )
        self.assertEqual(
            {
                "path": "direct",
                "profile": "task-agent",
                "primary_skill": "change-documentation-gate",
                "layer3_skills": ["documentation-generation"],
                "review_skill": None,
            },
            _route(prompt, task_id=self._testMethodName),
        )

    def test_windows_domain_object_analysis_honors_implementation_polarity(
        self,
    ) -> None:
        analysis = (
            "Analyze a Windows MSIX protocol-handler change whose application identity "
            "controls registration; identify domain object identity and writer authority"
        )
        expected_analysis = {
            "path": "analyzed",
            "profile": "analysis-agent",
            "primary_skill": "domain-impact-modeler",
            "layer3_skills": [
                "windows-platform-extension",
                "domain-object-identification",
            ],
            "review_skill": None,
        }
        mismatches: list[str] = []
        expected_domain_matches = [
            (
                "windows-platform-extension",
                "application-identity-authority",
            )
        ]
        for clause in (
            "before implementation",
            "without implementation",
            "do not implement it",
            "implementation is out of scope",
        ):
            with self.subTest(clause=clause):
                prompt = f"{analysis}; {clause}."
                actual_domain_matches = domain_route_families(prompt)
                if actual_domain_matches != expected_domain_matches:
                    mismatches.append(
                        f"[clause={clause!r}] mismatch=domain-relevance; "
                        f"expected={expected_domain_matches!r}; "
                        f"actual={actual_domain_matches!r}"
                    )
                actual_route = _route(
                    prompt,
                    task_id=f"{self._testMethodName}:{clause}",
                )
                if actual_route != expected_analysis:
                    mismatches.append(
                        f"[clause={clause!r}] mismatch=final-route; "
                        f"expected={expected_analysis!r}; "
                        f"actual={actual_route!r}"
                    )

        expected_implementation = {
            "path": "direct",
            "profile": "task-agent",
            "primary_skill": "installed-client-change-builder",
            "layer3_skills": ["windows-platform-extension"],
            "review_skill": None,
        }
        implementation_suffix = (
            "an accepted Windows packaged desktop application protocol-handler change "
            "whose application identity controls registration"
        )
        implementation_clauses = (
            f"Implement {implementation_suffix}",
            f"For the accepted task, implement {implementation_suffix}",
            f"We must implement {implementation_suffix}",
            f"Please implement {implementation_suffix}",
            f"The accepted task is to implement {implementation_suffix}",
        )
        for implementation in implementation_clauses:
            for prompt in (
                f"{analysis}. {implementation}.",
                f"{implementation}. {analysis}.",
            ):
                with self.subTest(prompt=prompt):
                    actual_route = _route(
                        prompt,
                        task_id=self._testMethodName,
                    )
                    if actual_route != expected_implementation:
                        mismatches.append(
                            f"[prompt={prompt!r}] "
                            "mismatch=implementation-final-route; "
                            f"expected={expected_implementation!r}; "
                            f"actual={actual_route!r}"
                        )

        contradictory = (
            f"{analysis}. We must implement {implementation_suffix} despite an "
            "instruction that we must not implement it."
        )
        expected_contradictory = {
            "path": "analyzed",
            "profile": "analysis-agent",
            "primary_skill": "engineering-change-analysis",
            "layer3_skills": [
                "windows-platform-extension",
                "repository-context-map",
            ],
            "review_skill": None,
        }
        actual_contradictory = _route(
            contradictory,
            task_id=f"{self._testMethodName}:contradictory",
        )
        if actual_contradictory != expected_contradictory:
            mismatches.append(
                "[clause='contradictory'] mismatch=final-route; "
                f"expected={expected_contradictory!r}; "
                f"actual={actual_contradictory!r}"
            )
        if mismatches:
            self.fail("\n".join(mismatches))

    def test_analysis_only_routes_ignore_negated_implementation_keywords(
        self,
    ) -> None:
        cases = {
            "node-business-rule": (
                "Analyze a Node.js backend business rule with no runtime or "
                "core-library behavior change",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "layer3_skills": ["repository-context-map"],
                    "review_skill": None,
                },
                (
                    "Implement a Node.js backend business rule with no runtime "
                    "or core-library behavior change.",
                    {
                        "path": "direct",
                        "profile": "task-agent",
                        "primary_skill": "backend-change-builder",
                        "layer3_skills": [],
                        "review_skill": None,
                    },
                ),
            ),
            "filesystem-safety": (
                "Analyze a backend utility that atomically replaces a local file "
                "while checking path containment and symlink behavior",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "layer3_skills": ["repository-context-map"],
                    "review_skill": None,
                },
                (
                    "Implement a backend utility that atomically replaces a local "
                    "file while checking path containment and symlink behavior.",
                    {
                        "path": "direct",
                        "profile": "task-agent",
                        "primary_skill": "backend-change-builder",
                        "layer3_skills": ["filesystem-process-safety"],
                        "review_skill": None,
                    },
                ),
            ),
            "design-pattern": (
                "Analyze whether backend provider variants have a current "
                "substitution contract, lifecycle, and extension force that "
                "justify a design pattern",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "architecture-impact-reviewer",
                    "layer3_skills": ["design-pattern-selection"],
                    "review_skill": None,
                },
                (
                    "Implement backend provider variants with a current "
                    "substitution contract, lifecycle, and extension force.",
                    {
                        "path": "direct",
                        "profile": "task-agent",
                        "primary_skill": "backend-change-builder",
                        "layer3_skills": ["design-pattern-selection"],
                        "review_skill": None,
                    },
                ),
            ),
            "minimality": (
                "Analyze whether a new pass-through wrapper is needed for "
                "accepted behavior; it has no current variation, lifecycle, "
                "protocol, or extension force",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "layer3_skills": ["minimal-correct-implementation"],
                    "review_skill": None,
                },
                (
                    "Implement accepted backend behavior while deciding whether "
                    "a new pass-through wrapper is needed; it has no current "
                    "variation, lifecycle, protocol, or extension force.",
                    {
                        "path": "direct",
                        "profile": "task-agent",
                        "primary_skill": "backend-change-builder",
                        "layer3_skills": ["minimal-correct-implementation"],
                        "review_skill": None,
                    },
                ),
            ),
        }
        for label, (analysis, expected_analysis, contrast) in cases.items():
            for prompt in (
                f"{analysis}; do not implement it.",
                f"Do not implement it. {analysis}.",
            ):
                with self.subTest(label=label, prompt=prompt):
                    self.assertEqual(
                        expected_analysis,
                        _route(prompt, task_id=f"{self._testMethodName}:{label}"),
                    )

        negated_review_prompts = (
            ("brief-plan-do-not-review", "Explain the engineering brief and task plan; do not review them."),
            ("brief-plan-without-reviewing", "Explain the engineering brief and task plan without reviewing them."),
            ("zh-plan-do-not-review", "解释这个任务计划，不要评审。"),
            ("diff-do-not-review", "Do not review the actual diff; explain why the retry handler duplicates orders."),
            ("snapshot-explain-do-not-review", "Explain the parser module at a fixed commit snapshot. Do not review it."),
            ("snapshot-audit-do-not-review", "Audit a fixed commit of the parser module snapshot. Do not review it."),
        )
        for label, prompt in negated_review_prompts:
            with self.subTest(negated_review=label):
                routed = _route(prompt, task_id=f"{self._testMethodName}:{label}")
                self.assertEqual("analysis-agent", routed["profile"])
                self.assertIsNone(routed["review_skill"])
                self.assertNotIn(
                    routed["primary_skill"],
                    {"ai-code-review-refactor", "engineering-artifact-review"},
                )

        direct_role_starts = (
            (
                "arch-review",
                "Review the architecture impact artifact for module boundary and dependency direction violations.",
                "review-agent",
                "architecture-impact-reviewer",
            ),
            (
                "doc-review",
                "Review the migration guide for accuracy and coverage against the code.",
                "review-agent",
                "change-documentation-gate",
            ),
            (
                "quality-review",
                "Review the test strategy and validation proof coverage for missing regression cases.",
                "review-agent",
                "quality-test-gate",
            ),
            (
                "reliability-analysis",
                "Analyze reliability SLOs, capacity limits, and observability gaps for the checkout service.",
                "analysis-agent",
                "reliability-observability-gate",
            ),
            (
                "reliability-task",
                "Implement circuit breaker resilience and SLO telemetry for the payment worker.",
                "task-agent",
                "reliability-observability-gate",
            ),
            (
                "delivery-analysis",
                "Analyze the production rollout order, compatibility stop signals, and rollback plan before deployment.",
                "analysis-agent",
                "delivery-release-gate",
            ),
            (
                "ordinary-artifact-review",
                "Review the accepted Engineering Brief and Task Plan before implementation begins.",
                "review-agent",
                "engineering-artifact-review",
            ),
            (
                "high-risk-brief-review",
                "Independently review the accepted current source-backed Engineering Brief for a material architecture critical path that commits to a new web framework and managed datastore with migration, operational ownership, rollback, and exit costs.",
                "review-agent",
                "high-risk-design-review",
            ),
        )
        for label, prompt, expected_profile, expected_primary in direct_role_starts:
            with self.subTest(direct_role_start=label):
                routed = _route(prompt, task_id=f"{self._testMethodName}:{label}")
                self.assertEqual(expected_profile, routed["profile"])
                self.assertEqual(expected_primary, routed["primary_skill"])
            positive_prompt, expected_positive = contrast
            with self.subTest(label=label, contrast="positive"):
                self.assertEqual(
                    expected_positive,
                    _route(
                        positive_prompt,
                        task_id=f"{self._testMethodName}:{label}:positive",
                    ),
                )

    def test_audit_integrity_action_polarity_is_clause_local(self) -> None:
        expected_analysis = {
            "path": "analyzed",
            "profile": "analysis-agent",
            "primary_skill": "security-privacy-gate",
            "layer3_skills": ["audit-evidence-integrity"],
            "review_skill": None,
        }
        analysis = (
            "Analyze audit evidence integrity for missing-record detection and "
            "tamper verification."
        )
        for action in ("update", "change"):
            negative = (
                f"Do not {action} audit evidence integrity for protected audit "
                "storage and export."
            )
            for prompt in (
                negative,
                f"{analysis} {negative}",
                f"{negative} {analysis}",
            ):
                with self.subTest(action=action, prompt=prompt):
                    self.assertEqual(
                        expected_analysis,
                        _route(
                            prompt,
                            task_id=f"{self._testMethodName}:{action}:negative",
                        ),
                    )
        for prompt in (
            analysis,
            (
                "Do not implement audit evidence integrity for protected audit "
                "storage and export."
            ),
        ):
            with self.subTest(prompt=prompt):
                self.assertEqual(
                    expected_analysis,
                    _route(prompt, task_id=f"{self._testMethodName}:analysis"),
                )

        expected_implementation = {
            "path": "direct",
            "profile": "task-agent",
            "primary_skill": "logging-design-gate",
            "layer3_skills": ["audit-evidence-integrity"],
            "review_skill": None,
        }
        for prompt in (
            (
                "Update audit evidence integrity for protected audit storage "
                "and export."
            ),
            (
                "Change audit evidence integrity for protected audit storage "
                "and export."
            ),
            (
                "Implement audit evidence integrity for protected audit storage "
                "and export."
            ),
        ):
            with self.subTest(prompt=prompt):
                self.assertEqual(
                    expected_implementation,
                    _route(
                        prompt,
                        task_id=f"{self._testMethodName}:implementation",
                    ),
                )

        contradictory = (
            "Change audit evidence integrity for protected audit storage despite "
            "an instruction that we must not change audit evidence integrity."
        )
        self.assertEqual(
            {
                "path": "analyzed",
                "profile": "analysis-agent",
                "primary_skill": "engineering-change-analysis",
                "layer3_skills": ["repository-context-map"],
                "review_skill": None,
            },
            _route(
                contradictory,
                task_id=f"{self._testMethodName}:contradictory",
            ),
        )

    def test_layer3_cell_accepts_exact_names_or_none(self) -> None:
        self.assertEqual(([], None), self.routing.parse_layer3_cell("none"))
        self.assertEqual(
            (["transaction-consistency", "concurrency-control"], None),
            self.routing.parse_layer3_cell(
                "transaction-consistency, concurrency-control"
            ),
        )

    def test_layer3_cell_accepts_four_and_rejects_vague_or_duplicate_values(self) -> None:
        self.assertEqual((["one", "two", "three", "four"], None),
                         self.routing.parse_layer3_cell("one, two, three, four"))
        for value in (
            "transaction, concurrency when triggered",
            "concurrency-control, concurrency-control",
            "Concurrency-Control",
            "concurrency-控制",
            "-concurrency-control",
        ):
            with self.subTest(value=value):
                _names, error = self.routing.parse_layer3_cell(value)
                self.assertIsNotNone(error)

    def test_router_row_checks_candidate_role_and_exact_review_name(self) -> None:
        professional = {
            "primary-skill": {
                "task_routable": True,
                "role_support": ["analysis-agent"],
                "layer3_candidates": ["allowed-layer3"],
            },
            "review-skill": {
                "task_routable": True,
                "role_support": ["review-agent"],
                "layer3_candidates": [],
            },
        }
        layer3 = {
            "allowed-layer3": {"role_support": ["task-agent"]},
            "outside-candidate": {"role_support": ["analysis-agent"]},
        }
        errors = self.routing.validate_router_row(
            [
                "signal",
                "task-agent",
                "primary-skill",
                "review-skill-extra",
            ],
            professional,
            layer3,
        )
        joined = "\n".join(errors)
        self.assertIn("unsupported profile task-agent", joined)
        self.assertIn("exactly one known Review Skill", joined)
        self.assertEqual(["allowed-layer3"], professional["primary-skill"]["layer3_candidates"])
        self.assertNotIn("outside-candidate", professional["primary-skill"]["layer3_candidates"])

    def test_domain_router_rows_preserve_registry_anti_triggers(self) -> None:
        domain_entries = self.routing.load_yaml_file(self.routing.DOMAIN)[
            "domain_skills"
        ]
        domain = {entry["name"]: entry for entry in domain_entries}
        router_rows = []
        for line in self.routing.ROUTER.read_text(encoding="utf-8").splitlines():
            if (
                line.startswith("|")
                and not line.startswith("| ---")
                and "Task signal" not in line
            ):
                router_rows.append(
                    [cell.strip() for cell in line.strip("|").split("|")]
                )

        self.assertEqual(
            [],
            self.routing.domain_router_coverage_errors(
                router_rows,
                domain,
            ),
        )
        bigdata = "bigdata-product-extension"
        signal = next(cells[0] for cells in router_rows if cells[1] == bigdata)
        for exclusion in domain[bigdata]["anti_trigger_signals"]:
            self.assertIn(exclusion, signal.split("; excluding ")[1])

        missing_ai = [cells for cells in router_rows if len(cells) != 2 or cells[1] != "ai-product-extension"]
        self.assertTrue(
            any(
                "ai-product-extension" in error
                and "no authoritative router row" in error
                for error in self.routing.domain_router_coverage_errors(
                    missing_ai,
                    domain,
                )
            )
        )

        stale_anti = copy.deepcopy(router_rows)
        ai_row = next(cells for cells in stale_anti if cells[0].startswith("prompt, retrieval"))
        ai_row[0] = "AI model retrieval or agent-tool authority decision"
        self.assertTrue(
            any(
                "ai-product-extension" in error
                and "Router omits trigger atoms" in error
                for error in self.routing.domain_router_coverage_errors(
                    stale_anti,
                    domain,
                )
            )
        )

        stale_trigger = copy.deepcopy(router_rows)
        ai_row = next(cells for cells in stale_trigger if cells[0].startswith("prompt, retrieval"))
        ai_row[0] = (
            "AI retrieval boundary; excluding AI terminology, static algorithms, "
            "or ordinary search without a model decision"
        )
        self.assertTrue(
            any(
                "ai-product-extension" in error
                and "Router omits trigger atoms" in error
                for error in self.routing.domain_router_coverage_errors(
                    stale_trigger,
                    domain,
                )
            )
        )

        stale_registry = copy.deepcopy(domain)
        stale_registry["ai-product-extension"]["trigger_signals"].append(
            "unmapped model surface"
        )
        self.assertTrue(
            any(
                "ai-product-extension" in error
                and "Registry/oracle trigger atoms differ" in error
                for error in self.routing.domain_router_coverage_errors(
                    router_rows,
                    stale_registry,
                )
            )
        )

        positive_only_drift = copy.deepcopy(router_rows)
        ai_row = next(
            cells
            for cells in positive_only_drift
            if cells[0].startswith("prompt, retrieval")
        )
        ai_row[0] = ai_row[0].replace("prompt, ", "", 1)
        self.assertTrue(
            any(
                "ai-product-extension" in error
                and "Router omits trigger atoms" in error and "prompt" in error
                for error in self.routing.domain_router_coverage_errors(
                    positive_only_drift,
                    domain,
                )
            )
        )

        missing_partition = copy.deepcopy(router_rows)
        bigdata_row = next(
            cells
            for cells in missing_partition
            if cells[0].startswith("batch, stream")
        )
        bigdata_row[0] = bigdata_row[0].replace("partition, ", "", 1)
        self.assertTrue(
            any(
                "bigdata-product-extension" in error
                and "Router omits boundary atoms: partition" in error
                for error in self.routing.domain_router_coverage_errors(
                    missing_partition,
                    domain,
                )
            )
        )

        missing_recovery = copy.deepcopy(router_rows)
        web3_row = next(
            cells
            for cells in missing_recovery
            if cells[0].startswith("blockchain, smart contract")
        )
        web3_row[0] = web3_row[0].replace("recovery, ", "", 1)
        self.assertTrue(
            any(
                "web3-product-extension" in error
                and "Router omits boundary atoms: recovery" in error
                for error in self.routing.domain_router_coverage_errors(
                    missing_recovery,
                    domain,
                )
            )
        )

    def test_domain_oracle_executes_authoritative_atomic_trigger_probes(self) -> None:
        probes = {
            "ai-product-extension": (
                "Migrate ordinary search to a prompt workflow whose tenant permission "
                "controls model context."
            ),
            "bigdata-product-extension": (
                "Migrate one large table to a distributed batch job with partition "
                "ownership and consumer compatibility."
            ),
            "iot-embedded-extension": (
                "Migrate a cloud API into an edge device protocol whose timing "
                "boundary controls hardware safety."
            ),
            "low-level-systems-extension": (
                "Migrate an ordinary Rust backend service to an OS resource boundary "
                "with native memory ownership."
            ),
            "payment-trading-extension": (
                "Migrate a price display into a payment wallet whose accounting and "
                "reconciliation control settlement."
            ),
            "web3-product-extension": (
                "Migrate an ordinary API signature key into chain custody where "
                "recovery authority controls wallet finality."
            ),
        }
        for domain, prompt in probes.items():
            with self.subTest(domain=domain):
                match = domain_route_family(" ".join(prompt.casefold().split()))
                self.assertIsNotNone(match)
                self.assertEqual(domain, match[0])

        migrated = domain_route_family(
            "migrate ordinary search to a prompt workflow whose tenant permission "
            "controls model context; legacy search behavior remains unchanged"
        )
        self.assertEqual(("ai-product-extension", "retrieval-data"), migrated)
        documentation_only = domain_route_family(
            "update rag tenant permission documentation and prompt copy"
        )
        self.assertIsNone(documentation_only)
        self.assertIsNone(
            domain_route_family(
                "replace wallet recovery wording; custody behavior remains unchanged"
            )
        )
        self.assertEqual(
            ("iot-embedded-extension", "firmware-update-recovery"),
            domain_route_family(
                "update firmware and documentation copy to change rollback behavior"
            ),
        )
        self.assertEqual(
            ("low-level-systems-extension", "kernel-realtime-concurrency"),
            domain_route_family(
                "real-time rust kernel deadline handling with memory safety"
            ),
        )
        self.assertIsNone(domain_route_family("ordinary api key recovery"))
        self.assertEqual(
            ("ai-product-extension", "retrieval-data"),
            domain_route_family(
                "change rag prompt behavior for tenant permission; "
                "http api behavior remains unchanged"
            ),
        )
        self.assertIsNone(
            domain_route_family(
                "migrate rag tenant permission documentation; "
                "model behavior remains unchanged"
            )
        )
        for adjacent in (
            "analyze a database model evaluation and schema approval",
            "analyze cloud network protocol timing",
            "change payment wallet account recovery",
        ):
            with self.subTest(adjacent=adjacent):
                self.assertIsNone(domain_route_family(adjacent))

    def test_domain_oracle_executes_each_declared_anti_atom(self) -> None:
        probes = {
            "ai-product-extension": "prompt retrieval permission model context",
            "bigdata-product-extension": "batch pipeline partition consumer",
            "iot-embedded-extension": "device protocol timing hardware",
            "low-level-systems-extension": "rust native memory ownership resource",
            "android-platform-extension": (
                "android application lifecycle permission revocation"
            ),
            "payment-trading-extension": (
                "payment wallet accounting reconciliation settlement"
            ),
            "web3-product-extension": (
                "blockchain wallet custody behavior recovery finality"
            ),
        }
        mismatches: list[str] = []
        anti_execution_counts: dict[str, int] = {}
        declared_anti_probe_counts = {
            domain: len(ALL_DOMAIN_ROUTE_SPECS[domain]["anti_atoms"]) * 2
            for domain in probes
        }
        for domain, prompt in probes.items():
            declared = {domain: ALL_DOMAIN_ROUTE_SPECS[domain]}
            positive_matches = domain_route_families(
                prompt,
                specs=declared,
            )
            anti_execution_counts[domain] = 0
            if not positive_matches:
                mismatches.append(
                    f"[domain={domain!r}] mismatch=positive-nonempty; "
                    f"expected_domain={domain!r}; actual=[]"
                )
                continue
            actual_positive_domains = [
                match[0] for match in positive_matches
            ]
            if actual_positive_domains != [domain]:
                mismatches.append(
                    f"[domain={domain!r}] mismatch=positive-exact; "
                    f"expected={[domain]!r}; "
                    f"actual={actual_positive_domains!r}"
                )
            for anti_atom in ALL_DOMAIN_ROUTE_SPECS[domain]["anti_atoms"]:
                for separator in (" ", "; "):
                    anti_execution_counts[domain] += 1
                    with self.subTest(
                        domain=domain,
                        anti_atom=anti_atom,
                        separator=separator,
                    ):
                        matches = domain_route_families(
                            f"{prompt}{separator}{anti_atom}",
                            specs=declared,
                        )
                        if (
                            domain == "payment-trading-extension"
                            and anti_atom == "no monetary invariant"
                            and separator == "; "
                        ):
                            actual_domains = {
                                match[0] for match in matches
                            }
                            if domain not in actual_domains:
                                mismatches.append(
                                    f"[domain={domain!r}, "
                                    f"anti_atom={anti_atom!r}, "
                                    f"separator={separator!r}] "
                                    "mismatch=anti-exception; "
                                    f"expected_domain={domain!r}; "
                                    f"actual={sorted(actual_domains)!r}"
                                )
                            continue
                        actual_domains = {
                            match[0] for match in matches
                        }
                        if domain in actual_domains:
                            mismatches.append(
                                f"[domain={domain!r}, "
                                f"anti_atom={anti_atom!r}, "
                                f"separator={separator!r}] "
                                "mismatch=anti-suppression; "
                                f"unexpected_domain={domain!r}; "
                                f"actual={sorted(actual_domains)!r}"
                            )
        expected_android_route = (
            "android-platform-extension",
            "platform-lifecycle-authority",
        )
        actual_android_route = domain_route_family(
            "android application lifecycle permission revocation "
            "after process recreation"
        )
        if actual_android_route != expected_android_route:
            mismatches.append(
                "[domain='android-platform-extension'] "
                "mismatch=final-positive-route; "
                f"expected={expected_android_route!r}; "
                f"actual={actual_android_route!r}"
            )
        if mismatches:
            self.fail(
                "\n".join(
                    [
                        *mismatches,
                        "declared-anti-probe-counts="
                        f"{declared_anti_probe_counts!r}",
                        "actual-anti-execution-counts="
                        f"{anti_execution_counts!r}",
                    ]
                )
            )

    def test_adjacent_domain_anti_does_not_cross_domain_boundaries(self) -> None:
        for prompt in (
            "batch pipeline partition consumer; without a distributed pipeline",
            "device protocol timing hardware; firmware behavior remains unchanged",
            "device protocol timing hardware; no firmware or physical device behavior changes",
            "payment wallet accounting settlement; funds and ledger state remain unchanged",
        ):
            with self.subTest(prompt=prompt):
                self.assertIsNone(domain_route_family(prompt))
        self.assertEqual(
            ("ai-product-extension", "retrieval-data"),
            domain_route_family(
                "change rag prompt behavior for tenant permission; "
                "http api behavior remains unchanged"
            ),
        )

    def test_schema_evolution_can_affect_a_downstream_consumer_without_a_pipeline(self) -> None:
        schema = "Analyze a warehouse table schema evolution changing grain"
        change = f"{schema} for a downstream consumer reading it directly"
        excluded = "without a distributed pipeline"
        for prompt in (
            f"{change}; no distributed pipeline or replay.",
            f"{change}, no distributed pipeline or replay.",
            f"{change}; {excluded}; API behavior remains unchanged.",
            f"{change}; {excluded}; a separate service uses ordinary transactional persistence.",
            f"{change}; {excluded} or replay.",
            f"{change} {excluded}.",
            f"{excluded}; {change}.",
        ):
            with self.subTest(prompt=prompt):
                route = _route(prompt, task_id=self._testMethodName)
                self.assertEqual("engineering-change-analysis", route["primary_skill"])
                self.assertEqual(
                    ["bigdata-product-extension", "repository-context-map"],
                    route["layer3_skills"],
                )

        for prompt in (
            f"{change}; {excluded}, replay, or downstream consumer boundary.",
            f"{change} {excluded}; ordinary transactional persistence.",
            f"Ordinary transactional persistence; {change}; {excluded}.",
            f"{change} and no downstream consumer; {excluded}.",
            f"No downstream consumer; {change}; {excluded}.",
            f"{schema} for a partition, not a downstream consumer; {excluded}.",
            f"{schema} with no downstream consumer; {excluded} or replay.",
            f"{schema} with no downstream consumer reading it directly; {excluded} or replay.",
            f"{schema} excluding a downstream consumer; {excluded}.",
            f"{schema} for an unaffected downstream consumer; {excluded}.",
            f"{change}; the downstream consumer boundary is absent; {excluded}.",
            f"{schema} for a partition; {excluded}; a separate downstream consumer.",
            f"{schema} for a partition and document a downstream consumer; {excluded}.",
            f"{change}; the downstream consumer remains unchanged; {excluded}.",
            f"No downstream consumer boundary; {change}; {excluded}.",
        ):
            with self.subTest(prompt=prompt):
                self.assertEqual([], domain_route_families(prompt))

    def test_domain_assessment_survives_adjacent_unchanged_code(self) -> None:
        bridge = "Analyze the cross-chain bridge pause and upgrade authority"
        web3 = "web3-product-extension"
        cases = (
            (bridge, "deployed code remains unchanged", web3, "contract-cross-chain"),
            (bridge, "the smart contract remains unchanged", web3, "contract-cross-chain"),
            (bridge, "the smart-contract code remains unchanged", web3, "contract-cross-chain"),
            ("Only analyze the bridge upgrade authority", "the smart contract remains unchanged",
             web3, "contract-cross-chain"),
            ("Analyze the bridge upgrade and do not edit the smart contract",
             "the smart contract remains unchanged", web3, "contract-cross-chain"),
            ("Inspect blockchain wallet recovery and finality", "the smart contract remains the same",
             web3, "chain-custody-finality"),
            ("Analyze RAG tenant permission", "model code remains unchanged",
             "ai-product-extension", "retrieval-data"),
            ("Analyze payment wallet reconciliation", "ledger code remains unchanged",
             "payment-trading-extension", "money-ledger-settlement"),
            ("Analyze device protocol timing", "firmware code remains unchanged",
             "iot-embedded-extension", "device-physical-runtime"),
            ("Review a native Rust ABI ownership boundary", "kernel code remains unchanged",
             "low-level-systems-extension", "abi-ffi-memory"),
        )
        for assessment, constraint, domain, family in cases:
            for prompt in (f"{assessment}; {constraint}.", f"{constraint}; {assessment}."):
                with self.subTest(prompt=prompt):
                    self.assertEqual([(domain, family)], domain_route_families(prompt))
                    route = _route(prompt, task_id=self._testMethodName)
                    self.assertEqual("engineering-change-analysis", route["primary_skill"])
                    self.assertEqual([domain, "repository-context-map"], route["layer3_skills"])

    def test_unchanged_contract_preserves_independent_diff_review(self) -> None:
        scope = "cross-chain bridge pause and upgrade authority"
        for request, expected in (
            (f"Review the diff for {scope}", ["web3-product-extension", "code-review"]),
            (f"Independently review the diff for {scope}", ["web3-product-extension", "code-review"]),
            (f"Review the diff for {scope} excluding tests", ["web3-product-extension", "code-review"]),
            (f"Review the diff excluding {scope}", ["code-review"]),
        ):
            prompt = f"{request}; the smart contract remains unchanged."
            with self.subTest(prompt=prompt):
                route = _route(prompt, task_id=self._testMethodName)
                self.assertEqual("review-agent", route["profile"])
                self.assertEqual("ai-code-review-refactor", route["primary_skill"])
                self.assertEqual(expected, route["layer3_skills"])

        self.assertEqual(
            [("web3-product-extension", "chain-custody-finality")],
            domain_route_families(
                "Review the diff for blockchain finality excluding cross-chain upgrade; "
                "the smart contract remains unchanged."
            ),
        )

    def test_behavior_verbs_do_not_exclude_domain_objects(self) -> None:
        for prompt in (
            "Implement a backend rule to ignore replay of cross-chain bridge events.",
            "Analyze whether to ignore a replay of cross-chain bridge events.",
        ):
            with self.subTest(prompt=prompt):
                self.assertEqual(
                    [("web3-product-extension", "contract-cross-chain")],
                    domain_route_families(prompt),
                )
                route = _route(prompt, task_id=self._testMethodName)
                self.assertEqual("engineering-change-analysis", route["primary_skill"])

    def test_unchanged_code_does_not_override_domain_exclusions(self) -> None:
        bridge = "Analyze the cross-chain bridge pause and upgrade authority"
        fixed = "the smart contract remains unchanged"
        for prompt in (
            f"{bridge}; smart contract behavior remains unchanged.",
            f"{bridge}; smart contract upgrade authority remains unchanged.",
            f"{bridge}; the smart contract is absent.",
            f"{bridge} and {fixed}.",
            f"{bridge} without chain or custody behavior; {fixed}.",
            f"{fixed}; {bridge}; ordinary non-Web3 application work.",
            f"Review only the cross-chain bridge pause documentation; {fixed}.",
            f"Assess only the cross-chain bridge pause documentation; {fixed}.",
            f"Audit the cross-chain bridge pause documentation; {fixed}.",
            f"Only analyse the cross-chain bridge pause documentation; {fixed}.",
            f"Analyze just the cross-chain bridge pause documentation; {fixed}.",
            f"Inspect only the bridge upgrade label; {fixed}.",
            f"Analyze only the bridge upgrade copy; {fixed}.",
            f"Review the bridge upgrade wording only; {fixed}.",
            f"Inspect the bridge upgrade keyword only; {fixed}.",
            f"{bridge} and modify the smart contract; {fixed}.",
            f"{bridge} and edit the smart contract; {fixed}.",
            f"{bridge} and delete the smart contract; {fixed}.",
            f"Implement a smart contract upgrade; {fixed}.",
            f"Do not analyze a smart contract upgrade; {fixed}.",
            f"Analyze the smart contract; {fixed}.",
            "Analyze device protocol timing; firmware behavior remains unchanged.",
        ):
            with self.subTest(prompt=prompt):
                self.assertEqual([], domain_route_families(prompt))
                route = _route(prompt, task_id=self._testMethodName)
                self.assertEqual(["repository-context-map"], route["layer3_skills"])

    def test_adjacent_monetary_anti_preserves_other_domain_evidence(self) -> None:
        controls = {
            "ai-product-extension": (
                "prompt retrieval permission model context",
                "no monetary invariant and no ai surface",
            ),
            "bigdata-product-extension": (
                "batch pipeline partition consumer",
                "no monetary invariant and without a distributed pipeline",
            ),
            "iot-embedded-extension": (
                "device protocol timing hardware",
                "no monetary invariant and without device or firmware behavior",
            ),
            "web3-product-extension": (
                "blockchain wallet custody behavior recovery finality",
                "no monetary invariant and without chain or custody behavior",
            ),
            "payment-trading-extension": (
                "payment wallet accounting reconciliation settlement",
                "no monetary invariant and without funds, ledger, settlement, "
                "or execution state",
            ),
        }
        for domain, (positive, adjacent_anti) in controls.items():
            with self.subTest(domain=domain):
                matches = domain_route_families(
                    f"{positive}; {adjacent_anti}",
                    specs={domain: ALL_DOMAIN_ROUTE_SPECS[domain]},
                )
                self.assertNotIn(domain, {match[0] for match in matches})

        ai_unchanged = domain_route_families(
            "prompt retrieval permission model context; no monetary invariant "
            "and model behavior remains unchanged",
            specs={
                "ai-product-extension": ALL_DOMAIN_ROUTE_SPECS[
                    "ai-product-extension"
                ]
            },
        )
        self.assertEqual([], ai_unchanged)

        payment_spec = {
            "payment-trading-extension": ALL_DOMAIN_ROUTE_SPECS[
                "payment-trading-extension"
            ]
        }
        adjacent_payment_absence = domain_route_families(
            "payment wallet accounting reconciliation settlement; "
            "a separate wallet has no monetary invariant",
            specs=payment_spec,
        )
        self.assertEqual(
            [("payment-trading-extension", "money-ledger-settlement")],
            adjacent_payment_absence,
        )
        same_clause_payment_absence = domain_route_families(
            "payment wallet accounting reconciliation settlement with "
            "no monetary invariant",
            specs=payment_spec,
        )
        self.assertEqual([], same_clause_payment_absence)

    def test_bare_comma_splits_only_independent_unchanged_clause(self) -> None:
        self.assertEqual(
            (
                "change rag prompt behavior for tenant permission",
                "model behavior remains the same",
            ),
            _domain_clauses(
                "change RAG prompt behavior for tenant permission, "
                "model behavior remains the same"
            ),
        )
        self.assertIsNone(
            domain_route_family(
                "change rag prompt behavior for tenant permission, "
                "model behavior remains the same"
            )
        )
        self.assertEqual(
            (
                "funds, ledger, settlement, and execution state remain unchanged",
            ),
            _domain_clauses(
                "funds, ledger, settlement, and execution state remain unchanged"
            ),
        )
        self.assertEqual(
            ("ai-product-extension", "retrieval-data"),
            domain_route_family(
                "change rag prompt behavior for tenant permission, "
                "http api behavior remains unchanged"
            ),
        )

    def test_contrast_punctuation_keeps_unrelated_unchanged_clause_isolated(self) -> None:
        for separator in (
            "; ",
            ". ",
            ", while ",
            ", but ",
            ", although ",
            ", whereas ",
            ", yet ",
        ):
            with self.subTest(separator=separator):
                prompt = (
                    "change rag prompt behavior for tenant permission"
                    f"{separator}http api behavior remains unchanged"
                )
                self.assertEqual(
                    ("ai-product-extension", "retrieval-data"),
                    domain_route_family(prompt),
                )

    def test_payment_context_beats_weak_web3_terms_without_chain_anchor(self) -> None:
        self.assertEqual(
            ("payment-trading-extension", "money-ledger-settlement"),
            domain_route_family(
                "analyze a payment wallet custody recovery where funds settlement "
                "and accounting must reconcile"
            ),
        )
        for prompt in (
            "analyze a chain key custody recovery where wallet finality survives a reorg",
            "analyze a smart contract payment wallet where chain finality and recovery "
            "protect settlement",
        ):
            with self.subTest(prompt=prompt):
                self.assertEqual(
                    ("web3-product-extension", "chain-custody-finality"),
                    domain_route_family(prompt),
                )

    def test_multi_domain_web3_payment_overlap_requires_independent_invariants(
        self,
    ) -> None:
        weak_payment_overlap = (
            "Migrate an ordinary API signature key into chain custody where "
            "recovery authority controls wallet finality."
        )
        self.assertEqual(
            [("web3-product-extension", "chain-custody-finality")],
            domain_route_families(weak_payment_overlap),
        )

        payment_only = (
            "Analyze a payment wallet custody recovery where funds settlement "
            "and accounting must reconcile."
        )
        self.assertEqual(
            [("payment-trading-extension", "money-ledger-settlement")],
            domain_route_families(payment_only),
        )

        mixed_invariants = (
            "Analyze a smart contract payment wallet where chain finality and "
            "recovery protect ledger settlement and accounting reconciliation."
        )
        self.assertEqual(
            [
                ("web3-product-extension", "chain-custody-finality"),
                ("payment-trading-extension", "money-ledger-settlement"),
            ],
            domain_route_families(mixed_invariants),
        )
        self.assertEqual(
            {
                "path": "analyzed",
                "profile": "analysis-agent",
                "primary_skill": "engineering-change-analysis",
                "layer3_skills": [
                    "web3-product-extension",
                    "payment-trading-extension",
                    "repository-context-map",
                ],
                "review_skill": None,
            },
            _route(mixed_invariants, task_id=self._testMethodName),
        )

        cross_clause_payment_absence = (
            "Analyze a blockchain chain transaction where custody recovery "
            "protects wallet finality; a separate payment wallet custody has "
            "no monetary invariant."
        )
        self.assertEqual(
            [("web3-product-extension", "chain-custody-finality")],
            domain_route_families(cross_clause_payment_absence),
        )

        cross_clause_independent_invariants = (
            "Analyze a blockchain chain transaction where custody recovery "
            "protects wallet finality; analyze a payment wallet where funds "
            "settlement and accounting reconcile."
        )
        self.assertEqual(
            [
                ("web3-product-extension", "chain-custody-finality"),
                ("payment-trading-extension", "money-ledger-settlement"),
            ],
            domain_route_families(cross_clause_independent_invariants),
        )
        self.assertEqual(
            "engineering-change-analysis",
            _route(cross_clause_independent_invariants, task_id=self._testMethodName)["primary_skill"],
        )

        ordinary_api = (
            "Rotate an ordinary API signature key and update recovery documentation."
        )
        self.assertEqual([], domain_route_families(ordinary_api))

    def test_domain_registry_modes_drive_modifier_oracle_membership(self) -> None:
        registry = load_yaml_file(ROOT / "src/registry/domain-skills.yaml")
        modifiers = domain_route_specs(registry)
        self.assertEqual(set(DOMAIN_ROUTE_SPECS), set(modifiers))
        self.assertEqual(20, len(modifiers))
        self.assertEqual(
            {row["name"] for row in registry["domain_skills"]},
            set(modifiers),
        )
        self.assertEqual(
            {path.parent.name for path in (ROOT / "src/domain-extensions").glob("*/SKILL.md")},
            set(modifiers),
        )
        self.assertTrue(
            all(
                row["routing_mode"] == "modifier-only"
                for row in registry["domain_skills"]
            )
        )

        malformed = copy.deepcopy(registry)
        malformed["domain_skills"][0]["routing_mode"] = "sometimes"
        with self.assertRaisesRegex(ValidationProblem, "routing_mode"):
            domain_route_specs(malformed)

        boolean_version = copy.deepcopy(registry)
        boolean_version["schema_version"] = True
        with self.assertRaisesRegex(ValidationProblem, "exact int 6"):
            domain_route_specs(boolean_version)

    def test_cross_platform_contract_rejects_fixed_platform_count_splitting(
        self,
    ) -> None:
        contract_paths = (
            ROOT
            / "src/domain-extensions/cross-platform-client-extension/SKILL.md",
            ROOT
            / "src/domain-extensions/cross-platform-client-extension/references/framework-target-evidence-contracts.md",
        )
        fixed_count_rules = (
            "one or two concrete platform Domains",
            "More than two concrete platforms",
        )
        for path in contract_paths:
            content = path.read_text(encoding="utf-8")
            for rule in fixed_count_rules:
                with self.subTest(path=path.relative_to(ROOT), rule=rule):
                    self.assertNotIn(rule, content)

    def test_ordered_domain_composition_is_bounded_and_platform_anchored(
        self,
    ) -> None:
        registered = [
            "cross-platform-client-extension",
            "android-platform-extension",
            "ios-ipados-platform-extension",
            "windows-platform-extension",
            "macos-platform-extension",
        ]
        with self.assertRaises(RoutingIntegrityError):
            compose_domain_extensions(
                (
                    "ios-ipados-platform-extension",
                    "cross-platform-client-extension",
                    "android-platform-extension",
                    "ios-ipados-platform-extension",
                ),
                registered_domains=registered,
            )
        flutter = compose_domain_extensions(
            (
                "ios-ipados-platform-extension",
                "cross-platform-client-extension",
                "android-platform-extension",
            ),
            registered_domains=registered,
        )
        self.assertEqual("selected", flutter["outcome"])
        self.assertEqual(
            [
                "cross-platform-client-extension",
                "android-platform-extension",
                "ios-ipados-platform-extension",
            ],
            flutter["ordered_domains"],
        )
        electron = compose_domain_extensions(
            (
                "windows-platform-extension",
                "cross-platform-client-extension",
            ),
            registered_domains=registered,
        )
        self.assertEqual(
            [
                "cross-platform-client-extension",
                "windows-platform-extension",
            ],
            electron["ordered_domains"],
        )
        cohesive_three_platforms = compose_domain_extensions(
            (
                "cross-platform-client-extension",
                "android-platform-extension",
                "ios-ipados-platform-extension",
                "windows-platform-extension",
            ),
            registered_domains=registered,
        )
        self.assertEqual("selected", cohesive_three_platforms["outcome"])
        self.assertEqual(
            [
                "cross-platform-client-extension",
                "android-platform-extension",
                "ios-ipados-platform-extension",
                "windows-platform-extension",
            ],
            cohesive_three_platforms["ordered_domains"],
        )
        with self.assertRaises(RoutingIntegrityError):
            compose_domain_extensions(
                ("cross-platform-client-extension",),
                registered_domains=registered,
            )

    def test_cross_platform_separability_routes_lower_platform_count_to_analysis(
        self,
    ) -> None:
        prompt = (
            "Implement accepted Flutter changes targeting Android and iOS as "
            "multiple dependent tasks: update the shared bridge contract, then "
            "change the platform adapters; the slices have separate write scopes, "
            "validation, release, and rollback."
        )
        actual = _route(prompt, task_id=self._testMethodName)
        self.assertEqual(
            {
                "path": "analyzed",
                "profile": "analysis-agent",
                "primary_skill": "engineering-change-analysis",
                "layer3_skills": [
                    "cross-platform-client-extension",
                    "android-platform-extension",
                    "ios-ipados-platform-extension",
                ],
                "review_skill": None,
            },
            actual,
        )

    def test_windows_service_keeps_backend_owner_with_windows_modifier(self) -> None:
        from deterministic_route_oracle import (
            classify_professional_families,
            route_with_trace,
        )

        cases = {
            "windows-service-positive": {
                "prompt": (
                    "Implement an accepted Windows service lifecycle change "
                    "in C# with async disposal and CancellationToken behavior."
                ),
                "domains": [
                    (
                        "windows-platform-extension",
                        "service-lifecycle-authority",
                    )
                ],
                "route": {
                    "path": "direct",
                    "profile": "task-agent",
                    "primary_skill": "backend-change-builder",
                    "layer3_skills": [
                        "windows-platform-extension",
                        "csharp-dotnet-professional-usage",
                    ],
                    "review_skill": None,
                },
            },
            "generic-backend-domain-anti": {
                "prompt": (
                    "Implement an accepted backend service endpoint change "
                    "with no Windows behavior."
                ),
                "domains": [],
                "route": {
                    "path": "direct",
                    "profile": "task-agent",
                    "primary_skill": "backend-change-builder",
                    "layer3_skills": [],
                    "review_skill": None,
                },
            },
        }
        mismatches: list[str] = []
        executed: list[str] = []
        for label, case in cases.items():
            executed.append(label)
            prompt = case["prompt"]
            actual_families = [
                row["routing_family"]
                for row in classify_professional_families(prompt)
            ]
            if actual_families != ["backend"]:
                mismatches.append(
                    f"[{label}] mismatch=professional-family; "
                    f"expected=['backend']; actual={actual_families!r}"
                )
            actual_domains = domain_route_families(prompt)
            if actual_domains != case["domains"]:
                mismatches.append(
                    f"[{label}] mismatch=domain-family; "
                    f"expected={case['domains']!r}; "
                    f"actual={actual_domains!r}"
                )
            observed = route_with_trace(
                prompt,
                main_execution=_main_execution(
                    f"{self._testMethodName}:{label}"
                ),
            )
            owner_ids = [
                item["candidate_id"]
                for item in observed["winner_trace"]["raw_candidates"]
                if item["candidate_id"].startswith(
                    "implementation-owner:"
                )
            ]
            expected_owner_ids = [
                "implementation-owner:backend-change-builder"
            ]
            if owner_ids != expected_owner_ids:
                mismatches.append(
                    f"[{label}] mismatch=raw-owner; "
                    f"expected={expected_owner_ids!r}; "
                    f"actual={owner_ids!r}"
                )
            decision = observed["route_decision"]
            route_result = decision["route_result"]
            actual_route = {
                "path": decision["path"],
                "profile": route_result["start_profile"],
                "primary_skill": route_result["primary_skill"],
                "layer3_skills": route_result["layer3_skills"],
                "review_skill": route_result["review_skill"],
            }
            if actual_route != case["route"]:
                mismatches.append(
                    f"[{label}] mismatch=route-envelope; "
                    f"expected={case['route']!r}; "
                    f"actual={actual_route!r}"
                )
            trace = observed["winner_trace"]
            if (
                decision.get("route_once") is not True
                or trace.get("route_once") != "proven"
                or trace.get("candidate_coverage") != "full"
            ):
                mismatches.append(
                    f"[{label}] mismatch=route-proof; "
                    f"route_once={decision.get('route_once')!r}; "
                    f"trace_route_once={trace.get('route_once')!r}; "
                    f"coverage={trace.get('candidate_coverage')!r}"
                )
        if executed != list(cases):
            mismatches.append(
                "[windows-service-effect-domain-anti] "
                f"mismatch=case-execution; expected={list(cases)!r}; "
                f"actual={executed!r}"
            )
        if mismatches:
            self.fail("\n".join(mismatches))

    def test_cross_platform_router_row_defers_to_proven_concrete_targets(
        self,
    ) -> None:
        rows = []
        for line in self.routing.ROUTER.read_text(encoding="utf-8").splitlines():
            if (
                line.startswith("|")
                and not line.startswith("| ---")
                and "Task signal" not in line
            ):
                rows.append(
                    [cell.strip() for cell in line.strip("|").split("|")]
                )
        shared = [
            cells
            for cells in rows
            if len(cells) == 2 and cells[1] == "cross-platform-client-extension"
            and cells[0].startswith("shared installed client")
        ]
        self.assertEqual(1, len(shared))
        self.assertEqual("cross-platform-client-extension", shared[0][1])
        professional = self.routing.load_yaml_file(self.routing.PROFESSIONAL)
        installed = next(
            row
            for row in professional["professional_skills"]
            if row["name"] == "installed-client-change-builder"
        )
        self.assertIn("cross-platform-client-extension", installed["layer3_candidates"])
        self.assertNotIn("android-platform-extension", shared[0])
        self.assertNotIn("ios-ipados-platform-extension", shared[0])

        cases = (
            (
                "Implement an accepted Flutter application change targeting "
                "Android and iOS.",
                "installed-client-change-builder",
                [
                    "cross-platform-client-extension",
                    "android-platform-extension",
                    "ios-ipados-platform-extension",
                ],
            ),
            (
                "Implement an accepted Electron packaged application change "
                "targeting Windows.",
                "installed-client-change-builder",
                [
                    "cross-platform-client-extension",
                    "windows-platform-extension",
                ],
            ),
            (
                "Implement an accepted Electron packaged application change "
                "targeting macOS.",
                "installed-client-change-builder",
                [
                    "cross-platform-client-extension",
                    "macos-platform-extension",
                ],
            ),
            (
                "Prepare an implementation for a cross-platform packaged client "
                "whose target platforms are not yet known.",
                "engineering-change-analysis",
                ["repository-context-map"],
            ),
        )
        for prompt, expected_primary, expected_layer3 in cases:
            with self.subTest(prompt=prompt):
                actual = _route(prompt, task_id=self._testMethodName)
                self.assertEqual(expected_primary, actual["primary_skill"])
                self.assertEqual(expected_layer3, actual["layer3_skills"])










    def test_retry_concurrency_contrast_family_routes_exactly(self) -> None:
        cases = {
            "retry-only": (
                "Analyze retry/replay or duplicate delivery where the same "
                "side effect may occur twice; lease ownership, overlapping "
                "execution, queue topology, failure contract and cross-service "
                "workflow are unchanged.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "layer3_skills": ["idempotency-retry-design"],
                    "review_skill": None,
                },
            ),
            "lease-only": (
                "Analyze lease expiry where a stale worker may retain ownership "
                "and overlap another execution; duplicate delivery, replay, "
                "unknown side-effect outcome, queue topology, failure contract "
                "and cross-service workflow are unchanged.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "layer3_skills": ["concurrency-control"],
                    "review_skill": None,
                },
            ),
            "combined": (
                "Analyze a reliability change where the owner is known; "
                "duplicate delivery has an unknown side-effect outcome; lease "
                "expiry permits stale-worker ownership and overlapping "
                "execution; terminal resolution is required; queue topology, "
                "failure contract and cross-service workflow remain unchanged.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "layer3_skills": [
                        "concurrency-control",
                        "idempotency-retry-design",
                    ],
                    "review_skill": None,
                },
            ),
            "combined-without-terminal-resolution": (
                "Analyze a reliability change where the owner is known; "
                "duplicate delivery has an unknown side-effect outcome; lease "
                "expiry permits stale-worker ownership and overlapping "
                "execution; queue topology, failure contract and cross-service "
                "workflow remain unchanged.",
                {
                    "path": "analyzed",
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "layer3_skills": [
                        "concurrency-control",
                        "idempotency-retry-design",
                    ],
                    "review_skill": None,
                },
            ),
            "neither": (
                "Implement an accepted bounded backend change to an "
                "already-decided retry-count/backoff constant; retry identity, "
                "idempotency, replay, lease ownership, terminal resolution, "
                "queue topology, failure contract and cross-service workflow "
                "are unchanged.",
                {
                    "path": "direct",
                    "profile": "task-agent",
                    "primary_skill": "backend-change-builder",
                    "layer3_skills": [],
                    "review_skill": None,
                },
            ),
        }
        forbidden_combined = {
            "message-queue-design",
            "failure-contract-design",
            "transaction-consistency",
            "distributed-workflow-consistency",
            "observability",
            "degradation-circuit-breaking",
            "consumer-impact-analysis",
            "release-rollback",
        }

        for label, (prompt, expected) in cases.items():
            with self.subTest(label=label):
                actual = _route(prompt, task_id=f"{self._testMethodName}:{label}")
                self.assertEqual(expected, actual)
                if label.startswith("combined"):
                    self.assertTrue(
                        forbidden_combined.isdisjoint(actual["layer3_skills"])
                    )

        nearest_negatives = {
            "generic-retry-constant": (
                "Implement an accepted bounded backend change to a retry "
                "constant; idempotency and replay semantics are unchanged.",
                {"concurrency-control", "idempotency-retry-design"},
            ),
            "lease-semantics-unchanged": (
                "Analyze a bounded backend change where lease expiry, stale "
                "worker ownership, and overlapping execution are unchanged.",
                {"concurrency-control"},
            ),
        }
        for label, (prompt, excluded) in nearest_negatives.items():
            with self.subTest(nearest_negative=label):
                actual = _route(prompt, task_id=f"{self._testMethodName}:{label}")
                self.assertTrue(excluded.isdisjoint(actual["layer3_skills"]))

    def test_p2_4_bilingual_primary_routing_and_description_alignment(self) -> None:
        migration_docs_only = (
            ("mig-docs-en-only", "Review the migration documentation only."),
            (
                "mig-docs-en-accuracy",
                "Review the database migration documentation only for accuracy and missing steps; do not review rollback or compatibility code.",
            ),
            ("mig-docs-zh-only", "仅评审迁移文档。"),
            (
                "mig-docs-zh-steps",
                "只 review 这份数据库迁移说明文档，检查步骤描述是否准确。",
            ),
            (
                "mig-docs-mix",
                "请 review migration docs only，确认说明准确即可。",
            ),
            (
                "mig-docs-mix-exclude-rollback",
                "只 review 这份迁移说明文档，不要 review 回滚方案。",
            ),
            (
                "mig-docs-mix-exclude-compat-rollback",
                "请 review 这份迁移文档的准确性，不要 review 兼容性或回滚代码。",
            ),
        )
        for label, prompt in migration_docs_only:
            with self.subTest(case=label):
                actual = _route(prompt, task_id=f"{self._testMethodName}:{label}")
                self.assertEqual("review-agent", actual["profile"])
                self.assertEqual("change-documentation-gate", actual["primary_skill"])
                self.assertEqual("change-documentation-gate", actual["review_skill"])
                self.assertTrue(
                    {"release-rollback", "version-compatibility", "data-migration-design"}.isdisjoint(
                        actual["layer3_skills"]
                    )
                )

        real_migration_reviews = (
            (
                "mig-real-en",
                "Review the production database migration and rollback readiness before deployment.",
            ),
            (
                "mig-real-doc-risk-en",
                "Review only the migration document for compatibility and rollback risks.",
            ),
            ("mig-real-zh", "请评审生产环境数据库迁移和回滚就绪方案。"),
            (
                "mig-real-mix",
                "请 review 这个 schema migration 的 compatibility 和 rollback 风险。",
            ),
        )
        for label, prompt in real_migration_reviews:
            with self.subTest(case=label):
                actual = _route(prompt, task_id=f"{self._testMethodName}:{label}")
                self.assertEqual("review-agent", actual["profile"])
                self.assertEqual("delivery-release-gate", actual["primary_skill"])
                self.assertEqual("delivery-release-gate", actual["review_skill"])

        ordinary_artifact_reviews = (
            (
                "brief-ord-en",
                "Review the Engineering Brief for completeness and consistency before implementation.",
            ),
            ("brief-ord-acc-en", "Review this acceptance criteria and Task Plan artifact."),
            ("brief-ord-zh", "请评审这份普通的 Engineering Brief 和任务计划。"),
            ("brief-ord-zh-acc", "请 review 这份验收标准文档和 Task Plan。"),
            ("brief-ord-mix", "Review 这份普通 Engineering Brief，确认没有遗漏。"),
        )
        for label, prompt in ordinary_artifact_reviews:
            with self.subTest(case=label):
                actual = _route(prompt, task_id=f"{self._testMethodName}:{label}")
                self.assertEqual("review-agent", actual["profile"])
                self.assertEqual("engineering-artifact-review", actual["primary_skill"])
                self.assertEqual("engineering-artifact-review", actual["review_skill"])

        high_risk_brief_reviews = (
            (
                "brief-hr-en",
                "Review the high-risk Engineering Brief covering a critical path architecture boundary across multiple downstream tasks.",
            ),
            (
                "brief-hr-zh",
                "请评审这份涉及关键路径和核心架构边界的高风险 Engineering Brief。",
            ),
            (
                "brief-hr-mix",
                "请对这份 critical-path 高风险 Engineering Brief 做深度设计评审。",
            ),
        )
        for label, prompt in high_risk_brief_reviews:
            with self.subTest(case=label):
                actual = _route(prompt, task_id=f"{self._testMethodName}:{label}")
                self.assertEqual("review-agent", actual["profile"])
                self.assertEqual("high-risk-design-review", actual["primary_skill"])
                self.assertEqual("high-risk-design-review", actual["review_skill"])

        pr_reviews = (
            ("pr-zh-exact", "请 review 这个 PR，不要修改"),
            ("pr-zh-code", "请 review 这个 PR，不要修改代码。"),
            ("pr-zh-readonly", "帮我评审这个 PR 的改动，只读不要改文件。"),
            ("pr-en", "Please review this PR without editing any files."),
            ("pr-mix", "Review this PR 改动，不要修改文件。"),
            ("pr-mix-exclude-docs", "请 review 这个 PR，不要 review 文档。"),
        )
        for label, prompt in pr_reviews:
            with self.subTest(case=label):
                actual = _route(prompt, task_id=f"{self._testMethodName}:{label}")
                self.assertEqual("review-agent", actual["profile"])
                self.assertEqual("ai-code-review-refactor", actual["primary_skill"])
                self.assertEqual("ai-code-review-refactor", actual["review_skill"])
                self.assertIn("code-review", actual["layer3_skills"])

        unclear_review_targets = (
            ("unclear-zh", "请 review 一下"),
            ("unclear-en", "Please review this."),
            ("unclear-module-zh", "请 review 这个模块"),
        )
        for label, prompt in unclear_review_targets:
            with self.subTest(case=label):
                actual = _route(prompt, task_id=f"{self._testMethodName}:{label}")
                self.assertEqual("analysis-agent", actual["profile"])
                self.assertEqual("engineering-change-analysis", actual["primary_skill"])
                self.assertIsNone(actual["review_skill"])

        explain_forbid_and_zh_analysis = (
            ("explain-forbid-en", "Explain how the payment retry module works; do not review it.", None),
            ("explain-forbid-zh", "只解释一下这个 PR 的逻辑，不要做 review。", None),
            ("explain-forbid-brief-zh", "解释这份 Engineering Brief 和 Task Plan，不要评审。", None),
            ("explain-forbid-mix", "Explain this PR only, 禁止 review。", None),
            ("pr-same-object-cancel-mix", "请 review 这个 PR，但是不要做代码 review。", None),
            ("mig-doc-backref-cancel-mix", "请 review 这份迁移文档，不要 review 它。", None),
            (
                "zh-diagnosis",
                "请分析一下为什么支付回调会重复创建订单，只做原因诊断不要改代码。",
                "failure-diagnosis",
            ),
            (
                "zh-source-answer",
                "请结合源码分析当前权限校验流程是如何工作的，不要修改代码。",
                "repository-context-map",
            ),
        )
        for label, prompt, required_l3 in explain_forbid_and_zh_analysis:
            with self.subTest(case=label):
                actual = _route(prompt, task_id=f"{self._testMethodName}:{label}")
                self.assertEqual("analysis-agent", actual["profile"])
                self.assertEqual("engineering-change-analysis", actual["primary_skill"])
                self.assertIsNone(actual["review_skill"])
                if required_l3 is not None:
                    self.assertIn(required_l3, actual["layer3_skills"])

        snapshot_audits = (
            (
                "snapshot-en",
                "Run a bounded snapshot audit on src/auth/session.py at the current commit without requiring a diff.",
            ),
            (
                "snapshot-zh",
                "对当前版本 src/auth/session.py 做一次有界快照审计，不要求 diff。",
            ),
            (
                "snapshot-mix",
                "对当前提交的 src/auth/session.py 做 snapshot-audit，只看指定文件，无需 diff。",
            ),
        )
        for label, prompt in snapshot_audits:
            with self.subTest(case=label):
                actual = _route(prompt, task_id=f"{self._testMethodName}:{label}")
                self.assertEqual("review-agent", actual["profile"])
                self.assertEqual("ai-code-review-refactor", actual["primary_skill"])
                self.assertEqual("ai-code-review-refactor", actual["review_skill"])

        extension_fixes = (
            (
                "ext-en-sw",
                "Fix the browser extension background service worker lifecycle bug when waking from idle.",
            ),
            (
                "ext-en-ide",
                "Fix IDE extension activation and host API background lifecycle handling.",
            ),
            ("ext-zh-browser", "修复浏览器扩展后台生命周期异常导致消息丢失的问题。"),
            ("ext-zh-miniprogram", "修复小程序后台生命周期和宿主权限处理缺陷。"),
            (
                "ext-mix",
                "修复 Chrome browser extension 的 background lifetime 和 host permission bug。",
            ),
        )
        for label, prompt in extension_fixes:
            with self.subTest(case=label):
                actual = _route(prompt, task_id=f"{self._testMethodName}:{label}")
                self.assertEqual("task-agent", actual["profile"])
                self.assertEqual("installed-client-change-builder", actual["primary_skill"])
                self.assertIn("hosted-app-extension", actual["layer3_skills"])

        web_pwa_contrasts = (
            (
                "web-pwa-en",
                "Fix the browser PWA service worker cache update and component loading state.",
            ),
            ("web-pwa-zh", "修复普通 Web 前端页面和 PWA 的加载状态显示 bug。"),
            ("web-pwa-mix", "修复 browser PWA 页面组件加载状态，不涉及浏览器扩展。"),
        )
        for label, prompt in web_pwa_contrasts:
            with self.subTest(case=label):
                actual = _route(prompt, task_id=f"{self._testMethodName}:{label}")
                self.assertEqual("task-agent", actual["profile"])
                self.assertEqual("frontend-change-builder", actual["primary_skill"])
                self.assertNotIn("hosted-app-extension", actual["layer3_skills"])

        # Visible descriptions must reflect these boundaries within governance limits.
        from validation_utils import parse_frontmatter

        audit = _load("audit-skill-content.py", "routing_content_audit")
        kind = "professional-skill"
        budget = audit.DESCRIPTION_BUDGETS[kind]
        desc_expectations = {
            "change-documentation-gate": ("migration docs", "rollback"),
            "delivery-release-gate": ("migration", "rollback", "analysis-agent", "task-agent", "review-agent"),
            "engineering-artifact-review": ("Engineering Brief", "Task Plan", "high-risk"),
            "high-risk-design-review": ("high-risk Engineering Brief", "critical path"),
            "ai-code-review-refactor": ("PR/diff", "snapshot-audit", "no diff"),
            "installed-client-change-builder": ("extension", "mini-program", "browser/PWA"),
            "frontend-change-builder": ("browser/PWA", "extension"),
        }
        for skill_name, markers in desc_expectations.items():
            meta, _raw, _body = parse_frontmatter(
                ROOT / "src/professional-skills" / skill_name / "SKILL.md"
            )
            desc = meta["description"]
            with self.subTest(description=skill_name):
                tracked, _, _ = parse_frontmatter(ROOT / "skills" / skill_name / "SKILL.md")
                self.assertEqual(desc, tracked["description"])
                length = len(desc.strip())
                self.assertLessEqual(length, budget["hard"])
                findings = audit._description_findings(kind, desc)
                self.assertEqual(
                    length > budget["recommended"],
                    any(item.startswith("description: recommended budget exceeded") for item in findings),
                    findings,
                )
                for marker in markers:
                    self.assertIn(marker.casefold(), desc.casefold())
                if skill_name == "delivery-release-gate":
                    # Verify both excluded scopes and the condition governing them.
                    clauses = [part.strip() for part in desc.casefold().split(".")]
                    exclusions = [part[5:] for part in clauses if part.startswith("skip ")]
                    self.assertEqual(len(exclusions), 1)
                    scopes, _, condition = exclusions[0].partition(" without ")
                    self.assertCountEqual(
                        scopes.replace("docs-only", "documentation").split(" or "),
                        ["local implementation", "documentation"],
                    )
                    self.assertRegex(condition, r"\A(?:(?:a|the) )?release decision\Z")

    def test_section3_bilingual_7_scenarios_five_layer_open_selection_contrast_matrix(
        self,
    ) -> None:
        """Verify all 7 bilingual (ZH/EN) scenarios across 5 distinct layers:
        (1) text oracle, (2) unselected local rules (selector.json & reference-records),
        (3) open candidates (optional/not forced to hit), (4) real built entries,
        and (5) actual consumption (required not missed, forbidden not loaded, optional justified).
        """
        import json
        import validation_utils as vu
        from fixture_capsule_contract import resolve_fixture_capsule_contract

        found = vu.load_yaml_file(ROOT / "src/registry/foundation-skills.yaml")
        prof = vu.load_yaml_file(ROOT / "src/registry/professional-skills.yaml")
        dom = vu.load_yaml_file(ROOT / "src/registry/domain-skills.yaml")
        auth = vu.layer3_selector_authority(found, prof, dom)
        build_id = "AAECAwQFBgcICQoLDA0ODw"

        scenarios = (
            {
                "id": "1-existing-tests-run-only",
                "prompts": {
                    "en": (
                        "Run the existing unit tests for the payment service and report the results without editing code or adding new tests.",
                        "Execute the existing regression test suite only; do not write new tests or modify source files.",
                    ),
                    "zh": (
                        "只运行已有的支付服务单元测试并汇报结果，不要修改代码也不要新增测试。",
                        "仅执行现有测试套件验证当前状态，不改代码、不补写测试。",
                    ),
                },
                "role": "task-agent",
                "primary": "quality-test-gate",
                "review_skill": None,
                "oracle_required_l3": [],
                "oracle_forbidden": {"backend-change-builder", "engineering-change-analysis", "regression-testing"},
                "local_signals": [
                    "no accepted defect incident review finding or equivalent recurrence mechanism exists",
                    "exact commands and their acceptance and risk coverage are already established",
                ],
                "local_required_l3": [],
                "local_forbidden_l3": {"regression-testing", "targeted-validation-selection", "test-strategy"},
                "open_optional_l3": {"unit-testing", "targeted-validation-selection"},
                "consumption_step": {
                    "profile": "task-agent",
                    "primary_skill": "quality-test-gate",
                    "goal": "Run existing unit tests and report current results without edits.",
                    "layer3_skills": [],
                    "professional_references": [],
                    "layer3_references": [],
                    "write_scope": [],
                },
                "required_bodies": [],
                "forbidden_bodies": ["regression-testing", "test-strategy"],
            },
            {
                "id": "2-coverage-eval-only",
                "prompts": {
                    "en": (
                        "Evaluate the current test coverage and proof quality of the checkout module independently; do not edit code or add tests.",
                        "Review only the test proof and coverage gaps for the latest auth changes without writing new tests.",
                    ),
                    "zh": (
                        "只评估当前结账模块的测试覆盖率和验证证据是否充分，不修改代码也不新增测试。",
                        "仅评审这次认证改动的测试覆盖和验证充分性，不要改文件。",
                    ),
                },
                "role": "review-agent",
                "primary": "quality-test-gate",
                "review_skill": "quality-test-gate",
                "oracle_required_l3": [],
                "oracle_forbidden": {"ai-code-review-refactor", "engineering-change-analysis", "code-review"},
                "local_signals": [
                    "one test level and command are already fixed or the task only implements tests or decides release readiness",
                ],
                "local_required_l3": [],
                "local_forbidden_l3": {"test-strategy"},
                "open_optional_l3": {"unit-testing", "regression-testing", "targeted-validation-selection"},
                "consumption_step": {
                    "profile": "review-agent",
                    "primary_skill": "quality-test-gate",
                    "goal": "Independently evaluate test coverage and freshness of current proof.",
                    "layer3_skills": [],
                    "professional_references": ["references/checklist.md"],
                    "layer3_references": [],
                },
                "required_bodies": ["references/checklist.md"],
                "forbidden_bodies": ["code-review", "snapshot-audit.md"],
            },
            {
                "id": "3-diff-review-exclude-migration-guide",
                "prompts": {
                    "en": (
                        "Review the code diff in this PR for correctness; do not review the migration guide.",
                        "Review this PR diff only, excluding the migration guide and documentation changes.",
                    ),
                    "zh": (
                        "请 review 这个 PR 的代码 diff，不要 review 迁移指南。",
                        "只评审这次改动的代码 diff，排除迁移指南文档。",
                    ),
                },
                "role": "review-agent",
                "primary": "ai-code-review-refactor",
                "review_skill": "ai-code-review-refactor",
                "oracle_required_l3": ["code-review"],
                "oracle_forbidden": {"change-documentation-gate", "documentation-generation", "delivery-release-gate"},
                "local_signals": [
                    "review code for defects regressions contracts security performance maintainability readability structure quality side effect pollution weak signatures change locality cleanup debt",
                ],
                "local_required_l3": ["code-review"],
                "local_forbidden_l3": {"documentation-generation", "release-rollback"},
                "open_optional_l3": {"regression-testing", "code-clarity-maintainability"},
                "consumption_step": {
                    "profile": "review-agent",
                    "primary_skill": "ai-code-review-refactor",
                    "mode": "diff-review",
                    "goal": "Review PR code diff only, excluding migration guide.",
                    "layer3_skills": ["code-review"],
                    "professional_references": ["references/checklist.md"],
                    "layer3_references": ["references/layer3/code-review/references/finding-taxonomy.md"],
                },
                "required_bodies": ["references/checklist.md", "references/layer3/code-review/references/finding-taxonomy.md"],
                "forbidden_bodies": ["snapshot-audit.md", "documentation-generation"],
            },
            {
                "id": "4-docs-only-review",
                "prompts": {
                    "en": (
                        "Review the migration guide documentation only for accuracy and completeness; do not review rollback or code.",
                        "Review the API reference documentation only for clarity and missing steps without reviewing implementation code.",
                    ),
                    "zh": (
                        "只审这份迁移指南文档的准确性和完整性，不审代码和回滚方案。",
                        "仅评审 API 使用文档是否准确清晰，不评审实现代码。",
                    ),
                },
                "role": "review-agent",
                "primary": "change-documentation-gate",
                "review_skill": "change-documentation-gate",
                "oracle_required_l3": [],
                "oracle_forbidden": {"ai-code-review-refactor", "code-review", "delivery-release-gate", "release-rollback"},
                "local_signals": [
                    "review mode assesses documentation accuracy freshness or audience impact",
                ],
                "local_required_l3": ["documentation-generation"],
                "local_forbidden_l3": {"code-review", "release-rollback"},
                "open_optional_l3": {"consumer-impact-analysis", "api-contract-design"},
                "consumption_step": {
                    "profile": "review-agent",
                    "primary_skill": "change-documentation-gate",
                    "goal": "Review documentation accuracy and coverage only; exclude code and rollback.",
                    "layer3_skills": ["documentation-generation"],
                    "professional_references": ["references/checklist.md"],
                    "layer3_references": [],
                    "layer3_references_by_owner": {"documentation-generation": []},
                },
                "required_bodies": ["references/checklist.md"],
                "forbidden_bodies": ["release-rollback", "code-review"],
            },
            {
                "id": "5-backend-with-accompanying-tests",
                "prompts": {
                    "en": (
                        "Fix the backend service handler bug and add accompanying unit tests.",
                        "Fix the backend service invalid input bug and add accompanying regression tests for this fix.",
                    ),
                    "zh": (
                        "修复后端服务非法输入处理 bug，并附带补充对应的回归测试。",
                        "修复后端订单状态更新缺陷，同时给这次修复加上单元测试。",
                    ),
                },
                "role": "task-agent",
                "primary": "backend-change-builder",
                "review_skill": None,
                "oracle_required_l3": [],
                "oracle_forbidden": {"quality-test-gate", "engineering-change-analysis"},
                "local_signals": [
                    "no accepted defect incident review finding or equivalent recurrence mechanism exists",
                ],
                "local_required_l3": [],
                "local_forbidden_l3": {"quality-test-gate", "hosted-app-extension"},
                "open_optional_l3": {"regression-testing", "python-professional-usage", "service-business-logic"},
                "consumption_step": {
                    "profile": "task-agent",
                    "primary_skill": "backend-change-builder",
                    "goal": "Fix backend handler bug and add accompanying unit tests in the same Task.",
                    "layer3_skills": [],
                    "professional_references": ["references/checklist.md"],
                    "layer3_references": [],
                    "write_scope": ["src/service.py", "tests/test_service.py"],
                    "validation": "Run focused unit tests after final edit.",
                },
                "required_bodies": ["references/checklist.md"],
                "forbidden_bodies": ["quality-test-gate", "hosted-app-extension"],
            },
            {
                "id": "6-extension-background-recovery",
                "prompts": {
                    "en": (
                        "Fix browser extension background recovery after service worker suspension.",
                        "Fix the browser extension background service worker lifecycle bug when waking from idle.",
                    ),
                    "zh": (
                        "修复浏览器扩展后台休眠唤醒后的状态恢复与消息重连问题。",
                        "修复 Chrome 扩展后台进程被回收后无法恢复任务状态和监听的 bug。",
                    ),
                },
                "role": "task-agent",
                "primary": "installed-client-change-builder",
                "review_skill": None,
                "oracle_required_l3": ["hosted-app-extension"],
                "oracle_forbidden": {"frontend-change-builder", "engineering-change-analysis"},
                "local_signals": [
                    "browser extension",
                    "background lifetime",
                    "changed-surface",
                ],
                "local_required_l3": ["hosted-app-extension"],
                "local_forbidden_l3": {"android-platform-extension", "ios-ipados-platform-extension"},
                "open_optional_l3": {"client-lifecycle-state-restoration", "offline-sync-conflict-resolution"},
                "consumption_step": {
                    "profile": "task-agent",
                    "primary_skill": "installed-client-change-builder",
                    "goal": "Repair browser extension background recovery after idle termination.",
                    "layer3_skills": ["hosted-app-extension"],
                    "professional_references": [],
                    "layer3_references": [
                        "references/layer3/hosted-app-extension/references/browser-extension-lifecycle-and-messaging.md"
                    ],
                    "write_scope": ["src/background.ts"],
                    "validation": "Verify alarm and message recovery after worker wake.",
                },
                "required_bodies": [
                    "references/layer3/hosted-app-extension/references/browser-extension-lifecycle-and-messaging.md"
                ],
                "forbidden_bodies": ["ide-extension-host-and-workspace.md", "mini-program-lifecycle-and-bridge.md"],
            },
            {
                "id": "7-local-concurrency-tx-diagnosis",
                "prompts": {
                    "en": (
                        "Diagnose the root cause of local concurrent write race and transaction rollback failure from logs, tests, and source code without editing files.",
                        "Analyze why concurrent local database transactions deadlock and roll back unexpectedly; diagnosis only, no code edits.",
                    ),
                    "zh": (
                        "诊断本地并发写入竞态和数据库事务回滚失败的根因，只做原因分析不要改代码。",
                        "结合源码和日志排查本地并发请求下事务隔离异常的原因，暂不修改实现。",
                    ),
                },
                "role": "analysis-agent",
                "primary": "engineering-change-analysis",
                "review_skill": None,
                "oracle_required_l3": ["failure-diagnosis"],
                "oracle_forbidden": {"backend-change-builder", "distributed-workflow-consistency", "repository-context-map"},
                "local_signals": [
                    "A failure has competing explanations or an unverified cause",
                    "local concurrent write failure race lock or optimistic conflict",
                    "local transaction rollback or atomic multi-step write failure boundary",
                ],
                "local_required_l3": ["failure-diagnosis", "concurrency-control", "transaction-consistency"],
                "local_forbidden_l3": {"distributed-workflow-consistency"},
                "open_optional_l3": {"idempotency-retry-design", "observability"},
                "consumption_step": {
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "mode": "diagnosis-only",
                    "goal": "Diagnose local concurrent write race and transaction rollback failure read-only.",
                    "layer3_skills": ["failure-diagnosis", "concurrency-control", "transaction-consistency"],
                    "professional_references": ["references/diagnosis-only.md"],
                    "layer3_references": [
                        "references/layer3/failure-diagnosis/references/evidence-freshness.md",
                        "references/layer3/concurrency-control/references/evidence-patterns.md",
                        "references/layer3/transaction-consistency/references/evidence-patterns.md",
                    ],
                },
                "required_bodies": [
                    "references/diagnosis-only.md",
                    "references/layer3/failure-diagnosis/references/evidence-freshness.md",
                    "references/layer3/concurrency-control/references/evidence-patterns.md",
                    "references/layer3/transaction-consistency/references/evidence-patterns.md",
                ],
                "forbidden_bodies": ["implementation-preparation.md", "distributed-workflow-consistency"],
            },
        )

        for spec in scenarios:
            with self.subTest(scenario=spec["id"]):
                # Layer 1: Text oracle (bilingual ZH + EN)
                for lang, prompts in spec["prompts"].items():
                    for idx, prompt in enumerate(prompts):
                        with self.subTest(layer="text-oracle", lang=lang, idx=idx):
                            actual = _route(prompt, task_id=f"{spec['id']}:{lang}:{idx}")
                            self.assertEqual(spec["role"], actual["profile"], prompt)
                            self.assertEqual(spec["primary"], actual["primary_skill"], prompt)
                            self.assertEqual(spec["review_skill"], actual["review_skill"], prompt)
                            for req in spec["oracle_required_l3"]:
                                self.assertIn(req, actual["layer3_skills"], prompt)
                            selected_all = {
                                actual["primary_skill"],
                                actual["review_skill"],
                                *actual["layer3_skills"],
                            }
                            self.assertTrue(
                                spec["oracle_forbidden"].isdisjoint(selected_all),
                                f"{prompt} selected forbidden {spec['oracle_forbidden'] & selected_all}",
                            )

                # Layer 2: Unselected local rules (selector authority & owner reference-records)
                proj = vu.layer3_selector_runtime_projection(
                    auth,
                    professional_skill=spec["primary"],
                    profile=spec["role"],
                    selection_owner="main-control-agent",
                    exact_layer3=None,
                )
                local_selected = vu.layer3_selector_runtime_selection(
                    proj,
                    evidence_signals=spec["local_signals"],
                    build_identity=build_id,
                )
                for req in spec["local_required_l3"]:
                    self.assertIn(req, local_selected)
                self.assertTrue(spec["local_forbidden_l3"].isdisjoint(local_selected))

                # Layer 3: Open candidates (authorized optional items exist without forcing all to hit)
                authorized_l3 = set(proj["authorized_layer3"])
                self.assertTrue(spec["open_optional_l3"] <= authorized_l3)
                self.assertFalse(
                    spec["open_optional_l3"] <= set(local_selected),
                    f"{spec['id']}: open optional candidates should not all be forced to hit",
                )

                # Layer 4: Real built entries under skills/<primary>/ (role prompt, SKILL.md, selector, owner index)
                pkg_root = ROOT / "skills" / spec["primary"]
                self.assertTrue((pkg_root / "SKILL.md").is_file())
                self.assertTrue((pkg_root / "references" / f"{spec['role']}.md").is_file())
                self.assertTrue((pkg_root / "references/runtime/selector.json").is_file())
                own_records_path = (
                    pkg_root / "references/runtime/reference-records" / f"{spec['primary']}.json"
                )
                self.assertTrue(own_records_path.is_file())
                own_records = json.loads(own_records_path.read_text(encoding="utf-8"))["reference_records"]
                for record in own_records:
                    self.assertIn("required_by", record)
                    self.assertIn("required_output", record)
                    self.assertIn("load_when", record)
                    self.assertIn("do_not_load_when", record)

                # Layer 5: Actual consumption (resolved handoff delivers required bodies, forbids excluded)
                resolved, rendered = resolve_fixture_capsule_contract(spec["consumption_step"])
                self.assertTrue(resolved["reference_selection_complete"])
                all_delivered = [
                    *(resolved["professional_references"] or []),
                    *(resolved["layer3_references"] or []),
                ]
                for req_body in spec["required_bodies"]:
                    self.assertIn(req_body, all_delivered)
                    self.assertIn(req_body, rendered)
                    self.assertTrue((pkg_root / req_body).is_file())
                for forb_body in spec["forbidden_bodies"]:
                    self.assertNotIn(forb_body, rendered)

    def test_section3_unseen_bilingual_paraphrases_generalize_without_overfitting(
        self,
    ) -> None:
        """Unseen natural ZH/EN paraphrases across all 7 open-selection scenarios."""
        paraphrases = (
            # Scenario 1: existing tests run-only
            ("s1-en-rerun", "Re-run our existing integration tests for billing and report any failures without modifying code.", "task-agent", "quality-test-gate", (), {"engineering-change-analysis", "regression-testing"}),
            ("s1-zh-rerun", "重跑一下现有的库存服务测试，汇报失败项就行，不要动代码。", "task-agent", "quality-test-gate", (), {"engineering-change-analysis", "regression-testing"}),
            ("s1-zh-run-casual", "跑一下现有的订单单测，看看哪些挂了，别改代码。", "task-agent", "quality-test-gate", (), {"engineering-change-analysis", "regression-testing"}),
            # Scenario 2: coverage evaluation only
            ("s2-en-assess", "Assess whether our verification proof and test coverage are sufficient for the checkout module; do not edit files.", "review-agent", "quality-test-gate", (), {"ai-code-review-refactor", "engineering-change-analysis"}),
            ("s2-en-check-indep", "Check independently whether the checkout module has adequate test proof and coverage gaps without modifying code.", "review-agent", "quality-test-gate", (), {"ai-code-review-refactor", "engineering-change-analysis"}),
            ("s2-zh-bangwo-shen", "帮我审一下认证模块目前的测试充分性和覆盖缺口，不改代码。", "review-agent", "quality-test-gate", (), {"ai-code-review-refactor", "engineering-change-analysis"}),
            ("s2-zh-duli-jiancha", "独立检查一下退款流程现有的测试覆盖够不够，不要新增测试。", "review-agent", "quality-test-gate", (), {"ai-code-review-refactor", "engineering-change-analysis"}),
            # Scenario 3: review diff excluding migration guide
            ("s3-en-diff-patch", "Do an independent diff review of the patch; skip the migration guide documentation.", "review-agent", "ai-code-review-refactor", (), {"change-documentation-gate"}),
            ("s3-en-perform-ignore", "Perform a diff review of this patch and ignore the migration guide.", "review-agent", "ai-code-review-refactor", (), {"change-documentation-gate"}),
            ("s3-zh-code-diff", "只审查这个补丁的代码 diff，不包括迁移说明文档。", "review-agent", "ai-code-review-refactor", (), {"change-documentation-gate"}),
            # Scenario 4: docs-only review
            ("s4-en-audit-guide", "Audit the API guide for accuracy and missing steps without reviewing source code.", "review-agent", "change-documentation-gate", (), {"ai-code-review-refactor"}),
            ("s4-en-check-runbook", "Check only the runbook documentation for accuracy and drift, omitting implementation code.", "review-agent", "change-documentation-gate", (), {"ai-code-review-refactor"}),
            ("s4-zh-bangwo-doc", "帮我审一下这份 API 文档的准确性和完整性，不要看实现代码。", "review-agent", "change-documentation-gate", (), {"ai-code-review-refactor"}),
            ("s4-zh-bukan-code", "只审这份运维手册文档是否与当前实现一致，不看代码改动。", "review-agent", "change-documentation-gate", (), {"ai-code-review-refactor"}),
            # Scenario 5: backend with accompanying tests
            ("s5-zh-xiuyixia", "修一下服务端订单处理器的边界 bug，并写上配套的回归测试。", "task-agent", "backend-change-builder", (), {"quality-test-gate"}),
            ("s5-en-webhook", "Repair the server-side payment webhook handler bug and include regression coverage for this fix.", "task-agent", "backend-change-builder", (), {"quality-test-gate"}),
            # Scenario 6: extended background recovery
            ("s6-zh-chrome-plugin", "修复 Chrome 插件在后台 worker 重启后消息通道断开无法恢复的 bug。", "task-agent", "installed-client-change-builder", ("hosted-app-extension",), {"backend-change-builder", "engineering-change-analysis"}),
            ("s6-en-mv3-sw", "Repair the Chrome extension so it restores message listeners cleanly after the MV3 service worker wakes up.", "task-agent", "installed-client-change-builder", ("hosted-app-extension",), {"backend-change-builder", "engineering-change-analysis"}),
            # Scenario 7: local concurrency/transaction diagnosis
            ("s7-en-investigate", "Investigate the root cause of local lock contention and transaction rollback corruption without editing files.", "analysis-agent", "engineering-change-analysis", ("failure-diagnosis",), {"repository-context-map", "distributed-workflow-consistency"}),
            ("s7-zh-fenxi-why", "分析一下为什么同一服务进程内并发写入会触发乐观锁冲突和事务原子性破坏，先不要修复。", "analysis-agent", "engineering-change-analysis", ("failure-diagnosis",), {"repository-context-map", "distributed-workflow-consistency"}),
        )
        for label, prompt, exp_role, exp_prim, req_l3, forb in paraphrases:
            with self.subTest(paraphrase=label):
                actual = _route(prompt, task_id=f"unseen-{label}")
                self.assertEqual(exp_role, actual["profile"], prompt)
                self.assertEqual(exp_prim, actual["primary_skill"], prompt)
                for req in req_l3:
                    self.assertIn(req, actual["layer3_skills"], prompt)
                selected_all = {
                    actual["primary_skill"],
                    actual["review_skill"],
                    *actual["layer3_skills"],
                }
                self.assertTrue(
                    forb.isdisjoint(selected_all),
                    f"{prompt} selected forbidden {forb & selected_all}",
                )

    def test_p2_5_same_object_bilingual_four_test_intents_and_mixed_controls(
        self,
    ) -> None:
        """Same object (timeout retry) x 4 test intents x EN/ZH paraphrases + mixed-intent controls."""
        matrix = (
            # Strategy-only -> quality-test-gate / analysis-agent
            ("strategy-zh-exact", "只制定测试策略，不写测试也不跑测试", "analysis-agent", "quality-test-gate", ("test-strategy",), set()),
            ("strategy-zh-retry", "为支付超时重试模块制定测试策略，不要编写或运行测试。", "analysis-agent", "quality-test-gate", ("test-strategy",), set()),
            ("strategy-zh-reordered", "超时重试模块的测试策略只需要设计好，测试不写、也不运行。", "analysis-agent", "quality-test-gate", ("test-strategy",), set()),
            ("strategy-en-plan", "Only plan the test strategy for the timeout retry module; do not write or run tests.", "analysis-agent", "quality-test-gate", ("test-strategy",), set()),
            ("strategy-en-design", "Design a validation strategy for timeout retries only — no test code, no test runs.", "analysis-agent", "quality-test-gate", ("test-strategy",), set()),
            ("strategy-en-donot-comma", "Do not change production code, just plan the test strategy for timeout retries.", "analysis-agent", "quality-test-gate", ("test-strategy",), set()),
            ("strategy-en-without-comma", "Without modifying production code, design a test strategy for timeout retries.", "analysis-agent", "quality-test-gate", ("test-strategy",), set()),
            ("strategy-en-nochange-comma", "With no behavior change, outline the test strategy for timeout retries.", "analysis-agent", "quality-test-gate", ("test-strategy",), set()),
            ("strategy-en-write", "Write a test strategy for the timeout retry module; do not write or run tests.", "analysis-agent", "quality-test-gate", ("test-strategy",), set()),
            # Standalone write tests -> quality-test-gate / task-agent
            ("write-en-new", "Write new tests for the timeout retry module.", "task-agent", "quality-test-gate", (), {"engineering-change-analysis"}),
            ("write-en-add", "Add focused integration tests for timeout retry backoff behavior.", "task-agent", "quality-test-gate", (), {"engineering-change-analysis"}),
            ("write-zh-add", "为超时重试模块补写测试。", "task-agent", "quality-test-gate", (), {"engineering-change-analysis"}),
            ("write-zh-unit", "单独为超时重试逻辑新增单元测试用例。", "task-agent", "quality-test-gate", (), {"engineering-change-analysis"}),
            # Run existing tests only -> quality-test-gate / task-agent
            ("run-en-only", "Run the existing timeout retry tests only without modifying code.", "task-agent", "quality-test-gate", (), {"engineering-change-analysis"}),
            ("run-en-rerun", "Re-run current timeout retry test suites and report failures only.", "task-agent", "quality-test-gate", (), {"engineering-change-analysis"}),
            ("run-zh-only", "只运行现有超时重试测试，不要改代码。", "task-agent", "quality-test-gate", (), {"engineering-change-analysis"}),
            ("run-zh-rerun", "重跑一下现有的超时重试单测，汇报结果就行。", "task-agent", "quality-test-gate", (), {"engineering-change-analysis"}),
            # Coverage / freshness assessment -> quality-test-gate / review-agent
            ("assess-zh-exact", "只评估现有测试是否覆盖超时重试风险", "review-agent", "quality-test-gate", (), {"ai-code-review-refactor", "engineering-change-analysis"}),
            ("assess-en-exact", "Review the freshness and coverage of the current test evidence only.", "review-agent", "quality-test-gate", (), {"ai-code-review-refactor", "engineering-change-analysis"}),
            ("assess-en-retry", "Assess whether the existing tests cover the timeout retry risk; do not edit files.", "review-agent", "quality-test-gate", (), {"ai-code-review-refactor", "engineering-change-analysis"}),
            ("assess-en-noun-fix", "Assess whether the existing tests cover the timeout retry fix; do not edit files.", "review-agent", "quality-test-gate", (), {"ai-code-review-refactor", "engineering-change-analysis"}),
            ("assess-zh-noun-fix", "评估现有测试是否覆盖本次修复的超时重试风险", "review-agent", "quality-test-gate", (), {"ai-code-review-refactor", "engineering-change-analysis"}),
            ("assess-zh-noun-impl", "评估现有测试是否覆盖这个实现的边界", "review-agent", "quality-test-gate", (), {"ai-code-review-refactor", "engineering-change-analysis"}),
            ("assess-en-check-comma", "Check if current tests cover timeout retries, without writing tests.", "review-agent", "quality-test-gate", (), {"ai-code-review-refactor", "engineering-change-analysis"}),
            ("assess-en-check-semi", "Check if current tests cover timeout retries; do not edit files.", "review-agent", "quality-test-gate", (), {"ai-code-review-refactor", "engineering-change-analysis"}),
            ("assess-zh-current-commit", "只评估当前提交的测试覆盖是否充分", "review-agent", "quality-test-gate", (), {"ai-code-review-refactor", "engineering-change-analysis"}),
            ("assess-en-check-excl", "Check if current tests cover timeout retries only, without writing tests and excluding docs.", "review-agent", "quality-test-gate", (), {"change-documentation-gate", "engineering-change-analysis"}),
            ("assess-zh-fresh", "评估当前测试证据的新鲜度和覆盖情况，只做评审，排除文档。", "review-agent", "quality-test-gate", (), {"change-documentation-gate", "engineering-change-analysis"}),
            ("assess-zh-look", "只看现有测试证据是否新鲜、覆盖是否足够。", "review-agent", "quality-test-gate", (), {"ai-code-review-refactor", "engineering-change-analysis"}),
            # Code diff / snapshot reviews mentioning tests keep ai-code-review-refactor
            ("diff-zh-code-change-and-test", "请独立审查本次代码改动并确认单测是否覆盖超时分支", "review-agent", "ai-code-review-refactor", ("code-review",), {"quality-test-gate"}),
            ("snap-en-code-and-test", "Review the current code snapshot and check if tests cover edge cases.", "review-agent", "ai-code-review-refactor", ("code-review",), {"quality-test-gate"}),
            # Production fix/update with accompanying regression stays with original Task owner
            ("prod-en-fix-reg", "Fix the server-side timeout retry bug and add a regression test for this fix.", "task-agent", "backend-change-builder", (), {"quality-test-gate"}),
            ("prod-zh-fix-reg", "修复服务端超时重试缺陷并补回归测试。", "task-agent", "backend-change-builder", (), {"quality-test-gate"}),
            ("prod-zh-update-reg", "更新后端重试逻辑并补充回归测试。", "task-agent", "backend-change-builder", (), {"quality-test-gate"}),
            # Compound Chinese prefixes (重新/应该/为此/因此) must NOT be stripped as nominal mentions
            ("prod-zh-reimpl-be", "重新实现后端超时重试逻辑。", "task-agent", "backend-change-builder", (), {"quality-test-gate", "engineering-change-analysis"}),
            ("prod-zh-remod-fe", "重新修改前端页面组件的错误提示。", "task-agent", "frontend-change-builder", (), {"quality-test-gate", "engineering-change-analysis"}),
            ("prod-zh-reimpl-ext", "重新实现浏览器扩展的后台生命周期和状态恢复逻辑。", "task-agent", "installed-client-change-builder", ("hosted-app-extension",), {"quality-test-gate", "engineering-change-analysis"}),
            ("prod-zh-reimpl-be-reg", "重新实现后端超时重试逻辑并补充回归测试。", "task-agent", "backend-change-builder", (), {"quality-test-gate"}),
            ("prod-zh-should-fix-reg", "后端重试逻辑应该修复并补充回归测试。", "task-agent", "backend-change-builder", (), {"quality-test-gate"}),
            ("prod-zh-weici-impl-reg", "为此实现服务端重试逻辑并补写单元测试。", "task-agent", "backend-change-builder", (), {"quality-test-gate"}),
            ("prod-zh-strategy-and-reimpl", "制定超时重试测试策略并重新实现后端重试逻辑。", "task-agent", "backend-change-builder", (), {"quality-test-gate"}),
        )
        for label, prompt, exp_prof, exp_prim, req_l3, forb in matrix:
            with self.subTest(case=label):
                actual = _route(prompt, task_id=f"p2-5-{label}")
                self.assertEqual(exp_prof, actual["profile"], prompt)
                self.assertEqual(exp_prim, actual["primary_skill"], prompt)
                for l3 in req_l3:
                    self.assertIn(l3, actual["layer3_skills"], prompt)
                selected_all = {
                    actual["primary_skill"],
                    actual["review_skill"],
                    *actual["layer3_skills"],
                }
                self.assertTrue(
                    forb.isdisjoint(selected_all),
                    f"{prompt} selected forbidden {forb & selected_all}",
                )

        # Verify snapshot vs diff review_request_intent targets explicitly.
        import validation_utils as VALIDATION

        snap_ri = VALIDATION.review_request_intent("Review the current code snapshot and check if tests cover edge cases.")
        self.assertEqual("snapshot", snap_ri["target"])
        self.assertFalse(snap_ri["diff_requested"])
        diff_ri = VALIDATION.review_request_intent("请独立审查本次代码改动并确认单测是否覆盖超时分支")
        self.assertEqual("diff", diff_ri["target"])
        self.assertTrue(diff_ri["diff_requested"])
        commit_qual_ri = VALIDATION.review_request_intent("只评估当前提交的测试覆盖是否充分")
        self.assertEqual("quality", commit_qual_ri["target"])
        self.assertTrue(commit_qual_ri["requested"])

        # Mixed-intent counterexamples that DO trigger soft assessment verbs MUST be cancelled by mixed-intent guard.
        for label, prompt, lang in (
            ("mixed-en-assess-without-then-fix", "Assess whether current tests cover timeout retries without changing mocks and then fix the server-side retry bug.", "en"),
            ("mixed-en-assess-and-update", "Assess whether current tests cover timeout retries and update the retry handler.", "en"),
            ("mixed-en-assess-and-run", "Assess whether existing tests cover timeout retries and run the test suite.", "en"),
            ("mixed-en-assess-modal-update", "Assess whether existing tests cover timeout retries, then our service must update the timeout logic.", "en"),
            ("mixed-en-assess-plural-update", "Assess whether existing tests cover timeout retries, then our services update retry logic.", "en"),
            ("mixed-zh-assess-then-add-test", "评估现有测试是否覆盖超时重试风险，然后添加缺失的测试用例。", "zh"),
            ("mixed-zh-assess-then-fix", "先评估现有测试是否覆盖超时重试风险，再修复服务端重试缺陷。", "zh"),
            ("mixed-zh-assess-then-reimpl", "评估现有测试是否覆盖超时重试风险，然后重新实现服务端重试逻辑。", "zh"),
            ("mixed-zh-assess-should-fix", "评估现有测试是否覆盖超时重试风险，如果不够就应该修复服务端重试逻辑。", "zh"),
            ("mixed-zh-assess-yinci-mod", "评估现有测试是否覆盖超时重试风险，因此修改服务端重试逻辑。", "zh"),
        ):
            with self.subTest(mixed=label):
                norm_p = " ".join(prompt.casefold().split())
                verb_re = VALIDATION._REVIEW_VERB_EN_RE if lang == "en" else VALIDATION._REVIEW_VERB_ZH_RE
                self.assertTrue(bool(verb_re.search(norm_p)), f"control must exercise review verb: {prompt}")
                ri_m = VALIDATION.review_request_intent(prompt)
                self.assertFalse(ri_m["requested"], prompt)
                actual = _route(prompt, task_id=f"p2-5-{label}")
                self.assertNotEqual("review-agent", actual["profile"], prompt)

        # Cross-clause `only` / `no changes` / non-review actions must NOT hijack `check if ... tests cover` to review-agent.
        for label, prompt, exp_prof, exp_prim in (
            ("cross-clause-diagnose-only", "Check if existing tests cover timeout retries. We only want to diagnose why retries fail in production.", "analysis-agent", "engineering-change-analysis"),
            ("cross-clause-migrate-no-api-changes", "Check if tests cover timeout retries; migrate the retry table with no changes to the public API.", "analysis-agent", "engineering-change-analysis"),
            ("cross-clause-strategy-only-noedit", "Check if existing tests cover timeout retries; design a test strategy only without editing code.", "analysis-agent", "quality-test-gate"),
            ("cross-clause-delete-only", "Check if tests cover timeout retries; delete only the deprecated retry helper.", "analysis-agent", "engineering-change-analysis"),
            ("cross-clause-deploy-only", "Check if tests cover timeout retries; deploy only the retry worker.", "analysis-agent", "engineering-change-analysis"),
            ("cross-clause-explain-only-when", "Check if current tests cover timeout retries; explain why retries fail only when latency spikes.", "analysis-agent", "engineering-change-analysis"),
        ):
            with self.subTest(cross_clause=label):
                ri_c = VALIDATION.review_request_intent(prompt)
                self.assertFalse(ri_c["requested"], prompt)
                actual = _route(prompt, task_id=f"p2-5-{label}")
                self.assertEqual(exp_prof, actual["profile"], prompt)
                self.assertEqual(exp_prim, actual["primary_skill"], prompt)

        # Comma-delimited negation, modal/plural predicate, & bare 用例 non-regression controls.
        for label, prompt in (
            ("no-mocks-comma-then-fix", "Design a test strategy with no mocks, and then fix the server-side timeout retry bug."),
            ("en-strategy-modal-should-fix", "Plan the test strategy for retries and this worker should fix the timeout bug."),
            ("en-strategy-plural-patch", "Plan the test strategy for retries and our workers patch timeout handling."),
            ("zh-readme-usage-example", "给README添加使用用例。"),
            ("zh-doc-usage-example", "为文档补充使用用例。"),
        ):
            with self.subTest(non_test_gate=label):
                actual = _route(prompt, task_id=f"p2-5-{label}")
                self.assertNotEqual("quality-test-gate", actual["primary_skill"], prompt)

    def test_pr_scope_preserves_the_requested_review_object(self) -> None:
        from validation_utils import review_request_intent

        cases = (
            ("quality", "Independently review the test coverage for the checkout module."),
            ("quality", "Independently review the test coverage for this PR."),
            ("quality", "Review the freshness of test evidence for this pull request. Do not rerun tests."),
            ("quality", "Review test evidence freshness on PR #32."),
            ("quality", "Review this MR's test coverage."),
            ("quality", "Review the test coverage of this PR."),
            ("quality", "Review this PR for test coverage only."),
            ("quality", "Review this PR for test coverage only and do not rerun tests."),
            ("quality", "Review this PR for test coverage only and do not inspect the diff."),
            ("quality", "Review this PR for test coverage, evidence freshness, and proof quality only."),
            ("quality", "Review this PR for test coverage only. Report any gaps."),
            ("quality", "Review this PR for test coverage only (read-only)."),
            ("quality", "Review PR #32 for test evidence freshness only. Do not rerun tests."),
            ("quality", "Review this pull request only for the freshness of test evidence."),
            ("quality", "Review this PR for test coverage and evidence freshness only without rerunning tests."),
            ("quality", "请审查这个 PR，只看测试覆盖率，不要重跑测试。"),
            ("quality", "请审查这个 PR，只看测试覆盖率，测试证据新鲜度，不要重跑测试。"),
            ("quality", "请审查这个 PR，只看测试覆盖率并且不要重跑测试。"),
            ("quality", "请审查这个 PR，只看测试覆盖率并不要检查 diff。"),
            ("quality", "仅评审本次 PR 的证据时效，不重跑测试。"),
            ("quality", "For this PR, independently assess test coverage."),
            ("quality", "In this PR, review the freshness of test evidence."),
            ("quality", "Review whether the tests cover the changes in this PR."),
            ("quality", "Review the test coverage for this PR, but do not inspect the diff."),
            ("quality", "Review the test coverage for this PR without inspecting its diff."),
            ("quality", "Review test coverage for this PR. Do not check this PR's diff."),
            ("quality", "独立评审这个 PR 的测试覆盖率。"),
            ("quality", "独立评审这个PR的测试覆盖率。"),
            ("quality", "请独立审查本次 PR 的测试证据新鲜度，不要重跑测试。"),
            ("quality", "请独立评审此 PR 中测试证据的新鲜度，不要重跑。"),
            ("quality", "请独立评审此 PR 中测试覆盖率。"),
            ("quality", "请独立评审此PR中测试覆盖率。"),
            ("quality", "请独立评审此PR中的测试证据新鲜度。"),
            ("quality", "请独立评审此 PR 中的测试覆盖率。"),
            ("quality", "针对这个 PR，独立评审测试覆盖率。"),
            ("quality", "独立评审这个 PR 的测试覆盖率，不要检查当前 diff。"),
            ("diff", "Review this PR and check whether tests cover the edge cases."),
            ("diff", "Review the test coverage and this PR."),
            ("diff", "Review the code in this PR and assess test coverage."),
            ("diff", "Review the changes in this PR and verify test coverage."),
            ("diff", "For this PR, review the code and test coverage."),
            ("diff", "Review test coverage for this PR, then review its code."),
            ("diff", "Review test coverage then review the changes in this PR."),
            ("diff", "Review this PR diff for test coverage."),
            ("diff", "Review this PR for test coverage and correctness."),
            ("diff", "Review this PR for test coverage, correctness and security."),
            ("diff", "Review this PR for test coverage, evidence freshness, and correctness only."),
            ("diff", "请审查这个 PR，只看测试覆盖率，正确性和安全性。"),
            ("diff", "请审查这个 PR，只看测试覆盖率并检查 diff。"),
            ("diff", "Review this PR diff for test coverage only. Do not rerun tests."),
            ("diff", "请审查这个 PR 的代码差异，只看测试覆盖率，不要重跑测试。"),
            ("diff", "Review the test coverage for this PR and review diff."),
            ("diff", "独立评审这个 PR 的测试覆盖率，并检查 diff。"),
            ("diff", "Review the test coverage for this PR and review the current diff."),
            ("diff", "Review test coverage for this PR and inspect its diff."),
            ("diff", "Review test coverage and perform a review of this PR."),
            ("diff", "请审查这个 PR 的 diff 并评估测试覆盖率。"),
            ("diff", "请审查这个PR的diff并评估测试覆盖率。"),
            ("diff", "请独立评审此 PR 中的 diff 并检查测试覆盖率。"),
            ("diff", "请独立评审此PR中测试覆盖率，并检查diff。"),
            ("none", "Run only the tests for this PR."),
            ("none", "请只运行这个 PR 的测试。"),
        )
        for index, (target, prompt) in enumerate(cases):
            with self.subTest(prompt=prompt):
                intent = review_request_intent(prompt)
                self.assertEqual(target, intent["target"])
                self.assertEqual(target == "diff", intent["diff_requested"])
                self.assertEqual(target != "none", intent["requested"])
                actual = _route(prompt, task_id=f"pr-scope-{index}")
                expected = "ai-code-review-refactor" if target == "diff" else "quality-test-gate"
                self.assertEqual(expected, actual["primary_skill"])
                self.assertEqual("task-agent" if target == "none" else "review-agent", actual["profile"])
                if target != "none":
                    self.assertEqual(expected, actual["review_skill"])
                self.assertEqual(target == "diff", "code-review" in actual["layer3_skills"])

    def test_wave2a_bilingual_same_object_paraphrases_conditionals_negation_and_impl_review(
        self,
    ) -> None:
        """Wave 2A: unified review intent, bilingual test-strategy paraphrases, sequential/conditional
        check-then-fix, read-only coverage/freshness no-hijack, cross-clause negation, and impl+review."""
        import deterministic_route_oracle as ORACLE
        import validation_utils as VALIDATION

        # Oracle delegates directly to Wave 1 unified validation_utils.review_request_intent.
        self.assertIs(ORACLE._review_request_intent, VALIDATION.review_request_intent)
        self.assertFalse(
            ORACLE._has_positive_non_test_implementation_action("resume the pr diff review.")
        )

        # 1. Test strategy paraphrases (ZH/EN/mixed) + nominal 4+ word EN / ZH bug-fix + 3-way negation.
        strategy_cases = (
            ("zh-geiwo-refund", "给我一份退款测试策略，不写代码"),
            ("zh-shuchu-refund", "输出一份退款测试策略，不写测试也不跑测试"),
            ("zh-tigong-refund", "提供退款模块的测试策略方案，先不要写代码"),
            ("zh-chuyifen-retry", "出一份超时重试的验证策略，不动代码"),
            ("zh-xieyifen-refund", "写一份退款测试策略，不写测试代码"),
            ("zh-zuoyifen-refund", "帮我做一份退款测试策略，不改代码不跑测试"),
            ("zh-bangwo-chuyifen", "帮我出一份退款流程的测试策略，不要改代码也不要跑测试。"),
            ("zh-zhiyao-doc", "只要退款的测试策略文档，不写代码。"),
            ("zh-neg-first", "不要写代码，给我一份退款测试策略。"),
            ("zh-norun-first", "不写测试、不跑测试，只要一份退款测试策略。"),
            ("en-give-me", "Give me a test strategy for refunds without writing code."),
            ("en-give-refund", "Give me a refund test strategy without writing code."),
            ("en-provide", "Provide a testing strategy for timeout retries; do not write or run tests."),
            ("en-prepare", "Prepare a test strategy for refunds; do not write or run tests."),
            ("en-write-refund", "Write a refund test strategy without writing test code."),
            ("en-3way-neg-or", "Plan a test strategy for the backend service; do not edit code, write tests, or run tests."),
            ("en-give-3way-neg-or", "Give me a refund test strategy; do not edit code, write tests, or run tests."),
            ("en-without-gerund-3way-neg", "Give me a refund test strategy; without editing code, writing tests, or running tests."),
            ("en-nominal-4mod", "Plan a test strategy for the server-side timeout retry bug fix; do not fix code or write tests."),
            ("zh-nominal-bugfix", "为服务端超时重试 bug 修复制定测试策略，不要改代码也不要写测试。"),
            ("mixed-strategy", "给退款模块做一个 test strategy，不要写代码也不要跑测试。"),
        )
        for label, prompt in strategy_cases:
            with self.subTest(strategy=label):
                actual = _route(prompt, task_id=f"w2a-strat-{label}")
                self.assertEqual("analysis-agent", actual["profile"], prompt)
                self.assertEqual("quality-test-gate", actual["primary_skill"], prompt)
                self.assertIsNone(actual["review_skill"], prompt)
                self.assertIn("test-strategy", actual["layer3_skills"], prompt)

        # Explain-only strategy & test questions MUST NOT route to quality-test-gate (Analysis OR Task).
        explain_only_cases = (
            ("zh-explain-design-idea", "只解释一下现有退款测试策略的设计思路，不做评审也不修改。"),
            ("zh-explain-how-made", "只解释一下这份退款测试策略是怎么制定的，不做评审也不修改。"),
            ("zh-zhiyao-explain", "只要解释一下退款测试策略，不改代码也不评审。"),
            ("zh-geiwo-explain", "给我解释一下退款测试策略，不改代码也不评审。"),
            ("zh-geiwo-yifen-explain", "给我一份现有测试策略的说明，不要改代码。"),
            ("zh-tigong-analysis-explain", "提供一下现有测试策略的分析说明，不要改代码。"),
            ("en-share-how-works", "Share how our refund test strategy works without editing or reviewing."),
            ("en-give-explanation", "Give me an explanation of how our refund test strategy works without editing or reviewing."),
            ("en-provide-overview", "Provide an overview of our refund test strategy without editing or reviewing."),
            ("en-explain-strategy-design", "Explain our current test strategy design without editing or reviewing."),
            ("en-explain-strategy-why", "Explain why our test strategy design failed in CI without editing or reviewing."),
            ("en-explain-how-works", "Explain how the refund test strategy works without editing or reviewing anything."),
            ("zh-explain-test-no-hijack", "只解释一下这个测试为什么存在，不要改代码也不要跑测试。"),
            ("zh-explain-val-no-hijack", "只说明一下现有验证逻辑，不要跑测试也不改代码。"),
            ("zh-look-test-no-hijack", "只看这个测试代码是如何 mock 超时的，不要运行也不要改代码。"),
        )
        for label, prompt in explain_only_cases:
            with self.subTest(explain_only=label):
                actual = _route(prompt, task_id=f"w2a-explain-{label}")
                self.assertEqual("analysis-agent", actual["profile"], prompt)
                self.assertEqual("engineering-change-analysis", actual["primary_skill"], prompt)
                self.assertIsNone(actual["review_skill"], prompt)

        # Strategy + positive write/run tests (including after negated constraint / if-clause) -> quality-test-gate Task.
        for label, prompt in (
            ("en-strat-and-write", "Plan a test strategy for the backend service and write unit tests."),
            ("zh-strat-and-write", "给我一份退款测试策略并补写退款单元测试。"),
            ("p0-1-without-add-or-run", "Give me a refund test strategy; without editing production code, add unit tests, or run regression tests."),
            ("p0-1-if-no-tests-write-or-run", "Give me a refund test strategy; if no tests exist, write unit tests, or run regression tests."),
            ("p0-1-if-do-not-write-or-run", "Give me a refund test strategy; if you do not edit production code, write unit tests, or run regression tests."),
            ("p0-1-do-not-and-write-or-run", "Give me a refund test strategy; do not edit production code, and write unit tests, or run regression tests."),
            ("p0-1-do-not-or-else-write", "Give me a refund test strategy; do not edit code, or else write unit tests."),
        ):
            with self.subTest(strat_write=label):
                actual = _route(prompt, task_id=f"w2a-sw-{label}")
                self.assertEqual("task-agent", actual["profile"], prompt)
                self.assertEqual("quality-test-gate", actual["primary_skill"], prompt)

        # 2. Sequential & conditional check-then-fix keeps backend-change-builder Task (EN/ZH/mixed).
        check_then_fix_cases = (
            ("en-and-then-fix", "Check whether existing tests cover timeout retries and then fix the server-side retry bug."),
            ("en-comma-then-fix", "Check if existing tests cover timeout retries, then fix the server-side retry bug."),
            ("en-first-next-fix", "First check whether existing tests cover timeout retries; next fix the server-side retry bug."),
            ("en-then-patch", "Check whether existing tests cover timeout retries, then patch the backend retry handler."),
            ("en-and-also-fix", "Check whether existing tests cover timeout retries and also fix the server-side retry bug."),
            ("en-cond-otherwise", "If existing tests already cover timeout retries, do not add tests; otherwise fix the server-side retry bug."),
            ("en-cond-if-not", "Check whether existing tests cover timeout retries; if not, fix the server-side retry bug."),
            ("en-cond-instead", "If existing tests do not cover timeout retries, fix the server-side retry bug instead of only writing tests."),
            ("en-strat-then-fix", "Give me a refund test strategy and then fix the server-side refund bug."),
            ("en-fix-and-strat", "Fix the backend service bug and design a test strategy."),
            ("zh-check-then-fix", "检查现有测试是否覆盖超时重试，然后修复服务端重试 bug。"),
            ("zh-zaixiu", "先确认已有单测是否覆盖超时重试，再修服务端重试缺陷。"),
            ("zh-ranhouxiu", "检查现有测试有没有覆盖超时重试，然后修服务端重试 bug。"),
            ("zh-zaigai", "先确认已有测试是否覆盖超时重试，再改服务端重试逻辑。"),
            ("zh-cond-jiuxiu", "检查现有测试是否覆盖超时重试，如果不够就修服务端重试 bug。"),
            ("zh-neg-api-then-fix", "不要修改公共 API，直接修复服务端超时重试 bug。"),
            ("mixed-check-then-fix", "Check whether existing tests cover timeout retries，然后修一下服务端重试 bug。"),
        )
        for label, prompt in check_then_fix_cases:
            with self.subTest(check_then_fix=label):
                actual = _route(prompt, task_id=f"w2a-ctf-{label}")
                self.assertEqual("task-agent", actual["profile"], prompt)
                self.assertEqual("backend-change-builder", actual["primary_skill"], prompt)
                self.assertIsNone(actual["review_skill"], prompt)

        # 3. Judging only coverage/freshness -> Review (quality-test-gate) honoring no-run, never Task.
        coverage_review_cases = (
            ("zh-judge-no-run", "只判断当前退款测试的覆盖率和验证新鲜度是否足够，不要跑测试也不要改代码。"),
            ("zh-judge-fresh-only", "只判断当前验证证据新鲜度，不运行测试也不改代码。"),
            ("zh-eval-run-proves", "只评估这次测试运行结果是否足以证明超时重试修复，不要重跑测试。"),
            ("zh-hecha-norun", "核查现有测试是否覆盖超时重试；不跑测试，不改代码。"),
            ("zh-precondition-hecha", "在不跑测试、不改代码的前提下，核查现有测试是否覆盖了超时重试。"),
            ("zh-neg-code-pos-judge", "不要评审实现代码，只判断现有单测是否覆盖超时重试，不运行测试。"),
            ("en-judge-no-run", "Judge whether the current refund tests have adequate coverage and freshness; do not run tests or edit files."),
            ("en-judge-fresh-only", "Judge only whether the current test proof is fresh enough without running tests."),
            ("en-review-run-proves", "Review only whether the new test run proves the timeout retry fix; do not rerun tests."),
            ("en-norun-judge-proves", "Do not run the tests; only judge whether the current test evidence proves the timeout retry fix."),
            ("en-neg-diff-pos-cov", "Do not review this PR diff; evaluate whether current tests cover timeout retries."),
        )
        for label, prompt in coverage_review_cases:
            with self.subTest(coverage_review=label):
                actual = _route(prompt, task_id=f"w2a-cov-{label}")
                self.assertEqual("review-agent", actual["profile"], prompt)
                self.assertEqual("quality-test-gate", actual["primary_skill"], prompt)
                self.assertEqual("quality-test-gate", actual["review_skill"], prompt)

        # 4. Code diff / snapshot review including tests & cross-clause negation stay ai-code-review-refactor.
        code_review_cases = (
            ("en-neg-eval-pos-diff", "Do not evaluate test coverage; review the PR code diff for correctness."),
            ("en-neg-assess-pos-diff", "Do not assess test coverage; please review this PR diff."),
            ("zh-neg-eval-pos-diff", "不要评估测试覆盖率，请评审这次代码 diff。"),
            ("zh-neg-only-cov-pos-diff", "不要只做测试覆盖评估，请评审这份包含单测的后端代码 diff。"),
            ("zh-diff-with-tests-mod", "审查这份包含服务端修复和新增测试的 diff。"),
            ("en-diff-includes-tests", "Review this code diff including the new unit tests for timeout retries."),
            ("en-pr-diff-parens", "Review this PR diff (server retry fix + new unit tests); do not edit code."),
            ("en-diff-fix-and-tests", "Review the current diff for a bug fix and check whether tests cover the retry edge case."),
            ("en-diff-that-fixes", "Review the PR code diff that fixes timeout retries."),
            ("zh-pr-with-tests", "请独立 review 这个包含实现代码和单测改动的 PR。"),
            ("zh-snap-with-tests", "对当前代码快照做一次有界审查，同时确认单元测试是否覆盖异常分支，不要修改。"),
            ("zh-snap-check-need-fix", "对现有后端代码快照做一次独立评审，看是否需要修复超时重试问题。"),
            ("en-pr-contains-fix-tests", "Review this PR diff containing the server fix and new tests."),
            # Round 3 (#38 R2-P0-1 & R2-P0-2): non-impl EN verbs, infinitives, and ZH past-tense/descriptive PR reviews.
            ("r3-en-review-analyze", "Review this PR diff and analyze concurrency risks."),
            ("r3-en-prepare-review", "Prepare an independent review of this PR diff."),
            ("r3-en-review-select", "Review this PR diff and select the highest-risk defects."),
            ("r3-en-resume-and-review", "Resume and review the PR diff."),
            ("r3-zh-pr-fixed-bug", "对这个 PR 做独立评审，它修复了服务端超时重试 bug。"),
            ("r3-zh-pr-modified-retry", "请审核这个 PR，主要修改了支付回调重试逻辑，不要改代码。"),
            ("r3-zh-change-updated-tests", "评审这次代码改动，该改动修改了重试逻辑并更新了单测。"),
            ("r3-zh-snapshot-refactored", "审查当前代码快照，其中重构了订单状态机并优化了超时逻辑。"),
        )
        for label, prompt in code_review_cases:
            with self.subTest(code_review=label):
                actual = _route(prompt, task_id=f"w2a-rev-{label}")
                self.assertEqual("review-agent", actual["profile"], prompt)
                self.assertEqual("ai-code-review-refactor", actual["primary_skill"], prompt)
                self.assertEqual("ai-code-review-refactor", actual["review_skill"], prompt)

        # Round 3 (#38 R2-P0-1 & R2-P0-2): non-diff pure reviews with non-impl verbs, infinitives, or reported ZH edits.
        non_diff_review_cases = (
            (
                "r3-en-arch-analyze",
                "Review the architecture artifact and analyze module boundary tradeoffs.",
                "architecture-impact-reviewer",
            ),
            (
                "r3-en-brief-infinitive",
                "Review this Engineering Brief to implement the new checkout flow.",
                "engineering-artifact-review",
            ),
            (
                "r3-zh-doc-describes-edit",
                "对这份迁移文档做准确性和一致性评审，文档里描述了如何修改和更新数据库表结构。",
                "change-documentation-gate",
            ),
        )
        for label, prompt, exp_skill in non_diff_review_cases:
            with self.subTest(non_diff_review=label):
                actual = _route(prompt, task_id=f"w2a-ndrev-{label}")
                self.assertEqual("review-agent", actual["profile"], prompt)
                self.assertEqual(exp_skill, actual["primary_skill"], prompt)
                self.assertEqual(exp_skill, actual["review_skill"], prompt)

        # 5. Multi-deliverable impl + final/retracted review selects implementation owner Task cleanly
        # via general ownership rules (both final version and final diff; ZERO retry special-casing).
        impl_plus_review_cases = (
            (
                "e2e-comma-reg-review-version",
                "Fix the server-side timeout retry bug, add a regression test, and perform an independent review of the final version.",
                "backend-change-builder",
            ),
            (
                "e2e-comma-reg-review-diff",
                "Fix the server-side timeout retry bug, add a regression test, and perform an independent review of the final diff.",
                "backend-change-builder",
            ),
            (
                "en-backend-refund-final-diff",
                "Fix refund calculation in the backend service (src/refund.py), add new independent tests in tests/test_refund.py, and perform an independent review of the final diff.",
                "backend-change-builder",
            ),
            (
                "zh-fix-and-final-review",
                "修复服务端超时重试 bug，最后再做一次独立评审。",
                "backend-change-builder",
            ),
            (
                "zh-fix-and-final-diff-review",
                "修复服务端超时重试 bug，最后对最终 diff 做一次独立评审。",
                "backend-change-builder",
            ),
            (
                "zh-fix-test-and-review",
                "修复服务端超时重试 bug，并补写独立单测，最后做一次独立评审。",
                "backend-change-builder",
            ),
            (
                "en-fix-withdraw-review",
                "Fix the server-side timeout retry bug; withdraw the independent review requirement.",
                "backend-change-builder",
            ),
            (
                "en-backend-drop-review",
                "Fix timeout retry handling in the backend service (src/retry.py); drop the review requirement.",
                "backend-change-builder",
            ),
            (
                "zh-fix-withdraw-review",
                "修复服务端超时重试 bug，撤回独立评审要求。",
                "backend-change-builder",
            ),
            (
                "zh-fix-cancel-review",
                "修复服务端超时重试 bug，取消独立评审要求。",
                "backend-change-builder",
            ),
            (
                "zh-fix-forbid-review",
                "不要做独立评审，只修复服务端超时重试 bug。",
                "backend-change-builder",
            ),
            (
                "en-fe-and-final-review",
                "Fix the frontend component button spacing in an AI chat page, and perform an independent review of the final version.",
                "frontend-change-builder",
            ),
            (
                "en-fe-and-final-diff-review",
                "Fix the frontend component button spacing in an AI chat page, and perform an independent review of the final diff.",
                "frontend-change-builder",
            ),
            (
                "zh-fe-and-final-diff-review",
                "修复前端页面组件的按钮间距异常，最后对最终 diff 做一次独立评审。",
                "frontend-change-builder",
            ),
            (
                "zh-ext-and-final-review",
                "修复浏览器扩展后台生命周期异常，最后做一次独立评审。",
                "installed-client-change-builder",
            ),
        )
        for label, prompt, exp_prim in impl_plus_review_cases:
            with self.subTest(impl_plus_review=label):
                actual = _route(prompt, task_id=f"w2a-ir-{label}")
                self.assertEqual("task-agent", actual["profile"], prompt)
                self.assertEqual(exp_prim, actual["primary_skill"], prompt)
                self.assertIsNone(actual["review_skill"], prompt)

        # 6. No retry special-casing: unqualified src/*.py paths (retry & refund parity, version & diff)
        # and CLI/SDK/K8s/CI/npm prompts keep repository-first analysis-agent / engineering-change-analysis
        # (never misrouted to backend-change-builder or hijacked to review-agent).
        repo_first_parity_cases = (
            ("p0-2-fp-cli", "Fix timeout retry handling in the CLI tool and add a regression test."),
            ("p0-2-fp-sdk", "Fix timeout retry handling in the Python SDK client and add a regression test."),
            ("p0-2-fp-k8s", "Update timeout retry backoff in the Kubernetes ingress deployment."),
            ("p0-2-fp-ci", "Fix timeout retries in the GitHub Actions CI build script."),
            ("p0-2-fp-npm", "Fix timeout retry handling in our public npm library package."),
            (
                "p0-2-parity-src-retry-version",
                "Fix timeout retry handling in src/retry.py, add new independent tests in tests/test_retry.py, and perform an independent review of the final version.",
            ),
            (
                "p0-2-parity-src-refund-version",
                "Fix refund calculation in src/refund.py, add new independent tests in tests/test_refund.py, and perform an independent review of the final version.",
            ),
            (
                "p0-2-parity-src-retry-diff",
                "Fix timeout retry handling in src/retry.py, add new independent tests in tests/test_retry.py, and perform an independent review of the final diff.",
            ),
            (
                "p0-2-parity-src-refund-diff",
                "Fix refund calculation in src/refund.py, add new independent tests in tests/test_refund.py, and perform an independent review of the final diff.",
            ),
            (
                "p0-2-parity-src-retry-drop-review",
                "Fix timeout retry handling in src/retry.py; drop the review requirement.",
            ),
        )
        for label, prompt in repo_first_parity_cases:
            with self.subTest(repo_first_parity=label):
                actual = _route(prompt, task_id=f"w2a-rf-{label}")
                self.assertEqual("analysis-agent", actual["profile"], prompt)
                self.assertEqual("engineering-change-analysis", actual["primary_skill"], prompt)
                self.assertIsNone(actual["review_skill"], prompt)

    def test_dynamic_routing_bilingual_paraphrase_matrix(self) -> None:
        """Section 2 bilingual paraphrase controls for action, object, condition, and negation scope."""
        cases = (
            # Test strategy -> quality-test-gate analysis-agent
            (
                "en-strategy-exact",
                "Create a test strategy only. Do not implement, run tests, or review a change.",
                "analysis-agent",
                "quality-test-gate",
            ),
            (
                "zh-strategy-exact",
                "仅制定测试策略，不要实现、运行测试或做审查。",
                "analysis-agent",
                "quality-test-gate",
            ),
            (
                "zh-strategy-plan",
                "设计一份测试方案，不写代码也不跑测试。",
                "analysis-agent",
                "quality-test-gate",
            ),
            # Standalone test writing or run-only -> quality-test-gate task-agent
            (
                "en-run-only-exact",
                "Run the retry tests only, do not review the changes.",
                "task-agent",
                "quality-test-gate",
            ),
            (
                "zh-run-only-exact",
                "只运行重试测试，不做代码审查。",
                "task-agent",
                "quality-test-gate",
            ),
            (
                "zh-run-path",
                "跑一下 tests/test_retry.py。",
                "task-agent",
                "quality-test-gate",
            ),
            (
                "zh-add-independent-test",
                "另请新增一项独立的超时回归测试。",
                "task-agent",
                "quality-test-gate",
            ),
            (
                "en-add-independent-test-path",
                "Also add a new independent test in tests/test_retry.py.",
                "task-agent",
                "quality-test-gate",
            ),
            (
                "zh-add-independent-test-path",
                "在 tests/test_retry.py 补一个独立的超时回归测试。",
                "task-agent",
                "quality-test-gate",
            ),
            # Coverage / sufficiency / freshness judgment -> quality-test-gate review-agent
            (
                "en-coverage-review",
                "Review whether the retry test coverage is sufficient.",
                "review-agent",
                "quality-test-gate",
            ),
            (
                "zh-coverage-review",
                "单独评估当前测试覆盖是否充分以及是否过期。",
                "review-agent",
                "quality-test-gate",
            ),
            (
                "en-sufficiency-freshness-review",
                "Review test sufficiency and freshness only.",
                "review-agent",
                "quality-test-gate",
            ),
            # Check coverage then fix backend -> backend-change-builder task-agent
            (
                "en-check-then-fix-backend",
                "First check test coverage, then fix the backend service retry timeout handling.",
                "task-agent",
                "backend-change-builder",
            ),
            (
                "zh-check-then-fix-backend",
                "先检查测试覆盖，再修复后端服务的超时重试逻辑。",
                "task-agent",
                "backend-change-builder",
            ),
            # Forbidding independent test does NOT cancel backend fix
            (
                "en-fix-no-independent-test",
                "Fix the backend service timeout retry handling; do not add an independent test.",
                "task-agent",
                "backend-change-builder",
            ),
            (
                "zh-fix-no-independent-test",
                "修复后端服务超时重试逻辑，不要新增独立测试。",
                "task-agent",
                "backend-change-builder",
            ),
            # Companion regression stays with implementation task
            (
                "en-fix-companion-regression",
                "Fix the backend service timeout retry handling and update its companion regression test.",
                "task-agent",
                "backend-change-builder",
            ),
            (
                "zh-fix-companion-regression",
                "修复后端服务超时重试逻辑并顺带补一个附带回归测试。",
                "task-agent",
                "backend-change-builder",
            ),
            # Review PR diff containing tests -> ai-code-review-refactor review-agent
            (
                "en-review-pr-diff-with-tests",
                "Review this PR diff including the new tests.",
                "review-agent",
                "ai-code-review-refactor",
            ),
            (
                "zh-review-pr-diff-with-tests",
                "审查这个包含测试改动的 PR diff。",
                "review-agent",
                "ai-code-review-refactor",
            ),
            # Strategy with & without Oxford comma + Chinese 只做/只设计
            (
                "en-test-strategy-oxford-comma",
                "Create a test strategy only. Do not implement, run tests, or review a change.",
                "analysis-agent",
                "quality-test-gate",
            ),
            (
                "en-test-strategy-no-oxford-comma",
                "Create a test strategy only. Do not implement, run tests or review a change.",
                "analysis-agent",
                "quality-test-gate",
            ),
            (
                "zh-test-strategy-zuo",
                "只做支付重试测试方案",
                "analysis-agent",
                "quality-test-gate",
            ),
            (
                "zh-test-strategy-sheji",
                "只设计支付重试测试方案",
                "analysis-agent",
                "quality-test-gate",
            ),
            # Pure test run variants with negated review or negated writing
            (
                "en-pure-run-no-review",
                "Run the retry tests only, do not review the changes.",
                "task-agent",
                "quality-test-gate",
            ),
            (
                "en-pure-run-no-write",
                "Only run the retry tests. Do not write tests.",
                "task-agent",
                "quality-test-gate",
            ),
            (
                "zh-pure-run-no-review",
                "只重新跑一遍重试测试，不要做代码审查",
                "task-agent",
                "quality-test-gate",
            ),
            # Standalone coverage/sufficiency/freshness review -> quality-test-gate review-agent
            (
                "en-test-proof-coverage-review",
                "Independently review test coverage, sufficiency, and proof freshness for the retry suite.",
                "review-agent",
                "quality-test-gate",
            ),
            # Inspect coverage first then fix backend -> backend-change-builder task-agent
            (
                "en-check-coverage-then-fix-backend",
                "Check existing retry test coverage first, then fix the backend timeout retry bug in src/retry.py.",
                "task-agent",
                "backend-change-builder",
            ),
            # Appended documentation update -> change-documentation-gate task-agent
            (
                "en-append-docs-retry",
                "Also update docs/retry.md with the new timeout retry limits.",
                "task-agent",
                "change-documentation-gate",
            ),
            (
                "zh-append-docs-retry",
                "请同时更新 docs/retry.md 文档。",
                "task-agent",
                "change-documentation-gate",
            ),
        )
        for label, prompt, exp_profile, exp_primary in cases:
            with self.subTest(bilingual=label):
                actual = _route(prompt, task_id=f"dyn-bi-{label}")
                self.assertEqual(exp_profile, actual["profile"], prompt)
                self.assertEqual(exp_primary, actual["primary_skill"], prompt)


if __name__ == "__main__":
    unittest.main()
