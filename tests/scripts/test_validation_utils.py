from __future__ import annotations

import builtins
import copy
import contextlib
import importlib.util
import tempfile
import unittest
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from unittest import mock


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "validation_utils.py"
TEST_BUILD_IDENTITY = "AAECAwQFBgcICQoLDA0ODw"


@contextlib.contextmanager
def _module_without_tiktoken() -> Iterator[tuple[ModuleType, list[str]]]:
    original_import = builtins.__import__
    tiktoken_imports: list[str] = []

    def guarded_import(
        name: str,
        globals=None,
        locals=None,
        fromlist=(),
        level: int = 0,
    ):
        if name == "tiktoken" or name.startswith("tiktoken."):
            tiktoken_imports.append(name)
            raise ModuleNotFoundError(
                "No module named 'tiktoken'",
                name="tiktoken",
            )
        return original_import(name, globals, locals, fromlist, level)

    spec = importlib.util.spec_from_file_location(
        "validation_utils_without_tiktoken",
        SCRIPT,
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    with mock.patch("builtins.__import__", side_effect=guarded_import):
        spec.loader.exec_module(module)
        yield module, tiktoken_imports


class ValidationUtilsDependencyBoundaryTests(unittest.TestCase):
    def test_semantic_v2_marker_contract_is_strict_and_invisible(self) -> None:
        with _module_without_tiktoken() as (module, _imports):
            source = (
                "# Rules\n\n"
                "<!-- rd-semantic-id:v2 finding=unconditional_absolute_candidate "
                "rule=example/recovery occurrence=recovery-main -->\n"
                "- Every retry must preserve the operation identity.\n"
            )
            projection = module.semantic_identity_projection(
                source,
                owner="example",
                axis="reference",
            )
            self.assertNotIn("rd-semantic-id", projection["visible_text"])
            self.assertEqual(source.count("\n"), projection["visible_text"].count("\n"))
            self.assertEqual(
                "# Rules\n\n- Every retry must preserve the operation identity.\n",
                module.strip_semantic_identity_markers(source),
            )
            self.assertEqual(
                {
                    "axis": "reference",
                    "finding": "unconditional_absolute_candidate",
                    "rule_id": "example/recovery",
                    "occurrence_id": "recovery-main",
                    "marker_line": 3,
                    "bound_line": 4,
                },
                projection["markers"][0],
            )

            frontmatter = (
                "---\n"
                "name: example\n"
                "# rd-semantic-id:v2 finding=unconditional_mechanism_candidate "
                "rule=example/description occurrence=description-main\n"
                "description: Every retry must preserve identity.\n"
                "---\n"
            )
            parsed = module.semantic_identity_projection(
                frontmatter,
                owner="example",
                axis="root",
            )
            self.assertEqual(4, parsed["markers"][0]["bound_line"])
            self.assertNotIn("rd-semantic-id", parsed["visible_text"])

            invalid = (
                "<!-- rd-semantic-id:v2 finding=unconditional_absolute_candidate "
                "rule=wrong/recovery occurrence=main -->\n"
                "- Every retry must preserve identity.\n"
            )
            with self.assertRaisesRegex(ValueError, "owner prefix"):
                module.semantic_identity_projection(
                    invalid,
                    owner="example",
                    axis="reference",
                )
            with self.assertRaisesRegex(ValueError, "orphan"):
                module.semantic_identity_projection(
                    "<!-- rd-semantic-id:v2 finding=unconditional_absolute_candidate "
                    "rule=example/recovery occurrence=main -->\n",
                    owner="example",
                    axis="reference",
                )
            with self.assertRaisesRegex(ValueError, "malformed"):
                module.semantic_identity_projection(
                    "<!-- rd-semantic-id:v2 finding=unconditional_absolute_candidate "
                    "rule=example--recovery occurrence=main -->\n"
                    "Rule.\n",
                    owner="example",
                    axis="reference",
                )
            for malformed in (
                "<!-- rd-semantic-id:v1 rule=example/recovery occurrence=main -->\nRule.\n",
                "<!-- rd-semantic-id:v2 finding=unknown_candidate "
                "rule=example/recovery occurrence=main -->\nRule.\n",
            ):
                with self.subTest(marker=malformed):
                    with self.assertRaisesRegex(ValueError, "malformed|finding"):
                        module.semantic_identity_projection(
                            malformed,
                            owner="example",
                            axis="reference",
                        )

    def test_semantic_v2_inventory_rejects_axis_collisions(self) -> None:
        with _module_without_tiktoken() as (module, _imports):
            def record(
                path: str,
                *,
                rule: str,
                occurrence: str,
            ) -> dict[str, object]:
                projection = module.semantic_identity_projection(
                    "<!-- rd-semantic-id:v2 "
                    "finding=unconditional_absolute_candidate "
                    f"rule={rule} occurrence={occurrence} -->\n"
                    "- Every retry retains current evidence.\n",
                    owner="example",
                    axis="reference",
                )
                return {
                    "path": path,
                    "owner": "example",
                    "axis": "reference",
                    "markers": projection["markers"],
                }

            module.validate_semantic_identity_marker_inventory(
                [
                    record(
                        "src/example/references/one.md",
                        rule="example/one",
                        occurrence="one",
                    )
                ]
            )
            with self.assertRaisesRegex(ValueError, "duplicate.*occurrence"):
                module.validate_semantic_identity_marker_inventory(
                    [
                        record(
                            "src/example/references/one.md",
                            rule="example/one",
                            occurrence="shared",
                        ),
                        record(
                            "src/example/references/two.md",
                            rule="example/two",
                            occurrence="shared",
                        ),
                    ]
                )
            with self.assertRaisesRegex(ValueError, "rule-id collision"):
                module.validate_semantic_identity_marker_inventory(
                    [
                        record(
                            "src/example/references/one.md",
                            rule="example/shared",
                            occurrence="one",
                        ),
                        record(
                            "src/example/references/two.md",
                            rule="example/shared",
                            occurrence="two",
                        ),
                    ]
                )

    def test_runtime_asset_build_identity_v2_vectors_and_canonical_decoder(
        self,
    ) -> None:
        with _module_without_tiktoken() as (module, imports):
            self.assertEqual(
                "AAAAAAAAAAAAAAAAAAAAAA",
                module.runtime_asset_build_identity("00" * 32),
            )
            self.assertEqual(
                "_____________________w",
                module.runtime_asset_build_identity("ff" * 32),
            )
            self.assertEqual(
                "AAECAwQFBgcICQoLDA0ODw",
                module.runtime_asset_build_identity(
                    "000102030405060708090a0b0c0d0e0f"
                    "101112131415161718191a1b1c1d1e1f"
                ),
            )
            self.assertEqual(
                bytes(range(16)),
                module.runtime_asset_build_identity_bytes(
                    "AAECAwQFBgcICQoLDA0ODw"
                ),
            )
            self.assertEqual([], imports)

            for malformed_digest in (
                None,
                b"00" * 32,
                "0" * 63,
                "0" * 65,
                "A" * 64,
                "g" * 64,
                "0" * 63 + " ",
            ):
                with self.subTest(digest=malformed_digest):
                    with self.assertRaises(ValueError):
                        module.runtime_asset_build_identity(malformed_digest)

            for malformed_identity in (
                None,
                b"A" * 22,
                "0" * 32,
                "A" * 21,
                "A" * 23,
                "A" * 21 + "B",
                "A" * 21 + "+",
                "A" * 21 + "/",
                "A" * 21 + "=",
                "A" * 21 + " ",
            ):
                with self.subTest(identity=malformed_identity):
                    with self.assertRaises(ValueError):
                        module.runtime_asset_build_identity_bytes(malformed_identity)

    def test_runtime_selection_wrapper_requires_and_forwards_build_identity(
        self,
    ) -> None:
        with _module_without_tiktoken() as (module, _imports):
            with self.assertRaises(TypeError):
                module.layer3_selector_runtime_selection(
                    {},
                    evidence_signals=["bounded signal"],
                )
            receipt = {"selected_layer3": ["configuration-runtime-policy"]}
            with mock.patch.object(
                module,
                "layer3_selector_runtime_selection_receipt",
                return_value=receipt,
            ) as consumer:
                selected = module.layer3_selector_runtime_selection(
                    {"contract": "fixed projection"},
                    evidence_signals=["bounded signal"],
                    build_identity=TEST_BUILD_IDENTITY,
                )
            self.assertEqual(["configuration-runtime-policy"], selected)
            consumer.assert_called_once_with(
                {"contract": "fixed projection"},
                evidence_signals=["bounded signal"],
                build_identity=TEST_BUILD_IDENTITY,
            )


    def test_quality_cost_gate_is_core_owned_and_quality_first(self) -> None:
        with _module_without_tiktoken() as (module, _imports):
            core = copy.deepcopy(module.CORE_CONTRACTS)
            gate = core["context_budget_contract"]["quality_cost_gate"]
            self.assertFalse(
                gate["candidate_total_not_greater_is_correctness_acceptance"]
            )
            self.assertTrue(gate["hard_ceiling_independent"])
            self.assertFalse(gate["runtime_dependency"])
            gate["candidate_total_not_greater_is_correctness_acceptance"] = True
            self.assertTrue(module.validate_core_contracts(core))

    def test_context_budget_taxonomy_and_rendered_categories_are_bijective(self) -> None:
        with _module_without_tiktoken() as (module, _imports):
            contract = module.CORE_CONTRACTS["context_budget_contract"]
            mutations: list[tuple[str, dict[str, object]]] = []

            swapped_entry = copy.deepcopy(contract)
            swapped_entry["budget_classes"]["main"][
                "category"
            ] = "dispatch_composition"
            mutations.append(("swapped-entry", swapped_entry))

            missing = copy.deepcopy(contract)
            missing["context_taxonomy"]["resident_runtime"]["classes"] = []
            mutations.append(("missing", missing))

            unknown = copy.deepcopy(contract)
            unknown["context_taxonomy"]["dispatch_composition"]["classes"].append(
                "unknown"
            )
            mutations.append(("unknown", unknown))

            overlap = copy.deepcopy(contract)
            overlap["context_taxonomy"]["dispatch_composition"]["classes"].append(
                "main"
            )
            mutations.append(("overlap", overlap))

            duplicate = copy.deepcopy(contract)
            duplicate["context_taxonomy"]["resident_runtime"]["classes"].append(
                "main"
            )
            mutations.append(("duplicate", duplicate))

            authoring_leak = copy.deepcopy(contract)
            authoring_leak["context_taxonomy"]["authoring"]["classes"].append(
                "main"
            )
            mutations.append(("authoring-leak", authoring_leak))

            dynamic_leak = copy.deepcopy(contract)
            dynamic_leak["context_taxonomy"]["runtime_dynamic_context"][
                "classes"
            ].append("task")
            mutations.append(("dynamic-leak", dynamic_leak))

            swapped_taxonomy = copy.deepcopy(contract)
            swapped_taxonomy["context_taxonomy"]["resident_runtime"][
                "classes"
            ].remove("main")
            swapped_taxonomy["context_taxonomy"]["dispatch_composition"][
                "classes"
            ].append("main")
            mutations.append(("swapped-taxonomy", swapped_taxonomy))

            for label, mutation in mutations:
                with self.subTest(label=label):
                    with self.assertRaises(ValueError):
                        module.derived_context_budget_limits(mutation)
                    core = copy.deepcopy(module.CORE_CONTRACTS)
                    core["context_budget_contract"] = mutation
                    self.assertTrue(module.validate_core_contracts(core))

    def test_unit_dependency_audit_rejects_workspace_outputs_not_temp_fixture_text(self) -> None:
        with _module_without_tiktoken() as (module, _imports), tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            tests = root / "tests/scripts"
            tests.mkdir(parents=True)
            fixture_only = tests / "test_fixture_only.py"
            fixture_only.write_text(
                "from pathlib import Path\n"
                "def fixture(root: Path) -> None:\n"
                "    (root / 'reports').mkdir()\n"
                "    (root / 'dist/example.txt').write_text('fixture')\n",
                encoding="utf-8",
            )
            contract = {
                "default_layer": "unit",
                "module_overrides": [],
                "unit_dependency_policy": {
                    "forbidden_workspace_roots": ["dist", "reports"],
                    "forbidden_test_layers": [
                        "integration",
                        "contract",
                        "governance",
                        "release",
                    ],
                },
            }
            self.assertEqual(
                [], module.unit_test_dependency_errors(root, contract)
            )

            fixture_only.write_text(
                "from pathlib import Path\n"
                "ROOT = Path(__file__).resolve().parents[2]\n"
                "REPORT = ROOT / 'reports/result.json'\n",
                encoding="utf-8",
            )
            errors = module.unit_test_dependency_errors(root, contract)
            self.assertTrue(any("reports" in item for item in errors), errors)

            integration = tests / "test_integration.py"
            integration.write_text("import unittest\n", encoding="utf-8")
            fixture_only.write_text(
                "import tests.scripts.test_integration\n", encoding="utf-8"
            )
            contract["module_overrides"] = [
                {
                    "module": "tests/scripts/test_integration.py",
                    "layer": "integration",
                }
            ]
            errors = module.unit_test_dependency_errors(root, contract)
            self.assertTrue(any("integration" in item for item in errors), errors)

            import_forms = (
                "from tests.scripts import test_integration\n",
                "from tests.scripts.test_integration import fixture\n",
                "import tests.scripts.test_integration as integration\n",
            )
            for source in import_forms:
                with self.subTest(source=source):
                    fixture_only.write_text(source, encoding="utf-8")
                    errors = module.unit_test_dependency_errors(root, contract)
                    self.assertTrue(
                        any("test_integration.py" in item for item in errors),
                        errors,
                    )

    def test_impact_graph_schema_and_stage_references_fail_closed(self) -> None:
        with _module_without_tiktoken() as (module, _imports):
            canonical = copy.deepcopy(module.CORE_CONTRACTS)
            self.assertEqual(
                [], module.validate_impact_graph_contract(canonical, ROOT)
            )
            cases = []
            missing = copy.deepcopy(canonical)
            del missing["impact_graph_contract"]
            cases.append((missing, "impact_graph_contract fields"))
            malformed = copy.deepcopy(canonical)
            malformed["impact_graph_contract"]["rules"][0]["extra"] = True
            cases.append((malformed, "fields must be exactly"))
            unknown = copy.deepcopy(canonical)
            unknown["impact_graph_contract"]["rules"][0]["producer_ids"] = [
                "unknown-producer"
            ]
            cases.append((unknown, "unknown producer"))
            ineligible = copy.deepcopy(canonical)
            eligible = ineligible["impact_graph_contract"]["stages"]["affected"][
                "eligible_producer_ids"
            ]
            producer_id = eligible.pop(0)
            ineligible["impact_graph_contract"]["rules"][0]["producer_ids"] = [
                producer_id
            ]
            cases.append((ineligible, "stage-ineligible"))
            for mutation, expected in cases:
                with self.subTest(expected=expected):
                    errors = module.validate_impact_graph_contract(mutation, ROOT)
                    self.assertTrue(any(expected in item for item in errors), errors)

            release_enabled = copy.deepcopy(canonical)
            policy = release_enabled["impact_graph_contract"]["stages"][
                "affected"
            ]["test_policy"]
            policy["forbidden_layers"].remove("release")
            policy["always_layers"].append("release")
            errors = module.validate_impact_graph_contract(release_enabled, ROOT)
            self.assertTrue(any("release" in item for item in errors), errors)

            duplicate_override = copy.deepcopy(canonical)
            overrides = duplicate_override["impact_graph_contract"]["test_selection"][
                "module_overrides"
            ]
            overrides.append(copy.deepcopy(overrides[0]))
            errors = module.validate_impact_graph_contract(duplicate_override, ROOT)
            self.assertTrue(any("unique" in item for item in errors), errors)

            unknown_layer = copy.deepcopy(canonical)
            unknown_layer["impact_graph_contract"]["test_selection"][
                "module_overrides"
            ][0]["layer"] = "system"
            errors = module.validate_impact_graph_contract(unknown_layer, ROOT)
            self.assertTrue(any("canonical layer" in item for item in errors), errors)

    def test_reference_type_exact_semantic_overrides_are_closed(self) -> None:
        with _module_without_tiktoken() as (module, _imports):
            expected = {
                "references/clean-checkout.md": "evidence-pattern",
                "references/execution-report-and-gates.md": "template",
                "references/simplicity-ladder.md": "benchmark-pattern",
            }
            for path, reference_type in expected.items():
                with self.subTest(path=path):
                    self.assertEqual(
                        reference_type,
                        module.reference_type_for_path(path),
                    )
                    self.assertNotEqual(
                        "targeted",
                        module.reference_type_for_path(path),
                    )

            for path in (
                "references/clean-checkout-notes.md",
                "references/execution-report-and-gates-extra.md",
                "references/simplicity-ladder-notes.md",
            ):
                with self.subTest(non_exact_path=path):
                    self.assertEqual(
                        "targeted",
                        module.reference_type_for_path(path),
                    )

    def test_non_token_helpers_import_and_work_without_tiktoken(self) -> None:
        with _module_without_tiktoken() as (module, tiktoken_imports):
            self.assertEqual([], tiktoken_imports)
            self.assertEqual(
                {"routes": [{"name": "example"}]},
                module.load_yaml_text(
                    "routes:\n  - name: example\n",
                    Path("fixture.yaml"),
                ),
            )
            self.assertEqual([], tiktoken_imports)

    def test_registry_reads_isolate_results_and_detect_live_inputs(self) -> None:
        with (
            _module_without_tiktoken() as (module, _),
            tempfile.TemporaryDirectory() as raw,
        ):
            module.ROOT = Path(raw)
            path = module.ROOT / "src/registry/foundation-skills.yaml"
            path.parent.mkdir(parents=True)
            path.write_text('skills: ["one"]\n', encoding="utf-8")
            module._yaml = None
            with mock.patch.object(
                module, "_simple_yaml_load", wraps=module._simple_yaml_load,
            ) as parser:
                module.load_yaml_file(path)["skills"].append("injected")
                self.assertEqual({"skills": ["one"]}, module.load_yaml_file(path))
                self.assertEqual(1, parser.call_count)
                path.write_text('skills: ["two"]\n', encoding="utf-8")
                self.assertEqual({"skills": ["two"]}, module.load_yaml_file(path))
                self.assertEqual(2, parser.call_count)
                with mock.patch.object(
                    module, "load_yaml_text", return_value={"changed": True},
                ):
                    self.assertEqual({"changed": True}, module.load_yaml_file(path))
                path.unlink()
                with self.assertRaises(FileNotFoundError):
                    module.load_yaml_file(path)

    def test_pyyaml_and_fallback_parser_agree_on_routing_and_registry_yaml(self) -> None:
        try:
            import yaml
        except Exception:
            self.skipTest("PyYAML is not installed")
        import validation_utils as vu

        repo_root = Path(__file__).resolve().parents[2]
        yaml_paths = sorted(
            [
                *(repo_root / "evals" / "capability-coverage").glob("*.yaml"),
                *(repo_root / "evals" / "routing").glob("*.yaml"),
                *(repo_root / "src" / "registry").glob("*.yaml"),
            ]
        )
        self.assertTrue(yaml_paths)
        for path in yaml_paths:
            rel = path.relative_to(repo_root).as_posix()
            with self.subTest(path=rel):
                text = path.read_text(encoding="utf-8")
                pyyaml_data = yaml.safe_load(text)
                fallback_data = vu._simple_yaml_load(text)
                self.assertEqual(pyyaml_data, fallback_data)

    def test_reference_conditions_preserve_owner_specific_errors_after_reuse(self) -> None:
        with _module_without_tiktoken() as (module, _):
            entries = [{
                "path": "references/task-template.md",
                "type": "template",
                "load_when": "Drafting the repository migration task",
                "do_not_load_when": "Only reporting repository validation results",
                "required_by": ["task-agent"],
                "required_output": ["completed-contract"],
            }]
            original = module.reference_contracts(entries, "original")
            original[0]["required_by"].clear()
            self.assertTrue(module.reference_contracts(entries, "again")[0]["required_by"])
            entries[0]["load_when"] = "when needed"
            for owner in ("first", "second"):
                with self.assertRaisesRegex(
                    module.ValidationProblem, rf"{owner}\[0\]\.load_when",
                ):
                    module.reference_contracts(entries, owner)

    def test_token_helper_fails_closed_without_tiktoken(self) -> None:
        with _module_without_tiktoken() as (module, tiktoken_imports):
            with self.assertRaisesRegex(
                RuntimeError,
                "exact o200k_base token counting requires the 'tiktoken' package",
            ) as caught:
                module.count_o200k_base_tokens("exact tokens only")

            self.assertEqual(["tiktoken"], tiktoken_imports)
            self.assertIsInstance(caught.exception.__cause__, ModuleNotFoundError)

    def test_empty_heading_scan_ignores_fenced_fake_headings(self) -> None:
        with _module_without_tiktoken() as (module, _imports):
            markdown = """## Example

```markdown
## Fenced Fake
```

## Decision

- Keep the real rule.
"""
            self.assertEqual([], module.empty_markdown_headings(markdown))

    def test_empty_heading_scan_detects_consecutive_headings(self) -> None:
        with _module_without_tiktoken() as (module, _imports):
            self.assertEqual(
                [(1, 2, "Empty")],
                module.empty_markdown_headings(
                    "## Empty\n\n### Next\n\n- Decision-bearing content.\n"
                ),
            )

    def test_empty_heading_scan_detects_heading_at_eof(self) -> None:
        with _module_without_tiktoken() as (module, _imports):
            self.assertEqual(
                [(1, 2, "Empty At EOF")],
                module.empty_markdown_headings("## Empty At EOF\n\n"),
            )

    def test_empty_heading_scan_treats_html_comments_as_placeholders(self) -> None:
        with _module_without_tiktoken() as (module, _imports):
            markdown = """## Placeholder

<!-- template authors fill this section
with decision-bearing content -->

## Complete

Decision rule.
"""
            self.assertEqual(
                [(1, 2, "Placeholder")],
                module.empty_markdown_headings(markdown),
            )

    def test_empty_heading_scan_accepts_authored_content(self) -> None:
        with _module_without_tiktoken() as (module, _imports):
            markdown = """# Root

## Decision

<!-- rationale label -->
- Reject the change when its owner is unknown.

## Return

Return the named owner and remaining risk.
"""
            self.assertEqual([], module.empty_markdown_headings(markdown))

    def test_professional_coverage_policy_is_typed_and_canonical(self) -> None:
        with _module_without_tiktoken() as (module, _imports), tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "release-review.yaml"
            path.write_text(
                "schema_version: 2\n"
                "review_owner: maintainers\n"
                'reviewed_at: "2026-07-14"\n'
                "decisions:\n"
                "  - id: release-critical-professional-coverage\n"
                "    kind: professional-coverage-gate\n"
                "    schema_version: 1\n"
                "    requirements:\n"
                "      security-privacy-gate:\n"
                "        - release_critical_covered\n"
                "        - registered\n"
                "expert_content_review_attestation: {}\n",
                encoding="utf-8",
            )
            policy = module.load_professional_coverage_policy(
                path, known_skills={"security-privacy-gate"}
            )
            self.assertEqual(
                ["registered", "release_critical_covered"],
                policy["requirements"]["security-privacy-gate"],
            )
            self.assertEqual(64, len(policy["fingerprint"]["value"]))

            path.write_text(
                path.read_text(encoding="utf-8").replace(
                    "        - registered\n",
                    "        - registered\n        - registered\n",
                ),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(module.ValidationProblem, "must not repeat"):
                module.load_professional_coverage_policy(
                    path, known_skills={"security-privacy-gate"}
                )

    def test_professional_coverage_policy_rejects_unknown_target(self) -> None:
        with _module_without_tiktoken() as (module, _imports), tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "release-review.yaml"
            path.write_text(
                "decisions:\n"
                "  - id: release-critical-professional-coverage\n"
                "    kind: professional-coverage-gate\n"
                "    schema_version: 1\n"
                "    requirements:\n"
                "      missing-skill: [registered]\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(module.ValidationProblem, "unknown Skill"):
                module.load_professional_coverage_policy(
                    path, known_skills={"security-privacy-gate"}
                )


class AiReadabilityContractTests(unittest.TestCase):
    @staticmethod
    def _blocking(module: ModuleType, markdown: str) -> list[dict[str, object]]:
        return [
            finding
            for finding in module.ai_readability_findings(markdown, "fixture.md")
            if finding["severity"] == "error"
        ]

    def test_sentence_hard_boundary_accepts_40_and_rejects_41_words(self) -> None:
        with _module_without_tiktoken() as (module, _imports):
            accepted = " ".join(["word"] * 40) + "."
            rejected = " ".join(["word"] * 41) + "."

            self.assertEqual([], self._blocking(module, accepted))
            findings = self._blocking(module, rejected)
            self.assertEqual(1, len(findings))
            self.assertEqual("sentence-length", findings[0]["kind"])
            self.assertEqual(41, findings[0]["words"])

    def test_wrapped_list_item_is_one_logical_sentence(self) -> None:
        with _module_without_tiktoken() as (module, _imports):
            markdown = "- " + " ".join(["word"] * 25) + "\n  " + " ".join(
                ["word"] * 16
            ) + ".\n"
            findings = self._blocking(module, markdown)
            self.assertEqual(1, len(findings))
            self.assertEqual(1, findings[0]["line"])
            self.assertEqual(41, findings[0]["words"])

    def test_abbreviation_detection_uses_complete_final_token(self) -> None:
        with _module_without_tiktoken() as (module, _imports):
            self.assertEqual(
                ["Claims.", "Compare the current result."],
                module._ai_sentence_slices(
                    "Claims. Compare the current result."
                ),
            )
            self.assertEqual(
                ["Ask Dr. Smith for evidence.", "Record the result."],
                module._ai_sentence_slices(
                    "Ask Dr. Smith for evidence. Record the result."
                ),
            )

    def test_non_prose_surfaces_are_exempt(self) -> None:
        with _module_without_tiktoken() as (module, _imports):
            long_words = " ".join(["word"] * 50)
            enumeration = ", ".join(f"field{index}" for index in range(50))
            markdown = (
                f"# {long_words}\n\n"
                f"| {long_words} | value |\n"
                "| --- | --- |\n"
                f"```text\n{long_words}\n```\n\n"
                f"python3 script.py {long_words}\n\n"
                f"{enumeration}\n"
            )
            self.assertEqual([], self._blocking(module, markdown))

    def test_inline_code_is_one_atom_and_link_uses_its_label(self) -> None:
        with _module_without_tiktoken() as (module, _imports):
            inline = " ".join(["argument"] * 80)
            sentence = f"Use [validator](https://example.test/path) with `{inline}`."
            self.assertEqual(4, module.ai_sentence_word_count(sentence))
            self.assertEqual([], self._blocking(module, sentence))

    def test_compound_bullet_obligations_fail(self) -> None:
        with _module_without_tiktoken() as (module, _imports):
            for markdown in (
                "- Validate the input and return the evidence.\n",
                "- Never edit files; never use the network.\n",
                "- Send the diff. Run the check. Return the evidence.\n",
                "- Run only non-modifying checks; never edit the target.\n",
            ):
                with self.subTest(markdown=markdown):
                    findings = self._blocking(module, markdown)
                    self.assertTrue(
                        any(item["kind"] == "bullet-decisions" for item in findings),
                        findings,
                    )

            self.assertEqual(
                [],
                self._blocking(
                    module,
                    "- Verify that denied requests fail and state the proof limit.\n",
                ),
            )
            self.assertEqual(
                [],
                self._blocking(
                    module,
                    "- **Use representative evidence.** Validate the changed boundary.\n",
                ),
            )

    def test_cross_sentence_decision_actions_accumulate(self) -> None:
        with _module_without_tiktoken() as (module, _imports):
            for markdown in (
                "- Bind the authority. Reject excess scope.\n",
                "- Record the source. Use independent review.\n",
                "- Define the boundary. Preserve the invariant.\n",
                "- Verify the input. Return the evidence.\n",
            ):
                with self.subTest(markdown=markdown):
                    findings = self._blocking(module, markdown)
                    self.assertTrue(
                        any(item["kind"] == "bullet-decisions" for item in findings),
                        findings,
                    )

    def test_supporting_decision_words_do_not_create_extra_clauses(self) -> None:
        with _module_without_tiktoken() as (module, _imports):
            for markdown in (
                "- Verify denied requests fail and state the proof limit.\n",
                "- Inspect the owning source and identify the owner.\n",
                "- Use the report to define the boundary.\n",
                "- The evidence records the owner and preserves the result.\n",
                "- **Use authoritative evidence**: Bind it to the intended operation.\n",
            ):
                with self.subTest(markdown=markdown):
                    self.assertEqual([], self._blocking(module, markdown))

    def test_single_decisions_are_not_split_by_action_like_nouns(self) -> None:
        with _module_without_tiktoken() as (module, _imports):
            cases = (
                "- Escalate unresolved ownership to the named reviewer.\n",
                "- Reject unsupported scope at the task boundary.\n",
                "- Route the unresolved decision to its owner.\n",
                "- Stop the task when required evidence is unavailable.\n",
                "- Preserve request, trace, and message identifiers across retries.\n",
                "- Preserve currency, monetary scale, and rounding semantics.\n",
                "- Define stop conditions, boundaries, criteria, signals, and rules.\n",
                "- Prove untrusted input never reaches the privileged sink.\n",
            )
            for markdown in cases:
                with self.subTest(markdown=markdown):
                    self.assertEqual(1, module._ai_decision_clause_count(markdown[2:]))
                    self.assertEqual([], self._blocking(module, markdown))

            for noun_phrase in (
                "Stop conditions describe terminal outcomes.",
                "Stop boundaries describe terminal outcomes.",
                "Stop criteria describe terminal outcomes.",
                "Stop signals describe terminal outcomes.",
                "Stop rules describe terminal outcomes.",
            ):
                with self.subTest(noun_phrase=noun_phrase):
                    self.assertEqual(0, module._ai_decision_clause_count(noun_phrase))

    def test_coordinated_action_like_reference_nouns_remain_one_decision(self) -> None:
        with _module_without_tiktoken() as (module, _imports):
            cases = (
                "- Record risks, mitigations, and review owner.\n",
                "- Prove current architecture, rejected option, ADR, and review owner.\n",
                "- Map provider values, strategy drift, and test coverage.\n",
                "- Reconcile current contract and route wiring.\n",
                "- Map read and write query patterns, volumes, and latency needs.\n",
                "- Define review and test evidence for component consistency.\n",
                "- Define owner, allowed implementers, and review process.\n",
                "- Define empty, denied, and load failure states.\n",
                "- Derive priority and scale-down behavior from capacity evidence.\n",
                "- Map redaction and trace propagation to validation commands.\n",
                "- Define required commands and pass criteria.\n",
                "- Define loop prevention and return destination behavior.\n",
                "- Reject snapshot-only and test-only-interface shortcuts.\n",
                "- Route performance and test-portfolio conclusions to specialist owners.\n",
                "- Map the changed guarantee to test/validation evidence.\n",
                "- Map read and write access patterns.\n",
                "- Use current rule evidence; state-machine-modeling applies to lifecycle discovery.\n",
            )
            for markdown in cases:
                with self.subTest(markdown=markdown):
                    self.assertEqual(1, module._ai_decision_clause_count(markdown[2:]))
                    self.assertEqual([], self._blocking(module, markdown))

    def test_contextual_noun_exclusions_do_not_hide_real_commands(self) -> None:
        with _module_without_tiktoken() as (module, _imports):
            leading_commands = (
                "Review owner permissions.",
                "Test coverage before release.",
                "Route wiring changes through independent review.",
                "Write query patterns into the design record.",
                "Load failure fixtures before validation.",
                "Scale down behavior after the pressure test.",
                "Return destination behavior to the caller.",
                "Trace propagation across the changed boundary.",
                "Pass criteria to the release owner.",
                "State the machine-modeling decision.",
            )
            for sentence in leading_commands:
                with self.subTest(sentence=sentence):
                    self.assertEqual(1, module._ai_decision_clause_count(sentence))

            coordinated_commands = (
                "- Define the contract and test it.\n",
                "- Map the source and write it to the report.\n",
                "- Inspect the artifact and review it.\n",
                "- Define the boundary and route the request.\n",
                "- Create the fixture and load it.\n",
                "- Measure the workload and scale down the deployment.\n",
                "- Validate ownership and return the result.\n",
                "- Map the signal and trace it.\n",
                "- Define the gate and pass the result to its owner.\n",
            )
            for markdown in coordinated_commands:
                with self.subTest(markdown=markdown):
                    findings = self._blocking(module, markdown)
                    self.assertTrue(
                        any(item["kind"] == "bullet-decisions" for item in findings),
                        findings,
                    )

    def test_expanded_decision_verbs_count_independent_obligations(self) -> None:
        with _module_without_tiktoken() as (module, _imports):
            cases = (
                "- Derive the compatibility boundary and remove the unsupported fallback.\n",
                "- Evaluate the failure mode; reconcile the conflicting owner contract.\n",
                "- Protect the tenant boundary. Trace the affected consumer path.\n",
                "- Measure representative load and scale the selected mechanism.\n",
                "- Handle the denied state and maintain the recovery invariant.\n",
            )
            for markdown in cases:
                with self.subTest(markdown=markdown):
                    findings = self._blocking(module, markdown)
                    self.assertTrue(
                        any(item["kind"] == "bullet-decisions" for item in findings),
                        findings,
                    )

    def test_coordinated_define_verify_and_implement_test_are_blocked(self) -> None:
        with _module_without_tiktoken() as (module, _imports):
            cases = (
                "- Define the compatibility contract and verify the migration path.\n",
                "- Identify the owning service and select the recovery policy.\n",
                "- Implement the accepted API change and test its rollback path.\n",
                "- Report the accepted result; do not omit its proof limit.\n",
                "- When current evidence conflicts, preserve the invariant and select the safe fallback.\n",
            )
            for markdown in cases:
                with self.subTest(markdown=markdown):
                    findings = self._blocking(module, markdown)
                    self.assertTrue(
                        any(item["kind"] == "bullet-decisions" for item in findings),
                        findings,
                    )

    def test_domain_candidate_selection_and_exception_mix_is_compound(self) -> None:
        with _module_without_tiktoken() as (module, _imports):
            real_mobile_rule = (
                "- **Connectivity-dependent flows need explicit degraded behavior**: "
                "when interruption can lose work or create duplicate effects, define "
                "offline, retry, pending, conflict, and user-visible states. Durable "
                "queues, local caches, optimistic state, or explicit online-only "
                "blocking are candidates selected from business semantics and storage "
                "guarantees; not every screen needs offline persistence.\n"
            )
            findings = self._blocking(module, real_mobile_rule)
            self.assertTrue(
                any(item["kind"] == "bullet-decisions" for item in findings),
                findings,
            )

            for markdown in (
                "- Candidate mechanisms depend on current storage guarantees.\n",
                "- Not every screen needs offline persistence.\n",
                "- Select one mechanism from current evidence.\n",
            ):
                with self.subTest(markdown=markdown):
                    self.assertEqual([], self._blocking(module, markdown))

    def test_targeted_reference_checks_load_and_skip_clauses_separately(self) -> None:
        with _module_without_tiktoken() as (module, _imports):
            short = (
                "- [checklist](references/checklist.md)\n"
                "  - Load when: cache invalidation changes affect correctness\n"
                "  - Do not load when: no cache behavior changes\n"
                "  - Required by: task-agent\n"
                "  - Required output: checklist-result\n"
            )
            self.assertEqual([], self._blocking(module, short))

            compiled = short.replace(
                "references/checklist.md",
                "cache-design/references/checklist.md",
            )
            self.assertEqual([], self._blocking(module, compiled))

            long_clause = " ".join(["condition"] * 41)
            findings = self._blocking(
                module,
                "- [checklist](references/checklist.md)\n"
                f"  - Load when: {long_clause}\n"
                f"  - Do not load when: {long_clause}\n"
                "  - Required by: task-agent\n"
                "  - Required output: checklist-result\n",
            )
            self.assertEqual(2, len(findings))
            self.assertTrue(
                all(item["kind"] == "sentence-length" for item in findings)
            )

    def test_targeted_reference_labels_are_metadata_but_bodies_remain_governed(self) -> None:
        with _module_without_tiktoken() as (module, _imports):
            self.assertEqual(
                [],
                self._blocking(
                    module,
                    "  - Load when: Validate the changed cache boundary.\n"
                    "  - Do not load when: Verify no cache behavior changed.\n"
                    "  - Required by: task-agent\n"
                    "  - Required output: checklist-result\n",
                ),
            )

            compound = self._blocking(
                module,
                "  - Load when: Validate the input and return the evidence.\n",
            )
            self.assertTrue(
                any(item["kind"] == "bullet-decisions" for item in compound),
                compound,
            )
            stop_action = self._blocking(
                module,
                "  - Load when: Validate the input and stop the task.\n",
            )
            self.assertTrue(
                any(item["kind"] == "bullet-decisions" for item in stop_action),
                stop_action,
            )

            long_body = " ".join(["condition"] * 41)
            findings = self._blocking(
                module,
                f"  - Required output: {long_body}\n",
            )
            self.assertEqual(1, len(findings))
            self.assertEqual("sentence-length", findings[0]["kind"])
            self.assertEqual(41, findings[0]["words"])

    def test_professional_and_domain_root_budgets_are_centralized(self) -> None:
        with _module_without_tiktoken() as (module, _imports):
            self.assertEqual(
                {
                    "target_words": 550,
                    "hard_words": 650,
                    "target_tokens": 850,
                    "hard_tokens": 1000,
                },
                module.LAYER_ROOT_CONTENT_BUDGETS["professional-skill"],
            )
            self.assertEqual(
                {
                    "target_words": 500,
                    "hard_words": 600,
                    "target_tokens": 800,
                    "hard_tokens": 900,
                },
                module.LAYER_ROOT_CONTENT_BUDGETS["domain-extension"],
            )
            self.assertEqual(
                "governed-body-excluding-registry-targeted-references",
                module.LAYER_ROOT_CONTENT_BUDGET_SCOPE,
            )

    def test_content_budget_classification_uses_closed_boundaries(self) -> None:
        with _module_without_tiktoken() as (module, _imports):
            values = {
                "token_count": 700,
                "target_words": 500,
                "hard_words": 600,
                "target_tokens": 800,
                "hard_tokens": 900,
            }
            expected = (
                (500, "KEEP"),
                (501, "REVIEW_DENSITY"),
                (540, "REVIEW_DENSITY"),
                (541, "TIGHTEN_BODY"),
                (600, "TIGHTEN_BODY"),
                (601, "BLOCK"),
            )
            for word_count, classification in expected:
                with self.subTest(word_count=word_count):
                    self.assertEqual(
                        classification,
                        module.classify_content_budget(
                            word_count=word_count,
                            **values,
                        ),
                    )

    def test_foundation_budget_contract_uses_synthetic_boundaries(self) -> None:
        with _module_without_tiktoken() as (module, _imports):
            for content_class, expected in (
                (
                    "compact",
                    ((499, "TIGHTEN_BODY"), (500, "TIGHTEN_BODY"), (501, "BLOCK")),
                ),
                (
                    "complex",
                    ((599, "TIGHTEN_BODY"), (600, "TIGHTEN_BODY"), (601, "BLOCK")),
                ),
            ):
                budget = module.foundation_content_budget(content_class)
                for word_count, classification in expected:
                    with self.subTest(
                        content_class=content_class,
                        dimension="words",
                        word_count=word_count,
                    ):
                        self.assertEqual(
                            classification,
                            module.classify_content_budget(
                                word_count=word_count,
                                token_count=899,
                                target_words=budget["target_words"],
                                hard_words=budget["hard_words"],
                                hard_tokens=module.FOUNDATION_CONTENT_HARD_TOKENS,
                            ),
                        )

            compact = module.foundation_content_budget("compact")
            for token_count, classification in (
                (899, "KEEP"),
                (900, "KEEP"),
                (901, "BLOCK"),
            ):
                with self.subTest(dimension="tokens", token_count=token_count):
                    self.assertEqual(
                        classification,
                        module.classify_content_budget(
                            word_count=compact["target_words"],
                            token_count=token_count,
                            target_words=compact["target_words"],
                            hard_words=compact["hard_words"],
                            hard_tokens=module.FOUNDATION_CONTENT_HARD_TOKENS,
                        ),
                    )

            with self.assertRaises(module.ValidationProblem):
                module.foundation_content_budget("unknown")
            with self.assertRaises(TypeError):
                module.foundation_content_budget({"content_class": "compact"})
            with self.assertRaisesRegex(
                module.ValidationProblem,
                "token target requires a token hard limit",
            ):
                module.classify_content_budget(
                    word_count=400,
                    token_count=801,
                    target_words=400,
                    hard_words=500,
                    target_tokens=800,
                    hard_tokens=None,
                )

    def test_only_canonical_registry_projection_is_blankable_metadata(self) -> None:
        with _module_without_tiktoken() as (module, _imports):
            canonical = (
                "# Root\n\nDecision text.\n\n## Targeted References\n\n"
                "| Path | Type | Load when | Do not load when | Required by | Required output |\n"
                "|---|---|---|---|---|---|\n"
                "| [checklist](references/checklist.md) | decision-checklist | "
                "cache invalidation changes affect correctness | no cache behavior changes | "
                "task-agent | checklist-result |\n"
            )
            governed = module.strip_registry_targeted_reference_projection(
                canonical
            )
            self.assertEqual(
                len(canonical.splitlines()), len(governed.splitlines())
            )
            self.assertIn("Decision text.", governed)
            self.assertNotIn("cache invalidation", governed)

            bare = canonical.replace(
                "| [checklist](references/checklist.md) | decision-checklist | "
                "cache invalidation changes affect correctness | no cache behavior changes | "
                "task-agent | checklist-result |",
                "- [checklist.md](references/checklist.md)",
            )
            self.assertEqual(
                bare, module.strip_registry_targeted_reference_projection(bare)
            )

            for path in (
                "references/../checklist.md",
                "references//checklist.md",
                "references/./checklist.md",
                " references/checklist.md",
                "references/checklist.md ",
                "references/bad path.md",
                "references/bad[name].md",
                "references/bad(name).md",
                r"references/bad\name.md",
                "references/bad|name.md",
            ):
                with self.subTest(path=path):
                    noncanonical = canonical.replace(
                        "references/checklist.md",
                        path,
                    )
                    self.assertEqual(
                        noncanonical,
                        module.strip_registry_targeted_reference_projection(
                            noncanonical
                        ),
                    )

    def test_compact_table_serializer_has_one_canonical_pipe_escape(self) -> None:
        with _module_without_tiktoken() as (module, _imports):
            self.assertEqual(
                "| First | Second |\n|---|---|\n| alpha\\|beta | gamma |",
                module.render_compact_markdown_table(
                    ("First", "Second"),
                    (("alpha|beta", "gamma"),),
                    "fixture",
                ),
            )
            with self.assertRaisesRegex(module.ValidationProblem, "backslashes"):
                module.render_compact_markdown_table(
                    ("First",),
                    ((r"alpha\\beta",),),
                    "fixture",
                )

    def test_projection_stripper_rejects_every_noncanonical_table_shape(self) -> None:
        with _module_without_tiktoken() as (module, _imports):
            canonical = (
                "# Root\n\n## Targeted References\n\n"
                "| Path | Type | Load when | Do not load when | Required by | Required output |\n"
                "|---|---|---|---|---|---|\n"
                "| [checklist](references/checklist.md) | decision-checklist | "
                "cache invalidation changes affect correctness | no cache behavior changes | "
                "task-agent | checklist-result |\n"
            )
            row = (
                "| [checklist](references/checklist.md) | decision-checklist | "
                "cache invalidation changes affect correctness | no cache behavior changes | "
                "task-agent | checklist-result |"
            )
            header = (
                "| Path | Type | Load when | Do not load when | Required by | Required output |"
            )
            noncanonical = (
                canonical.replace(
                    "## Targeted References\n\n",
                    "## Targeted References \n\n",
                ),
                canonical.replace(
                    "## Targeted References\n\n",
                    "## Targeted References\n",
                ),
                canonical.replace(
                    "task-agent | checklist-result |",
                    "task-agent, task-agent | checklist-result |",
                ),
                canonical.replace(
                    "checklist-result |",
                    "checklist-result, checklist-result |",
                ),
                canonical.replace("[checklist]", "[custom label]"),
                canonical.replace("Path | Type", "Type | Path"),
                canonical.replace("|---|---|---|---|---|---|", "| --- | --- | --- | --- | --- | --- |"),
                canonical.replace(header, header + " Extra"),
                canonical.replace(" | checklist-result |", " |"),
                canonical.replace(" | checklist-result |", " | checklist-result | extra |"),
                canonical.replace("affect correctness |", "affect | correctness |"),
                canonical.replace("affect correctness |", r"affect \\q correctness |"),
                canonical.replace("affect correctness |", "affect correctness  |"),
                canonical.replace("decision-checklist", "template"),
                canonical.replace(row + "\n", row + "\n" + row + "\n"),
                canonical.replace(row + "\n", ""),
                (
                    "# Root\n\n## Targeted References\n\n"
                    f"{header}\n|---|---|---|---|---|---|\n"
                ),
                (
                    "# Root\n\n## Targeted References\n\n"
                    "- [checklist](references/checklist.md)\n"
                    "  - Load when: cache invalidation changes affect correctness\n"
                    "  - Do not load when: no cache behavior changes\n"
                    "  - Required by: task-agent\n"
                    "  - Required output: checklist-result\n"
                ),
                canonical + canonical.split("## Targeted References\n\n", 1)[1],
                canonical + "\n\n",
            )
            for markdown in noncanonical:
                with self.subTest(markdown=markdown):
                    self.assertEqual(
                        markdown,
                        module.strip_registry_targeted_reference_projection(markdown),
                    )

            sentinel = (
                "# Root\n\n## Targeted References\n\n"
                "- No task-local Reference is indexed for this Skill.\n"
            )
            self.assertNotEqual(
                sentinel,
                module.strip_registry_targeted_reference_projection(sentinel),
            )

    def test_projection_stripper_requires_contextual_exact_terminator(self) -> None:
        with _module_without_tiktoken() as (module, _imports):
            table = (
                "## Targeted References\n\n"
                "| Path | Type | Load when | Do not load when | Required by | Required output |\n"
                "|---|---|---|---|---|---|\n"
                "| [checklist](references/checklist.md) | decision-checklist | "
                "cache invalidation changes affect correctness | no cache behavior changes | "
                "task-agent | checklist-result |"
            )
            sentinel = (
                "## Targeted References\n\n"
                "- No task-local Reference is indexed for this Skill."
            )

            for label, core, eof_lines, h2_lines in (
                ("table", table, 5, 6),
                ("sentinel", sentinel, 3, 4),
            ):
                with self.subTest(shape=label, terminator="eof-canonical"):
                    markdown = core + "\n"
                    self.assertNotEqual(
                        markdown,
                        module.strip_registry_targeted_reference_projection(markdown),
                    )
                    self.assertEqual(
                        eof_lines,
                        module.registry_targeted_reference_projection_line_count(markdown),
                    )
                for suffix in ("", "\n\n", "\n\n\n"):
                    with self.subTest(shape=label, terminator=repr(suffix)):
                        markdown = core + suffix
                        self.assertEqual(
                            markdown,
                            module.strip_registry_targeted_reference_projection(markdown),
                        )
                        self.assertEqual(
                            0,
                            module.registry_targeted_reference_projection_line_count(markdown),
                        )

                canonical_h2 = core + "\n\n## Next\n\nDecision.\n"
                with self.subTest(shape=label, terminator="h2-canonical"):
                    stripped = module.strip_registry_targeted_reference_projection(
                        canonical_h2
                    )
                    self.assertNotEqual(canonical_h2, stripped)
                    self.assertIn("## Next\n\nDecision.\n", stripped)
                    self.assertEqual(canonical_h2.count("\n"), stripped.count("\n"))
                    self.assertEqual(
                        h2_lines,
                        module.registry_targeted_reference_projection_line_count(
                            canonical_h2
                        ),
                    )
                for separator in ("", "\n", "\n\n\n"):
                    with self.subTest(shape=label, terminator=f"h2-{separator!r}"):
                        markdown = core + separator + "## Next\n"
                        self.assertEqual(
                            markdown,
                            module.strip_registry_targeted_reference_projection(markdown),
                        )
                        self.assertEqual(
                            0,
                            module.registry_targeted_reference_projection_line_count(markdown),
                        )

    def test_frontmatter_body_projection_requires_proven_raw_source(self) -> None:
        with _module_without_tiktoken() as (module, _imports):
            prefix = "---\nname: fixture\ndescription: Fixture.\n---\n"
            table = (
                "## Targeted References\n\n"
                "| Path | Type | Load when | Do not load when | Required by | Required output |\n"
                "|---|---|---|---|---|---|\n"
                "| [checklist](references/checklist.md) | decision-checklist | "
                "cache invalidation changes affect correctness | no cache behavior changes | "
                "task-agent | checklist-result |"
            )
            sentinel = (
                "## Targeted References\n\n"
                "- No task-local Reference is indexed for this Skill."
            )
            for label, projection, eof_lines, h2_lines in (
                ("table", table, 5, 6),
                ("sentinel", sentinel, 3, 4),
            ):
                body = "\n# Root\n\n" + projection
                canonical_source = prefix + body + "\n"
                with self.subTest(shape=label, source="canonical-eof"):
                    governed = (
                        module.strip_frontmatter_body_targeted_reference_projection(
                            body,
                            canonical_source,
                        )
                    )
                    self.assertNotEqual(body, governed)
                    self.assertEqual(len(body.splitlines()), len(governed.splitlines()))
                    self.assertEqual(
                        eof_lines,
                        module.frontmatter_body_targeted_reference_projection_line_count(
                            body,
                            canonical_source,
                        ),
                    )

                for source_label, raw_source in (
                    ("missing-eof", prefix + body),
                    ("double-eof", prefix + body + "\n\n"),
                    (
                        "crlf-source",
                        (prefix + body + "\n").replace("\n", "\r\n"),
                    ),
                    ("fragment-mismatch", prefix + body.replace("# Root", "# Other") + "\n"),
                    ("non-frontmatter", body + "\n"),
                ):
                    with self.subTest(shape=label, source=source_label):
                        self.assertEqual(
                            body,
                            module.strip_frontmatter_body_targeted_reference_projection(
                                body,
                                raw_source,
                            ),
                        )
                        self.assertEqual(
                            0,
                            module.frontmatter_body_targeted_reference_projection_line_count(
                                body,
                                raw_source,
                            ),
                        )

                h2_body = body + "\n\n## Next\n\nDecision."
                h2_source = prefix + h2_body + "\n"
                with self.subTest(shape=label, source="canonical-before-h2"):
                    governed = (
                        module.strip_frontmatter_body_targeted_reference_projection(
                            h2_body,
                            h2_source,
                        )
                    )
                    self.assertNotEqual(h2_body, governed)
                    self.assertIn("## Next\n\nDecision.", governed)
                    self.assertEqual(
                        h2_lines,
                        module.frontmatter_body_targeted_reference_projection_line_count(
                            h2_body,
                            h2_source,
                        ),
                    )

    def test_raw_text_reader_preserves_on_disk_newline_sequences(self) -> None:
        with _module_without_tiktoken() as (module, _imports):
            with tempfile.TemporaryDirectory() as raw:
                path = Path(raw) / "fixture.md"
                source = "alpha\r\nbeta\ngamma\r"
                path.write_bytes(source.encode("utf-8"))

                self.assertEqual(source, module.read_text_preserve_newlines(path))


class Repair177OccurrenceMatcherValidationRedTests(unittest.TestCase):
    MATCHER_FIELDS = (
        "contract",
        "rollout",
        "action",
        "combine",
        "relations",
    )
    RELATION_FIELDS = (
        "atom",
        "operator",
        "scope",
        "actions",
        "objects",
        "owner_relation",
        "non_owner_modifiers",
    )
    OWNER_RELATION_FIELDS = ("mode", "qualifiers")
    BUSINESS_OBJECTS = [
        "business invariant",
        "business invariants",
        "domain invariant",
        "domain invariants",
        "business policy",
        "business policies",
        "domain policy",
        "domain policies",
        "business calculation",
        "business calculations",
        "domain calculation",
        "domain calculations",
        "business constraint",
        "business constraints",
        "domain constraint",
        "domain constraints",
        "business rule",
        "business rules",
        "domain rule",
        "domain rules",
        "business decision authority",
        "domain decision authority",
    ]
    STATE_OBJECTS = [
        "state machine",
        "state machines",
        "lifecycle state",
        "lifecycle states",
        "lifecycle transition",
        "lifecycle transitions",
        "allowed transition",
        "allowed transitions",
        "allowed lifecycle transition",
        "allowed lifecycle transitions",
        "forbidden transition",
        "forbidden transitions",
        "forbidden lifecycle transition",
        "forbidden lifecycle transitions",
        "state guard",
        "state guards",
        "transition guard",
        "transition guards",
        "terminal state",
        "terminal states",
    ]

    @classmethod
    def _matcher(
        cls,
        *,
        atom: str,
        actions: list[str],
        objects: list[str],
        mode: str,
        modifiers: list[str],
    ) -> dict[str, object]:
        return {
            "contract": "foundation-occurrence-matcher/v1",
            "rollout": "enabled",
            "action": "analysis-only",
            "combine": "any",
            "relations": [
                {
                    "atom": atom,
                    "operator": "governed-object-occurrence",
                    "scope": "bounded-clause",
                    "actions": actions,
                    "objects": objects,
                    "owner_relation": {
                        "mode": mode,
                        "qualifiers": ["business", "domain"],
                    },
                    "non_owner_modifiers": modifiers,
                }
            ],
        }

    @classmethod
    def _business_matcher(cls) -> dict[str, object]:
        return cls._matcher(
            atom="business-rule-occurrence",
            actions=["analyze", "analyse", "extract"],
            objects=list(cls.BUSINESS_OBJECTS),
            mode="intrinsic-qualified-object",
            modifiers=["accepted", "current", "existing", "material"],
        )

    @classmethod
    def _state_matcher(cls) -> dict[str, object]:
        return cls._matcher(
            atom="state-machine-occurrence",
            actions=["analyze", "analyse", "model"],
            objects=list(cls.STATE_OBJECTS),
            mode="immediate-qualified-subject",
            modifiers=[
                "accepted",
                "current",
                "existing",
                "material",
                "proposed",
                "target",
            ],
        )

    def test_repair177_occurrence_matcher_closed_schema_matrix(self) -> None:
        with _module_without_tiktoken() as (module, _imports):
            validator = getattr(
                module,
                "_foundation_runtime_matcher_errors",
                None,
            )
            self.assertTrue(
                callable(validator),
                "the existing private matcher-schema owner must remain reused",
            )
            if not callable(validator):
                return

            business = self._business_matcher()
            state = self._state_matcher()
            self.assertEqual(
                [],
                validator(
                    copy.deepcopy(business),
                    ["business-rule-occurrence"],
                    "repair177.business",
                ),
            )
            self.assertEqual(
                [],
                validator(
                    copy.deepcopy(state),
                    ["state-machine-occurrence"],
                    "repair177.state",
                ),
            )
            combined = copy.deepcopy(business)
            combined["relations"].append(
                copy.deepcopy(state["relations"][0])
            )
            combined_atoms = [
                "business-rule-occurrence",
                "state-machine-occurrence",
            ]
            self.assertEqual(
                [],
                validator(
                    copy.deepcopy(combined),
                    combined_atoms,
                    "repair177.combined-selected-rows",
                ),
                "the validator must select each relation's own vocabulary "
                "instead of one union/global list",
            )
            self.assertEqual(
                self.MATCHER_FIELDS,
                tuple(business),
            )
            self.assertEqual(
                self.RELATION_FIELDS,
                tuple(business["relations"][0]),
            )
            self.assertEqual(
                self.OWNER_RELATION_FIELDS,
                tuple(business["relations"][0]["owner_relation"]),
            )

            cases: list[tuple[str, object, list[str], tuple[str, ...]]] = []

            cases.append(
                (
                    "matcher-nonmapping",
                    "not-a-mapping",
                    ["business-rule-occurrence"],
                    ("mapping",),
                )
            )
            for field in self.MATCHER_FIELDS:
                value = copy.deepcopy(business)
                del value[field]
                cases.append(
                    (
                        f"matcher-missing-{field}",
                        value,
                        ["business-rule-occurrence"],
                        (field, "required"),
                    )
                )
            value = copy.deepcopy(business)
            value["unexpected"] = "closed"
            cases.append(
                (
                    "matcher-unknown",
                    value,
                    ["business-rule-occurrence"],
                    ("unexpected", "unknown"),
                )
            )
            value = {
                field: copy.deepcopy(business[field])
                for field in reversed(self.MATCHER_FIELDS)
            }
            cases.append(
                (
                    "matcher-reordered",
                    value,
                    ["business-rule-occurrence"],
                    ("field order",),
                )
            )
            for field, invalid in (
                ("contract", "foundation-occurrence-matcher/v2"),
                ("rollout", "disabled"),
                ("action", "implementation"),
                ("combine", "all"),
            ):
                value = copy.deepcopy(business)
                value[field] = invalid
                cases.append(
                    (
                        f"matcher-wrong-{field}",
                        value,
                        ["business-rule-occurrence"],
                        (field,),
                    )
                )

            for label, relations in (
                ("relations-nonlist", {}),
                ("relations-empty", []),
                (
                    "relations-oversized",
                    copy.deepcopy(business["relations"]) * 2,
                ),
                ("relation-nonmapping", ["not-a-mapping"]),
            ):
                value = copy.deepcopy(business)
                value["relations"] = relations
                cases.append(
                    (
                        label,
                        value,
                        ["business-rule-occurrence"],
                        ("relations",),
                    )
                )

            for field in self.RELATION_FIELDS:
                value = copy.deepcopy(business)
                del value["relations"][0][field]
                cases.append(
                    (
                        f"relation-missing-{field}",
                        value,
                        ["business-rule-occurrence"],
                        (field, "required"),
                    )
                )
            value = copy.deepcopy(business)
            value["relations"][0]["unexpected"] = "closed"
            cases.append(
                (
                    "relation-unknown",
                    value,
                    ["business-rule-occurrence"],
                    ("unexpected", "unknown"),
                )
            )
            value = copy.deepcopy(business)
            relation = value["relations"][0]
            value["relations"][0] = {
                field: relation[field]
                for field in reversed(self.RELATION_FIELDS)
            }
            cases.append(
                (
                    "relation-reordered",
                    value,
                    ["business-rule-occurrence"],
                    ("field order",),
                )
            )

            for label, atoms, mutation in (
                (
                    "atom-misaligned",
                    ["other-occurrence"],
                    lambda value: None,
                ),
                (
                    "atom-duplicate",
                    [
                        "business-rule-occurrence",
                        "business-rule-occurrence",
                    ],
                    lambda value: value["relations"].append(
                        copy.deepcopy(value["relations"][0])
                    ),
                ),
                (
                    "atom-out-of-order",
                    [
                        "state-machine-occurrence",
                        "business-rule-occurrence",
                    ],
                    lambda value: (
                        value["relations"].append(
                            copy.deepcopy(value["relations"][0])
                        ),
                        value["relations"][0].__setitem__(
                            "atom",
                            "business-rule-occurrence",
                        ),
                        value["relations"][1].__setitem__(
                            "atom",
                            "state-machine-occurrence",
                        ),
                    ),
                ),
            ):
                value = copy.deepcopy(business)
                mutation(value)
                cases.append((label, value, atoms, ("atom",)))

            for field, invalid in (
                ("operator", "substring"),
                ("scope", "whole-prompt"),
            ):
                value = copy.deepcopy(business)
                value["relations"][0][field] = invalid
                cases.append(
                    (
                        f"relation-wrong-{field}",
                        value,
                        ["business-rule-occurrence"],
                        (field,),
                    )
                )

            for field, invalid, fragments in (
                ("actions", {}, ("actions", "list")),
                ("actions", [], ("actions", "non-empty")),
                (
                    "actions",
                    ["analyze", "analyze"],
                    ("actions", "duplicate"),
                ),
                (
                    "actions",
                    ["Analyze"],
                    ("actions", "normalized"),
                ),
                (
                    "actions",
                    ["review"],
                    ("actions",),
                ),
                (
                    "actions",
                    ["analyze", "analyse", "extract", "model"],
                    ("actions",),
                ),
                ("objects", {}, ("objects", "list")),
                ("objects", [], ("objects", "non-empty")),
                (
                    "objects",
                    [
                        self.BUSINESS_OBJECTS[0],
                        self.BUSINESS_OBJECTS[0],
                    ],
                    ("objects", "duplicate"),
                ),
                (
                    "objects",
                    ["Business invariant"],
                    ("objects", "normalized"),
                ),
                (
                    "objects",
                    self.BUSINESS_OBJECTS + ["domain decision authorities"],
                    ("objects",),
                ),
                (
                    "objects",
                    self.STATE_OBJECTS,
                    ("objects",),
                ),
            ):
                value = copy.deepcopy(business)
                value["relations"][0][field] = invalid
                cases.append(
                    (
                        f"relation-invalid-{field}-{len(cases)}",
                        value,
                        ["business-rule-occurrence"],
                        fragments,
                    )
                )

            owner_path = "owner_relation"
            for field in self.OWNER_RELATION_FIELDS:
                value = copy.deepcopy(business)
                del value["relations"][0][owner_path][field]
                cases.append(
                    (
                        f"owner-missing-{field}",
                        value,
                        ["business-rule-occurrence"],
                        (owner_path, field, "required"),
                    )
                )
            for label, owner, fragments in (
                ("owner-nonmapping", [], (owner_path, "mapping")),
                (
                    "owner-unknown",
                    {
                        "mode": "intrinsic-qualified-object",
                        "qualifiers": ["business", "domain"],
                        "unexpected": True,
                    },
                    ("unexpected", "unknown"),
                ),
                (
                    "owner-reordered",
                    {
                        "qualifiers": ["business", "domain"],
                        "mode": "intrinsic-qualified-object",
                    },
                    (owner_path, "field order"),
                ),
                (
                    "owner-mode",
                    {
                        "mode": "remote-qualified-object",
                        "qualifiers": ["business", "domain"],
                    },
                    ("mode",),
                ),
                (
                    "qualifiers-nonlist",
                    {
                        "mode": "intrinsic-qualified-object",
                        "qualifiers": {},
                    },
                    ("qualifiers", "list"),
                ),
                (
                    "qualifiers-empty",
                    {
                        "mode": "intrinsic-qualified-object",
                        "qualifiers": [],
                    },
                    ("qualifiers", "non-empty"),
                ),
                (
                    "qualifiers-duplicate",
                    {
                        "mode": "intrinsic-qualified-object",
                        "qualifiers": ["business", "business"],
                    },
                    ("qualifiers", "duplicate"),
                ),
                (
                    "qualifiers-reordered",
                    {
                        "mode": "intrinsic-qualified-object",
                        "qualifiers": ["domain", "business"],
                    },
                    ("qualifiers", "order"),
                ),
                (
                    "qualifiers-workflow",
                    {
                        "mode": "intrinsic-qualified-object",
                        "qualifiers": ["business", "workflow"],
                    },
                    ("qualifiers",),
                ),
                (
                    "qualifiers-product",
                    {
                        "mode": "intrinsic-qualified-object",
                        "qualifiers": ["business", "product"],
                    },
                    ("qualifiers",),
                ),
            ):
                value = copy.deepcopy(business)
                value["relations"][0][owner_path] = owner
                cases.append(
                    (
                        label,
                        value,
                        ["business-rule-occurrence"],
                        fragments,
                    )
                )

            value = copy.deepcopy(business)
            value["relations"][0]["objects"][0] = "invariant"
            cases.append(
                (
                    "business-object-unqualified",
                    value,
                    ["business-rule-occurrence"],
                    ("objects",),
                )
            )
            value = copy.deepcopy(state)
            value["relations"][0]["owner_relation"]["mode"] = (
                "intrinsic-qualified-object"
            )
            cases.append(
                (
                    "state-intrinsic-mode",
                    value,
                    ["state-machine-occurrence"],
                    ("mode",),
                )
            )
            value = copy.deepcopy(state)
            value["relations"][0]["owner_relation"]["qualifiers"] = [
                "business",
                "workflow",
            ]
            cases.append(
                (
                    "state-workflow-owner",
                    value,
                    ["state-machine-occurrence"],
                    ("qualifiers",),
                )
            )

            for label, modifiers, fragments in (
                ("modifiers-nonlist", {}, ("non_owner_modifiers", "list")),
                (
                    "modifiers-duplicate",
                    ["accepted", "accepted"],
                    ("non_owner_modifiers", "duplicate"),
                ),
                (
                    "modifiers-nonnormalized",
                    ["Accepted"],
                    ("non_owner_modifiers", "normalized"),
                ),
                (
                    "modifiers-reordered",
                    ["current", "accepted", "existing", "material"],
                    ("non_owner_modifiers",),
                ),
                (
                    "modifiers-oversized",
                    [
                        "accepted",
                        "current",
                        "existing",
                        "material",
                        "proposed",
                    ],
                    ("non_owner_modifiers",),
                ),
                (
                    "modifiers-unknown",
                    ["accepted", "current", "existing", "revised"],
                    ("non_owner_modifiers",),
                ),
            ):
                value = copy.deepcopy(business)
                value["relations"][0]["non_owner_modifiers"] = modifiers
                cases.append(
                    (
                        label,
                        value,
                        ["business-rule-occurrence"],
                        fragments,
                    )
                )

            state_selected_cases = (
                (
                    "state-selected-modifiers-missing",
                    "non_owner_modifiers",
                    [
                        "accepted",
                        "current",
                        "existing",
                        "material",
                        "proposed",
                    ],
                    ("relations[1].non_owner_modifiers",),
                ),
                (
                    "state-selected-modifiers-reordered",
                    "non_owner_modifiers",
                    [
                        "current",
                        "accepted",
                        "existing",
                        "material",
                        "proposed",
                        "target",
                    ],
                    ("relations[1].non_owner_modifiers",),
                ),
                (
                    "state-selected-modifiers-duplicate",
                    "non_owner_modifiers",
                    [
                        "accepted",
                        "current",
                        "existing",
                        "material",
                        "proposed",
                        "accepted",
                    ],
                    ("relations[1].non_owner_modifiers", "duplicate"),
                ),
                (
                    "state-selected-modifiers-extra",
                    "non_owner_modifiers",
                    [
                        "accepted",
                        "current",
                        "existing",
                        "material",
                        "proposed",
                        "target",
                        "revised",
                    ],
                    ("relations[1].non_owner_modifiers",),
                ),
                (
                    "state-selected-actions-nonlist",
                    "actions",
                    {},
                    ("relations[1].actions", "list"),
                ),
                (
                    "state-selected-actions-empty",
                    "actions",
                    [],
                    ("relations[1].actions", "non-empty"),
                ),
                (
                    "state-selected-actions-reordered",
                    "actions",
                    ["analyse", "analyze", "model"],
                    ("relations[1].actions",),
                ),
                (
                    "state-selected-actions-duplicate",
                    "actions",
                    ["analyze", "analyse", "analyze"],
                    ("relations[1].actions", "duplicate"),
                ),
                (
                    "state-selected-actions-extra",
                    "actions",
                    ["analyze", "analyse", "model", "extract"],
                    ("relations[1].actions",),
                ),
                (
                    "state-selected-objects-nonlist",
                    "objects",
                    {},
                    ("relations[1].objects", "list"),
                ),
                (
                    "state-selected-objects-empty",
                    "objects",
                    [],
                    ("relations[1].objects", "non-empty"),
                ),
                (
                    "state-selected-objects-reordered",
                    "objects",
                    [
                        self.STATE_OBJECTS[1],
                        self.STATE_OBJECTS[0],
                        *self.STATE_OBJECTS[2:],
                    ],
                    ("relations[1].objects",),
                ),
                (
                    "state-selected-objects-duplicate",
                    "objects",
                    [
                        self.STATE_OBJECTS[0],
                        self.STATE_OBJECTS[0],
                        *self.STATE_OBJECTS[2:],
                    ],
                    ("relations[1].objects", "duplicate"),
                ),
                (
                    "state-selected-objects-extra",
                    "objects",
                    [*self.STATE_OBJECTS, "workflow state"],
                    ("relations[1].objects",),
                ),
            )
            for label, field, invalid, fragments in state_selected_cases:
                value = copy.deepcopy(combined)
                value["relations"][1][field] = invalid
                cases.append((label, value, combined_atoms, fragments))

            violations: list[str] = []
            for label, value, atoms, fragments in cases:
                errors = validator(value, atoms, f"repair177.{label}")
                diagnostic = "; ".join(errors)
                if not errors:
                    violations.append(f"{label}: malformed schema was accepted")
                    continue
                missing = [
                    fragment
                    for fragment in fragments
                    if fragment not in diagnostic
                ]
                if missing:
                    violations.append(
                        f"{label}: missing diagnostics {missing!r}: "
                        f"{diagnostic!r}"
                    )
                if (
                    label.startswith("state-selected-")
                    and ".relations[0]" in diagnostic
                ):
                    violations.append(
                        f"{label}: State-row mutation leaked a diagnostic "
                        f"onto the valid Business row: {diagnostic!r}"
                    )
            self.assertEqual([], violations)


class HandoffProjectionAndIntentTests(unittest.TestCase):
    @staticmethod
    def _load_validation() -> ModuleType:
        import sys
        scripts_dir = str(ROOT / "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        import validation_utils as mod
        return mod

    def test_p1_3_projection_tristate_partial_later_layer3_and_rejections(self) -> None:
        VALIDATION = self._load_validation()
        authority = VALIDATION.layer3_selector_authority(
            VALIDATION.load_yaml_file(ROOT / "src/registry/foundation-skills.yaml"),
            VALIDATION.load_yaml_file(ROOT / "src/registry/professional-skills.yaml"),
            VALIDATION.load_yaml_file(ROOT / "src/registry/domain-skills.yaml"),
            context="p1-3 projection contract",
        )
        selectors, partitions = VALIDATION.layer3_selector_normalized_control_projections(authority)
        owner = "data-middleware-change-builder"
        selected_l3 = ["data-migration-design", "transaction-consistency", "release-rollback"]
        base = selectors[f"{owner}.json"]

        # 1. Partial exact references preserve known item while keeping uncovered owners unresolved.
        partial_proj = VALIDATION.layer3_selector_runtime_projection(
            authority,
            professional_skill=owner,
            profile="task-agent",
            selection_owner="main-control-agent",
            exact_layer3=selected_l3,
            exact_professional_references=[],
            exact_layer3_references=[
                "references/layer3/transaction-consistency/references/evidence-patterns.md"
            ],
        )
        self.assertTrue(partial_proj["reference_selector_loaded"])
        self.assertEqual(
            ["data-migration-design", "release-rollback"],
            partial_proj["unresolved_reference_owners"],
        )
        self.assertEqual(
            {"data-migration-design", "release-rollback"},
            {r["owner_skill"] for r in partial_proj["reference_records"]},
        )

        # Expander agrees identically and loads ONLY uncovered owner partitions.
        uncovered_partitions = {
            name: partitions[f"{owner}/{name}.json"]
            for name in ("data-migration-design", "release-rollback")
        }
        partial_exp = VALIDATION.layer3_selector_expand_runtime_projection(
            base,
            uncovered_partitions,
            profile="task-agent",
            selection_owner="main-control-agent",
            exact_layer3=selected_l3,
            selected_layer3=selected_l3,
            exact_professional_references=[],
            exact_layer3_references=[
                "references/layer3/transaction-consistency/references/evidence-patterns.md"
            ],
        )
        self.assertEqual(partial_proj, partial_exp)

        # 2. Per-owner explicit empty [] distinguishes settled empty from unresolved.
        settled_empty = VALIDATION.layer3_selector_runtime_projection(
            authority,
            professional_skill=owner,
            profile="task-agent",
            selection_owner="main-control-agent",
            exact_layer3=selected_l3,
            exact_professional_references=[],
            exact_layer3_references={
                "data-migration-design": [],
                "transaction-consistency": [
                    "references/layer3/transaction-consistency/references/evidence-patterns.md"
                ],
                "release-rollback": [],
            },
        )
        self.assertFalse(settled_empty["reference_selector_loaded"])
        self.assertEqual([], settled_empty["unresolved_reference_owners"])
        self.assertEqual([], settled_empty["reference_records"])

        # 3. Unresolved Layer 3 with exact Primary still keeps reference selection open for later Layer 3.
        later_l3 = VALIDATION.layer3_selector_runtime_projection(
            authority,
            professional_skill=owner,
            profile="task-agent",
            selection_owner="main-control-agent",
            exact_layer3=None,
            exact_professional_references=["references/checklist.md"],
        )
        self.assertTrue(later_l3["selector_loaded"])
        self.assertTrue(later_l3["reference_selector_loaded"])
        self.assertTrue(later_l3["later_layer3_references_unresolved"])
        self.assertNotIn(owner, {r["owner_skill"] for r in later_l3["reference_records"]})

        # Expander with unresolved Layer 3 + later-selected Layer 3 requires ONLY the later-selected partition.
        later_exp = VALIDATION.layer3_selector_expand_runtime_projection(
            base,
            {"data-migration-design": partitions[f"{owner}/data-migration-design.json"]},
            profile="task-agent",
            selection_owner="main-control-agent",
            exact_layer3=None,
            selected_layer3=["data-migration-design"],
            exact_professional_references=["references/checklist.md"],
        )
        self.assertTrue(later_exp["selector_loaded"])
        self.assertTrue(later_exp["reference_selector_loaded"])
        self.assertTrue(later_exp["later_layer3_references_unresolved"])
        self.assertEqual(["data-migration-design"], later_exp["unresolved_reference_owners"])
        self.assertEqual(
            {"data-migration-design"},
            {r["owner_skill"] for r in later_exp["reference_records"]},
        )

        # 4. Reject alias duplicates, same-name wrong pages, index-as-body, mutex conflicts, missing mode.
        # Alias duplicates: bare Primary path + qualified Primary path
        with self.assertRaises(VALIDATION.ValidationProblem):
            VALIDATION.layer3_selector_runtime_projection(
                authority,
                professional_skill=owner,
                profile="task-agent",
                selection_owner="main-control-agent",
                exact_layer3=[],
                exact_references=[
                    "references/checklist.md",
                    f"{owner}:references/checklist.md",
                ],
            )
        # Alias duplicates: Layer 3 qualified + runtime nested path
        with self.assertRaises(VALIDATION.ValidationProblem):
            VALIDATION.layer3_selector_runtime_projection(
                authority,
                professional_skill=owner,
                profile="task-agent",
                selection_owner="main-control-agent",
                exact_layer3=["data-migration-design"],
                exact_references=[
                    "data-migration-design:references/checklist.md",
                    "references/layer3/data-migration-design/references/checklist.md",
                ],
            )
        # Same-name wrong page: bare Layer 3 path in expander binding or wrong owner dict entry
        with self.assertRaises(VALIDATION.ValidationProblem):
            VALIDATION.layer3_selector_expand_runtime_projection(
                base,
                None,
                profile="task-agent",
                selection_owner="main-control-agent",
                exact_layer3=["data-migration-design"],
                selected_layer3=["data-migration-design"],
                exact_references=["references/checklist.md"],
                exact_reference_bindings=[
                    {"owner_skill": "data-migration-design", "path": "references/checklist.md"}
                ],
            )
        with self.assertRaises(VALIDATION.ValidationProblem):
            VALIDATION.layer3_selector_runtime_projection(
                authority,
                professional_skill=owner,
                profile="task-agent",
                selection_owner="main-control-agent",
                exact_layer3=["data-migration-design", "release-rollback"],
                exact_professional_references=[],
                exact_layer3_references={
                    "data-migration-design": [
                        "references/layer3/release-rollback/references/checklist.md"
                    ],
                    "release-rollback": [],
                },
            )
        # Mutex conflict: declared conflicts_with AND snapshot + diff-only even when mode is omitted
        for bad_review_refs in (
            ["references/ai-review-pattern-catalog.md", "references/checklist.md"],
            ["references/snapshot-audit.md", "references/checklist.md"],
            ["references/snapshot-audit.md", "references/review-output-and-gates.md"],
        ):
            with self.subTest(bad_review_refs=bad_review_refs), self.assertRaises(
                VALIDATION.ValidationProblem
            ):
                VALIDATION.layer3_selector_runtime_projection(
                    authority,
                    professional_skill="ai-code-review-refactor",
                    profile="review-agent",
                    selection_owner="main-control-agent",
                    exact_layer3=[],
                    exact_references=bad_review_refs,
                )
        # Multiple mode-contracts rejected; missing required mode body rejected when mode explicit
        with self.assertRaises(VALIDATION.ValidationProblem):
            VALIDATION.layer3_selector_runtime_projection(
                authority,
                professional_skill="engineering-change-analysis",
                profile="analysis-agent",
                selection_owner="main-control-agent",
                exact_layer3=[],
                exact_references=[
                    "references/source-backed-answer.md",
                    "references/diagnosis-only.md",
                ],
            )
        with self.assertRaises(VALIDATION.ValidationProblem):
            VALIDATION.layer3_selector_runtime_projection(
                authority,
                professional_skill="engineering-change-analysis",
                profile="analysis-agent",
                selection_owner="main-control-agent",
                exact_layer3=[],
                exact_professional_references=[],
                mode="technical-investigation",
            )

    def test_review_request_intent_bilingual_pr_snapshot_and_migration_docs(self) -> None:
        VALIDATION = self._load_validation()
        pr = VALIDATION.review_request_intent("请 review 这个 PR，不要修改")
        self.assertTrue(pr["requested"])
        self.assertEqual("diff", pr["target"])
        self.assertTrue(pr["diff_requested"])

        for vague in ("请 review 一下", "Please review this."):
            with self.subTest(vague=vague):
                res = VALIDATION.review_request_intent(vague)
                self.assertTrue(res["requested"])
                self.assertEqual("none", res["target"])
                self.assertFalse(res["diff_requested"])

        for negated in ("不要 review", "不要做 review", "禁止 review", "请解释代码，不要 audit"):
            with self.subTest(negated=negated):
                res = VALIDATION.review_request_intent(negated)
                self.assertFalse(res["requested"])
                self.assertTrue(res["negated"])

        feedback = VALIDATION.review_request_intent("Address the PR review feedback on the parser.")
        self.assertFalse(feedback["requested"])

        for audit_noun in ("修复审计日志记录", "检查审计证据完整性"):
            with self.subTest(audit_noun=audit_noun):
                res = VALIDATION.review_request_intent(audit_noun)
                self.assertFalse(res["requested"])

        for snap in (
            "快照审计当前版本，不要求 diff",
            "请对当前提交做快照审计，无需 diff",
            "Please snapshot-audit current code without requiring a diff.",
        ):
            with self.subTest(snap=snap):
                res = VALIDATION.review_request_intent(snap)
                self.assertTrue(res["requested"])
                self.assertEqual("snapshot", res["target"])
                self.assertFalse(res["diff_requested"])

        for mig_doc in (
            "Review the migration docs for accuracy.",
            "请评审迁移文档与代码一致性",
            "Review the migration guide only.",
        ):
            with self.subTest(mig_doc=mig_doc):
                res = VALIDATION.review_request_intent(mig_doc)
                self.assertTrue(res["requested"])
                self.assertEqual("documentation", res["target"])
                self.assertFalse(res["diff_requested"])

        mig_risk = VALIDATION.review_request_intent(
            "Review the migration document for compatibility and rollback risks."
        )
        self.assertTrue(mig_risk["requested"])
        self.assertEqual("migration", mig_risk["target"])

        android_doc = VALIDATION.review_request_intent(
            "Only review Android Jetpack Compose screen documentation."
        )
        self.assertTrue(android_doc["requested"])
        self.assertEqual("none", android_doc["target"])

        rollout = VALIDATION.review_request_intent(
            "Review the production rollout decision for a material production apply and release rollback risk."
        )
        self.assertTrue(rollout["requested"])
        self.assertEqual("none", rollout["target"])
        self.assertFalse(rollout["diff_requested"])

        # Mixed-language object-scoped negation preserves different-object review
        # while cancelling same-object / backref review.
        for preserved_doc in (
            "只 review 这份迁移说明文档，不要 review 回滚方案。",
            "请 review 这份迁移文档的准确性，不要 review 兼容性或回滚代码。",
            "请 review 这份迁移说明文档，不要做代码 review。",
            "请 review 这份迁移说明文档，不要做代码评审。",
            "只 review 这份迁移说明文档，不做独立代码审查。",
            "Review the migration docs, do not do independent code review.",
            "Review the migration docs, do not do a code review.",
            "请 review 这份迁移说明文档（不要做代码 review）",
        ):
            with self.subTest(preserved_doc=preserved_doc):
                res = VALIDATION.review_request_intent(preserved_doc)
                self.assertTrue(res["requested"])
                self.assertFalse(res["negated"])
                self.assertEqual("documentation", res["target"])
                self.assertFalse(res["diff_requested"])

        for cancelled_same in (
            "请 review 这个 PR，但是不要做代码 review",
            "Review this PR, but do not do code review.",
            "Review this PR, but do not do independent code review.",
            "请 review 这个 PR，不要做任何独立评审",
            "请 review 迁移文档的回滚风险，不要 review 迁移文档的回滚风险",
            "请 review 这份迁移说明文档，不要 review 迁移文档",
        ):
            with self.subTest(cancelled_same=cancelled_same):
                res = VALIDATION.review_request_intent(cancelled_same)
                self.assertFalse(res["requested"])
                self.assertTrue(res["negated"])

    def test_layer3_selector_reachability_and_diagnosis_envelope_guidance(self) -> None:
        VALIDATION = self._load_validation()
        authority = VALIDATION.layer3_selector_authority(
            VALIDATION.load_yaml_file(ROOT / "src/registry/foundation-skills.yaml"),
            VALIDATION.load_yaml_file(ROOT / "src/registry/professional-skills.yaml"),
            VALIDATION.load_yaml_file(ROOT / "src/registry/domain-skills.yaml"),
            context="reachability alignment",
        )
        build_id = "AAECAwQFBgcICQoLDA0ODw"
        # 1. Background/guard tokens alone must NOT fire DTO/SDK/API/docs/contract-testing.
        api_proj = VALIDATION.layer3_selector_runtime_projection(
            authority,
            professional_skill="data-api-contract-changer",
            profile="analysis-agent",
            selection_owner="main-control-agent",
            exact_layer3=None,
        )
        self.assertEqual([], VALIDATION.layer3_selector_runtime_selection(api_proj, evidence_signals=["accepted-brief"], build_identity=build_id))
        self.assertEqual(["model-boundary-mapping"], VALIDATION.layer3_selector_runtime_selection(api_proj, evidence_signals=["dto-mapping"], build_identity=build_id))
        self.assertEqual(["sdk-library-contract-design"], VALIDATION.layer3_selector_runtime_selection(api_proj, evidence_signals=["sdk-contract"], build_identity=build_id))
        self.assertEqual(["model-boundary-mapping"], VALIDATION.layer3_selector_runtime_selection(api_proj, evidence_signals=["accepted-brief", "dto-mapping"], build_identity=build_id))
        self.assertEqual(["sdk-library-contract-design"], VALIDATION.layer3_selector_runtime_selection(api_proj, evidence_signals=["accepted-brief", "sdk-contract"], build_identity=build_id))
        self.assertEqual([], VALIDATION.layer3_selector_runtime_selection(api_proj, evidence_signals=["no-security-sink"], build_identity=build_id))
        self.assertEqual(["api-contract-design"], VALIDATION.layer3_selector_runtime_selection(api_proj, evidence_signals=["input-shape-change"], build_identity=build_id))

        integ_proj = VALIDATION.layer3_selector_runtime_projection(
            authority,
            professional_skill="integration-change-builder",
            profile="task-agent",
            selection_owner="main-control-agent",
            exact_layer3=None,
        )
        self.assertEqual([], VALIDATION.layer3_selector_runtime_selection(integ_proj, evidence_signals=["accepted-brief", "integration-handoff"], build_identity=build_id))
        self.assertEqual(
            ["contract-testing"],
            VALIDATION.layer3_selector_runtime_selection(
                integ_proj,
                evidence_signals=["prove provider consumer compatibility for an API event schema generated client or captured external behavior"],
                build_identity=build_id,
            ),
        )

        doc_proj = VALIDATION.layer3_selector_runtime_projection(
            authority,
            professional_skill="change-documentation-gate",
            profile="task-agent",
            selection_owner="main-control-agent",
            exact_layer3=None,
        )
        self.assertEqual([], VALIDATION.layer3_selector_runtime_selection(doc_proj, evidence_signals=["no-security-verdict"], build_identity=build_id))
        self.assertEqual(["documentation-generation"], VALIDATION.layer3_selector_runtime_selection(doc_proj, evidence_signals=["scanner-report-organization"], build_identity=build_id))

        sec_proj = VALIDATION.layer3_selector_runtime_projection(
            authority,
            professional_skill="security-privacy-gate",
            profile="analysis-agent",
            selection_owner="main-control-agent",
            exact_layer3=None,
        )
        self.assertEqual(["privacy-data-lifecycle"], VALIDATION.layer3_selector_runtime_selection(sec_proj, evidence_signals=["personal-data-purpose"], build_identity=build_id))
        self.assertEqual(["privacy-data-lifecycle"], VALIDATION.layer3_selector_runtime_selection(sec_proj, evidence_signals=["retention"], build_identity=build_id))

        eca_proj = VALIDATION.layer3_selector_runtime_projection(
            authority,
            professional_skill="engineering-change-analysis",
            profile="analysis-agent",
            selection_owner="main-control-agent",
            exact_layer3=None,
        )

        # Local concurrent write + transaction rollback selects both without cache/lease/distributed signals.
        both = VALIDATION.layer3_selector_runtime_selection(
            eca_proj,
            evidence_signals=[
                "control concurrent writes races locks leases optimistic conflicts and queues",
                "design transaction boundaries isolation consistency locking and conflict handling",
            ],
            build_identity=build_id,
        )
        self.assertEqual({"concurrency-control", "transaction-consistency"}, set(both))

        # 2. Domain Group 3 read-only assessment signal vs task-agent changed-surface only.
        for role, expected_group3 in (
            ("analysis-agent", ["changed-surface", "read-only-existing-mechanism-assessment"]),
            ("review-agent", ["changed-surface", "read-only-existing-mechanism-assessment"]),
            ("task-agent", ["changed-surface"]),
        ):
            proj = VALIDATION.layer3_selector_runtime_projection(
                authority,
                professional_skill="installed-client-change-builder" if role == "task-agent" else (
                    "engineering-change-analysis" if role == "analysis-agent" else "ai-code-review-refactor"
                ),
                profile=role,
                selection_owner="main-control-agent",
                exact_layer3=None,
            )
            android = next(s for s in proj["selectors"] if s["selector_id"] == "domain:android-platform-extension")
            self.assertEqual(expected_group3, android["positive_signal_groups"][2])

        # 3. Decision-envelope guidance constant.
        selectors, _partitions = VALIDATION.layer3_selector_normalized_control_projections(authority)
        raw_env = copy.deepcopy(selectors["engineering-change-analysis.json"])
        for row in raw_env["decisions"]:
            row["path"] = f"selectors/{Path(row['path']).name}"
        raw_env["complete"]["path"] = "selectors/complete.json"
        ai_env = VALIDATION.layer3_selector_ai_projection(raw_env)
        raw_slice = copy.deepcopy(selectors["engineering-change-analysis/failure-diagnosis-analysis.json"])
        raw_slice["projection"]["reference_records_partition"]["path_template"] = "../reference-records/{owner_skill}.json"
        ai_slice = VALIDATION.layer3_selector_ai_projection(raw_slice)
        self.assertEqual(VALIDATION.LAYER3_SELECTOR_AI_DECISION_ENVELOPE_GUIDANCE, ai_env["guidance"])
        self.assertEqual(VALIDATION.LAYER3_SELECTOR_AI_REFERENCE_GUIDANCE, ai_slice["guidance"])
        self.assertEqual([], VALIDATION.layer3_selector_ai_document_errors(ai_env))
        self.assertEqual([], VALIDATION.layer3_selector_ai_document_errors(ai_slice))

    def test_cached_route_and_professional_authorities_isolate_and_detect_live_edits(self) -> None:
        VALIDATION = self._load_validation()
        first = VALIDATION.professional_routing_authority()
        first["review_skills"].append("injected-fake-skill")
        second = VALIDATION.professional_routing_authority()
        self.assertNotIn("injected-fake-skill", second["review_skills"])

        with tempfile.TemporaryDirectory() as raw:
            tmp_path = Path(raw) / "professional-skills.yaml"
            source_path = ROOT / "src/registry/professional-skills.yaml"
            tmp_path.write_text(source_path.read_text(encoding="utf-8"), encoding="utf-8")
            before = VALIDATION.professional_routing_authority(tmp_path)
            self.assertIn("ai-code-review-refactor", before["review_skills"])
            # Mutating the file on disk immediately invalidates the text-keyed cache.
            tmp_path.write_text("professional_skills: []\n", encoding="utf-8")
            with self.assertRaises(VALIDATION.ValidationProblem):
                VALIDATION.professional_routing_authority(tmp_path)

    def test_section2_handoff_double_write_all_unresolved_routing_asset_and_three_engine_parity(self) -> None:
        VALIDATION = self._load_validation()
        import fixture_capsule_contract as FCC

        authority = VALIDATION.layer3_selector_authority(
            VALIDATION.load_yaml_file(ROOT / "src/registry/foundation-skills.yaml"),
            VALIDATION.load_yaml_file(ROOT / "src/registry/professional-skills.yaml"),
            VALIDATION.load_yaml_file(ROOT / "src/registry/domain-skills.yaml"),
            context="section2 contract parity",
        )
        selectors, partitions = VALIDATION.layer3_selector_normalized_control_projections(authority)
        owner = "data-middleware-change-builder"
        selected_l3 = ["data-migration-design", "transaction-consistency", "release-rollback"]
        tc_ref = "references/layer3/transaction-consistency/references/evidence-patterns.md"
        rr_ref = "references/layer3/release-rollback/references/evidence-patterns.md"
        dm_base = selectors[f"{owner}.json"]

        # 1. Bidirectional contradictory double-writes MUST be rejected.
        for bad_flat, bad_map in (
            ([tc_ref], {"release-rollback": [rr_ref]}),
            ([tc_ref], {"transaction-consistency": [tc_ref], "release-rollback": [rr_ref], "data-migration-design": []}),
            ([tc_ref], {"release-rollback": []}),
            ([], {"data-migration-design": None}),
            ([], {"transaction-consistency": [tc_ref]}),
        ):
            with self.subTest(bad_flat=bad_flat, bad_map=bad_map), self.assertRaises(FCC.FixtureCapsuleError):
                FCC.resolve_fixture_capsule_contract({
                    "profile": "task-agent",
                    "primary_skill": owner,
                    "layer3_skills": selected_l3,
                    "professional_references": [],
                    "layer3_references": bad_flat,
                    "layer3_references_by_owner": bad_map,
                    "goal": "Preserve migration compatibility.",
                    "write_scope": ["src/owner.py"],
                })

        # 2. All-unresolved by_owner returns layer3_references=None (distinct from settled []).
        for raw_map in (
            {"data-migration-design": None, "transaction-consistency": None, "release-rollback": None},
            {},
        ):
            with self.subTest(raw_map=raw_map):
                resolved_unres, _ = FCC.resolve_fixture_capsule_contract({
                    "profile": "task-agent",
                    "primary_skill": owner,
                    "layer3_skills": selected_l3,
                    "professional_references": [],
                    "layer3_references_by_owner": raw_map,
                    "goal": "Preserve migration compatibility.",
                    "write_scope": ["src/owner.py"],
                })
                self.assertIsNone(resolved_unres["layer3_references"])
                self.assertEqual(selected_l3, resolved_unres["unresolved_reference_owners"])
                self.assertFalse(resolved_unres["reference_selection_complete"])

        # 3. Genuine routing-asset-read keeps [] valid and rejects non-mode Primary refs (e.g. checklist.md).
        rar_ok, _ = FCC.resolve_fixture_capsule_contract({
            "profile": "analysis-agent",
            "primary_skill": "engineering-change-analysis",
            "purpose": "routing-asset-read",
            "asset_paths": ["references/professional-skill-router.md"],
            "layer3_skills": [],
            "professional_references": [],
            "layer3_references": [],
            "goal": "Return routing asset text.",
        })
        self.assertTrue(rar_ok["is_routing_asset_read"])
        self.assertTrue(rar_ok["reference_selection_complete"])
        with self.assertRaises(FCC.FixtureCapsuleError):
            FCC.resolve_fixture_capsule_contract({
                "profile": "analysis-agent",
                "primary_skill": "engineering-change-analysis",
                "purpose": "routing-asset-read",
                "asset_paths": ["references/professional-skill-router.md"],
                "layer3_skills": [],
                "professional_references": ["references/checklist.md"],
                "layer3_references": [],
                "goal": "Return routing asset text.",
            })

        # 4. Exact 3-way parity: source projection == normalized projection == fixture capsule contract.
        eca_base = selectors["engineering-change-analysis/complete.json"]
        eca_src = VALIDATION.layer3_selector_runtime_projection(
            authority,
            professional_skill="engineering-change-analysis",
            profile="analysis-agent",
            selection_owner="main-control-agent",
            exact_layer3=[],
            exact_professional_references=None,
            exact_layer3_references=[],
            mode="source-backed-answer",
        )
        eca_norm = VALIDATION.layer3_selector_expand_runtime_projection(
            eca_base,
            {"engineering-change-analysis": partitions["engineering-change-analysis/engineering-change-analysis.json"]},
            profile="analysis-agent",
            selection_owner="main-control-agent",
            exact_layer3=[],
            selected_layer3=[],
            exact_professional_references=None,
            exact_layer3_references=[],
            mode="source-backed-answer",
        )
        eca_cap, _ = FCC.resolve_fixture_capsule_contract({
            "profile": "analysis-agent",
            "primary_skill": "engineering-change-analysis",
            "mode": "source-backed-answer",
            "layer3_skills": [],
            "layer3_references": [],
            "goal": "Answer which owner controls retry semantics.",
        })
        self.assertEqual(eca_src, eca_norm)
        self.assertEqual(eca_src["unresolved_reference_owners"], eca_cap["unresolved_reference_owners"])
        self.assertEqual(["engineering-change-analysis"], eca_cap["unresolved_reference_owners"])
        self.assertFalse(eca_cap["reference_selection_complete"])

        mixed_map = {
            "data-migration-design": [],
            "transaction-consistency": [tc_ref],
            "release-rollback": None,
        }
        src_mixed = VALIDATION.layer3_selector_runtime_projection(
            authority,
            professional_skill=owner,
            profile="task-agent",
            selection_owner="main-control-agent",
            exact_layer3=selected_l3,
            exact_professional_references=[],
            exact_layer3_references=mixed_map,
        )
        norm_mixed = VALIDATION.layer3_selector_expand_runtime_projection(
            dm_base,
            {"release-rollback": partitions[f"{owner}/release-rollback.json"]},
            profile="task-agent",
            selection_owner="main-control-agent",
            exact_layer3=selected_l3,
            selected_layer3=selected_l3,
            exact_professional_references=[],
            exact_layer3_references=mixed_map,
        )
        cap_mixed, _ = FCC.resolve_fixture_capsule_contract({
            "profile": "task-agent",
            "primary_skill": owner,
            "layer3_skills": selected_l3,
            "professional_references": [],
            "layer3_references_by_owner": mixed_map,
            "goal": "Preserve migration compatibility.",
            "write_scope": ["src/owner.py"],
        })
        self.assertEqual(src_mixed, norm_mixed)
        self.assertEqual(src_mixed["unresolved_reference_owners"], cap_mixed["unresolved_reference_owners"])
        self.assertEqual(["release-rollback"], cap_mixed["unresolved_reference_owners"])
        self.assertEqual([tc_ref], cap_mixed["layer3_references"])

        # 5. P1 #2: layer3_references=[] with partial or empty layer3_references_by_owner
        #    MUST be rejected as contradictory double-write (never promote omitted owners to "empty").
        for bad_by_owner in ({"data-migration-design": []}, {}):
            with self.subTest(bad_by_owner=bad_by_owner), self.assertRaises(FCC.FixtureCapsuleError):
                FCC.resolve_fixture_capsule_contract({
                    "profile": "task-agent",
                    "primary_skill": owner,
                    "layer3_skills": ["data-migration-design", "transaction-consistency"],
                    "professional_references": [],
                    "layer3_references": [],
                    "layer3_references_by_owner": bad_by_owner,
                    "goal": "Preserve migration compatibility.",
                    "write_scope": ["src/owner.py"],
                })
        # Complete explicit [] map agreeing with layer3_references=[] remains valid.
        ok_empty_pair, _ = FCC.resolve_fixture_capsule_contract({
            "profile": "task-agent",
            "primary_skill": owner,
            "layer3_skills": ["data-migration-design", "transaction-consistency"],
            "professional_references": [],
            "layer3_references": [],
            "layer3_references_by_owner": {
                "data-migration-design": [],
                "transaction-consistency": [],
            },
            "goal": "Preserve migration compatibility.",
            "write_scope": ["src/owner.py"],
        })
        self.assertTrue(ok_empty_pair["reference_selection_complete"])
        self.assertEqual([], ok_empty_pair["layer3_references"])

    def test_wave1_grouped_flat_parity_write_scope_routing_read_supplied_and_notify(
        self,
    ) -> None:
        VALIDATION = self._load_validation()
        import fixture_capsule_contract as FCC

        authority = VALIDATION.layer3_selector_authority(
            VALIDATION.load_yaml_file(ROOT / "src/registry/foundation-skills.yaml"),
            VALIDATION.load_yaml_file(ROOT / "src/registry/professional-skills.yaml"),
            VALIDATION.load_yaml_file(ROOT / "src/registry/domain-skills.yaml"),
            context="wave1 handoff parity",
        )
        selectors, partitions = VALIDATION.layer3_selector_normalized_control_projections(authority)
        owner = "data-middleware-change-builder"
        selected_l3 = ["data-migration-design", "transaction-consistency", "release-rollback"]
        tc_ref = "references/layer3/transaction-consistency/references/evidence-patterns.md"
        rr_ref = "references/layer3/release-rollback/references/evidence-patterns.md"
        dm_base = selectors[f"{owner}.json"]
        all_dm_partitions = {
            name: partitions[f"{owner}/{name}.json"]
            for name in [owner, *selected_l3]
        }

        # 1. Grouped vs flat all-unresolved exact parity in BOTH projection & expander.
        flat_unres = VALIDATION.layer3_selector_runtime_projection(
            authority,
            professional_skill=owner,
            profile="task-agent",
            selection_owner="main-control-agent",
            exact_layer3=selected_l3,
            exact_professional_references=None,
            exact_layer3_references=None,
        )
        for grouped_unres_in in (
            {name: None for name in selected_l3},
            {},
        ):
            with self.subTest(grouped_unres=grouped_unres_in):
                map_unres = VALIDATION.layer3_selector_runtime_projection(
                    authority,
                    professional_skill=owner,
                    profile="task-agent",
                    selection_owner="main-control-agent",
                    exact_layer3=selected_l3,
                    exact_professional_references=None,
                    exact_layer3_references=grouped_unres_in,
                )
                self.assertEqual(flat_unres, map_unres)
                self.assertIsNone(map_unres["exact_references"])
                exp_unres = VALIDATION.layer3_selector_expand_runtime_projection(
                    dm_base,
                    all_dm_partitions,
                    profile="task-agent",
                    selection_owner="main-control-agent",
                    exact_layer3=selected_l3,
                    selected_layer3=selected_l3,
                    exact_professional_references=None,
                    exact_layer3_references=grouped_unres_in,
                )
                self.assertEqual(flat_unres, exp_unres)

        # 2. write_scope=[] explicitly forbids writes vs omitted write_scope; malformed rejected.
        res_empty_ws, rend_empty_ws = FCC.resolve_fixture_capsule_contract({
            "profile": "task-agent",
            "primary_skill": "backend-change-builder",
            "layer3_skills": [],
            "professional_references": [],
            "layer3_references": [],
            "goal": "Read-only inspection.",
            "write_scope": [],
        })
        res_omit_ws, rend_omit_ws = FCC.resolve_fixture_capsule_contract({
            "profile": "task-agent",
            "primary_skill": "backend-change-builder",
            "layer3_skills": [],
            "professional_references": [],
            "layer3_references": [],
            "goal": "Read-only inspection.",
        })
        self.assertTrue(res_empty_ws["writes_forbidden"])
        self.assertEqual([], res_empty_ws["write_scope"])
        self.assertIn("Write scope: [] (writes forbidden)", rend_empty_ws)
        self.assertFalse(res_omit_ws["writes_forbidden"])
        self.assertIsNone(res_omit_ws["write_scope"])
        self.assertNotIn("Write scope", rend_omit_ws)
        self.assertNotEqual(rend_empty_ws, rend_omit_ws)
        for bad_field, bad_val in (
            ("write_scope", "src/owner.py"),
            ("write_scope", ["../escape.py"]),
            ("write_scope", ["/abs/path.py"]),
            ("write_scope", ["src//owner.py"]),
            ("write_targets", "src/owner.py"),
            ("constraints", "no edits"),
        ):
            with self.subTest(bad_field=bad_field, bad_val=bad_val), self.assertRaises(FCC.FixtureCapsuleError):
                FCC.resolve_fixture_capsule_contract({
                    "profile": "task-agent",
                    "primary_skill": "backend-change-builder",
                    "layer3_skills": [],
                    "professional_references": [],
                    "layer3_references": [],
                    "goal": "Fix owner.",
                    bad_field: bad_val,
                })

        # 3. routing-asset-read: safe relative asset_paths, omitted prof_refs never emits business partition, renders asset_paths.
        rar_omit_prof, rar_rend = FCC.resolve_fixture_capsule_contract({
            "profile": "analysis-agent",
            "primary_skill": "engineering-change-analysis",
            "purpose": "routing-asset-read",
            "asset_paths": ["references/professional-skill-router.md"],
            "layer3_skills": [],
            "layer3_references": [],
            "goal": "Return routing asset text.",
        })
        self.assertTrue(rar_omit_prof["is_routing_asset_read"])
        self.assertEqual([], rar_omit_prof["unresolved_reference_owners"])
        self.assertEqual([], rar_omit_prof["professional_references"])
        self.assertTrue(rar_omit_prof["reference_selection_complete"])
        self.assertIn("Routing assets:\n- references/professional-skill-router.md", rar_rend)
        self.assertNotIn("engineering-change-analysis.json", rar_rend)
        for bad_asset in (
            ["./references/professional-skill-router.md"],
            ["references//professional-skill-router.md"],
            ["references/./professional-skill-router.md"],
            ["../src/a.md"],
            ["/etc/passwd"],
        ):
            with self.subTest(bad_asset=bad_asset), self.assertRaises(FCC.FixtureCapsuleError):
                FCC.resolve_fixture_capsule_contract({
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "purpose": "routing-asset-read",
                    "asset_paths": bad_asset,
                    "layer3_skills": [],
                    "professional_references": [],
                    "layer3_references": [],
                    "goal": "Return routing asset text.",
                })

        # 4. supplied_bodies validation on initial dispatch (valid SKILL.md + own role + ref vs wrong role/root/skill/summary).
        ok_supplied, _ = FCC.resolve_fixture_capsule_contract({
            "profile": "analysis-agent",
            "primary_skill": "engineering-change-analysis",
            "mode": "diagnosis-only",
            "layer3_skills": ["failure-diagnosis"],
            "professional_references": ["references/diagnosis-only.md"],
            "layer3_references_by_owner": {"failure-diagnosis": []},
            "goal": "Diagnose failure.",
            "supplied_bodies": {
                "SKILL.md": {"from_package": True},
                "references/analysis-agent.md": {"from_package": True},
                "references/diagnosis-only.md": {"from_package": True},
                "references/layer3/failure-diagnosis.md": {"from_package": True},
            },
        })
        self.assertEqual(
            {
                "SKILL.md",
                "references/analysis-agent.md",
                "references/diagnosis-only.md",
                "references/layer3/failure-diagnosis.md",
            },
            set(ok_supplied["supplied_bodies"]),
        )
        for bad_label, bad_sb in (
            ("wrong-role-prompt", {"references/task-agent.md": {"from_package": True}}),
            ("wrong-professional-root", {"/rd-skills-fixture/skills/backend-change-builder/references/checklist.md": {"from_package": True}}),
            ("cross-skill-from-package", {"references/diagnosis-only.md": {"from_package_skill": "quality-test-gate", "from_package_path": "references/checklist.md"}}),
            ("summary-only", {"references/diagnosis-only.md": "Summary: short excerpt"}),
            ("unapproved-ref", {"references/checklist.md": {"from_package": True}}),
        ):
            with self.subTest(bad_supplied=bad_label), self.assertRaises(FCC.FixtureCapsuleError):
                FCC.resolve_fixture_capsule_contract({
                    "profile": "analysis-agent",
                    "primary_skill": "engineering-change-analysis",
                    "mode": "diagnosis-only",
                    "layer3_skills": ["failure-diagnosis"],
                    "professional_references": ["references/diagnosis-only.md"],
                    "layer3_references_by_owner": {"failure-diagnosis": []},
                    "goal": "Diagnose failure.",
                    "supplied_bodies": bad_sb,
                })

        # 5. Shared notify contract helpers: reopen only release-rollback, new owner never inherits [],
        #    mode switch, permission narrowing, fictional/conflicting rejection.
        dm_dispatch = {
            "profile": "task-agent",
            "primary_skill": owner,
            "layer3_skills": selected_l3,
            "professional_references": [],
            "layer3_references_by_owner": {
                "data-migration-design": [],
                "transaction-consistency": [tc_ref],
                "release-rollback": [],
            },
            "goal": "Preserve migration compatibility.",
            "write_scope": ["src/owner.py"],
            "validation": "pytest",
        }
        dm_state = FCC.initial_handoff_state(dm_dispatch)
        reopen_rr = FCC.apply_notify_handoff_update(
            dm_state,
            {"layer3_references_by_owner": {"release-rollback": None}},
        )
        self.assertEqual(["release-rollback"], reopen_rr["reopened_owners"])
        self.assertEqual(["release-rollback"], reopen_rr["resolved"]["unresolved_reference_owners"])
        self.assertEqual("empty", reopen_rr["resolved"]["layer3_owner_states"]["data-migration-design"])
        self.assertEqual([tc_ref], reopen_rr["resolved"]["layer3_references"])

        # Add new Layer 3 owner when prior set was []: new owner MUST become unresolved, never inherit [].
        empty_dm_state = FCC.initial_handoff_state({
            **dm_dispatch,
            "layer3_skills": ["data-migration-design"],
            "layer3_references_by_owner": {"data-migration-design": []},
        })
        added_owner = FCC.apply_notify_handoff_update(
            empty_dm_state,
            {"add_layer3_skills": ["release-rollback"]},
        )
        self.assertEqual(["release-rollback"], added_owner["added_layer3"])
        self.assertEqual(["release-rollback"], added_owner["reopened_owners"])
        self.assertEqual("empty", added_owner["resolved"]["layer3_owner_states"]["data-migration-design"])
        self.assertEqual("unresolved", added_owner["resolved"]["layer3_owner_states"]["release-rollback"])

        # Permission narrowing renders non-empty handoff text & updates writes_forbidden.
        narrowed = FCC.apply_notify_handoff_update(dm_state, {"write_scope": []})
        self.assertTrue(narrowed["resolved"]["writes_forbidden"])
        self.assertIn("Write scope: [] (writes forbidden)", narrowed["rendered_notify"])

        # ECA source-backed-answer -> diagnosis-only clean replace vs mismatched rejection.
        eca_state = FCC.initial_handoff_state({
            "profile": "analysis-agent",
            "primary_skill": "engineering-change-analysis",
            "mode": "source-backed-answer",
            "layer3_skills": [],
            "professional_references": ["references/source-backed-answer.md"],
            "layer3_references": [],
            "goal": "Explain retry owner.",
        })
        switched = FCC.apply_notify_handoff_update(
            eca_state,
            {
                "mode": "diagnosis-only",
                "professional_references": ["references/diagnosis-only.md"],
                "add_layer3_skills": ["failure-diagnosis"],
                "layer3_references_by_owner": {
                    "failure-diagnosis": [
                        "references/layer3/failure-diagnosis/references/evidence-freshness.md"
                    ]
                },
                "supplied_bodies": {
                    "references/diagnosis-only.md": {"from_package": True},
                    "references/layer3/failure-diagnosis.md": {"from_package": True},
                },
            },
        )
        self.assertEqual("diagnosis-only", switched["resolved"]["mode"])
        self.assertIn("references/source-backed-answer.md", switched["removed_references"])
        self.assertIn("references/diagnosis-only.md", switched["supplied_bodies"])

        # Reject fictional paths, ECA mode mismatch, and contradictory flat/grouped notify updates.
        with self.assertRaises(FCC.FixtureCapsuleError):
            FCC.apply_notify_handoff_update(eca_state, {"mode": "diagnosis-only"})
        with self.assertRaises(FCC.FixtureCapsuleError):
            FCC.apply_notify_handoff_update(
                dm_state,
                {"layer3_references": ["references/layer3/release-rollback/references/fictional.md"]},
            )
        with self.assertRaises(FCC.FixtureCapsuleError):
            FCC.apply_notify_handoff_update(
                dm_state,
                {"layer3_references": [], "layer3_references_by_owner": {"release-rollback": [rr_ref]}},
            )

    def test_wave1_unified_review_request_intent_withdrawal_quality_and_negation(
        self,
    ) -> None:
        VALIDATION = self._load_validation()

        # Review withdrawal: retracted=True, requested=False (never inverted to requested=True).
        for wd_prompt, exp_neg in (
            ("Drop the review requirement and finish after adding the new test.", False),
            ("Withdraw the independent review requirement.", False),
            ("Cancel the independent review.", False),
            ("撤回独立评审要求，补完测试即可。", False),
            ("取消评审要求，不需要做 review 了。", True),
        ):
            with self.subTest(withdrawal=wd_prompt):
                res = VALIDATION.review_request_intent(wd_prompt)
                self.assertFalse(res["requested"], res)
                self.assertTrue(res["retracted"], res)
                self.assertEqual(exp_neg, res["negated"], res)

        # Positive cases merged from oracle + #7 P0 fixes.
        for prompt, exp_target, exp_diff in (
            ("最后对终版做一次独立 review。", "none", False),
            ("Also require a final independent review.", "none", False),
            ("Require a final independent review of the final diff.", "diff", True),
            ("Do not evaluate test coverage; review the PR code diff for correctness.", "diff", True),
            ("Do not assess test coverage; please review this PR diff.", "diff", True),
            ("Judge whether the current refund tests have adequate coverage and freshness; do not run tests or edit files.", "quality", False),
            ("Judge only whether the current test proof is fresh enough without running tests.", "quality", False),
            ("Review only whether the new test run proves the timeout retry fix; do not rerun tests.", "quality", False),
            ("只判断当前退款测试的覆盖率和验证新鲜度是否足够，不要跑测试也不要改代码。", "quality", False),
            ("只判断当前验证证据新鲜度，不运行测试也不改代码。", "quality", False),
            ("只评估这次测试运行结果是否足以证明超时重试修复，不要重跑测试。", "quality", False),
            ("核查现有测试是否覆盖超时重试；不跑测试，不改代码。", "quality", False),
            ("在不跑测试、不改代码的前提下，核查现有测试是否覆盖了超时重试。", "quality", False),
            ("审查这份包含服务端修复和新增测试的 diff。", "diff", True),
            ("Cancel code edits; review this PR diff.", "diff", True),
            ("Drop column legacy_flag in migration and review the migration for rollback risk.", "migration", False),
            ("Drop the migration docs review; review this PR diff instead.", "diff", True),
        ):
            with self.subTest(positive=prompt):
                res = VALIDATION.review_request_intent(prompt)
                self.assertTrue(res["requested"], res)
                self.assertFalse(res["retracted"], res)
                self.assertFalse(res["negated"], res)
                self.assertEqual(exp_target, res["target"], res)
                self.assertEqual(exp_diff, res["diff_requested"], res)

        # Negative controls: explain-only & mixed implementation requests must NOT become review.
        for neg_prompt in (
            "只解释一下这个测试为什么存在，不要改代码也不要跑测试。",
            "只说明一下现有验证逻辑，不要跑测试也不改代码。",
            "Check whether existing tests cover timeout retries and then fix the server-side retry bug.",
            "检查现有测试有没有覆盖超时重试，然后修服务端重试 bug。",
        ):
            with self.subTest(control=neg_prompt):
                res = VALIDATION.review_request_intent(neg_prompt)
                self.assertFalse(res["requested"], res)

    def test_round2_review_intent_negation_withdrawal_zh_object_and_require_guards(
        self,
    ) -> None:
        VALIDATION = self._load_validation()

        # P0-3(a): Negated quality verb must NOT leak into positive_subclauses.
        for prompt, exp_target in (
            ("Do not judge test freshness; review the architecture artifact.", "architecture"),
            ("Do not evaluate test coverage; review the Engineering Brief.", "engineering-artifact"),
            ("不要评估测试覆盖率，评审这份工程简报。", "engineering-artifact"),
            ("不要做测试覆盖评估，评审这份工程简报。", "engineering-artifact"),
        ):
            with self.subTest(p0_3a=prompt):
                res = VALIDATION.review_request_intent(prompt)
                self.assertTrue(res["requested"], res)
                self.assertFalse(res["negated"], res)
                self.assertFalse(res["retracted"], res)
                self.assertEqual(exp_target, res["target"], res)

        # P0-3(b): Withdrawal guards for non-review nouns & leading negators.
        for prompt, exp_req, exp_target in (
            ("Remove audit logging from the service and review the PR diff.", True, "diff"),
            ("Drop the review comments from the file and review the PR diff.", True, "diff"),
            ("去掉审计日志并审查这次代码改动。", True, "diff"),
            ("不要撤回独立评审要求，请评审这份 diff。", True, "diff"),
            ("Do not drop the independent review requirement.", False, "none"),
            ("Do not drop the independent review requirement and review the PR diff.", True, "diff"),
            ("Update the docs without dropping the review requirement.", False, "none"),
            ("Do not edit review comments; review the PR diff.", True, "diff"),
            ("Remove the review button from the UI and review the PR diff.", True, "diff"),
            ("Remove the review field from the response payload and review the PR diff.", True, "diff"),
            ("Do not remove the review button from the UI; review the PR diff.", True, "diff"),
        ):
            with self.subTest(p0_3b=prompt):
                res = VALIDATION.review_request_intent(prompt)
                self.assertEqual(exp_req, res["requested"], res)
                self.assertFalse(res["retracted"], res)
                self.assertFalse(res["negated"], res)
                self.assertEqual(exp_target, res["target"], res)

        # P1-1: ZH object-before-评估 quality review & negation.
        for prompt, exp_req, exp_neg, exp_target in (
            ("只做测试覆盖评估，不跑测试也不改代码。", True, False, "quality"),
            ("只做验证新鲜度评估，不要跑测试也不改代码。", True, False, "quality"),
            ("不要做测试覆盖评估。", False, True, "none"),
            ("不做测试覆盖评估。", False, True, "none"),
            ("做一个退款测试方案，不改代码。", False, False, "none"),
            ("做一个测试覆盖评估报告。", False, False, "none"),
            ("做一次测试覆盖评估，然后修复服务端重试 bug。", False, False, "none"),
        ):
            with self.subTest(p1_1=prompt):
                res = VALIDATION.review_request_intent(prompt)
                self.assertEqual(exp_req, res["requested"], res)
                self.assertEqual(exp_neg, res["negated"], res)
                self.assertFalse(res["retracted"], res)
                self.assertEqual(exp_target, res["target"], res)

        # P1-7: Interrogative / explain-only `require ... review` must NOT request review.
        for prompt, exp_req in (
            ("Does this change require a review?", False),
            ("Does this change require an independent review?", False),
            ("Do we require a review?", False),
            ("Explain which changes require a review.", False),
            ("Explain when we require a review.", False),
            ("Also require a final independent review.", True),
            ("Require a final independent review of the final diff.", True),
            ("Fix the bug, add a test, and require a final independent review.", True),
        ):
            with self.subTest(p1_7=prompt):
                res = VALIDATION.review_request_intent(prompt)
                self.assertEqual(exp_req, res["requested"], res)

    def test_round2_notify_disjoint_ws_cancel_supplied_bodies_revoke_validation_and_host_ws(
        self,
    ) -> None:
        import fixture_capsule_contract as FCC

        dm_state = FCC.initial_handoff_state({
            "profile": "task-agent",
            "primary_skill": "data-middleware-change-builder",
            "layer3_skills": ["release-rollback"],
            "professional_references": [],
            "layer3_references_by_owner": {"release-rollback": []},
            "goal": "Update.",
            "write_scope": ["src/a.py", "src/b.py"],
            "validation": "pytest",
        })

        # P1-4: Disjoint revoke_write_scope + reauthorize_write_scope both apply.
        disj = FCC.apply_notify_handoff_update(
            dm_state,
            {"revoke_write_scope": ["src/a.py"], "reauthorize_write_scope": ["src/c.py"]},
        )
        self.assertEqual(["src/b.py", "src/c.py"], disj["resolved"]["write_scope"])
        self.assertFalse(disj["resolved"]["writes_forbidden"])

        # P1-4: Contradictory cancel=True + non-empty write_scope / reauthorize rejected.
        for bad_cancel in (
            {"cancel": True, "write_scope": ["src/a.py"]},
            {"cancel": True, "write_scope": None},
            {"cancel": True, "reauthorize_write_scope": ["src/c.py"]},
        ):
            with self.subTest(bad_cancel=bad_cancel), self.assertRaises(FCC.FixtureCapsuleError):
                FCC.apply_notify_handoff_update(dm_state, bad_cancel)
        ok_cancel = FCC.apply_notify_handoff_update(dm_state, {"cancel": True, "write_scope": []})
        self.assertTrue(ok_cancel["cancelled"])
        self.assertTrue(ok_cancel["resolved"]["writes_forbidden"])

        # Round 3 P2: Subsequent full-replace non-empty write_scope without cancel resets cancelled=False,
        # while empty [] preserves cancelled=True.
        still_cancelled = FCC.apply_notify_handoff_update(ok_cancel["state"], {"write_scope": []})
        self.assertTrue(still_cancelled["cancelled"])
        self.assertTrue(still_cancelled["resolved"]["writes_forbidden"])
        reopened_after_cancel = FCC.apply_notify_handoff_update(
            ok_cancel["state"], {"write_scope": ["src/c.py"]}
        )
        self.assertFalse(reopened_after_cancel["cancelled"])
        self.assertFalse(reopened_after_cancel["resolved"]["writes_forbidden"])
        self.assertEqual(["src/c.py"], reopened_after_cancel["resolved"]["write_scope"])

        # P1-5: supplied_bodies content+from_package_skill, empty strings, and context_bodies fallback.
        eca_base = {
            "profile": "analysis-agent",
            "primary_skill": "engineering-change-analysis",
            "mode": "diagnosis-only",
            "layer3_skills": [],
            "professional_references": ["references/diagnosis-only.md"],
            "layer3_references": [],
            "goal": "Diagnose.",
        }
        for label, extra in (
            (
                "partial-content-with-from-package-skill",
                {
                    "supplied_bodies": {
                        "references/diagnosis-only.md": {
                            "from_package_skill": "engineering-change-analysis",
                            "content": "Summary: truncated excerpt",
                        }
                    }
                },
            ),
            (
                "empty-from-package-skill-and-path",
                {
                    "supplied_bodies": {
                        "references/diagnosis-only.md": {
                            "from_package_skill": "",
                            "from_package_path": "",
                        }
                    }
                },
            ),
            (
                "empty-supplied-with-invalid-context-bodies",
                {
                    "supplied_bodies": {},
                    "context_bodies": {
                        "references/diagnosis-only.md": "Summary: truncated excerpt"
                    },
                },
            ),
            (
                "from-package-false-with-skill",
                {
                    "supplied_bodies": {
                        "references/diagnosis-only.md": {
                            "from_package_skill": "engineering-change-analysis",
                            "from_package": False,
                        }
                    }
                },
            ),
        ):
            with self.subTest(p1_5=label), self.assertRaises(FCC.FixtureCapsuleError):
                FCC.resolve_fixture_capsule_contract({**eca_base, **extra})

        # P2-2: Unsafe revoke_write_scope / host_write_scope & fictional revoke entries rejected.
        for label, bad_notify in (
            ("escape-revoke-ws", {"revoke_write_scope": ["../escape.py"]}),
            ("abs-reauth-ws", {"reauthorize_write_scope": ["/abs/path.py"]}),
            ("escape-host-ws", {"host_write_scope": ["../escape.py"]}),
            ("fictional-revoke-l3", {"revoke_layer3_skills": ["fictional-layer3"]}),
            ("unauthorized-revoke-l3", {"revoke_layer3_skills": ["ios-navigation"]}),
            (
                "fictional-revoke-l3-ref",
                {"revoke_layer3_references": ["references/layer3/release-rollback/references/fictional.md"]},
            ),
            ("fictional-revoke-prof-ref", {"revoke_professional_references": ["references/fictional.md"]}),
        ):
            with self.subTest(p2_2_notify=label), self.assertRaises(FCC.FixtureCapsuleError):
                FCC.apply_notify_handoff_update(dm_state, bad_notify)

        # P2-2: Foreign Primary-exclusive modes rejected; implementation mode preserved.
        for prim, prof, bad_mode in (
            ("backend-change-builder", "task-agent", "diagnosis-only"),
            ("backend-change-builder", "task-agent", "source-backed-answer"),
            ("data-middleware-change-builder", "task-agent", "technical-investigation"),
            ("quality-test-gate", "review-agent", "diff-review"),
            ("quality-test-gate", "review-agent", "snapshot-audit"),
        ):
            with self.subTest(p2_2_mode=(prim, bad_mode)), self.assertRaises(FCC.FixtureCapsuleError):
                FCC.resolve_fixture_capsule_contract({
                    "profile": prof,
                    "primary_skill": prim,
                    "mode": bad_mode,
                    "layer3_skills": [],
                    "professional_references": [],
                    "layer3_references": [],
                    "goal": "Work.",
                })
        ok_impl, _ = FCC.resolve_fixture_capsule_contract({
            "profile": "task-agent",
            "primary_skill": "backend-change-builder",
            "mode": "implementation",
            "layer3_skills": [],
            "professional_references": [],
            "layer3_references": [],
            "goal": "Fix.",
        })
        self.assertEqual("implementation", ok_impl["mode"])

        # 2C-P2-1: render_notify_handoff_text renders host_write_scope (non-empty, [], None).
        self.assertIn(
            "Host write scope: src/a.py, src/b.py",
            FCC.render_notify_handoff_text({"host_write_scope": ["src/a.py", "src/b.py"]}),
        )
        self.assertIn(
            "Host write scope: [] (writes forbidden)",
            FCC.render_notify_handoff_text({"host_write_scope": []}),
        )
        self.assertIn(
            "Host write scope: unresolved",
            FCC.render_notify_handoff_text({"host_write_scope": None}),
        )

    def test_dynamic_routing_handoff_and_review_withdrawal_contracts(self) -> None:
        """Section 1 & 2 handoff edge cases: write_scope=[], host_write_scope, cancel, review mode switch, NL withdrawal."""
        VALIDATION = self._load_validation()
        import fixture_capsule_contract as FCC

        # write_scope=[] conflicts with write_targets at dispatch.
        with self.assertRaises(FCC.FixtureCapsuleError):
            FCC.resolve_fixture_capsule_contract({
                "profile": "task-agent",
                "primary_skill": "backend-change-builder",
                "layer3_skills": [],
                "professional_references": [],
                "layer3_references": [],
                "mode": "implementation",
                "goal": "Fix.",
                "write_scope": [],
                "write_targets": ["src/a.py"],
                "validation": "pytest",
            })

        # Explicit layer3_references=None conflicts with settled grouped layer3_references_by_owner.
        with self.assertRaises(FCC.FixtureCapsuleError):
            FCC.resolve_fixture_capsule_contract({
                "profile": "task-agent",
                "primary_skill": "data-middleware-change-builder",
                "layer3_skills": ["release-rollback"],
                "professional_references": [],
                "layer3_references": None,
                "layer3_references_by_owner": {"release-rollback": []},
                "mode": "implementation",
                "goal": "Fix.",
                "write_scope": ["src/a.py"],
                "validation": "pytest",
            })

        # host_write_scope validation + persistence across notify; cancel rejects write_scope=None/write_targets/host_write_scope.
        base_task_step = {
            "profile": "task-agent",
            "primary_skill": "backend-change-builder",
            "layer3_skills": [],
            "professional_references": [],
            "layer3_references": [],
            "mode": "implementation",
            "goal": "Fix.",
            "write_scope": ["src/a.py"],
            "host_write_scope": ["src/a.py"],
            "validation": "pytest",
        }
        resolved, _ = FCC.resolve_fixture_capsule_contract(base_task_step)
        state = FCC.initial_handoff_state(base_task_step, resolved)
        self.assertEqual(["src/a.py"], state["host_write_scope"])
        for bad_cancel in (
            {"cancelled": True, "write_scope": None},
            {"cancelled": True, "write_targets": ["src/a.py"]},
            {"cancelled": True, "host_write_scope": ["src/a.py"]},
        ):
            with self.subTest(bad_cancel=bad_cancel), self.assertRaises(FCC.FixtureCapsuleError):
                FCC.apply_notify_handoff_update(state, bad_cancel)

        # revoke_write_scope records revoked paths even when write_scope is None/glob.
        none_ws_state = copy.deepcopy(state)
        none_ws_state["write_scope"] = None
        upd_rev = FCC.apply_notify_handoff_update(none_ws_state, {"revoke_write_scope": ["src/secret.py"]})
        self.assertIn("src/secret.py", upd_rev["state"]["revoked_write_scope"])

        # ai-code-review-refactor diff-review <-> snapshot-audit switch via notify is rejected.
        rev_step = {
            "profile": "review-agent",
            "primary_skill": "ai-code-review-refactor",
            "layer3_skills": [],
            "professional_references": [],
            "layer3_references": [],
            "mode": "diff-review",
            "goal": "Review diff.",
        }
        rev_res, _ = FCC.resolve_fixture_capsule_contract(rev_step)
        rev_state = FCC.initial_handoff_state(rev_step, rev_res)
        with self.assertRaises(FCC.FixtureCapsuleError):
            FCC.apply_notify_handoff_update(
                rev_state,
                {"mode": "snapshot-audit", "professional_references": ["references/snapshot-audit.md"]},
            )

        # Re-adding a previously revoked Layer 3 skill clears its child references from revoked_items.
        obs_step = {
            "profile": "task-agent",
            "primary_skill": "reliability-observability-gate",
            "layer3_skills": ["degradation-circuit-breaking"],
            "professional_references": [],
            "layer3_references_by_owner": {
                "degradation-circuit-breaking": [
                    "references/layer3/degradation-circuit-breaking/references/evidence-patterns.md"
                ]
            },
            "goal": "Update retries.",
            "write_scope": ["src/a.py"],
            "validation": "pytest",
        }
        obs_res, _ = FCC.resolve_fixture_capsule_contract(obs_step)
        obs_state = FCC.initial_handoff_state(obs_step, obs_res)
        u1 = FCC.apply_notify_handoff_update(obs_state, {"revoke_layer3_skills": ["degradation-circuit-breaking"]})
        u2 = FCC.apply_notify_handoff_update(
            u1["state"],
            {
                "add_layer3_skills": ["degradation-circuit-breaking"],
                "layer3_references_by_owner": {
                    "degradation-circuit-breaking": [
                        "references/layer3/degradation-circuit-breaking/references/evidence-patterns.md"
                    ]
                },
            },
        )
        self.assertNotIn(
            "references/layer3/degradation-circuit-breaking/references/evidence-patterns.md",
            u2["state"]["revoked_items"],
        )

        # NL review withdrawal and bare PR diff intent.
        for withdraw in (
            "The final independent review is no longer needed.",
            "不再需要最终独立审查。",
        ):
            with self.subTest(withdraw=withdraw):
                ri = VALIDATION.review_request_intent(withdraw)
                self.assertFalse(ri["requested"])
                self.assertTrue(ri["retracted"])
        pr_diff_ri = VALIDATION.review_request_intent("Review this PR diff including the tests.")
        self.assertTrue(pr_diff_ri["requested"])
        self.assertTrue(pr_diff_ri["diff_requested"])

        # Negated comma-list with AND without Oxford comma before "or" must negate review.
        for strat_neg in (
            "Create a test strategy only. Do not implement, run tests, or review a change.",
            "Create a test strategy only. Do not implement, run tests or review a change.",
            "Run the retry tests only, do not review the changes.",
            "只重新跑一遍重试测试，不要做代码审查。",
        ):
            with self.subTest(negated_review=strat_neg):
                ri = VALIDATION.review_request_intent(strat_neg)
                self.assertFalse(ri["requested"], strat_neg)
                self.assertTrue(ri["negated"], strat_neg)


if __name__ == "__main__":
    unittest.main()
