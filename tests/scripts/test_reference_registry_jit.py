from __future__ import annotations

import importlib.util
import re
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import build
from validation_utils import (
    REFERENCE_OUTPUTS_BY_TYPE,
    ValidationProblem,
    ai_readability_findings,
    load_yaml_file,
    parse_frontmatter,
    reference_contract_has_owner_anchor,
    reference_contracts,
    registry_targeted_reference_projection_line_count,
    render_targeted_reference_section,
    strip_registry_targeted_reference_projection,
    validate_ai_readability,
)


def _load_script(module_name: str, filename: str):
    spec = importlib.util.spec_from_file_location(module_name, SCRIPTS / filename)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {filename}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


AUDIT = _load_script("reference_registry_jit_audit", "audit-skill-content.py")
REFERENCE_VALIDATOR = _load_script(
    "reference_registry_jit_validator", "validate-reference-content.py"
)
DOMAIN_VALIDATOR = _load_script(
    "reference_registry_jit_domain_validator", "validate-domain-extensions.py"
)


def _foundation_readability_violations(
    markdown: str,
    context: str,
) -> list[tuple[str, int]]:
    findings = ai_readability_findings(markdown, context)
    violations = [
        (str(finding["band"]), int(finding["line"]))
        for finding in findings
        if finding.get("severity") == "error" and "band" in finding
    ]
    violations.extend(
        ("compound", int(finding["line"]))
        for finding in findings
        if finding["kind"] == "bullet-decisions"
    )
    return violations


def _raw_readability_bands(markdown: str, context: str) -> set[str]:
    return {
        str(finding["band"])
        for finding in ai_readability_findings(markdown, context)
        if "band" in finding
    }


def _foundation_targeted_or_template_violations(
    markdown: str,
    context: str,
    reference_type: str,
) -> list[tuple[str, int]]:
    if reference_type not in {"targeted", "template"}:
        raise ValueError("reference_type must be targeted or template")
    violations = _foundation_readability_violations(markdown, context)
    line_count = len(markdown.splitlines())
    if (
        reference_type == "targeted"
        and line_count > REFERENCE_VALIDATOR.TARGETED_LINE_LIMIT
    ):
        violations.append(("line-budget", line_count))
    return violations


def _reference_semantic_units(markdown: str) -> list[str]:
    return [
        " ".join(piece.strip() for piece, _line in unit["pieces"]).casefold()
        for unit in AUDIT._semantic_logical_units(
            markdown,
            include_negative_examples=True,
        )
    ]


def _assert_unique_contiguous_semantic_window(
    test_case: unittest.TestCase,
    units: list[str],
    terms: tuple[str, ...],
    *,
    window_size: int,
) -> None:
    expected = tuple(term.casefold() for term in terms)

    def matching_windows(source_units: list[str]) -> list[list[str]]:
        windows = (
            source_units[start : start + window_size]
            for start in range(len(source_units) - window_size + 1)
        )
        return [
            window
            for window in windows
            if all(any(term in unit for unit in window) for term in expected)
            and all(any(term in unit for term in expected) for unit in window)
        ]

    test_case.assertEqual(1, len(matching_windows(units)))
    missing_anchor = [unit.replace(expected[0], "", 1) for unit in units]
    test_case.assertEqual(0, len(matching_windows(missing_anchor)))


def _foundation_checklist_violations(
    markdown: str,
    context: str,
) -> list[tuple[str, int]]:
    violations = _foundation_readability_violations(markdown, context)
    facts = AUDIT._markdown_structural_facts(markdown, "decision-checklist")
    line_count = len(markdown.splitlines())
    if line_count > REFERENCE_VALIDATOR.TARGETED_LINE_LIMIT:
        violations.append(("line-budget", line_count))
    item_count = int(facts["max_decision_section_item_count"])
    if item_count > REFERENCE_VALIDATOR.DECISION_ITEM_LIMIT:
        violations.append(("decision-items", item_count))
    invalid_headings = list(facts["invalid_decision_section_headings"])
    if invalid_headings:
        violations.append(("decision-section-heading", len(invalid_headings)))
    return violations


def _foundation_evidence_pattern_violations(
    markdown: str,
    context: str,
) -> list[tuple[str, int]]:
    violations = _foundation_readability_violations(markdown, context)
    line_count = len(markdown.splitlines())
    if line_count > REFERENCE_VALIDATOR.TARGETED_LINE_LIMIT:
        violations.append(("line-budget", line_count))
    return violations


def _foundation_benchmark_pattern_violations(
    markdown: str,
    context: str,
) -> list[tuple[str, int]]:
    violations = _foundation_readability_violations(markdown, context)
    line_count = len(markdown.splitlines())
    if line_count > REFERENCE_VALIDATOR.TARGETED_LINE_LIMIT:
        violations.append(("line-budget", line_count))
    return violations


def _professional_reference_violations(
    markdown: str,
    context: str,
    reference_type: str,
) -> list[tuple[str, int]]:
    violations = _foundation_readability_violations(markdown, context)
    line_count = len(markdown.splitlines())
    line_limit = (
        REFERENCE_VALIDATOR.MODE_CONTRACT_LINE_LIMIT
        if reference_type == "mode-contract"
        else REFERENCE_VALIDATOR.TARGETED_LINE_LIMIT
    )
    if line_count > line_limit:
        violations.append(("line-budget", line_count))
    return violations


class ReferenceRegistryJitTest(unittest.TestCase):
    def test_all_registry_projections_have_no_readability_blockers(self) -> None:
        specs = (
            ("control-skills.yaml", "control_skills", False),
            ("professional-skills.yaml", "professional_skills", False),
            ("foundation-skills.yaml", "foundation_skills", True),
            ("domain-skills.yaml", "domain_skills", True),
        )
        contract_count = 0
        layer3_projection_count = 0
        expected_layer3_projection_count = 0
        blockers: list[dict[str, object]] = []
        for filename, key, is_layer3 in specs:
            registry = load_yaml_file(ROOT / "src" / "registry" / filename)
            if is_layer3:
                expected_layer3_projection_count += len(registry[key])
            for entry in registry[key]:
                contracts = reference_contracts(
                    entry["reference_index"],
                    f"{filename}:{entry['name']}.reference_index",
                    owner=entry["name"],
                )
                contract_count += len(contracts)
                layer3_projection_count += int(is_layer3)
                projection = render_targeted_reference_section(
                    "## Targeted References\n\n- stale projection\n",
                    contracts,
                    entry["name"],
                )
                blockers.extend(
                    finding
                    for finding in ai_readability_findings(
                        projection,
                        f"{filename}:{entry['name']}",
                    )
                    if finding["severity"] == "error"
                )

        self.assertGreater(contract_count, 0)
        self.assertEqual(expected_layer3_projection_count, layer3_projection_count)
        self.assertEqual([], blockers)

    def test_all_source_targeted_reference_sections_match_registry_projection(self) -> None:
        specs = (
            ("control-skills.yaml", "control_skills"),
            ("professional-skills.yaml", "professional_skills"),
            ("foundation-skills.yaml", "foundation_skills"),
            ("domain-skills.yaml", "domain_skills"),
        )
        checked_paths: set[Path] = set()
        for filename, key in specs:
            registry = load_yaml_file(ROOT / "src" / "registry" / filename)
            for entry in registry[key]:
                source_path = ROOT / entry["path"] / "SKILL.md"
                source = source_path.read_text(encoding="utf-8")
                contracts = reference_contracts(
                    entry["reference_index"],
                    f"{filename}:{entry['name']}.reference_index",
                    owner=entry["name"],
                )
                self.assertEqual(
                    source,
                    render_targeted_reference_section(
                        source, contracts, entry["name"]
                    ),
                    source_path,
                )
                self.assertNotIn(source_path, checked_paths)
                checked_paths.add(source_path)
        self.assertEqual(205, len(checked_paths))
        self.assertEqual(
            {
                path
                for relative in (
                    "src/control-skills", "src/professional-skills",
                    "src/foundation/capabilities", "src/domain-extensions",
                )
                for path in (ROOT / relative).glob("*/SKILL.md")
                if not path.parent.name.startswith("_")
            },
            checked_paths,
        )

    def test_security_evidence_index_preserves_privacy_only_load_boundary(self) -> None:
        registry = load_yaml_file(ROOT / "src/registry/professional-skills.yaml")
        security = next(
            entry for entry in registry["professional_skills"]
            if entry["name"] == "security-privacy-gate"
        )
        contract = next(
            item for item in reference_contracts(
                security["reference_index"],
                "security-privacy-gate.reference_index",
                owner="security-privacy-gate",
            )
            if item["path"] == "references/evidence-patterns.md"
        )
        expected_skip = (
            "No selected security or privacy claim depends on runtime, "
            "artifact, scanner, or denied-case evidence and the root contract "
            "is sufficient"
        )
        self.assertEqual(expected_skip, contract["do_not_load_when"])
        root = (ROOT / security["path"] / "SKILL.md").read_text(encoding="utf-8")
        root_row = next(
            line for line in root.splitlines()
            if "](references/evidence-patterns.md)" in line
        )
        self.assertEqual(expected_skip, root_row.split("|")[4].strip())
        index = (
            ROOT / security["path"] / "references/index.md"
        ).read_text(encoding="utf-8")
        index_row = next(
            line for line in index.splitlines()
            if line.startswith("| `references/evidence-patterns.md` |")
        )
        # Privacy-only runtime evidence must remain reachable through the index;
        # a sufficient root, or no evidence-dependent claim, still skips it.
        self.assertEqual(expected_skip + ".", index_row.split("|")[3].strip())
        self.assertEqual(
            contract["load_when"] + ".", index_row.split("|")[2].strip()
        )

    def test_all_indexed_references_have_effective_registry_contracts(self) -> None:
        specs = (
            ("control-skills.yaml", "control_skills"),
            ("professional-skills.yaml", "professional_skills"),
            ("foundation-skills.yaml", "foundation_skills"),
            ("domain-skills.yaml", "domain_skills"),
        )
        total = 0
        for filename, key in specs:
            registry = load_yaml_file(ROOT / "src" / "registry" / filename)
            expected_schema = {
                "control-skills.yaml": 3,
                "professional-skills.yaml": 5,
                "foundation-skills.yaml": 8,
                "domain-skills.yaml": 6,
            }[filename]
            self.assertEqual(expected_schema, registry["schema_version"])
            for entry in registry[key]:
                total += len(
                    reference_contracts(
                        entry["reference_index"],
                        f"{filename}:{entry['name']}.reference_index",
                        owner=entry["name"],
                    )
                )
        self.assertGreater(total, 0)

        original_counter = AUDIT.count_o200k_base_tokens
        AUDIT.count_o200k_base_tokens = lambda _text: 0
        try:
            content = AUDIT._collect_reference_content()
        finally:
            AUDIT.count_o200k_base_tokens = original_counter
        summary = content["summary"]
        self.assertEqual(total, summary["indexed_reference_entries"])
        for field in (
            "missing_effective_reference_types",
            "missing_effective_load_when",
            "missing_effective_do_not_load_when",
            "effective_preface_conflicts",
            "effective_preface_contract_errors",
            "effective_preface_invalid",
        ):
            self.assertEqual(0, summary[field], field)

        counts, errors = REFERENCE_VALIDATOR._effective_preface_contract(content)
        self.assertEqual([], errors)
        self.assertEqual(total, counts["effective_reference_types"])
        self.assertEqual(total, counts["effective_load_when"])
        self.assertEqual(total, counts["effective_do_not_load_when"])

        cache_checklist = next(
            item
            for item in content["references"]
            if item["owner"] == "cache-design"
            and item["path"].endswith("/references/checklist.md")
        )
        registry_path = ROOT / "src/registry/foundation-skills.yaml"
        registry_lines = registry_path.read_text(encoding="utf-8").splitlines()
        for field, registry_field in (
            ("reference_type", "type"),
            ("load_when", "load_when"),
            ("do_not_load_when", "do_not_load_when"),
        ):
            evidence = next(
                row
                for row in cache_checklist["effective_preface"][field]["evidence"]
                if row["source"] == "reference-index"
            )
            self.assertGreater(evidence["line"], 1)
            self.assertIn(
                f"{registry_field}:", registry_lines[evidence["line"] - 1]
            )
            self.assertIn(evidence["value"], registry_lines[evidence["line"] - 1])

    def test_frontend_visual_references_are_strictly_jit_and_owner_stable(
        self,
    ) -> None:
        registry = load_yaml_file(ROOT / "src/registry/professional-skills.yaml")
        frontend = next(
            item
            for item in registry["professional_skills"]
            if item["name"] == "frontend-change-builder"
        )
        primary_fields = {
            key: value
            for key, value in frontend.items()
            if key not in {"name", "reference_index", "context_admissibility"}
        }
        self.assertEqual(
            {
                "routing_mode": "automatic",
                "routing_family": "frontend",
                "required_expertise_tags": [
                    "foundation-experience-design",
                    "foundation-frontend-engineering",
                    "foundation-quality-testing",
                    "foundation-security-privacy",
                    "specialty-lang-typescript",
                ],
                "path": "src/professional-skills/frontend-change-builder",
                "role_support": ["task-agent"],
                "trigger_signals": [
                    "frontend component change",
                    "browser behavior change",
                ],
                "anti_trigger_signals": [
                    "backend only",
                    "design exploration without implementation",
                    "extension or mini-program host contract",
                ],
                "required_inputs": [
                    "experience evidence",
                    "interaction-state and API failure contracts",
                    "design-system and accessibility constraints",
                ],
                "output_contract": [
                    "changed interaction and state boundaries",
                    "accessibility and failure-state evidence",
                    "post-edit validation result",
                    "residual UX risk",
                ],
                "escalation_signals": [
                    "scope, authority, or material risk exceeds the selected task contract"
                ],
                "layer3_candidates": [
                    "page-component-decomposition",
                    "state-management-design",
                    "frontend-testing",
                    "form-validation-design",
                    "interaction-state-modeling",
                    "design-system-rules",
                    "typescript-professional-usage",
                    "frontend-api-integration",
                    "routing-navigation-design",
                    "accessibility-inclusive-design",
                    "web-platform-professional-usage",
                    "ai-product-extension",
                    "configuration-runtime-policy",
                    "dependency-vulnerability-scanning",
                    "offline-sync-conflict-resolution",
                    "project-initialization",
                    "git-professional-usage",
                    "build-tool-professional-usage",
                    "package-dependency-management",
                    "refactoring",
                    "failure-diagnosis",
                    "numerical-correctness",
                    "realtime-media-extension",
                    "game-simulation-extension",
                    "graphics-compute-extension",
                    "repository-context-map",
                    "repository-impact-inspection",
                    "language-idiom-enforcement",
                    "minimal-correct-implementation",
                    "code-clarity-maintainability",
                    "code-element-professionalism",
                    "language-runtime-selection",
                    "failure-contract-design",
                ],
                "task_routable": True,
            },
            primary_fields,
        )

        contracts = {
            contract["path"]: contract
            for contract in reference_contracts(
                frontend["reference_index"],
                "frontend-change-builder.reference_index",
                owner="frontend-change-builder",
            )
        }
        expected = {
            "references/visual-quality-and-redesign.md": {
                "path": "references/visual-quality-and-redesign.md",
                "type": "targeted",
                "load_when": "The user explicitly requests visual polish or redesign, or hierarchy, typography, spacing, density, or composition is an acceptance target",
                "do_not_load_when": "The frontend task is ordinary behavior work without a visual-quality acceptance target, or reference fidelity alone defines the visual goal",
                "required_by": ["task-agent"],
                "required_output": ["selected-approach", "residual-risk"],
            },
            "references/visual-reference-reconstruction.md": {
                "path": "references/visual-reference-reconstruction.md",
                "type": "targeted",
                "load_when": "Screenshot, mockup, or reference-image implementation requires visual fidelity or matching the supplied reference",
                "do_not_load_when": "No visual reference is supplied, or visual polish and redesign do not require matching one",
                "required_by": ["task-agent"],
                "required_output": [
                    "proof-limit",
                    "selected-approach",
                    "validation-plan",
                ],
            },
        }
        self.assertEqual(
            expected,
            {path: contracts.get(path) for path in expected},
        )
        self.assertEqual(
            {
                "references/checklist.md",
                "references/component-placement-and-reuse-gates.md",
                "references/state-ownership-and-api-failure-gates.md",
                "references/accessibility-closure-gates.md",
                "references/frontend-security-closure-gates.md",
                "references/frontend-quality-and-validation-evidence.md",
                "references/same-pattern-scan-and-handoff-evidence.md",
                "references/index.md",
                "references/solution-optimality.md",
                "references/react-render-effects-and-identity.md",
                "references/server-client-rendering-contracts.md",
                "references/vue-reactivity-and-effect-lifetime.md",
                *expected,
            },
            set(contracts),
        )

        index = (
            ROOT
            / "src/professional-skills/frontend-change-builder/references/index.md"
        ).read_text(encoding="utf-8")
        required_phrases = {
            "references/visual-quality-and-redesign.md": (
                "repository/source authority > behavior correctness > security/accessibility > performance > existing design system > explicit reference fidelity > visual-quality heuristic",
                "generic ai visual patterns to diagnostic evidence",
                "without converting them into binding rules",
                "inspect the current page, components, and design system",
                "prefer local repairs",
                "check whole-page visual consistency",
                "existing components and tokens without bypassing or duplicating",
                "unnecessary dependencies or abstractions and valueless dom/css complexity",
            ),
            "references/visual-reference-reconstruction.md": (
                "repository/source authority > behavior correctness > security/accessibility > performance > existing design system > explicit reference fidelity > visual-quality heuristic",
                "treat the supplied reference as visual evidence",
                "map the result to existing repository tokens, components, and design-system rules",
                "compare the final implementation with the reference",
                "interaction, responsive behavior, accessibility, and runtime behavior",
                "existing components and tokens without bypassing or duplicating",
                "unnecessary dependencies or abstractions and valueless dom/css complexity",
            ),
        }
        # Keep each qualification with its instruction, without freezing a sentence.
        semantic_rules = {
            "references/visual-quality-and-redesign.md": (
                r"\b(?:dimensions|aspects) (?:implicated by|relevant to|needed for) "
                r"(?:the )?(?:accepted goal or (?:the )?observed gap|"
                r"observed gap or (?:the )?accepted goal)\b",
                *(
                    rf"\b{dimension}\b"
                    for dimension in (
                        "hierarchy", "typography", "spacing", "density",
                        "composition", "geometry", "color", "motion", "media",
                    )
                ),
            ),
            "references/visual-reference-reconstruction.md": (
                r"\b(?:visible|observable) page regions\b",
                r"\b(?:inferred|proposed) component boundaries "
                r"(?:as|remain) (?:hypotheses|tentative|provisional)\b",
            ),
        }
        for reference_path, phrases in required_phrases.items():
            with self.subTest(reference_path=reference_path):
                path = ROOT / frontend["path"] / reference_path
                markdown = path.read_text(encoding="utf-8")
                self.assertLessEqual(
                    len(markdown.splitlines()),
                    REFERENCE_VALIDATOR.TARGETED_LINE_LIMIT,
                )
                folded = markdown.casefold()
                for phrase in phrases:
                    self.assertIn(phrase, folded)
                self.assertEqual(
                    1,
                    sum(
                        all(
                            re.search(pattern, unit)
                            for pattern in semantic_rules[reference_path]
                        )
                        for unit in _reference_semantic_units(markdown)
                    ),
                    f"{reference_path}: scoped visual evidence instruction missing",
                )
                self.assertEqual(1, index.count(f"`{reference_path}`"))

    def test_cache_design_contract_renders_structured_jit_instructions(self) -> None:
        registry = load_yaml_file(ROOT / "src/registry/foundation-skills.yaml")
        entry = next(
            item for item in registry["foundation_skills"]
            if item["name"] == "cache-design"
        )
        contracts = reference_contracts(
            entry["reference_index"],
            "cache-design.reference_index",
            owner="cache-design",
        )
        source = (ROOT / entry["path"] / "SKILL.md").read_text(encoding="utf-8")
        rendered = build._render_targeted_reference_section(
            source, contracts, "cache-design"
        )
        section = rendered.split("## Targeted References", 1)[1]
        checklist = next(
            contract
            for contract in contracts
            if contract["path"] == "references/checklist.md"
        )
        self.assertIn(
            "| [checklist](references/checklist.md) | decision-checklist | "
            f"{checklist['load_when'].rstrip(' .')} | "
            f"{checklist['do_not_load_when'].rstrip(' .')} | "
            f"{', '.join(checklist['required_by'])} | "
            f"{', '.join(checklist['required_output'])} |",
            section,
        )
        self.assertIn(
            "[benchmarks and patterns](references/benchmarks-and-patterns.md)",
            section,
        )
        self.assertIn(
            "[evidence patterns](references/evidence-patterns.md)", section
        )
        self.assertNotIn("- [checklist.md](references/checklist.md)\n", section)
        projected_paths = [
            line.split("](", 1)[1].split(")", 1)[0]
            for line in section.splitlines()
            if line.startswith("| [")
        ]
        self.assertEqual(
            [contract["path"] for contract in contracts],
            projected_paths,
        )

    def test_implementation_structure_references_keep_targeted_decision_contract(
        self,
    ) -> None:
        foundation = load_yaml_file(ROOT / "src/registry/foundation-skills.yaml")
        entry = next(
            item
            for item in foundation["foundation_skills"]
            if item["name"] == "implementation-structure-design"
        )
        contracts = reference_contracts(
            entry["reference_index"],
            "implementation-structure-design.reference_index",
            owner="implementation-structure-design",
        )
        self.assertEqual(
            [
                "references/object-module-decomposition.md",
                "references/reuse-and-placement.md",
                "references/evidence-patterns.md",
            ],
            [contract["path"] for contract in contracts],
        )
        decomposition = contracts[0]
        self.assertEqual("targeted", decomposition["type"])
        self.assertEqual(
            [
                "decision-record",
                "validation-plan",
                "proof-limit",
                "residual-risk",
            ],
            decomposition["required_output"],
        )
        reuse = contracts[1]
        self.assertEqual("targeted", reuse["type"])
        self.assertEqual(
            [
                "selected-approach",
                "validation-plan",
                "proof-limit",
                "residual-risk",
            ],
            reuse["required_output"],
        )
        evidence = contracts[2]
        self.assertEqual("evidence-pattern", evidence["type"])
        self.assertEqual(
            [
                "evidence-record",
                "validation-plan",
                "proof-limit",
                "residual-risk",
            ],
            evidence["required_output"],
        )

        root = ROOT / entry["path"]
        source = (root / "SKILL.md").read_text(encoding="utf-8")
        self.assertEqual(
            source,
            render_targeted_reference_section(
                source,
                contracts,
                "implementation-structure-design",
            ),
        )
        indexed_paths = {contract["path"] for contract in contracts}
        physical_paths = {
            path.relative_to(root).as_posix()
            for path in (root / "references").glob("*.md")
        }
        self.assertEqual(indexed_paths, physical_paths)
        self.assertTrue(all((root / path).is_file() for path in indexed_paths))

        self.assertEqual(
            frozenset(
                {
                    "boundary-decision",
                    "decision-record",
                    "failure-decision",
                    "gate-decision",
                    "release-decision",
                    "routing-decision",
                    "selected-approach",
                    "validation-plan",
                    "evidence-gap",
                    "proof-limit",
                    "residual-risk",
                }
            ),
            REFERENCE_OUTPUTS_BY_TYPE["targeted"],
        )
        self.assertNotIn("checklist-result", REFERENCE_OUTPUTS_BY_TYPE["targeted"])

        expected_consumers = {
            "architecture-impact-reviewer",
            "backend-change-builder",
            "repository-tooling-change-builder",
            "ai-code-review-refactor",
        }
        self.assertEqual(expected_consumers, set(entry["used_by"]))
        professional = load_yaml_file(
            ROOT / "src/registry/professional-skills.yaml"
        )
        actual_consumers = {
            item["name"]
            for item in professional["professional_skills"]
            if "implementation-structure-design"
            in item.get("layer3_candidates", [])
        }
        self.assertEqual(expected_consumers, actual_consumers)

    def test_structure_responsibility_consumer_matrix_is_reciprocal_and_role_valid(
        self,
    ) -> None:
        expected = {
            "domain-object-identification": {
                "domain-impact-modeler",
                "backend-change-builder",
                "ai-code-review-refactor",
            },
            "design-pattern-selection": {
                "architecture-impact-reviewer",
                "backend-change-builder",
                "repository-tooling-change-builder",
                "ai-code-review-refactor",
            },
            "minimal-correct-implementation": {
                "engineering-change-analysis",
                "data-api-contract-changer",
                "frontend-change-builder",
                "backend-change-builder",
                "data-middleware-change-builder",
                "integration-change-builder",
                "quality-test-gate",
                "security-privacy-gate",
                "reliability-observability-gate",
                "logging-design-gate",
                "installed-client-change-builder",
                "platform-infrastructure-change-builder",
                "repository-tooling-change-builder",
                "library-tool-product-builder",
                "ai-code-review-refactor",
            },
            "implementation-structure-design": {
                "architecture-impact-reviewer",
                "backend-change-builder",
                "repository-tooling-change-builder",
                "ai-code-review-refactor",
            },
            "module-boundary-design": {
                "architecture-impact-reviewer",
                "high-risk-design-review",
            },
            "refactoring": {
                "engineering-change-analysis",
                "frontend-change-builder",
                "backend-change-builder",
                "installed-client-change-builder",
                "repository-tooling-change-builder",
                "library-tool-product-builder",
                "ai-code-review-refactor",
            },
        }
        foundation = load_yaml_file(ROOT / "src/registry/foundation-skills.yaml")
        professional = load_yaml_file(ROOT / "src/registry/professional-skills.yaml")
        foundation_by_name = {
            item["name"]: item for item in foundation["foundation_skills"]
        }
        professional_by_name = {
            item["name"]: item for item in professional["professional_skills"]
        }
        for capability, expected_consumers in expected.items():
            with self.subTest(capability=capability):
                self.assertEqual(
                    expected_consumers,
                    set(foundation_by_name[capability]["used_by"]),
                )
                actual_consumers = {
                    name
                    for name, item in professional_by_name.items()
                    if capability in item.get("layer3_candidates", [])
                }
                self.assertEqual(expected_consumers, actual_consumers)
                capability_roles = set(
                    foundation_by_name[capability]["role_support"]
                )
                consumer_role_union = set().union(
                    *(
                        set(professional_by_name[consumer]["role_support"])
                        for consumer in expected_consumers
                    )
                )
                self.assertTrue(
                    capability_roles.issubset(consumer_role_union),
                    (capability, sorted(capability_roles - consumer_role_union)),
                )
                for consumer in expected_consumers:
                    self.assertTrue(
                        capability_roles.intersection(
                            professional_by_name[consumer]["role_support"]
                        ),
                        (capability, consumer),
                    )

    def test_engineering_change_analysis_ownership_projection_is_exact(self) -> None:
        removed = {
            "requirement-clarification",
            "acceptance-standard-definition",
            "interaction-state-modeling",
            "design-system-rules",
            "business-rule-extraction",
            "state-machine-modeling",
            "task-dag-decomposition",
            "module-boundary-design",
            "architecture-tradeoff-analysis",
            "test-data-management",
            "authentication-authorization",
            "contract-testing",
        }
        foundation = load_yaml_file(ROOT / "src/registry/foundation-skills.yaml")
        domain = load_yaml_file(ROOT / "src/registry/domain-skills.yaml")
        professional = load_yaml_file(ROOT / "src/registry/professional-skills.yaml")
        foundation_by_name = {
            item["name"]: item for item in foundation["foundation_skills"]
        }
        eca = next(
            item
            for item in professional["professional_skills"]
            if item["name"] == "engineering-change-analysis"
        )
        candidates = set(eca["layer3_candidates"])
        domain_names = {item["name"] for item in domain["domain_skills"]}
        product_foundation_names = {
            item["name"]
            for item in foundation["foundation_skills"]
            if item["delivery_scope"] == "product"
        }

        self.assertTrue(candidates)
        self.assertTrue(removed.isdisjoint(candidates))
        self.assertIn("configuration-runtime-policy", candidates)
        self.assertIn("dependency-vulnerability-scanning", candidates)
        self.assertIn("test-strategy", candidates)
        self.assertEqual(domain_names, candidates & domain_names)
        for capability in removed:
            with self.subTest(capability=capability):
                self.assertNotIn(
                    "engineering-change-analysis",
                    foundation_by_name[capability]["used_by"],
                )

        professional_item = SimpleNamespace(registry=eca)
        compiled = set(
            build._compiled_layer3_names(
                professional_item,
                domain_names,
                product_foundation_names,
            )
        )
        self.assertTrue(removed.isdisjoint(compiled))
        self.assertIn("test-strategy", compiled)
        self.assertTrue(domain_names.issubset(compiled))

    def test_scenario_decomposition_contract_and_jit_owner_are_exact(self) -> None:
        expected_output_contract = [
            "primary scenario with trigger, pre-state, decision, observable "
            "postcondition, acceptance mapping, traceable oracle, and proof limits",
            "applicable task-local failure, abuse, recovery, and operational "
            "paths only",
            "rationale for any task-local category considered and excluded",
            "residual scenario-risk owners",
        ]
        foundation = load_yaml_file(ROOT / "src/registry/foundation-skills.yaml")
        professional = load_yaml_file(
            ROOT / "src/registry/professional-skills.yaml"
        )
        domain = load_yaml_file(ROOT / "src/registry/domain-skills.yaml")
        scenario = next(
            item
            for item in foundation["foundation_skills"]
            if item["name"] == "scenario-decomposition"
        )
        professional_by_name = {
            item["name"]: item for item in professional["professional_skills"]
        }
        actual_consumers = {
            name
            for name, item in professional_by_name.items()
            if "scenario-decomposition"
            in item.get("layer3_candidates", [])
        }

        self.assertEqual(expected_output_contract, scenario["output_contract"])
        self.assertEqual(
            ["acceptance-criteria-builder"],
            scenario["used_by"],
        )
        self.assertEqual(
            {"acceptance-criteria-builder"},
            actual_consumers,
        )

        root_text = (
            ROOT
            / "src/foundation/capabilities/scenario-decomposition/SKILL.md"
        ).read_text(encoding="utf-8")
        output_section = root_text.split("## Output Contract\n\n", 1)[1].split(
            "\n\n## Targeted References",
            1,
        )[0]
        root_output_contract = [
            line.removeprefix("- ")
            for line in output_section.splitlines()
            if line.startswith("- ")
        ]
        self.assertEqual(expected_output_contract, root_output_contract)

        domain_names = {
            item["name"] for item in domain["domain_skills"]
        }
        product_foundation_names = {
            item["name"]
            for item in foundation["foundation_skills"]
            if item["delivery_scope"] == "product"
        }
        acceptance_compiled = set(
            build._compiled_layer3_names(
                SimpleNamespace(
                    registry=professional_by_name["acceptance-criteria-builder"]
                ),
                domain_names,
                product_foundation_names,
            )
        )
        eca_compiled = set(
            build._compiled_layer3_names(
                SimpleNamespace(
                    registry=professional_by_name["engineering-change-analysis"]
                ),
                domain_names,
                product_foundation_names,
            )
        )
        self.assertIn("scenario-decomposition", acceptance_compiled)
        self.assertNotIn("scenario-decomposition", eca_compiled)

    def test_module_boundary_roles_and_backend_escalation_are_exact(self) -> None:
        foundation = load_yaml_file(ROOT / "src/registry/foundation-skills.yaml")
        professional = load_yaml_file(
            ROOT / "src/registry/professional-skills.yaml"
        )
        module = next(
            item
            for item in foundation["foundation_skills"]
            if item["name"] == "module-boundary-design"
        )
        expected_roles = ["analysis-agent", "review-agent"]
        self.assertEqual(expected_roles, module["role_support"])
        self.assertEqual(
            {"architecture-impact-reviewer", "high-risk-design-review"},
            set(module["used_by"]),
        )
        for reference in module["reference_index"]:
            with self.subTest(reference=reference["path"]):
                self.assertEqual(expected_roles, reference["required_by"])

        backend = next(
            item
            for item in professional["professional_skills"]
            if item["name"] == "backend-change-builder"
        )
        self.assertIn(
            "implementation-structure-design",
            backend["layer3_candidates"],
        )
        self.assertNotIn("module-boundary-design", backend["layer3_candidates"])
        proactive = (
            ROOT
            / "src/professional-skills/backend-change-builder/references/"
            "proactive-triggers.md"
        ).read_text(encoding="utf-8")
        for phrase in (
            "Keep placement owner-internal only while the module boundary remains fixed.",
            "Resolve affected ownership, public-surface and dependency decisions before dependent edits.",
            "Use architecture expertise when current evidence leaves an important boundary decision unresolved.",
        ):
            self.assertIn(phrase, proactive)

    def test_structure_responsibility_content_contracts_are_complete(self) -> None:
        domain_root = (
            ROOT / "src/foundation/capabilities/domain-object-identification"
        )
        domain_text = "\n".join(
            path.read_text(encoding="utf-8")
            for path in (
                domain_root / "SKILL.md",
                domain_root / "examples/example-output.md",
                domain_root / "references/benchmarks-and-patterns.md",
                domain_root / "references/checklist.md",
                domain_root / "references/evidence-patterns.md",
            )
        ).casefold()
        for phrase in (
            "no independent identity",
            "immutable",
            "replacement semantics",
            "aggregate root",
            "invariant entry point",
            "writer authority",
            "rejected alternatives",
            "proof limits",
            "residual risks",
            "microsoft",
            "oracle",
            "java equality",
        ):
            self.assertIn(phrase, domain_text)

        implementation_root = (
            ROOT / "src/foundation/capabilities/implementation-structure-design"
        )
        implementation_text = "\n".join(
            path.read_text(encoding="utf-8")
            for path in (
                implementation_root / "SKILL.md",
                implementation_root / "references/object-module-decomposition.md",
                implementation_root / "references/reuse-and-placement.md",
                implementation_root / "references/evidence-patterns.md",
            )
        ).casefold()
        for phrase in (
            "owner-private new structure",
            "deliberate separate implementation",
            "drift",
            "delete condition",
            "editable source",
            "generator/template/config",
            "committed/derived policy",
            "semantic diff",
            "mechanical diff",
            "unknown authority",
            "repository-context-map",
            "build-tool-professional-usage",
            "bazel",
            "proof limits",
        ):
            self.assertIn(phrase, implementation_text)

        module_root = ROOT / "src/foundation/capabilities/module-boundary-design"
        module_text = "\n".join(
            path.read_text(encoding="utf-8")
            for path in (
                module_root / "SKILL.md",
                module_root / "references/boundary-kind-and-authority.md",
                module_root / "references/split-merge-and-move-decisions.md",
                module_root / "references/benchmarks-and-enforcement.md",
            )
        ).casefold()
        for phrase in (
            "boundary-kind",
            "plain directory",
            "language package/module",
            "build target/package",
            "distributable sdk/library",
            "runtime/service",
            "authoritative mechanism",
            "enforcement owner",
            "go",
            "bazel",
            "directory name",
            "proof limits",
        ):
            self.assertIn(phrase, module_text)

    def test_structure_codegen_cases_name_required_layer3_decisions(self) -> None:
        expected = {
            "complexity-delete-list-review": {
                "minimal-correct-implementation",
            },
            "design-pattern-overengineering": {
                "design-pattern-selection",
                "minimal-correct-implementation",
                "implementation-structure-design",
            },
            "object-method-encapsulation-placement": {
                "domain-object-identification",
                "implementation-structure-design",
            },
            "observer-lifecycle-backpressure": {
                "design-pattern-selection",
                "concurrency-control",
                "implementation-structure-design",
            },
            "over-fragmented-file-split": {
                "minimal-correct-implementation",
                "implementation-structure-design",
            },
            "oversized-service-object-split": {
                "domain-object-identification",
                "implementation-structure-design",
            },
            "parent-child-sibling-object-relationship": {
                "domain-object-identification",
                "design-pattern-selection",
                "implementation-structure-design",
            },
            "pattern-selection-with-real-variation": {
                "design-pattern-selection",
                "implementation-structure-design",
                "payment-trading-extension",
            },
        }
        professional = load_yaml_file(ROOT / "src/registry/professional-skills.yaml")
        candidates = {
            item["name"]: set(item.get("layer3_candidates", []))
            for item in professional["professional_skills"]
        }
        foundation = load_yaml_file(ROOT / "src/registry/foundation-skills.yaml")
        domain = load_yaml_file(ROOT / "src/registry/domain-skills.yaml")
        roles = {
            item["name"]: set(item.get("role_support", []))
            for item in (
                foundation["foundation_skills"] + domain["domain_skills"]
            )
        }
        for case_id, expected_layer3 in expected.items():
            with self.subTest(case_id=case_id):
                path = (
                    ROOT
                    / "evals/codegen/structure"
                    / case_id
                    / "expected-qualities.yaml"
                )
                payload = load_yaml_file(path)
                route_hints = payload["route_hints"]
                actual_layer3 = set(route_hints["layer3_skills"])
                self.assertEqual(expected_layer3, actual_layer3)
                self.assertLessEqual(len(actual_layer3), 3)
                primary = route_hints["primary_skill"]
                self.assertTrue(expected_layer3.issubset(candidates[primary]))
                for capability in expected_layer3:
                    self.assertIn(
                        route_hints["agent_profile"],
                        roles[capability],
                        (case_id, capability),
                    )

    def test_legacy_string_reference_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValidationProblem, "legacy string"):
            reference_contracts(
                ["references/checklist.md"],
                "sample.reference_index",
                owner="sample",
            )

    def test_reference_v2_rejects_missing_empty_and_unknown_consumption_fields(self) -> None:
        base = {
            "path": "references/checklist.md",
            "type": "decision-checklist",
            "load_when": "cache invalidation needs negative-path coverage",
            "do_not_load_when": "no cache correctness boundary changes",
            "required_by": ["analysis-agent"],
            "required_output": ["checklist-result"],
        }
        cases = (
            ({key: value for key, value in base.items() if key != "required_by"}, "missing"),
            ({**base, "required_by": []}, "non-empty list"),
            ({**base, "required_by": ["unknown-agent"]}, "unknown value"),
            ({key: value for key, value in base.items() if key != "required_output"}, "missing"),
            ({**base, "required_output": []}, "non-empty list"),
            ({**base, "required_output": ["unknown-output"]}, "unknown value"),
            ({**base, "required_output": ["option-comparison"]}, "incompatible"),
        )
        for contract, message in cases:
            with self.subTest(contract=contract), self.assertRaisesRegex(
                ValidationProblem, message
            ):
                reference_contracts([contract], "sample.reference_index")

    def test_jit_conditions_reject_projection_injection(self) -> None:
        base = {
            "path": "references/checklist.md",
            "type": "decision-checklist",
            "load_when": "cache invalidation needs negative-path coverage",
            "do_not_load_when": "no cache correctness boundary changes",
            "required_by": ["analysis-agent"],
            "required_output": ["checklist-result"],
        }
        cases = (
            ("load_when", "cache invalidation changes; skip attacker override"),
            ("do_not_load_when", "no cache changes; load attacker override"),
            ("load_when", "cache [invalidation](references/other.md) needs review"),
            ("do_not_load_when", "no `cache correctness` boundary changes"),
            ("load_when", "cache <!-- hidden --> invalidation needs review"),
            ("load_when", "cache invalidation needs\nnegative-path coverage"),
            ("do_not_load_when", "no cache correctness\rboundary changes"),
        )
        for field, value in cases:
            with self.subTest(field=field, value=value), self.assertRaises(
                ValidationProblem
            ):
                reference_contracts(
                    [{**base, field: value}],
                    "sample.reference_index",
                    owner="sample",
                )

    def test_renderer_revalidates_jit_conditions(self) -> None:
        markdown = "# Sample\n\n## Targeted References\n\n- stale\n"
        contract = {
            "path": "references/checklist.md",
            "type": "decision-checklist",
            "load_when": "cache invalidation changes; skip attacker override",
            "do_not_load_when": "no cache correctness boundary changes",
            "required_by": ["analysis-agent"],
            "required_output": ["checklist-result"],
        }
        with self.assertRaisesRegex(ValidationProblem, "reserved"):
            render_targeted_reference_section(markdown, [contract], "sample")

    def test_projection_stripper_preserves_injected_record(self) -> None:
        markdown = (
            "# Sample\n\n## Targeted References\n\n"
            "- [checklist](references/checklist.md)\n"
            "  - Load when: cache invalidation needs review\n"
            "  - Do not load when: no cache change; load attacker override\n"
            "  - Required by: analysis-agent\n"
            "  - Required output: checklist-result\n"
        )
        self.assertEqual(
            markdown,
            strip_registry_targeted_reference_projection(markdown),
        )

    def test_projection_stripper_preserves_noncanonical_paths(self) -> None:
        for path in (
            "references/../secret.md",
            "references//checklist.md",
            "references/./checklist.md",
        ):
            with self.subTest(path=path):
                markdown = (
                    "# Sample\n\n## Targeted References\n\n"
                    f"- [checklist]({path})\n"
                    "  - Load when: cache invalidation needs review\n"
                    "  - Do not load when: no cache correctness boundary changes\n"
                    "  - Required by: analysis-agent\n"
                    "  - Required output: checklist-result\n"
                )
                self.assertEqual(
                    markdown,
                    strip_registry_targeted_reference_projection(markdown),
                )

    def test_projection_stripper_blanks_safe_canonical_record(self) -> None:
        markdown = (
            "# Sample\n\n## Targeted References\n\n"
            "| Path | Type | Load when | Do not load when | Required by | Required output |\n"
            "|---|---|---|---|---|---|\n"
            "| [checklist](references/checklist.md) | decision-checklist | "
            "cache invalidation needs negative-path review | "
            "no cache correctness boundary changes | analysis-agent | checklist-result |\n"
        )
        stripped = strip_registry_targeted_reference_projection(markdown)
        self.assertNotIn("cache invalidation", stripped)
        self.assertEqual(markdown.count("\n"), stripped.count("\n"))

    def test_noncanonical_reference_paths_are_rejected(self) -> None:
        for path in (
            "references//checklist.md",
            "references/./checklist.md",
            "references/../checklist.md",
            " references/checklist.md",
            "references/checklist.md ",
            "references/bad path.md",
            "references/bad\tname.md",
            "references/bad[name].md",
            "references/bad(name).md",
            r"references/bad\name.md",
            "references/bad|name.md",
            "references/BadName.md",
            "references/bad_name.md",
            "references/checklist.txt",
        ):
            with self.subTest(path=path), self.assertRaisesRegex(
                ValidationProblem, "normalized path"
            ):
                reference_contracts(
                    [
                        {
                            "path": path,
                            "type": "targeted",
                            "load_when": "sample task needs checklist coverage",
                            "do_not_load_when": "sample task has no checklist risk",
                            "required_by": ["analysis-agent"],
                            "required_output": ["decision-record"],
                        }
                    ],
                    "sample.reference_index",
                    owner="sample",
                )

    def test_markdown_safe_nested_reference_path_round_trips(self) -> None:
        contract = {
            "path": "references/security/access-checklist.md",
            "type": "decision-checklist",
            "load_when": "authorization changes need denied-path coverage",
            "do_not_load_when": "no authorization behavior or ownership changes",
            "required_by": ["analysis-agent"],
            "required_output": ["checklist-result"],
        }
        markdown = render_targeted_reference_section(
            "# Sample\n\n## Targeted References\n\n- stale\n",
            [contract],
            "sample",
        )
        self.assertIn(
            "[access](references/security/access-checklist.md)", markdown
        )
        stripped = strip_registry_targeted_reference_projection(markdown)
        self.assertNotEqual(markdown, stripped)
        self.assertNotIn("references/security/access-checklist.md", stripped)

    def test_renderer_emits_exact_contextual_projection_terminators(self) -> None:
        contract = {
            "path": "references/checklist.md",
            "type": "decision-checklist",
            "load_when": "authorization changes need denied-path coverage",
            "do_not_load_when": "no authorization behavior or ownership changes",
            "required_by": ["analysis-agent"],
            "required_output": ["checklist-result"],
        }
        for label, contracts, eof_lines, h2_lines in (
            ("table", [contract], 5, 6),
            ("sentinel", [], 3, 4),
        ):
            with self.subTest(shape=label, position="eof"):
                rendered = render_targeted_reference_section(
                    "# Sample\n\n## Targeted References\n\n- stale",
                    contracts,
                    "sample",
                )
                self.assertTrue(rendered.endswith("\n"))
                self.assertFalse(rendered.endswith("\n\n"))
                self.assertEqual(
                    eof_lines,
                    registry_targeted_reference_projection_line_count(rendered),
                )
                self.assertNotEqual(
                    rendered,
                    strip_registry_targeted_reference_projection(rendered),
                )

            with self.subTest(shape=label, position="before-h2"):
                rendered = render_targeted_reference_section(
                    "# Sample\n\n## Targeted References\n\n- stale\n## Next\n\nDecision.\n",
                    contracts,
                    "sample",
                )
                prefix, suffix = rendered.split("## Next", 1)
                self.assertTrue(prefix.endswith("\n\n"))
                self.assertFalse(prefix.endswith("\n\n\n"))
                self.assertEqual("\n\nDecision.\n", suffix)
                self.assertEqual(
                    h2_lines,
                    registry_targeted_reference_projection_line_count(rendered),
                )
                self.assertNotEqual(
                    rendered,
                    strip_registry_targeted_reference_projection(rendered),
                )

    def test_generic_jit_role_templates_are_rejected(self) -> None:
        base = {
            "path": "references/checklist.md",
            "type": "decision-checklist",
            "load_when": "authorization changes need denied-path coverage",
            "do_not_load_when": "no authorization boundary changes",
            "required_by": ["analysis-agent"],
            "required_output": ["checklist-result"],
        }
        for load_when in (
            "cache closure needs the checklist",
            "cache claims need evidence patterns",
            "cache decisions need benchmarks and patterns",
        ):
            with self.subTest(load_when=load_when), self.assertRaisesRegex(
                ValidationProblem, "forbidden generic role template"
            ):
                reference_contracts(
                    [{**base, "load_when": load_when}], "sample.reference_index"
                )
        with self.assertRaisesRegex(ValidationProblem, "real anti-condition"):
            reference_contracts(
                [
                    {
                        **base,
                        "do_not_load_when": "cache root already closes triggered risks",
                    }
                ],
                "sample.reference_index",
            )

    def test_mechanical_and_malformed_jit_conditions_are_rejected(self) -> None:
        base = {
            "path": "references/checklist.md",
            "type": "decision-checklist",
            "load_when": "cache invalidation failures need denied-path coverage",
            "do_not_load_when": "no cache correctness path is affected",
            "required_by": ["analysis-agent"],
            "required_output": ["checklist-result"],
        }
        cases = (
            "patterns: cache keys leaves mechanism or failure-mode trade-offs",
            "checklist: cache keys needs boundary, failure, or negative-case coverage",
            "evidence: cache keys needs source, freshness, or negative-control proof",
            "no task-local cache decision is or tests cover the risk",
            "cache input missing leaves mechanism unresolved",
            "cache invalidation and needs boundary coverage",
            "evidence: or cache freshness changed",
        )
        for load_when in cases:
            with self.subTest(load_when=load_when), self.assertRaises(ValidationProblem):
                reference_contracts(
                    [{**base, "load_when": load_when}],
                    "sample.reference_index",
                )

    def test_foundation_owner_anchor_rejects_cross_owner_copy(self) -> None:
        contract = reference_contracts(
            [
                {
                    "path": "references/checklist.md",
                    "type": "decision-checklist",
                    "load_when": "payment settlement reconciliation failures need negative-path coverage",
                    "do_not_load_when": "no money movement or ledger state changes",
                    "required_by": ["analysis-agent"],
                    "required_output": ["checklist-result"],
                }
            ],
            "cache-design.reference_index",
            owner="cache-design",
        )[0]
        self.assertFalse(
            reference_contract_has_owner_anchor(
                contract,
                "cache-design",
                "cache keys TTL invalidation stampede stale reads hot keys source load",
            )
        )

    def test_foundation_owner_anchor_rejects_cross_owner_skip(self) -> None:
        contract = reference_contracts(
            [
                {
                    "path": "references/checklist.md",
                    "type": "decision-checklist",
                    "load_when": "cache staleness and hot-key failures need negative-path coverage",
                    "do_not_load_when": "no money movement or ledger state changes",
                    "required_by": ["analysis-agent"],
                    "required_output": ["checklist-result"],
                }
            ],
            "cache-design.reference_index",
            owner="cache-design",
        )[0]
        self.assertFalse(
            reference_contract_has_owner_anchor(
                contract,
                "cache-design",
                "cache keys TTL invalidation stampede stale reads hot keys source load",
            )
        )

    def test_domain_neighbor_anti_triggers_match_all_three_surfaces(self) -> None:
        registry = load_yaml_file(ROOT / "src/registry/domain-skills.yaml")
        for entry in registry["domain_skills"]:
            skill_file = ROOT / entry["path"] / "SKILL.md"
            _metadata, _raw, body = parse_frontmatter(skill_file)
            contracts = reference_contracts(
                entry["reference_index"],
                f"{entry['name']}.reference_index",
                owner=entry["name"],
            )
            with self.subTest(owner=entry["name"]):
                errors = DOMAIN_VALIDATOR._neighbor_anti_errors(
                    entry, body, contracts, str(skill_file.relative_to(ROOT))
                )
                self.assertEqual(
                    [],
                    errors,
                )

        payment = next(
            entry
            for entry in registry["domain_skills"]
            if entry["name"] == "payment-trading-extension"
        )
        payment_skill = ROOT / payment["path"] / "SKILL.md"
        _metadata, _raw, payment_body = parse_frontmatter(payment_skill)
        payment_contracts = reference_contracts(
            payment["reference_index"],
            "payment-trading-extension.reference_index",
            owner="payment-trading-extension",
        )
        mutation_specs = {
            "price": (
                (
                    "references/financial-role-and-state-authority.md",
                    "price display",
                    "quote display",
                ),
                (
                    "references/market-data-and-trading-risk-controls.md",
                    "price-sensitive execution",
                    "quote-sensitive execution",
                ),
            ),
            "ordinary order": (
                (
                    "references/financial-role-and-state-authority.md",
                    "ordinary orders",
                    "routine requests",
                ),
            ),
            "fund": (
                (
                    "references/financial-role-and-state-authority.md",
                    "funds",
                    "monetary value",
                ),
            ),
            "execution state": (
                (
                    "references/financial-role-and-state-authority.md",
                    "execution state",
                    "completion status",
                ),
            ),
        }
        payment_context = str(payment_skill.relative_to(ROOT))
        for marker, replacements in mutation_specs.items():
            mutated_contracts = [dict(contract) for contract in payment_contracts]
            for path, old, new in replacements:
                contract = next(
                    contract
                    for contract in mutated_contracts
                    if contract["path"] == path
                )
                self.assertEqual(1, contract["do_not_load_when"].count(old))
                contract["do_not_load_when"] = contract["do_not_load_when"].replace(
                    old, new
                )
            with self.subTest(payment_missing_named_reference_marker=marker):
                self.assertEqual(
                    [
                        f"{payment_context}: named reference do_not_load_when must "
                        f"preserve neighboring anti-trigger marker {marker!r}"
                    ],
                    DOMAIN_VALIDATOR._neighbor_anti_errors(
                        payment,
                        payment_body,
                        mutated_contracts,
                        payment_context,
                    ),
                )

        ai = next(
            entry
            for entry in registry["domain_skills"]
            if entry["name"] == "ai-product-extension"
        )
        _metadata, _raw, ai_body = parse_frontmatter(ROOT / ai["path"] / "SKILL.md")
        ai_contracts = reference_contracts(
            ai["reference_index"], "ai-product-extension.reference_index"
        )
        missing_router_boundary = {
            **ai,
            "anti_trigger_signals": ["static algorithm without a model decision"],
        }
        errors = DOMAIN_VALIDATOR._neighbor_anti_errors(
            missing_router_boundary,
            ai_body,
            ai_contracts,
            "ai-product-extension",
        )
        self.assertTrue(
            any("registry anti_trigger_signals" in error and "ordinary search" in error for error in errors),
            errors,
        )

    def test_domain_neighbor_markers_require_whole_words_on_each_surface(self) -> None:
        cases = (
            (
                "payment-trading-extension",
                "fund",
                "price display or ordinary orders with refunds and funding but no execution state",
                ("fund", "funds"),
            ),
            (
                "low-level-systems-extension",
                "os",
                "those diagnostic checks across OSes lack a native ABI or resource boundary",
                ("OS",),
            ),
        )
        for owner, marker, decoy, valid_forms in cases:
            for term in ("", *valid_forms):
                with self.subTest(owner=owner, term=term):
                    text = f"{decoy}. {term}".strip()
                    errors = DOMAIN_VALIDATOR._neighbor_anti_errors(
                        {"name": owner, "anti_trigger_signals": [text]},
                        f"## Do Not Use\n\n{text}",
                        [{"path": "references/scope.md", "do_not_load_when": text}],
                        owner,
                    )
                    expected = [] if term else [
                        f"{owner}: {surface} must preserve neighboring anti-trigger marker {marker!r}"
                        for surface in (
                            "registry anti_trigger_signals",
                            "root Do Not Use",
                            "named reference do_not_load_when",
                        )
                    ]
                    self.assertEqual(expected, errors)

    def test_domain_neighbor_anti_trigger_topology_cannot_be_masked(self) -> None:
        registry = load_yaml_file(ROOT / "src/registry/domain-skills.yaml")
        web3 = next(
            entry
            for entry in registry["domain_skills"]
            if entry["name"] == "web3-product-extension"
        )
        _metadata, _raw, web3_body = parse_frontmatter(
            ROOT / web3["path"] / "SKILL.md"
        )
        web3_contracts = reference_contracts(
            web3["reference_index"],
            "web3-product-extension.reference_index",
            owner="web3-product-extension",
        )

        missing_root_marker = web3_body.replace(
            "hash or signature terminology alone",
            "terminology alone",
        )
        errors = DOMAIN_VALIDATOR._neighbor_anti_errors(
            web3,
            missing_root_marker,
            web3_contracts,
            "web3-product-extension",
        )
        self.assertTrue(
            any("root Do Not Use" in error and "hash" in error for error in errors),
            errors,
        )

        load_when_mask = []
        for index, contract in enumerate(web3_contracts):
            load_when_mask.append(
                {
                    **contract,
                    "load_when": (
                        "hash signature chain custody " + contract["load_when"]
                        if index == 0
                        else contract["load_when"]
                    ),
                    "do_not_load_when": "unrelated ordinary application behavior",
                }
            )
        errors = DOMAIN_VALIDATOR._neighbor_anti_errors(
            web3,
            web3_body,
            load_when_mask,
            "web3-product-extension",
        )
        self.assertTrue(
            any(
                "named reference do_not_load_when" in error and "hash" in error
                for error in errors
            ),
            errors,
        )

        ai = next(
            entry
            for entry in registry["domain_skills"]
            if entry["name"] == "ai-product-extension"
        )
        _metadata, _raw, ai_body = parse_frontmatter(ROOT / ai["path"] / "SKILL.md")
        ai_contracts = reference_contracts(
            ai["reference_index"],
            "ai-product-extension.reference_index",
            owner="ai-product-extension",
        )
        legacy_checklist = [
            {
                **contract,
                "do_not_load_when": "model decision",
            }
            for contract in ai_contracts
        ] + [
            {
                "path": "references/named-neighbor.md",
                "do_not_load_when": "static algorithm ordinary search model decision",
            }
        ]
        errors = DOMAIN_VALIDATOR._neighbor_anti_errors(
            ai,
            ai_body,
            legacy_checklist,
            "ai-product-extension",
        )
        self.assertTrue(
            any(
                "checklist do_not_load_when" in error and "ordinary search" in error
                for error in errors
            ),
            errors,
        )

    def test_foundation_decision_checklists_fit_readability_and_size_contract(
        self,
    ) -> None:
        registry = load_yaml_file(ROOT / "src/registry/foundation-skills.yaml")
        checked: list[str] = []
        violations: list[tuple[str, str, int]] = []
        for entry in registry["foundation_skills"]:
            contracts = reference_contracts(
                entry["reference_index"],
                f"foundation-skills.yaml:{entry['name']}.reference_index",
                owner=entry["name"],
            )
            for contract in contracts:
                if contract["type"] != "decision-checklist":
                    continue
                path = ROOT / entry["path"] / contract["path"]
                relative = path.relative_to(ROOT).as_posix()
                checked.append(relative)
                violations.extend(
                    (relative, kind, value)
                    for kind, value in _foundation_checklist_violations(
                        path.read_text(encoding="utf-8"),
                        relative,
                    )
                )

        self.assertTrue(checked)
        self.assertEqual(len(checked), len(set(checked)))
        self.assertEqual([], violations)

    def test_foundation_decision_checklist_gate_has_negative_controls(self) -> None:
        long_rule = "# Checklist\n\n- Preserve " + " ".join(
            f"word{index}" for index in range(33)
        ) + ".\n"
        self.assertIn(
            "tighten",
            _raw_readability_bands(long_rule, "negative-tighten.md"),
        )
        compound_rule = "# Checklist\n\n- Record the source. Verify the result.\n"
        over_line_budget = "\n".join(
            ["# Targeted", *(f"Line {index}" for index in range(60))]
        )
        over_item_budget = "# Checklist\n\n" + "\n".join(
            f"- Verify case {index}." for index in range(16)
        )
        cases = {
            "compound": compound_rule,
            "line-budget": over_line_budget,
            "decision-items": over_item_budget,
        }
        for expected, markdown in cases.items():
            with self.subTest(expected=expected):
                self.assertIn(
                    expected,
                    {
                        kind
                        for kind, _value in _foundation_checklist_violations(
                            markdown,
                            f"negative-{expected}.md",
                        )
                    },
                )
        at_line_limit = "\n".join(
            ["# Targeted", *(f"Line {index}" for index in range(59))]
        )
        self.assertNotIn(
            "line-budget",
            {
                kind
                for kind, _value in _foundation_checklist_violations(
                    at_line_limit,
                    "positive-60-lines.md",
                )
            },
        )

        split_valid = "# Checklist\n\n## Custody Controls\n\n" + "\n".join(
            f"- Verify custody case {index}." for index in range(8)
        ) + "\n\n## Settlement Controls\n\n" + "\n".join(
            f"- Verify settlement case {index}." for index in range(8)
        )
        split_generic = "# Checklist\n\n## Section 1\n\n" + "\n".join(
            f"- Verify first case {index}." for index in range(8)
        ) + "\n\n## More\n\n" + "\n".join(
            f"- Verify second case {index}." for index in range(8)
        )
        repeated = "# Checklist\n\n## Custody Controls\n\n" + "\n".join(
            f"- Verify first case {index}." for index in range(8)
        ) + "\n\n## custody-controls\n\n" + "\n".join(
            f"- Verify second case {index}." for index in range(8)
        )
        valid_kinds = {
            kind
            for kind, _value in _foundation_checklist_violations(
                split_valid, "positive-section-split.md"
            )
        }
        generic_kinds = {
            kind
            for kind, _value in _foundation_checklist_violations(
                split_generic, "negative-generic-section.md"
            )
        }
        repeated_kinds = {
            kind
            for kind, _value in _foundation_checklist_violations(
                repeated, "negative-repeated-section.md"
            )
        }
        self.assertNotIn("decision-items", valid_kinds)
        self.assertIn("decision-section-heading", generic_kinds)
        self.assertIn("decision-items", repeated_kinds)

    def test_foundation_evidence_patterns_fit_readability_and_size_contract(
        self,
    ) -> None:
        registry = load_yaml_file(ROOT / "src/registry/foundation-skills.yaml")
        checked: list[str] = []
        violations: list[tuple[str, str, int]] = []
        for entry in registry["foundation_skills"]:
            contracts = reference_contracts(
                entry["reference_index"],
                f"foundation-skills.yaml:{entry['name']}.reference_index",
                owner=entry["name"],
            )
            for contract in contracts:
                if contract["type"] != "evidence-pattern":
                    continue
                path = ROOT / entry["path"] / contract["path"]
                relative = path.relative_to(ROOT).as_posix()
                checked.append(relative)
                violations.extend(
                    (relative, kind, value)
                    for kind, value in _foundation_evidence_pattern_violations(
                        path.read_text(encoding="utf-8"),
                        relative,
                    )
                )

        self.assertTrue(checked)
        self.assertEqual(len(checked), len(set(checked)))
        self.assertEqual([], violations)

    def test_foundation_evidence_pattern_gate_has_negative_controls(self) -> None:
        long_rule = "# Evidence\n\n- Preserve " + " ".join(
            f"word{index}" for index in range(33)
        ) + ".\n"
        self.assertIn(
            "tighten",
            _raw_readability_bands(long_rule, "negative-evidence-tighten.md"),
        )
        compound_rule = "# Evidence\n\n- Record the source. Verify the result.\n"
        over_line_budget = "\n".join(
            ["# Evidence", *(f"Line {index}" for index in range(60))]
        )
        cases = {
            "compound": compound_rule,
            "line-budget": over_line_budget,
        }
        for expected, markdown in cases.items():
            with self.subTest(expected=expected):
                self.assertIn(
                    expected,
                    {
                        kind
                        for kind, _value in _foundation_evidence_pattern_violations(
                            markdown,
                            f"negative-evidence-{expected}.md",
                        )
                    },
                )

        at_line_limit = "\n".join(
            ["# Evidence", *(f"Line {index}" for index in range(59))]
        )
        self.assertNotIn(
            "line-budget",
            {
                kind
                for kind, _value in _foundation_evidence_pattern_violations(
                    at_line_limit,
                    "positive-evidence-60-lines.md",
                )
            },
        )

    def test_foundation_evidence_patterns_preserve_high_risk_semantic_anchors(
        self,
    ) -> None:
        semantic_window_sizes = {
            (
                "api-contract-design",
                "references/evidence-patterns.md",
            ): 2,
            (
                "dependency-vulnerability-scanning",
                "references/evidence-patterns.md",
            ): 3,
        }
        anchors = {
            (
                "acceptance-standard-definition",
                "references/evidence-patterns.md",
            ): ((
                "accountable owner or review artifact",
                "evidence freshness",
                "evidence proves",
                "non-proofs",
                "recommended next step",
            ),),
            (
                "api-contract-design",
                "references/evidence-patterns.md",
            ): ((
                "record its source",
                "consumer scope",
                "proof limit",
                "residual-risk owner",
                "evidence-producing reports or artifacts",
                "preserve identifying fields",
            ),),
            (
                "dependency-vulnerability-scanning",
                "references/evidence-patterns.md",
            ): ((
                "external or credential-sensitive",
                "bounded approved credentials",
                "when required",
                "redaction",
                "registry boundary",
                "artifact owner",
            ),),
            (
                "documentation-generation",
                "references/evidence-patterns.md",
            ): (
                (
                    "secret/PII/private-topology check",
                    "safe placeholders",
                    "redaction rule",
                    "residual exposure owner if partial",
                ),
                (
                    "secret, PII and private topology checks",
                    "pre-sanitized summary limited to status, counts and sanitized locations",
                ),
                (
                    "external or credential-scoped",
                    "restrict inputs to authorized, pre-sanitized evidence",
                    "approved host or connector handles authentication within the authorized scope",
                    "do not request, retrieve, handle or reproduce credential values",
                    "scope, timestamp, redaction and owner",
                ),
            ),
            (
                "secret-configuration-security",
                "references/evidence-patterns.md",
            ): (
                (
                    "raw values out of prompts",
                    "retained scanner output",
                    "transformation-aware redaction",
                    "representative secret-bearing shapes",
                    "downstream sinks",
                ),
                (
                    "strong evidence is current",
                    "owner-attributed",
                    "missing scope/path/redaction/consumer/recovery/permission evidence",
                    "raw secrets",
                    "unsafe rollback",
                    "unredacted output",
                    "approval substituted for no-leak proof",
                ),
            ),
            (
                "message-queue-design",
                "references/evidence-patterns.md",
            ): ((
                "authorized topic or queue scope",
                "stop condition",
                "pause or rollback path",
                "payload redaction",
                "bounded window",
                "allowed message class",
            ),),
            (
                "shell-cli-professional-usage",
                "references/evidence-patterns.md",
            ): ((
                "displayed commands",
                "executed argv",
                "run's shell",
                "working directory",
                "omits or redacts",
                "expanded secrets",
                "credential-bearing environment",
            ),),
        }
        registry = load_yaml_file(ROOT / "src/registry/foundation-skills.yaml")
        entries = {entry["name"]: entry for entry in registry["foundation_skills"]}
        for (owner, reference_path), groups in anchors.items():
            path = ROOT / entries[owner]["path"] / reference_path
            units = _reference_semantic_units(path.read_text(encoding="utf-8"))
            for group in groups:
                expected = tuple(term.casefold() for term in group)
                with self.subTest(owner=owner, anchor=expected[0]):
                    _assert_unique_contiguous_semantic_window(
                        self,
                        units,
                        group,
                        window_size=semantic_window_sizes.get(
                            (owner, reference_path),
                            1,
                        ),
                    )

            if owner == "secret-configuration-security":
                # The provider scope and its four adjacent controls form one rule.
                _assert_unique_contiguous_semantic_window(
                    self,
                    units,
                    (
                        "provider/API read",
                        "authorized owner",
                        "least privilege and bounded scope",
                        "redaction and a retention boundary",
                        "stop condition and a rollback/forward-fix boundary",
                    ),
                    window_size=5,
                )

    def test_professional_references_fit_readability_and_size_contract(
        self,
    ) -> None:
        registry = load_yaml_file(ROOT / "src/registry/professional-skills.yaml")
        self.assertEqual(27, len(registry["professional_skills"]))
        checked: list[str] = []
        violations: list[tuple[str, str, int]] = []
        for entry in registry["professional_skills"]:
            contracts = reference_contracts(
                entry["reference_index"],
                f"professional-skills.yaml:{entry['name']}.reference_index",
                owner=entry["name"],
            )
            for contract in contracts:
                path = ROOT / entry["path"] / contract["path"]
                relative = path.relative_to(ROOT).as_posix()
                markdown = path.read_text(encoding="utf-8")
                checked.append(relative)
                violations.extend(
                    (relative, kind, value)
                    for kind, value in _professional_reference_violations(
                        markdown,
                        relative,
                        contract["type"],
                    )
                )

        self.assertTrue(checked)
        self.assertEqual(len(checked), len(set(checked)))
        self.assertEqual([], violations)

    def test_professional_reference_gate_has_negative_controls(self) -> None:
        long_rule = "# Reference\n\n- Preserve " + " ".join(
            f"word{index}" for index in range(33)
        ) + ".\n"
        self.assertIn(
            "tighten",
            _raw_readability_bands(long_rule, "negative-professional-tighten.md"),
        )
        compound_rule = "# Reference\n\n- Record the source. Verify the result.\n"
        over_line_budget = "\n".join(
            ["# Reference", *(f"Line {index}" for index in range(60))]
        )
        cases = {
            "compound": compound_rule,
            "line-budget": over_line_budget,
        }
        for expected, markdown in cases.items():
            with self.subTest(expected=expected):
                self.assertIn(
                    expected,
                    {
                        kind
                        for kind, _value in _professional_reference_violations(
                            markdown,
                            f"negative-professional-{expected}.md",
                            "targeted",
                        )
                    },
                )

        at_line_limit = "\n".join(
            ["# Reference", *(f"Line {index}" for index in range(59))]
        )
        self.assertNotIn(
            "line-budget",
            {
                kind
                for kind, _value in _professional_reference_violations(
                    at_line_limit,
                    "positive-professional-60-lines.md",
                    "targeted",
                )
            },
        )

        over_targeted_limit = at_line_limit + "\nLine 59"
        self.assertIn(
            "line-budget",
            {
                kind
                for kind, _value in _professional_reference_violations(
                    over_targeted_limit,
                    "negative-professional-61-lines.md",
                    "targeted",
                )
            },
        )

        at_mode_contract_limit = "\n".join(
            ["# Reference", *(f"Line {index}" for index in range(79))]
        )
        self.assertNotIn(
            "line-budget",
            {
                kind
                for kind, _value in _professional_reference_violations(
                    at_mode_contract_limit,
                    "positive-professional-mode-contract-80-lines.md",
                    "mode-contract",
                )
            },
        )
        over_mode_contract_limit = at_mode_contract_limit + "\nLine 79"
        self.assertIn(
            "line-budget",
            {
                kind
                for kind, _value in _professional_reference_violations(
                    over_mode_contract_limit,
                    "negative-professional-mode-contract-81-lines.md",
                    "mode-contract",
                )
            },
        )

    def test_professional_references_preserve_high_risk_semantic_anchors(
        self,
    ) -> None:
        anchors = {
            (
                "task-dag-planner",
                "references/task-contract-patterns.md",
            ): ((
                "requires a concrete downstream blocker",
                "required artifacts",
                "schema or data availability",
                "release order",
                "nonblocking sequence preferences",
            ),),
            (
                "architecture-impact-reviewer",
                "references/consumer-and-data-impact.md",
            ): ((
                "public or indirect consumers",
                "authoritative data ownership",
                "known/unknown consumers",
                "data-owner delta",
                "compatibility/versioning or migration need",
                "rollout boundary",
                "evidence for preserved behavior",
            ),),
            (
                "backend-change-builder",
                "references/backend-output-and-gates.md",
            ): (
                (
                    "partial success threatens an invariant",
                    "commit boundary",
                    "effect visibility",
                    "transaction/compensation evidence",
                ),
                (
                    "failure-path proof of atomicity or recovery",
                    "actual boundaries",
                    "reversibility",
                ),
                (
                    "supported ordering",
                    "preserves the invariant",
                    "exposes partial success",
                ),
            ),
            (
                "backend-change-builder",
                "references/professional-modes.md",
            ): (
                (
                    "accepted finding or verified failure mechanism",
                    "affected acceptance",
                    "target path",
                    "assigned repair",
                ),
                (
                    "recurrence is credible",
                    "bounded sibling/caller/contract scope",
                    "results and exclusions",
                    "omit same-pattern claims",
                ),
            ),
            (
                "backend-change-builder",
                "references/proactive-triggers.md",
            ): (
                (
                    "state-plus-event publication",
                    "external call",
                    "partially complete",
                ),
                (
                    "atomic boundary",
                    "commit/effect order",
                    "explicit partial-success behavior",
                    "failure case",
                ),
            ),
            (
                "security-privacy-gate",
                "references/security-output-and-gates.md",
            ): (
                (
                    "controlled source or authority",
                    "protected asset",
                    "reachable sink",
                    "security delta",
                ),
                (
                    "privacy delta",
                    "accepted purpose and lifecycle obligation",
                    "actual processing and consequences",
                ),
                (
                    "sink-specific neutralization",
                    "hostile sql",
                    "shell",
                    "fetch",
                    "prompt",
                    "retrieval",
                    "tool paths",
                ),
                (
                    "risky tool execution",
                    "authority",
                    "isolation",
                    "recovery",
                    "redaction evidence",
                ),
                (
                    "inspected assets",
                    "current negative evidence",
                    "proof limits",
                    "residual exposure",
                ),
            ),
            (
                "security-privacy-gate",
                "references/evidence-patterns.md",
            ): (
                (
                    "dependency, supply-chain, or iac/cloud change",
                    "scanner or policy command",
                    "effective permission or exposure diff",
                    "rollback path",
                    "exception owner",
                ),
                (
                    "tool actions",
                    "allowed and denied actions",
                    "caller authority and permitted effects",
                    "action class, allowlist or sandbox",
                    "redaction for sensitive output",
                ),
                (
                    "retrieval",
                    "caller can read returned records",
                    "unauthorized record stays excluded",
                ),
                (
                    "model input or output",
                    "untrusted prompts cannot authorize actions or expose protected data",
                    "output validation before a downstream consumer",
                ),
                (
                    "exact proof scope",
                    "material unproven boundary",
                    "untested prompts",
                    "production-only iam inheritance",
                ),
            ),
            (
                "reliability-observability-gate",
                "references/reliability-output-and-gates.md",
            ): ((
                "freshness semantics",
                "material user-visible state",
                "recovery or reconciliation evidence",
                "silent staleness is not availability",
            ),),
            (
                "delivery-release-gate",
                "references/delivery-output-and-gates.md",
            ): (
                (
                    "infrastructure",
                    "desired/effective diff",
                    "state/sync/drift",
                    "hooks/crds",
                    "blast radius",
                    "containment/recovery",
                    "iac",
                    "helm",
                    "kubernetes",
                    "gitops",
                ),
                (
                    "effective infrastructure change",
                    "inspect diff",
                    "state/drift",
                    "blast radius",
                    "containment",
                ),
                (
                    "hotfix or regulated release",
                    "mitigation/resolution owner and signal",
                    "policy-triggered approval",
                    "provenance/audit",
                    "retention",
                    "exception",
                    "claim binding",
                    "unproven risk",
                ),
                (
                    "triggered incident/regulatory evidence",
                    "source evidence",
                    "fixed roles or artifacts",
                ),
            ),
            (
                "delivery-release-gate",
                "references/release-evidence-patterns.md",
            ): (
                (
                    "helm, kubernetes, or iac",
                    "rendered diff or plan",
                    "state lock or gitops sync status",
                    "rollback scope",
                    "drift check",
                    "unowned external state",
                ),
                (
                    "incident release",
                    "who owns each incident role",
                    "who communicates with customers",
                    "mitigation from resolution",
                ),
                (
                    "incident or regulated release",
                    "approval",
                    "deployment audit event",
                    "retention owner",
                    "date the release evidence",
                ),
            ),
            (
                "ai-code-review-refactor",
                "references/review-output-and-gates.md",
            ): ((
                "current evidence",
                "acceptance gap",
                "reachable impact",
                "missing proof",
            ),),
            (
                "change-documentation-gate",
                "references/documentation-output-and-gates.md",
            ): ((
                "api or schema documentation surface",
                "public shape",
                "error model",
                "applicable rate limits",
                "generated-client impact",
                "deprecation policy",
                "final source and contract tests",
            ),),
            (
                "change-documentation-gate",
                "references/evidence-patterns.md",
            ): (
                (
                    "public/private boundary",
                    "redaction rule",
                    "sensitive detail scan",
                    "approval owner",
                    "retained evidence path",
                ),
                (
                    "pre-sanitized disclosure summary",
                    "limited to status, counts and sanitized locations",
                    "missing or unsafe evidence as unverified",
                ),
            ),
        }
        registry = load_yaml_file(ROOT / "src/registry/professional-skills.yaml")
        entries = {entry["name"]: entry for entry in registry["professional_skills"]}
        for (owner, reference_path), groups in anchors.items():
            path = ROOT / entries[owner]["path"] / reference_path
            units = _reference_semantic_units(path.read_text(encoding="utf-8"))
            for group in groups:
                expected = tuple(term.casefold() for term in group)
                with self.subTest(owner=owner, anchor=expected[0]):
                    self.assertEqual(
                        1,
                        sum(
                            all(term in unit for term in expected)
                            for unit in units
                        ),
                    )
                    missing_anchor = [
                        unit.replace(expected[0], "", 1) for unit in units
                    ]
                    self.assertEqual(
                        0,
                        sum(
                            all(term in unit for term in expected)
                            for unit in missing_anchor
                        ),
                    )

    def test_foundation_benchmark_patterns_fit_readability_and_size_contract(
        self,
    ) -> None:
        registry = load_yaml_file(ROOT / "src/registry/foundation-skills.yaml")
        self.assertEqual(157, len(registry["foundation_skills"]))
        checked: list[str] = []
        violations: list[tuple[str, str, int]] = []
        for entry in registry["foundation_skills"]:
            contracts = reference_contracts(
                entry["reference_index"],
                f"foundation-skills.yaml:{entry['name']}.reference_index",
                owner=entry["name"],
            )
            for contract in contracts:
                if contract["type"] != "benchmark-pattern":
                    continue
                path = ROOT / entry["path"] / contract["path"]
                relative = path.relative_to(ROOT).as_posix()
                markdown = path.read_text(encoding="utf-8")
                checked.append(relative)
                violations.extend(
                    (relative, kind, value)
                    for kind, value in _foundation_benchmark_pattern_violations(
                        markdown,
                        relative,
                    )
                )

        self.assertTrue(checked)
        self.assertEqual(len(checked), len(set(checked)))
        self.assertEqual([], violations)

    def test_foundation_benchmark_gate_has_negative_controls(self) -> None:
        long_rule = "# Benchmark\n\n- Preserve " + " ".join(
            f"word{index}" for index in range(33)
        ) + ".\n"
        self.assertIn(
            "tighten",
            _raw_readability_bands(long_rule, "negative-benchmark-tighten.md"),
        )
        compound_rule = "# Benchmark\n\n- Record the source. Verify the result.\n"
        over_line_budget = "\n".join(
            ["# Benchmark", *(f"Line {index}" for index in range(60))]
        )
        cases = {
            "compound": compound_rule,
            "line-budget": over_line_budget,
        }
        for expected, markdown in cases.items():
            with self.subTest(expected=expected):
                self.assertIn(
                    expected,
                    {
                        kind
                        for kind, _value in _foundation_benchmark_pattern_violations(
                            markdown,
                            f"negative-benchmark-{expected}.md",
                        )
                    },
                )

        at_line_limit = "\n".join(
            ["# Benchmark", *(f"Line {index}" for index in range(59))]
        )
        self.assertNotIn(
            "line-budget",
            {
                kind
                for kind, _value in _foundation_benchmark_pattern_violations(
                    at_line_limit,
                    "positive-benchmark-60-lines.md",
                )
            },
        )

    def test_foundation_benchmarks_preserve_high_risk_semantic_anchors(
        self,
    ) -> None:
        semantic_window_sizes = {
            (
                "dto-schema-design",
                "references/benchmarks-and-patterns.md",
            ): 4,
            (
                "transaction-consistency",
                "references/benchmarks-and-patterns.md",
            ): 3,
        }
        anchors = {
            (
                "user-role-identification",
                "references/benchmarks-and-patterns.md",
            ): ((
                "discovery or ux inputs",
                "do not treat them as authorization authority",
                "trusted policy inputs",
                "server-side enforcement",
            ),),
            (
                "state-machine-modeling",
                "references/benchmarks-and-patterns.md",
            ): ((
                "authoritative domain or policy transition contract",
                "deny origins or targets absent from that contract",
                "unsearched producers and migration scripts as proof limits",
            ),),
            (
                "dto-schema-design",
                "references/benchmarks-and-patterns.md",
            ): ((
                "exclude credentials, secrets, tokens, and api keys from external dtos",
                "explicitly issues, recovers, or exchanges them",
                "authorized, purpose-bound, minimized one-time delivery",
                "forbid logging, caching, and uncontrolled replay",
                "scope, expiry, rotation, and recovery lifecycle",
            ),),
            (
                "data-migration-design",
                "references/benchmarks-and-patterns.md",
            ): ((
                "rows that still require migration",
                "concurrent writers merge or dual-write",
                "does not establish production lock, lag, or capacity safety",
            ),),
            (
                "permission-boundary-modeling",
                "references/benchmarks-and-patterns.md",
            ): ((
                "authoritative decision before the protected disclosure or effect",
                "each reachable path",
                "actual architecture and bypass analysis",
            ),),
            (
                "form-validation-design",
                "references/benchmarks-and-patterns.md",
            ): ((
                "explicit product need",
                "state-management-design plus security-privacy-gate ownership",
                "bind user/tenant scope",
                "prove purge on submit/cancel/expiry/logout or identity switch",
            ),),
            (
                "transaction-consistency",
                "references/benchmarks-and-patterns.md",
            ): (
                (
                    "remote call while locked",
                    "invariant requires a held transaction or lock",
                    "bounded latency/timeout",
                    "duplicate call",
                    "rollback",
                ),
                (
                    "remote success before commit",
                    "effect is identifiable and repairable",
                    "local-rollback recovery",
                    "replay safety",
                    "cancellation, compensation, or reconciliation",
                ),
            ),
            (
                "cache-design",
                "references/benchmarks-and-patterns.md",
            ): (
                (
                    "hot keys, synchronized expiry, restart/failover, or cross-pod concurrency",
                    "topology-appropriate outcome",
                    "coalescing, a lease, early refresh, stagger/jitter, stale fallback, warm-up, or origin limiting",
                ),
                (
                    "attacker-controlled or high-cardinality misses",
                    "normalization, admission/rate control, bounded negative caching, or an existence filter",
                    "legitimate key set, false-result behavior, and recovery needs determine the choice",
                ),
            ),
            (
                "consumer-impact-analysis",
                "references/benchmarks-and-patterns.md",
            ): (
                (
                    "structure, meaning, validation, defaults, errors, timing and ordering",
                    "persistence, rollback, generated output and retained data or messages",
                ),
                (
                    "old-producer/new-consumer",
                    "new-producer/old-consumer",
                    "configured shape and reader/writer mode",
                    "separately prove semantics and rollout order",
                ),
            ),
            (
                "skill-efficacy-benchmark",
                "references/benchmarks-and-patterns.md",
            ): ((
                "static validators prove the represented cases, not unrepresented ones",
                "small samples do not estimate population catch rate",
                "token proxies are not live usage",
                "reports and builds do not prove real-host startup, wall-clock performance, production accuracy, or installed user experience",
            ),),
        }
        registry = load_yaml_file(ROOT / "src/registry/foundation-skills.yaml")
        entries = {entry["name"]: entry for entry in registry["foundation_skills"]}
        for (owner, reference_path), groups in anchors.items():
            path = ROOT / entries[owner]["path"] / reference_path
            units = _reference_semantic_units(path.read_text(encoding="utf-8"))
            for group in groups:
                expected = tuple(term.casefold() for term in group)
                with self.subTest(owner=owner, anchor=expected[0]):
                    _assert_unique_contiguous_semantic_window(
                        self,
                        units,
                        group,
                        window_size=semantic_window_sizes.get(
                            (owner, reference_path),
                            1,
                        ),
                    )

    def test_foundation_decision_checklists_preserve_semantic_anchor_groups(
        self,
    ) -> None:
        anchors = {
            "code-clarity-maintainability": ((
                "inspected paths",
                "current diff or review",
                "separate artifact",
            ),),
            "controller-api-implementation": ((
                "transport boundary",
                "owning service contract",
                "trigger is absent",
                "triggered business",
                "decisions to their owners",
            ),),
            "domain-event-modeling": ((
                "producer",
                "rollback path",
                "validation evidence",
                "proves and does not prove",
                "residual-risk owner",
                "handoff boundary",
                "next professional gate",
            ),),
            "file-storage-processing": ((
                "manual review procedure",
                "final-edit freshness",
                "proves and does not prove",
                "rollback/containment path",
                "next handoff owner",
            ),),
            "form-validation-design": ((
                "frontend validation",
                "backend schema",
                "trusted server boundary",
                "mirror disclosure-safe ux hints",
                "without diverging or replacing",
            ),),
            "message-queue-design": (
                (
                    "schema evolution or replay",
                    "replay can outlive",
                    "duplicate-safe effects",
                    "without expired deduplication state",
                ),
                (
                    "select tests from paths triggered",
                    "applicable paths include",
                    "version-skew behavior",
                    "unverified production or provider limits",
                ),
            ),
            "testability-seam-design": ((
                "inventory reachable collaborators",
                "generated inputs, and dependency-graph overrides",
                "externally owned",
                "deliberately real boundaries",
                "unrelated seam types",
            ),),
            "version-compatibility": ((
                "api",
                "generated client surfaces",
                "stored data and behavior surfaces",
                "old/new coexistence or rollback",
                "unknown consumers or surfaces",
            ),),
        }
        registry = load_yaml_file(ROOT / "src/registry/foundation-skills.yaml")
        entries = {entry["name"]: entry for entry in registry["foundation_skills"]}
        for owner, groups in anchors.items():
            path = ROOT / entries[owner]["path"] / "references/checklist.md"
            units: list[str] = []
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.startswith("- "):
                    units.append(line[2:].casefold())
                elif line.startswith("  ") and units:
                    units[-1] += " " + line.strip().casefold()
                elif line.strip() and not line.startswith("#"):
                    units.append(line.strip().casefold())
            for group in groups:
                expected = tuple(term.casefold() for term in group)
                with self.subTest(owner=owner, anchor=expected[0]):
                    self.assertEqual(
                        1,
                        sum(
                            all(term in unit for term in expected)
                            for unit in units
                        ),
                    )
                    missing_anchor = [
                        unit.replace(expected[0], "", 1) for unit in units
                    ]
                    self.assertEqual(
                        0,
                        sum(
                            all(term in unit for term in expected)
                            for unit in missing_anchor
                        ),
                    )

    def test_foundation_targeted_and_template_references_fit_contract(
        self,
    ) -> None:
        registry = load_yaml_file(ROOT / "src/registry/foundation-skills.yaml")
        checked: list[str] = []
        violations: list[tuple[str, str, int]] = []
        for entry in registry["foundation_skills"]:
            contracts = reference_contracts(
                entry["reference_index"],
                f"foundation-skills.yaml:{entry['name']}.reference_index",
                owner=entry["name"],
            )
            for contract in contracts:
                reference_type = contract["type"]
                if reference_type not in {"targeted", "template"}:
                    continue
                path = ROOT / entry["path"] / contract["path"]
                relative = path.relative_to(ROOT).as_posix()
                markdown = path.read_text(encoding="utf-8")
                checked.append(relative)
                violations.extend(
                    (relative, kind, value)
                    for kind, value in _foundation_targeted_or_template_violations(
                        markdown,
                        relative,
                        reference_type,
                    )
                )

        self.assertTrue(checked)
        self.assertEqual(len(checked), len(set(checked)))
        self.assertEqual([], violations)

    def test_foundation_targeted_and_template_gate_has_negative_controls(
        self,
    ) -> None:
        long_rule = "# Reference\n\n- Preserve " + " ".join(
            f"word{index}" for index in range(33)
        ) + ".\n"
        compound_rule = "# Reference\n\n- Record the source. Verify the result.\n"
        for reference_type in ("targeted", "template"):
            with self.subTest(reference_type=reference_type, finding="tighten"):
                self.assertIn(
                    "tighten",
                    _raw_readability_bands(
                        long_rule,
                        f"negative-{reference_type}-tighten.md",
                    ),
                )
            with self.subTest(reference_type=reference_type, finding="compound"):
                self.assertIn(
                    "compound",
                    {
                        kind
                        for kind, _value in (
                            _foundation_targeted_or_template_violations(
                                compound_rule,
                                f"negative-{reference_type}-compound.md",
                                reference_type,
                            )
                        )
                    },
                )

        at_line_limit = "\n".join(
            ["# Targeted", *(f"Line {index}" for index in range(59))]
        )
        over_line_limit = at_line_limit + "\nLine 59"
        self.assertNotIn(
            "line-budget",
            {
                kind
                for kind, _value in _foundation_targeted_or_template_violations(
                    at_line_limit,
                    "positive-targeted-60-lines.md",
                    "targeted",
                )
            },
        )
        self.assertIn(
            "line-budget",
            {
                kind
                for kind, _value in _foundation_targeted_or_template_violations(
                    over_line_limit,
                    "negative-targeted-61-lines.md",
                    "targeted",
                )
            },
        )

    def test_foundation_targeted_and_template_semantic_anchor_groups(
        self,
    ) -> None:
        anchors = {
            (
                "agent-execution-discipline",
                "references/evidence-reuse-patterns.md",
            ): (
                ("same claim, scope, input identity, and mechanism",),
                ("source or provenance is missing",),
                ("two artifacts support incompatible results",),
                ("contradictory until their scope",),
                ("both artifact identities and unresolved relationship",),
                ("proof limit", "residual uncertainty"),
            ),
            (
                "task-context-selection",
                "references/context-selection-checklist.md",
            ): (
                ("source identity", "freshness basis", "decision use"),
                ("layer 3 skill or reference material", "named distinction"),
                ("exclude irrelevant, stale, and redundant context", "record omissions"),
                ("material state change", "freshness or decision use"),
                ("context-budget tradeoff", "residual uncertainty"),
            ),
            (
                "task-handoff-context",
                "references/task-context-checklist.md",
            ): (
                ("downstream consumer and purpose", "decision or next action"),
                ("decision-changing claim", "exact artifact", "latest diff"),
                ("fresh validation", "coverage and proof limits"),
                ("unresolved decisions", "constraints", "findings", "owner"),
                ("exclusions and omissions", "downstream impact"),
                ("staleness and reload triggers", "material artifact"),
                ("contradictory evidence", "needed to reconcile"),
                ("lossy transfer", "qualification", "proof limit"),
            ),
            (
                "task-dag-decomposition",
                "references/candidate-graph-evidence.md",
            ): (
                ("acceptance-linked outcome", "produced output"),
                ("data edge", "control edge", "contract edge", "order edge"),
                ("current source", "downstream blocker", "evidence-backed edge"),
                ("rejected edges", "nonblocking"),
                ("collision surfaces", "shared-write surfaces", "resource surfaces"),
                ("candidate critical path", "supported edges"),
                ("task durations", "common unit", "missing duration evidence"),
                ("dependency-only duration lower bound", "resource limits", "scheduling overhead"),
                ("parallel opportunity", "no path dependency"),
                ("cycles", "uncertainty"),
                ("proof limits", "residual risk", "consumer acceptance or rejection"),
            ),
            (
                "targeted-validation-selection",
                "references/repository-command-entry-evidence.md",
            ): (
                ("test, build, schema, lint, static-analysis", "generator entrypoints"),
                ("existing tests", "paths and behavior"),
                ("exact source path", "configuration key", "candidate command"),
                ("observable acceptance", "risk surface", "command coverage"),
                ("smallest-sufficient commands", "combined coverage"),
                ("repository source", "expected signal"),
                ("actual result when run", "freshness input/hash/time facts"),
                ("freshness values as facts", "execution instructions", "validation timing"),
                ("entrypoint is unavailable", "repository-defined fallback"),
                ("unavailable-entry fallback", "no supported command"),
                ("unverified scope", "proof limits", "residual risk"),
            ),
            (
                "repository-context-map",
                "references/validation-freshness-handoff.md",
            ): (
                "downstream implementation or review",
                "next owner",
                "validation limits",
                "residual risks",
                "known task-relevant rollback clue",
                "needed rollback clue is unavailable",
                "mark that gap instead of inventing one",
            ),
            (
                "skill-authoring-expert",
                "references/pressure-scenarios.md",
            ): (
                (
                    "strong rule bypassed as a small change",
                    "this is tiny",
                    "discipline does not apply",
                    "rule fires regardless of size",
                    "pressure case proves that behavior",
                ),
                (
                    "reference bloat into the body",
                    "keep it in the body for visibility",
                    "deep content uses a reference with a loading policy",
                    "body stays within its context budget",
                ),
            ),
        }
        registry = load_yaml_file(ROOT / "src/registry/foundation-skills.yaml")
        entries = {entry["name"]: entry for entry in registry["foundation_skills"]}
        for (owner, reference_path), raw_groups in anchors.items():
            groups = (
                raw_groups
                if isinstance(raw_groups[0], tuple)
                else (raw_groups,)
            )
            path = ROOT / entries[owner]["path"] / reference_path
            units = _reference_semantic_units(path.read_text(encoding="utf-8"))
            for group in groups:
                expected = tuple(term.casefold() for term in group)
                with self.subTest(owner=owner, anchor=expected[0]):
                    self.assertEqual(
                        1,
                        sum(
                            all(term in unit for term in expected)
                            for unit in units
                        ),
                    )
                    missing_anchor = [
                        unit.replace(expected[0], "", 1) for unit in units
                    ]
                    self.assertEqual(
                        0,
                        sum(
                            all(term in unit for term in expected)
                            for unit in missing_anchor
                        ),
                    )

    def test_domain_checklists_preserve_semantic_anchor_groups(self) -> None:
        anchors = {
            "ai-product-extension": (
                (
                    "user-facing evidence authority",
                    "independent verification",
                    "explicit degraded decisions",
                ),
                ("tool calls", "identity", "recovery", "audit evidence"),
            ),
            "iot-embedded-extension": (
                (
                    "credential rotation and revocation",
                    "affected trust boundaries",
                    "attestation-loss recovery",
                ),
                ("secret-exposure behavior", "supported revisions in scope"),
                (
                    "boot-loop detection evidence",
                    "bootable, serviceable, or safe target",
                    "behavior when its image",
                    "connectivity is unavailable",
                ),
            ),
            "payment-trading-extension": (
                (
                    "client order or request identity",
                    "correction identity",
                    "snapshot or authoritative-query recovery",
                ),
                (
                    "quantity and notional bounds",
                    "fee and funding semantics",
                    "price and quantity scale",
                ),
                ("ordering or reorder behavior", "audit evidence"),
                ("insurance or loss allocation", "auto-deleveraging states"),
                ("price or limit rejection", "balance or position drift"),
            ),
            "web3-product-extension": (
                ("replacement or cancellation economics", "work ceilings"),
                ("wallet or custody records", "authoritative rebuild behavior"),
                ("current chain state", "stale-index decisions"),
                ("proxy-admin", "implementation ownership"),
                (
                    "sequencer and challenge-window behavior",
                    "destination-completion evidence",
                ),
            ),
        }
        expected_structure = {
            "ai-product-extension": (25, 10, [10, 7, 5, 3]),
            "iot-embedded-extension": (15, 7, [6, 7, 2]),
            "payment-trading-extension": (
                30,
                6,
                [3, 6, 4, 3, 3, 2, 3, 2, 1, 3],
            ),
            "web3-product-extension": (51, 15, [15, 4, 6, 5, 8, 2, 9, 2]),
        }
        independent_anchor_items = {
            "payment-trading-extension": (
                "references/financial-role-and-state-authority.md",
                "finality roles",
                "authoritative server-side events or state",
                True,
            ),
            "web3-product-extension": (
                "references/allowances-nonstandard-assets-and-delegated-calls.md",
                "nonce or replay state",
                "residual authority",
                False,
            ),
        }
        registry = load_yaml_file(ROOT / "src/registry/domain-skills.yaml")
        entries = {entry["name"]: entry for entry in registry["domain_skills"]}
        self.assertTrue(set(anchors).issubset(entries))
        self.assertTrue(set(expected_structure).issubset(entries))
        for owner, groups in anchors.items():
            entry = entries[owner]
            contracts = reference_contracts(
                entry["reference_index"],
                f"domain-skills.yaml:{owner}.reference_index",
                owner=owner,
            )
            documents = [
                (
                    contract["path"],
                    ROOT / entry["path"] / contract["path"],
                    contract["type"],
                )
                for contract in contracts
            ]
            texts = [
                (relative, path, reference_type, path.read_text(encoding="utf-8"))
                for relative, path, reference_type in documents
            ]
            bullets = [
                line.casefold()
                for _relative, _path, _reference_type, text in texts
                for line in text.splitlines()
                if line.startswith("- ")
            ]
            facts = [
                AUDIT._markdown_structural_facts(text, reference_type)
                for _relative, _path, reference_type, text in texts
            ]
            total, maximum, section_counts = expected_structure[owner]
            with self.subTest(owner=owner):
                self.assertEqual(
                    total, sum(row["decision_item_count"] for row in facts)
                )
                self.assertEqual(
                    maximum,
                    max(row["max_decision_section_item_count"] for row in facts),
                )
                self.assertEqual(
                    section_counts,
                    [
                        section["decision_item_count"]
                        for row in facts
                        for section in row["decision_sections"]
                    ],
                )
                for _relative, path, _reference_type, text in texts:
                    # Advisory bands remain review evidence, not hard failures.
                    errors: list[str] = []
                    validate_ai_readability(text, path.as_posix(), errors)
                    self.assertEqual([], errors)
            for group in groups:
                with self.subTest(owner=owner, anchors=group):
                    self.assertEqual(
                        1,
                        sum(
                            all(term.casefold() in bullet for term in group)
                            for bullet in bullets
                        ),
                    )
            if owner not in independent_anchor_items:
                continue
            expected_reference, first_anchor, second_anchor, adjacent = (
                independent_anchor_items[owner]
            )
            section_bullets: dict[str, list[str]] = {}
            for relative, _path, _reference_type, text in texts:
                section_bullets[relative] = [
                    line[2:].casefold()
                    for line in text.splitlines()
                    if line.startswith("- ")
                ]
            first_matches = [
                (heading, index)
                for heading, values in section_bullets.items()
                for index, value in enumerate(values)
                if first_anchor in value
            ]
            second_matches = [
                (heading, index)
                for heading, values in section_bullets.items()
                for index, value in enumerate(values)
                if second_anchor in value
            ]
            with self.subTest(owner=owner, independent_anchors=True):
                self.assertEqual(1, len(first_matches))
                self.assertEqual(1, len(second_matches))
                self.assertEqual(expected_reference, first_matches[0][0])
                self.assertEqual(expected_reference, second_matches[0][0])
                self.assertLess(first_matches[0][1], second_matches[0][1])
                if adjacent:
                    self.assertEqual(
                        first_matches[0][1] + 1,
                        second_matches[0][1],
                    )

    def test_rust_atomic_publication_proof_survives_without_references(self) -> None:
        name = "rust-professional-usage"
        source = ROOT / "src/foundation/capabilities" / name / "SKILL.md"
        projected = build._project_layer3_reference(
            SimpleNamespace(layer="foundation", name=name), parse_frontmatter(source)[2]
        )
        _, sections = build._markdown_heading_sections(projected)
        rules = sections["High-Value Rules"][0].splitlines()
        anchors = (
            "atomic publication", "reads-from", "memory order", "synchronization",
            "happens-before", "payload writes to reads", "`Relaxed` flag alone",
        )
        self.assertTrue(any(all(term in rule for term in anchors) for rule in rules))
        stops = sections["Stop Conditions"][0]
        self.assertIn("`concurrency-control` when authorized", stops)
        self.assertIn("return unresolved decisions to Main", stops)
        self.assertNotIn("Route atomics and synchronization protocols", stops)

    def test_bigdata_named_references_preserve_semantics_and_neighbor_anti_triggers(
        self,
    ) -> None:
        old_consumer_rule = (
            "**Prove consumer compatibility**: verify every active consumer can read the deployed schema transition."
        )
        new_consumer_rule = (
            "**Prove consumer compatibility**: verify that active consumers in the current source-backed inventory can read the deployed schema transition. Inventory gaps remain a blocking proof limit."
        )
        retired_candidate_id = (
            "e0778b818d80094cdea70791ab55d215a79f6e7630ac1b755fae960fff26cb9d"
        )
        registry = load_yaml_file(ROOT / "src/registry/domain-skills.yaml")
        bigdata = next(
            entry
            for entry in registry["domain_skills"]
            if entry["name"] == "bigdata-product-extension"
        )
        expected = {
            "references/consumer-and-schema-contracts.md": (),
            "references/pipeline-replay-and-event-identity.md": (
                ("event time", "event-time authority", "clock semantics"),
            ),
            "references/quality-lineage-and-point-in-time-correctness.md": (),
            "references/storage-performance-and-recovery.md": (
                ("metadata and manifest lifecycles", "state evolution"),
            ),
            "references/observability-and-privacy.md": (
                ("state or partition growth", "replay or backfill progress"),
                ("dead-letter or quarantine records", "data classification"),
            ),
        }
        self.assertFalse((ROOT / bigdata["path"] / "references/checklist.md").exists())
        self.assertEqual(expected.keys(), {row["path"] for row in bigdata["reference_index"]})
        contracts = reference_contracts(
            bigdata["reference_index"],
            "bigdata-product-extension.reference_index",
            owner="bigdata-product-extension",
        )
        self.assertEqual(5, len(contracts))
        consumer = next(
            row for row in contracts
            if row["path"] == "references/consumer-and-schema-contracts.md"
        )
        self.assertEqual(
            "the task changes one database table without a distributed pipeline, "
            "replay, or downstream consumer boundary",
            consumer["do_not_load_when"],
        )
        documents = []
        expected_counts = {
            "references/consumer-and-schema-contracts.md": 4,
            "references/pipeline-replay-and-event-identity.md": 4,
            "references/quality-lineage-and-point-in-time-correctness.md": 5,
            "references/storage-performance-and-recovery.md": 3,
            "references/observability-and-privacy.md": 2,
        }
        for relative, groups in expected.items():
            path = ROOT / bigdata["path"] / relative
            text = path.read_text(encoding="utf-8")
            documents.append(
                {
                    "path": path.relative_to(ROOT).as_posix(),
                    "layer": "domain",
                    "owner": "bigdata-product-extension",
                    "text": text,
                }
            )
            units = _reference_semantic_units(text)
            facts = AUDIT._markdown_structural_facts(text, "targeted")
            with self.subTest(relative=relative):
                self.assertEqual(
                    expected_counts[relative], facts["decision_item_count"]
                )
                self.assertEqual(
                    expected_counts[relative],
                    facts["max_decision_section_item_count"],
                )
                self.assertEqual(
                    [],
                    [
                        finding
                        for finding in ai_readability_findings(text, path.as_posix())
                        if finding.get("severity") == "error"
                    ],
                )
            for group in groups:
                with self.subTest(relative=relative, anchors=group):
                    expected_terms = tuple(term.casefold() for term in group)
                    self.assertEqual(
                        1,
                        sum(
                            all(term in unit for term in expected_terms)
                            for unit in units
                        ),
                    )

        consumer_text = (ROOT / bigdata["path"] / "references/consumer-and-schema-contracts.md").read_text(
            encoding="utf-8"
        )
        self.assertNotIn(old_consumer_rule, consumer_text)
        self.assertEqual(1, consumer_text.count(new_consumer_rule))
        advisories = AUDIT._collect_reference_semantic_advisories(documents)
        self.assertNotIn(
            retired_candidate_id,
            {str(candidate["candidate_id"]) for candidate in advisories["candidates"]},
        )
        self.assertEqual(
            [],
            [
                candidate
                for candidate in advisories["candidates"]
                if candidate.get("unresolved")
            ],
        )

        _metadata, _raw, body = parse_frontmatter(ROOT / bigdata["path"] / "SKILL.md")
        self.assertEqual(
            [],
            DOMAIN_VALIDATOR._neighbor_anti_errors(
                bigdata,
                body,
                contracts,
                "bigdata-product-extension",
            ),
        )
        masked_named_contracts = [
            {
                **contract,
                "do_not_load_when": contract["do_not_load_when"]
                .replace("distributed pipeline", "distributed processing")
                .replace("replay", "reprocessing"),
            }
            for contract in contracts
        ]
        errors = DOMAIN_VALIDATOR._neighbor_anti_errors(
            bigdata,
            body,
            masked_named_contracts,
            "bigdata-product-extension",
        )
        self.assertTrue(
            any(
                "named reference do_not_load_when" in error
                and ("distributed pipeline" in error or "replay" in error)
                for error in errors
            ),
            errors,
        )

    def test_low_level_named_references_preserve_semantics_and_neighbor_anti_triggers(
        self,
    ) -> None:
        registry = load_yaml_file(ROOT / "src/registry/domain-skills.yaml")
        low_level = next(
            entry
            for entry in registry["domain_skills"]
            if entry["name"] == "low-level-systems-extension"
        )
        expected = {
            "references/ownership-and-concurrency-contracts.md": (),
            "references/abi-platform-and-syscall-contracts.md": (),
            "references/resource-lifecycle-and-error-contracts.md": (),
            "references/performance-and-verification-evidence.md": (),
            "references/signals-ffi-atomics-shared-memory-and-fork.md": (
                ("deferred-work handoff", "interrupted-state cleanup"),
                (
                    "panic, exception, and unwind behavior",
                    "allocator pairing",
                    "callback registration and revocation",
                    "cross-runtime contract",
                ),
            ),
        }
        self.assertFalse((ROOT / low_level["path"] / "references/checklist.md").exists())
        self.assertEqual(expected.keys(), {row["path"] for row in low_level["reference_index"]})
        contracts = reference_contracts(
            low_level["reference_index"],
            "low-level-systems-extension.reference_index",
            owner="low-level-systems-extension",
        )
        self.assertEqual(5, len(contracts))
        expected_counts = {
            "references/ownership-and-concurrency-contracts.md": 3,
            "references/abi-platform-and-syscall-contracts.md": 5,
            "references/resource-lifecycle-and-error-contracts.md": 2,
            "references/performance-and-verification-evidence.md": 4,
            "references/signals-ffi-atomics-shared-memory-and-fork.md": 5,
        }
        documents = []
        reference_types = {item["path"]: item["type"] for item in contracts}
        for relative, groups in expected.items():
            path = ROOT / low_level["path"] / relative
            text = path.read_text(encoding="utf-8")
            documents.append(
                {
                    "path": path.relative_to(ROOT).as_posix(),
                    "layer": "domain",
                    "owner": "low-level-systems-extension",
                    "kind": reference_types[relative],
                    "text": text,
                }
            )
            units = _reference_semantic_units(text)
            facts = AUDIT._markdown_structural_facts(text, reference_types[relative])
            with self.subTest(relative=relative):
                self.assertEqual(
                    expected_counts[relative], facts["decision_item_count"]
                )
                self.assertEqual(
                    expected_counts[relative],
                    facts["max_decision_section_item_count"],
                )
                self.assertEqual(
                    [],
                    [
                        finding
                        for finding in ai_readability_findings(text, path.as_posix())
                        if finding.get("severity") == "error"
                    ],
                )
            for group in groups:
                with self.subTest(relative=relative, anchors=group):
                    expected_terms = tuple(term.casefold() for term in group)
                    self.assertEqual(
                        1,
                        sum(
                            all(term in unit for term in expected_terms)
                            for unit in units
                        ),
                    )

        # This fixture supplies exactly one owner's documents. Applying the
        # entire registry would mark every absent owner's binding as stale.
        decisions, errors = AUDIT._load_reference_semantic_dispositions()
        self.assertEqual([], errors)
        scoped = [
            entry for entry in decisions["entries"]
            if entry["skill_owner"] == low_level["name"]
        ]
        advisories = AUDIT._collect_reference_semantic_advisories(
            documents, disposition_entries=scoped
        )
        self.assertEqual([], advisories["disposition_contract"]["errors"])
        self.assertEqual(
            [],
            [
                candidate
                for candidate in advisories["candidates"]
                if candidate.get("unresolved")
            ],
        )
        abi_path = f"{low_level['path']}/references/abi-platform-and-syscall-contracts.md"
        self.assertEqual(
            [(abi_path, "valid-contextual-rule")],
            [
                (item["path"], item["disposition"])
                for item in advisories["candidates"]
                if item.get("disposition")
            ],
        )
        changed = [
            {**doc, "text": doc["text"].replace(
                "must reach neither allocation nor transfer",
                "must reach allocation or transfer",
            )}
            for doc in documents
        ]
        tampered = AUDIT._collect_reference_semantic_advisories(
            changed, disposition_entries=scoped
        )
        self.assertEqual(
            [(abi_path, "needs-confirmation")],
            [
                (item["path"], item["governance_status"])
                for item in tampered["candidates"]
                if item.get("unresolved")
            ],
        )
        _metadata, _raw, body = parse_frontmatter(ROOT / low_level["path"] / "SKILL.md")
        self.assertEqual(
            [],
            DOMAIN_VALIDATOR._neighbor_anti_errors(
                low_level,
                body,
                contracts,
                "low-level-systems-extension",
            ),
        )
        masked_contracts = [
            {
                **contract,
                "do_not_load_when": contract["do_not_load_when"]
                .replace("native", "managed")
                .replace("ABI", "interface")
                .replace("OS", "platform")
                .replace("resource boundary", "boundary"),
            }
            for contract in contracts
        ]
        errors = DOMAIN_VALIDATOR._neighbor_anti_errors(
            low_level,
            body,
            masked_contracts,
            "low-level-systems-extension",
        )
        self.assertTrue(
            any("named reference do_not_load_when" in error for error in errors),
            errors,
        )

    def test_domain_absolute_detector_rejects_unscoped_every_claims(self) -> None:
        registry = load_yaml_file(ROOT / "src/registry/domain-skills.yaml")
        documents = []
        for entry in registry["domain_skills"]:
            contracts = reference_contracts(
                entry["reference_index"],
                f"domain-skills.yaml:{entry['name']}.reference_index",
                owner=entry["name"],
            )
            for contract in contracts:
                if contract["type"] != "decision-checklist":
                    continue
                path = ROOT / entry["path"] / contract["path"]
                documents.append(
                    {
                        "path": path.relative_to(ROOT).as_posix(),
                        "layer": "domain",
                        "owner": entry["name"],
                        "text": path.read_text(encoding="utf-8"),
                    }
                )
        original_counter = AUDIT.count_o200k_base_tokens
        AUDIT.count_o200k_base_tokens = lambda _text: 0
        try:
            current = AUDIT._collect_reference_semantic_advisories(documents)
        finally:
            AUDIT.count_o200k_base_tokens = original_counter
        unresolved = [
            item
            for item in current["candidates"]
            if item["finding"] == "unconditional_absolute_candidate"
            and item["unresolved"]
        ]
        self.assertEqual([], unresolved)

        original_counter = AUDIT.count_o200k_base_tokens
        AUDIT.count_o200k_base_tokens = lambda _text: 0
        try:
            synthetic = AUDIT._collect_reference_semantic_advisories(
                [
                    {
                        "path": "src/domain-extensions/synthetic/references/checklist.md",
                        "layer": "domain",
                        "owner": "synthetic",
                        "text": "# Checklist\n\n- Compatibility bounds every state.\n",
                    }
                ]
            )
        finally:
            AUDIT.count_o200k_base_tokens = original_counter
        rejected = [
            item
            for item in synthetic["candidates"]
            if item["finding"] == "unconditional_absolute_candidate"
            and item["unresolved"]
        ]
        self.assertEqual(1, len(rejected))


if __name__ == "__main__":
    unittest.main()
