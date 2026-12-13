from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from collections import Counter
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = ROOT
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from validation_utils import (  # noqa: E402
    EXPECTED_FOUNDATION_DELIVERY_SCOPE_COUNTS,
    EXPECTED_PROFESSIONAL_SKILL_COUNT,
    EXPECTED_RUNTIME_DELIVERY_MODE_COUNTS,
    EXPECTED_RUNTIME_TOP_LEVEL_SKILL_COUNT,
    authoritative_build_input_snapshot_errors,
    count_o200k_base_tokens,
    role_prompt_asset_errors,
    runtime_asset_build_identity,
    runtime_asset_bundle_metadata_errors,
    strip_semantic_identity_markers,
)


def load_script(name: str, relative: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


BUILD = load_script("hookless_build_install_build", "scripts/build.py")

_RUNTIME_TEMPORARY: tempfile.TemporaryDirectory[str] | None = None
_BUILD_LAYOUT_PATCHER: mock._patch | None = None


def _copy_runtime_inputs(destination: Path) -> None:
    ignored = shutil.ignore_patterns("__pycache__", "*.pyc")
    # Installer freshness reloads the Core graph and verifies its declared test
    # and evaluation paths, so those tracked authorities belong to this fixture
    # even though the canonical build itself only consumes src/ and scripts/.
    for name in ("src", "scripts", "installers", "tests", "evals"):
        shutil.copytree(SOURCE_ROOT / name, destination / name, ignore=ignored)
    shutil.copy2(SOURCE_ROOT / "pyproject.toml", destination / "pyproject.toml")


def _build_layout(root: Path) -> dict[str, object]:
    source = root / "src"
    dist = root / "dist"
    return {
        "ROOT": root,
        "SRC_DIR": source,
        "REGISTRY_DIR": source / "registry",
        "DIST_DIR": dist,
        "UNIVERSAL_SKILLS_ROOT": dist / "universal/skills",
        "OPENAI_ZIP_DIR": dist / "openai-api/zips",
        "CONTROL_PROMPT_SOURCE": source / "control-prompts/main-control-agent.md",
        "CORE_CONTRACTS_PATH": source / "control-model/core-contracts.json",
        "LAYER_SOURCE_ROOTS": {
            "control": source / "control-skills",
            "professional": source / "professional-skills",
            "foundation": source / "foundation/capabilities",
            "domain": source / "domain-extensions",
        },
        "AGENT_SKILL_ROOTS": (
            dist / "codex/project/.agents/skills",
            dist / "codex/user/.agents/skills",
            dist / "codex/admin/skills",
            dist / "claude/project/.claude/skills",
            dist / "claude/user/.claude/skills",
            dist / "copilot/project/.github/skills",
            dist / "copilot/user/.copilot/skills",
            dist / "antigravity/project/.agents/skills",
            dist / "antigravity/user/.gemini/config/skills",
            dist / "cline/project/.cline/skills",
            dist / "cline/user/.cline/skills",
        ),
    }


def _cleanup_runtime_fixture() -> None:
    global ROOT, SCRIPTS, _BUILD_LAYOUT_PATCHER, _RUNTIME_TEMPORARY

    ROOT = SOURCE_ROOT
    SCRIPTS = SOURCE_ROOT / "scripts"
    if _BUILD_LAYOUT_PATCHER is not None:
        _BUILD_LAYOUT_PATCHER.stop()
        _BUILD_LAYOUT_PATCHER = None
    if _RUNTIME_TEMPORARY is not None:
        _RUNTIME_TEMPORARY.cleanup()
        _RUNTIME_TEMPORARY = None


def setUpModule() -> None:
    global ROOT, SCRIPTS, _BUILD_LAYOUT_PATCHER, _RUNTIME_TEMPORARY

    runtime = tempfile.TemporaryDirectory(prefix="changeforge-hookless-build-install-")
    root = (Path(runtime.name) / "repo").resolve()
    root.mkdir()
    try:
        root.relative_to(SOURCE_ROOT.resolve())
    except ValueError:
        pass
    else:
        runtime.cleanup()
        raise AssertionError("temporary Runtime fixture must be outside the source tree")

    try:
        _copy_runtime_inputs(root)
        patcher = mock.patch.multiple(BUILD, **_build_layout(root))
        patcher.start()
        ROOT = root
        SCRIPTS = root / "scripts"
        result = BUILD.build_profile(BUILD.RUNTIME_PROFILE)
        if result != {
            "profile": "recommended",
            "top_level_count": EXPECTED_RUNTIME_TOP_LEVEL_SKILL_COUNT,
            "compiled_layer3_reference_count": EXPECTED_RUNTIME_DELIVERY_MODE_COUNTS["targeted_reference"],
            "zip_count": EXPECTED_RUNTIME_TOP_LEVEL_SKILL_COUNT,
        }:
            raise AssertionError(f"unexpected canonical Runtime build result: {result}")
    except BaseException:
        ROOT = SOURCE_ROOT
        SCRIPTS = SOURCE_ROOT / "scripts"
        if "patcher" in locals():
            patcher.stop()
        runtime.cleanup()
        raise

    _RUNTIME_TEMPORARY = runtime
    _BUILD_LAYOUT_PATCHER = patcher
    unittest.addModuleCleanup(_cleanup_runtime_fixture)


def assert_build_profile_artifact_semantics(
    test_case: unittest.TestCase,
    root: Path,
    profile: str,
    expected_skill_count: int,
) -> dict:
    test_case.assertTrue(root.is_dir(), f"build profile root is missing: {profile}")
    skills = [
        path
        for path in root.iterdir()
        if path.is_dir() and (path / "SKILL.md").is_file()
    ]
    test_case.assertEqual(expected_skill_count, len(skills), profile)
    manifest_path = root / ".changeforge-build-manifest.json"
    test_case.assertTrue(
        manifest_path.is_file(), f"build manifest is missing: {profile}"
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    test_case.assertIsInstance(manifest, dict, profile)
    build_input_errors = authoritative_build_input_snapshot_errors(
        manifest.get("authoritative_build_inputs"),
        ROOT,
    )
    test_case.assertEqual(
        [],
        build_input_errors,
        f"{profile}: {'; '.join(build_input_errors)}",
    )
    test_case.assertEqual("hookless-control-plane-v1", manifest["architecture"])
    test_case.assertEqual(
        "ai-consumption-v1", manifest["compiled_layer3_format"]
    )
    test_case.assertEqual(
        Counter(manifest["foundation_delivery_scopes"].values()),
        EXPECTED_FOUNDATION_DELIVERY_SCOPE_COUNTS,
    )
    test_case.assertEqual(
        EXPECTED_FOUNDATION_DELIVERY_SCOPE_COUNTS["product"],
        len(manifest["compiled_foundation_skills"]),
    )
    return manifest


class BuildArtifactConsumerContractTests(unittest.TestCase):
    def test_profile_artifact_consumer_rejects_real_manifest_file_and_count_mutations(
        self,
    ) -> None:
        consumer = globals().get("assert_build_profile_artifact_semantics")
        self.assertTrue(callable(consumer), "build artifact consumer is missing")
        source_manifest = json.loads(
            (
                ROOT
                / "dist/universal/skills/recommended/.changeforge-build-manifest.json"
            ).read_text(encoding="utf-8")
        )

        def fixture(directory: Path) -> Path:
            root = directory / "recommended"
            root.mkdir()
            for index in range(26):
                skill = root / f"skill-{index:02d}"
                skill.mkdir()
                (skill / "SKILL.md").write_text("# fixture\n", encoding="utf-8")
            (root / ".changeforge-build-manifest.json").write_text(
                json.dumps(source_manifest), encoding="utf-8"
            )
            return root

        with tempfile.TemporaryDirectory() as raw:
            root = fixture(Path(raw))
            manifest_path = root / ".changeforge-build-manifest.json"
            self.assertEqual(
                "hookless-control-plane-v1",
                consumer(self, root, "recommended", 26)["architecture"],
            )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["architecture"] = "mutated"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaises(AssertionError):
                consumer(self, root, "recommended", 26)

        with tempfile.TemporaryDirectory() as raw:
            root = fixture(Path(raw))
            manifest_path = root / ".changeforge-build-manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["authoritative_build_inputs"]["sha256"] = "0" * 64
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(
                AssertionError, "authoritative build inputs are stale"
            ):
                consumer(self, root, "recommended", 26)

        with tempfile.TemporaryDirectory() as raw:
            root = fixture(Path(raw))
            (root / ".changeforge-build-manifest.json").unlink()
            with self.assertRaisesRegex(AssertionError, "build manifest is missing"):
                consumer(self, root, "recommended", 26)

        with tempfile.TemporaryDirectory() as raw:
            root = fixture(Path(raw))
            (root / "skill-00/SKILL.md").unlink()
            with self.assertRaises(AssertionError):
                consumer(self, root, "recommended", 26)


class HooklessBuildInstallTests(unittest.TestCase):
    @staticmethod
    def _runtime_bundle(root: Path, professional: str) -> tuple[bytes, dict[str, bytes], dict]:
        skill_root = root / professional
        integrity_path = skill_root / "references/runtime/integrity-manifest.json"
        build_manifest = json.loads(
            (root / ".changeforge-build-manifest.json").read_text(encoding="utf-8")
        )
        assets = {
            path.relative_to(skill_root).as_posix(): path.read_bytes()
            for path in sorted(skill_root.rglob("*"))
            if path.is_file() and path != integrity_path
        }
        return (
            integrity_path.read_bytes(),
            assets,
            build_manifest["runtime_asset_bindings"][professional],
        )

    def test_professional_local_runtime_bundle_has_manifest_identity_and_complete_closure(self) -> None:
        root = ROOT / "dist/universal/skills/recommended"
        manifest = json.loads(
            (root / ".changeforge-build-manifest.json").read_text(encoding="utf-8")
        )
        full_digest = manifest["authoritative_build_inputs"]["sha256"]
        professional = "engineering-change-analysis"
        bundle = self._runtime_bundle(root, professional)
        professional_root = root / professional
        self.assertFalse(
            (professional_root / "references/runtime/identity.json").exists()
        )
        skill_text = (professional_root / "SKILL.md").read_text(encoding="utf-8")
        self.assertNotIn("Runtime:", skill_text)
        self.assertIn("Layer 3 selector: `references/runtime/selector.json`.", skill_text)
        self.assertIn(
            f"Reference indexes: `references/runtime/reference-records/{professional}.json`",
            skill_text,
        )
        self.assertEqual("changeforge.runtime-inline-identity/v4", bundle[2]["inline_identity_contract"])
        self.assertEqual(4, bundle[2]["inline_identity_version"])
        self.assertEqual(
            [],
            runtime_asset_bundle_metadata_errors(
                *bundle,
                expected_source_version=manifest["source_version"],
                expected_authoritative_build_inputs_sha256=full_digest,
                expected_professional_skill=professional,
            ),
        )
        self.assertTrue(
            (root / professional / "references/runtime/selector.json").is_file()
        )
        self.assertTrue(
            (root / professional / "references/runtime/selectors/complete.json").is_file()
        )

    def test_root_runtime_binding_uses_full_digest_and_prefix_comparator(self) -> None:
        root = ROOT / "dist/universal/skills/recommended"
        manifest = json.loads(
            (root / ".changeforge-build-manifest.json").read_text(encoding="utf-8")
        )
        full_digest = manifest["authoritative_build_inputs"]["sha256"]
        bindings = manifest["runtime_asset_bindings"]
        self.assertEqual(set(manifest["professional_skills"]), set(bindings))
        for professional, binding in bindings.items():
            with self.subTest(professional=professional):
                self.assertEqual(full_digest, binding["authoritative_build_inputs_sha256"])
                self.assertEqual(
                    runtime_asset_build_identity(full_digest),
                    binding["build_identity"],
                )
                self.assertEqual(
                    "sha256-prefix-128-base64url-nopad",
                    binding["build_identity_algorithm"],
                )

    def test_runtime_bundle_verifier_rejects_declared_asset_byte_mutation(self) -> None:
        root = ROOT / "dist/universal/skills/recommended"
        manifest = json.loads(
            (root / ".changeforge-build-manifest.json").read_text(encoding="utf-8")
        )
        professional = "engineering-change-analysis"
        integrity, assets, binding = self._runtime_bundle(root, professional)
        assets["SKILL.md"] += b"\nmutated"
        errors = runtime_asset_bundle_metadata_errors(
            integrity,
            assets,
            binding,
            expected_source_version=manifest["source_version"],
            expected_authoritative_build_inputs_sha256=manifest[
                "authoritative_build_inputs"
            ]["sha256"],
            expected_professional_skill=professional,
        )
        self.assertTrue(any("bytes mismatch" in error for error in errors), errors)

    def test_retry_lease_selector_authority_projects_for_supported_builds(
        self,
    ) -> None:
        foundation = BUILD.load_yaml_file(
            ROOT / "src/registry/foundation-skills.yaml"
        )
        professional = BUILD.load_yaml_file(
            ROOT / "src/registry/professional-skills.yaml"
        )
        domain = BUILD.load_yaml_file(
            ROOT / "src/registry/domain-skills.yaml"
        )
        authority = BUILD.layer3_selector_authority(
            foundation,
            professional,
            domain,
            context="temporary generated retry/lease selector projection",
        )
        alias = next(
            row
            for row in authority["aliases"]
            if row["candidate_id"]
            == "retry-lease-terminal-resolution-analysis"
        )
        self.assertEqual(
            ["backend-idempotency-analysis", "concurrency-control-analysis"],
            alias["source_selector_ids"],
        )
        self.assertEqual(
            ["concurrency-control", "idempotency-retry-design"],
            authority["alias_member_subsets"][
                "retry-lease-terminal-resolution-analysis"
            ],
        )

        with tempfile.TemporaryDirectory() as raw:
            temporary_root = Path(raw)
            destination = temporary_root / "engineering-control-plane"
            BUILD._write_control_layer3_selector_projections(destination)
            complete = json.loads(
                (
                    destination
                    / "references/selectors/engineering-change-analysis/complete.json"
                ).read_text(encoding="utf-8")
            )
            analysis_surface = next(
                row
                for row in complete["profile_authority"]
                if row["profile"] == "analysis-agent"
            )
            selectors = {
                row["selector_id"]: row
                for row in analysis_surface["selectors"]
            }
            self.assertEqual(
                ["idempotency-retry-design"],
                selectors["backend-idempotency-analysis"]["selectable_layer3"],
            )
            self.assertEqual(
                ["concurrency-control"],
                selectors["concurrency-control-analysis"]["selectable_layer3"],
            )
            self.assertNotIn("cache-stampede-analysis", selectors)

    def test_profile_counts_and_standard_skill_roots(self) -> None:
        profile = "recommended"
        root = ROOT / "dist/universal/skills" / profile
        manifest = assert_build_profile_artifact_semantics(
            self, root, profile, EXPECTED_RUNTIME_TOP_LEVEL_SKILL_COUNT
        )
        for retired in ("full", "dev"):
            self.assertFalse((ROOT / "dist/universal/skills" / retired).exists())
            self.assertFalse((ROOT / "dist/openai-api/zips" / retired).exists())
        self.assertFalse(any("agent_profile" in key for key in manifest))
        self.assertEqual(
            {
                "path": "src/control-model/core-contracts.json",
                "schema_version": 1,
                "kind": "changeforge.core_contracts",
                "sha256": hashlib.sha256(
                    (ROOT / "src/control-model/core-contracts.json").read_bytes()
                ).hexdigest(),
            },
            manifest["core_model"],
        )
        for obsolete in ("runtime_engine", "hidden_role_packs", "executable_interception"):
            self.assertNotIn(obsolete, manifest)

    def test_recommended_exposes_control_and_all_professional_skills(self) -> None:
        root = ROOT / "dist/universal/skills/recommended"
        names = {path.name for path in root.iterdir() if (path / "SKILL.md").is_file()}
        self.assertIn("engineering-control-plane", names)
        self.assertEqual(EXPECTED_PROFESSIONAL_SKILL_COUNT, len(names - {"engineering-control-plane"}))
        self.assertTrue((root / "backend-change-builder/references/layer3/transaction-consistency.md").is_file())


    def test_build_copies_current_control_prompt_bytes(self) -> None:
        build = load_script("runtime_prompt_build_copy", "scripts/build.py")
        with tempfile.TemporaryDirectory() as raw:
            destination = Path(raw) / "engineering-control-plane"
            prompt = destination / "references/main-control-agent.md"
            prompt.parent.mkdir(parents=True)
            prompt.write_text("authored reference", encoding="utf-8")
            with self.assertRaisesRegex(build.BuildError, "role prompt conflicts"):
                build._copy_role_prompts(destination)
            self.assertEqual("authored reference", prompt.read_text(encoding="utf-8"))
            destination = Path(raw) / "clean-control"
            build._copy_role_prompts(destination)
            references = destination / "references"
            self.assertEqual([prompt.name], [path.name for path in references.iterdir()])
            self.assertEqual(build.CONTROL_PROMPT_SOURCE.read_bytes(), (references / prompt.name).read_bytes())

    def test_compiled_layer3_is_selectively_reachable_from_professional_root(self) -> None:
        root = ROOT / "dist/universal/skills/recommended"
        recommended_manifest = json.loads(
            (root / ".changeforge-build-manifest.json").read_text()
        )
        for skill_name, candidates in recommended_manifest[
            "compiled_layer3_references"
        ].items():
            skill_root = root / skill_name
            skill_text = (skill_root / "SKILL.md").read_text()
            self.assertEqual(1, skill_text.count("## Layer 3 Delivery"))
            self.assertNotIn("## Compiled Layer 3 References", skill_text)
            expected_delivery = (
                "Foundation and Domain items are compiled at "
                "`references/layer3/<name>.md`."
                if candidates
                else "No Foundation or Domain Layer 3 items are assigned to this Skill."
            )
            self.assertEqual(
                expected_delivery,
                skill_text.split("## Layer 3 Delivery\n\n", 1)[1].strip(),
            )
            self.assertNotIn("Never preload Layer 3", skill_text)
            self.assertNotIn("Layer 3 index or catalog", skill_text)
            if not candidates:
                self.assertFalse((skill_root / "references/layer3").exists())
                self.assertNotIn("(references/layer3/index.md)", skill_text)
                continue
            self.assertNotIn("(references/layer3/index.md)", skill_text)
            index_text = (skill_root / "references/layer3/index.md").read_text()
            for candidate in candidates:
                self.assertIn(f"- [{candidate}]({candidate}.md)", index_text)
                self.assertTrue(
                    (skill_root / f"references/layer3/{candidate}.md").is_file()
                )
            self.assertNotIn("- Trigger:", index_text)
            self.assertNotIn("- Do not load:", index_text)
            self.assertLessEqual(len(index_text.encode("utf-8")), 4096)
            self.assertIn("`references/layer3/<name>.md`", skill_text)

        self.assertFalse(
            set(recommended_manifest["top_level_skills"])
            & set(recommended_manifest["foundation_skills"] + recommended_manifest["domain_skills"])
        )
        self.assertIn(
            "payment-trading-extension",
            {
                candidate
                for candidates in recommended_manifest["compiled_layer3_references"].values()
                for candidate in candidates
            },
        )
        non_product = {
            name
            for name, scope in recommended_manifest[
                "foundation_delivery_scopes"
            ].items()
            if scope != "product"
        }
        self.assertEqual(9, len(non_product))
        compiled = {
            candidate
            for candidates in recommended_manifest["compiled_layer3_references"].values()
            for candidate in candidates
        }
        self.assertFalse(non_product & compiled)

    def test_compiled_projection_and_top_level_authoring_boundaries(self) -> None:
        expected_foundation = [
            "Decision Boundary",
            "High-Value Rules",
            "Anti-Patterns",
            "Stop Conditions",
        ]
        expected_domain = [
            "Decision Boundary",
            "Professional Decision Rules",
            "High-Value Gotchas",
            "Stop / Escalation Conditions",
        ]
        forbidden = {
            "Registry Trigger",
            "Inputs",
            "Required Inputs",
            "Output Contract",
            "Execution Checklist",
            "When To Use",
            "Do Not Use",
        }

        compiled_paths = {
            "recommended-foundation": (
                ROOT
                / "dist/universal/skills/recommended/backend-change-builder"
                / "references/layer3/transaction-consistency.md",
                expected_foundation,
            ),
            "recommended-domain": (
                ROOT
                / "dist/universal/skills/recommended/data-middleware-change-builder"
                / "references/layer3/bigdata-product-extension.md",
                expected_domain,
            ),
        }
        for label, (path, expected) in compiled_paths.items():
            with self.subTest(label=label):
                text = path.read_text(encoding="utf-8")
                headings = [
                    line.removeprefix("## ").strip()
                    for line in text.splitlines()
                    if line.startswith("## ")
                ]
                self.assertEqual(expected, headings)
                self.assertFalse(forbidden & set(headings))
                self.assertFalse(text.startswith("<!-- Build:"))
                for forbidden_control in (
                    "## JIT Loading",
                    "## JIT Reference Delivery",
                    "Current-Professional JIT",
                    "engineering-control-plane/references/selectors/",
                    "never select/reroute/preload",
                    "index/catalog",
                ):
                    self.assertNotIn(forbidden_control, text)

        nested = compiled_paths["recommended-foundation"][0]
        self.assertTrue(
            (
                nested.parent
                / "transaction-consistency/references/evidence-patterns.md"
            ).is_file()
        )
        selector = json.loads(
            (
                ROOT
                / "dist/universal/skills/recommended/backend-change-builder"
                / "references/runtime/selector.json"
            ).read_text(encoding="utf-8")
        )
        partition = json.loads(
            (
                ROOT
                / "dist/universal/skills/recommended/backend-change-builder"
                / "references/runtime/reference-records"
                / "transaction-consistency.json"
            ).read_text(encoding="utf-8")
        )
        self.assertTrue(selector["selection"])
        self.assertNotIn("build", selector)
        self.assertEqual("reference-records/{owner_skill}.json", selector["reference_records"])
        self.assertEqual({"reference_records"}, set(partition))
        self.assertTrue(all("owner_skill" not in record for record in partition["reference_records"]))
        self.assertTrue(
            any(
                record.get("path")
                == "references/layer3/transaction-consistency/references/evidence-patterns.md"
                and record.get("required_output")
                for record in partition["reference_records"]
            )
        )

        source_domain = (
            ROOT / "src/domain-extensions/bigdata-product-extension/SKILL.md"
        ).read_text(encoding="utf-8")
        for heading in ("When To Use", "Do Not Use", "Required Inputs"):
            self.assertIn(f"## {heading}", source_domain)
        source_foundation_without_inputs = (
            ROOT / "src/foundation/capabilities/transaction-consistency/SKILL.md"
        ).read_text(encoding="utf-8")
        source_foundation_with_inputs = (
            ROOT
            / "src/foundation/capabilities/targeted-validation-selection/SKILL.md"
        ).read_text(encoding="utf-8")
        self.assertIn("## Registry Trigger", source_foundation_without_inputs)
        self.assertNotIn("## Inputs", source_foundation_without_inputs)
        self.assertIn("## Inputs", source_foundation_with_inputs)
        for source in (
            source_foundation_without_inputs,
            source_foundation_with_inputs,
        ):
            self.assertIn("## Output Contract", source)

        def without_section(text: str, heading: str) -> str:
            marker = f"\n## {heading}\n"
            self.assertIn(marker, text)
            prefix, remainder = text.split(marker, 1)
            next_heading = remainder.find("\n## ")
            if next_heading < 0:
                return prefix.rstrip() + "\n"
            return prefix + remainder[next_heading:]

        with tempfile.TemporaryDirectory() as raw:
            fixture_root = Path(raw) / "transaction-consistency"
            fixture_root.mkdir()
            fixture_file = fixture_root / "SKILL.md"
            item = BUILD.SkillItem(
                name="transaction-consistency",
                path=fixture_root,
                layer="foundation",
                description="synthetic",
                metadata={},
                body=source_foundation_without_inputs,
                registry={"reference_index": []},
            )
            for required_heading in (
                "Skill Role",
                "High-Value Rules",
                "Anti-Patterns",
                "Stop Conditions",
                "Output Contract",
                "Targeted References",
            ):
                fixture_file.write_text(
                    without_section(
                        source_foundation_without_inputs,
                        required_heading,
                    ),
                    encoding="utf-8",
                )
                expected_error = (
                    "complete source Targeted References authority"
                    if required_heading == "Targeted References"
                    else f"one non-empty {required_heading!r} section"
                )
                with self.subTest(required_heading=required_heading):
                    with self.assertRaisesRegex(BUILD.BuildError, expected_error):
                        BUILD._write_compact_layer3_root_projection(
                            fixture_root,
                            item,
                        )

    def test_temporary_generated_install_has_unique_professional_jit_and_no_layer3_control(self) -> None:
        registries = BUILD._load_registries()
        professional_items = BUILD._load_items(
            "professional", registries["professional"]
        )
        layer3_items = [
            *BUILD._load_items("foundation", registries["foundation"]),
            *BUILD._load_items("domain", registries["domain"]),
        ]
        forbidden = (
            "## JIT Loading",
            "## JIT Reference Delivery",
            "Current-Professional JIT",
            "engineering-control-plane/references/selectors/",
            "never select/reroute/preload",
            "index/catalog",
        )
        with tempfile.TemporaryDirectory() as raw:
            profile_root = Path(raw) / BUILD.RUNTIME_PROFILE
            selector_projections, reference_partitions = (
                BUILD._selector_projection_assets()
            )
            snapshot = BUILD.authoritative_build_input_snapshot(ROOT)
            build_identity = runtime_asset_build_identity(snapshot["sha256"])
            runtime_version = BUILD._source_version()
            for item in professional_items:
                with self.subTest(professional=item.name):
                    skill_root = profile_root / item.name
                    BUILD._copy_skill_tree(item.path, skill_root)
                    BUILD._write_compact_professional_projection(
                        skill_root,
                        item,
                        runtime_version=runtime_version,
                        build_identity=build_identity,
                    )
                    BUILD._write_professional_runtime_selector_closure(
                        skill_root,
                        item.name,
                        selector_projections,
                        reference_partitions,
                        build_identity,
                    )
                    rendered = (skill_root / "SKILL.md").read_text(encoding="utf-8")
                    self.assertEqual(1, rendered.count("## JIT Loading"))
                    self.assertNotIn("## JIT Reference Delivery", rendered)
                    self.assertEqual(
                        1,
                        rendered.count("references/runtime/selector.json"),
                    )
                    self.assertNotIn("Runtime:", rendered)
                    self.assertIn("Layer 3 selector: `references/runtime/selector.json`.", rendered)
                    self.assertIn(
                        f"Reference indexes: `references/runtime/reference-records/{item.name}.json`",
                        rendered,
                    )
                    self.assertIn("references/runtime/reference-records/<selected-layer3>.json", rendered)
                    self.assertIn("Unresolved References: read these indexes directly.", rendered)
                    self.assertNotIn("references/runtime/identity.json", rendered)
                    self.assertTrue(
                        (skill_root / "references/runtime/selector.json").is_file()
                    )
                    self.assertTrue(
                        (skill_root / f"references/runtime/reference-records/{item.name}.json").is_file()
                    )
            for item in layer3_items:
                with self.subTest(layer3=item.name):
                    top_level = profile_root / f"layer3-{item.name}"
                    BUILD._copy_skill_tree(item.path, top_level)
                    BUILD._write_compact_layer3_root_projection(top_level, item)
                    projections = [
                        (top_level / "SKILL.md").read_text(encoding="utf-8")
                    ]
                    if (
                        item.layer == "domain"
                        or item.registry.get("delivery_scope") == "product"
                    ):
                        projections.append(
                            BUILD._render_layer3_reference(item, build_identity)
                        )
                    for rendered in projections:
                        for value in forbidden:
                            self.assertNotIn(value, rendered)

    def test_role_prompts_are_available_in_all_delivery_roots(self) -> None:
        sources = BUILD.role_prompt_sources()
        self.assertEqual(
            {"main-control-agent", "analysis-agent", "task-agent", "review-agent"},
            {path.stem for path in sources},
        )
        templates = {
            source.stem: strip_semantic_identity_markers(source.read_text(encoding="utf-8")).encode()
            for source in sources
        }
        delivery = {
            row["name"]: set(row["role_support"])
            for row in BUILD._load_registries()["professional"]
        }
        self.assertEqual(EXPECTED_PROFESSIONAL_SKILL_COUNT, len(delivery))
        delivery["engineering-control-plane"] = {"main-control-agent"}
        for root in (BUILD.UNIVERSAL_SKILLS_ROOT, *BUILD.AGENT_SKILL_ROOTS):
            runtime = root / BUILD.RUNTIME_PROFILE
            for name, roles in delivery.items():
                with self.subTest(root=root, skill=name):
                    package = runtime / name
                    entry = (package / "SKILL.md").read_text(encoding="utf-8")
                    for role, expected in templates.items():
                        relative = f"references/{role}.md"
                        self.assertEqual(role in roles, (package / relative).is_file(), relative)
                        if role in roles:
                            self.assertEqual(expected, (package / relative).read_bytes(), relative)
                            self.assertIn(f"]({relative})", entry)
                        else:
                            self.assertNotIn(relative, entry)
        for name, roles in delivery.items():
            bundle = BUILD.OPENAI_ZIP_DIR / BUILD.RUNTIME_PROFILE / f"{name}.zip"
            with self.subTest(bundle=name), zipfile.ZipFile(bundle) as archive:
                files = {
                    path.removeprefix(f"{name}/"): archive.read(path)
                    for path in archive.namelist() if not path.endswith("/")
                }
                # A single archive has no neighbouring control or Professional package.
                self.assertEqual([], role_prompt_asset_errors(name, files, roles=tuple(sorted(roles))))
                for role, expected in templates.items():
                    relative = f"references/{role}.md"
                    self.assertEqual(role in roles, relative in files, relative)
                    if role in roles:
                        self.assertEqual(expected, files[relative], relative)

    def test_no_built_runtime_or_hidden_delivery(self) -> None:
        forbidden_names = {".changeforge-packs", ".changeforge-control", "hooks", "runtime_governance"}
        residue = [path for path in (ROOT / "dist").rglob("*") if path.name in forbidden_names]
        self.assertFalse(residue)
        self.assertFalse(list((ROOT / "dist").rglob("changeforge_*.py")))
        self.assertFalse(list((ROOT / "dist").rglob("hooks.json")))

    def test_no_host_agent_directories_or_registrations(self) -> None:
        self.assertFalse(list((ROOT / "dist").rglob("agents")))
        for manifest in (ROOT / "dist").rglob(".changeforge-build-manifest.json"):
            data = json.loads(manifest.read_text(encoding="utf-8"))
            self.assertFalse(any("agent_profile" in key for key in data), manifest)

    def test_quickstart_plan_has_no_obsolete_flags(self) -> None:
        # The fixture is deleted at module teardown. Do not leak its installer
        # module or source paths into other Quickstart tests in this process.
        with mock.patch.dict(sys.modules), mock.patch.object(sys, "path", sys.path.copy()):
            sys.modules.pop("changeforge_install", None)
            quickstart = load_script("hookless_quickstart", "scripts/quickstart.py")
        args = argparse.Namespace(
            agent="codex",
            scope="project",
            target=Path("/tmp/project"),
            dry_run=True,
            no_doctor=False,
        )
        plan = quickstart.build_plan(args)
        command_text = " ".join(" ".join(command) for command in plan.commands)
        self.assertFalse(hasattr(plan, "selected_profile"))
        self.assertEqual(EXPECTED_RUNTIME_TOP_LEVEL_SKILL_COUNT, plan.expected_skill_count)
        for token in (
            "--profile",
            "--with-hooks",
            "--without-hooks",
            "--hook-profile",
            "activation-level",
        ):
            self.assertNotIn(token, command_text)

        for agent in ("cline", "openai-api"):
            host_args = argparse.Namespace(
                agent=agent,
                scope="project" if agent == "cline" else None,
                target=Path("/tmp/project") if agent == "cline" else None,
                dry_run=True,
                no_doctor=False,
            )
            self.assertFalse(hasattr(quickstart.build_plan(host_args), "agent_profiles"))

    def test_real_project_install_doctor_and_uninstall(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            target = Path(raw) / "project"
            install = subprocess.run(
                [sys.executable, "installers/install.py", "--agent", "codex", "--scope", "project", "--target", str(target)],
                cwd=ROOT, text=True, capture_output=True, check=False,
            )
            self.assertEqual(0, install.returncode, install.stderr or install.stdout)
            manifest = json.loads(
                (target / ".agents/skills/.changeforge-install-manifest.json").read_text()
            )
            self.assertEqual("recommended", manifest["profile"])
            self.assertEqual(EXPECTED_RUNTIME_TOP_LEVEL_SKILL_COUNT, len(manifest["installed_skills"]))
            self.assertEqual(1, len(manifest["installed_control_skills"]))
            self.assertEqual(EXPECTED_PROFESSIONAL_SKILL_COUNT, len(manifest["installed_professional_skills"]))
            self.assertEqual([], manifest["installed_foundation_skills"])
            self.assertEqual([], manifest["installed_domain_skills"])
            self.assertFalse(any("agent_profile" in key for key in manifest))
            self.assertFalse((target / ".codex/agents").exists())
            self.assertEqual(
                "ai-consumption-v1",
                manifest["compiled_layer3_format"],
            )
            self.assertEqual(
                {
                    "path": "src/control-model/core-contracts.json",
                    "schema_version": 1,
                    "kind": "changeforge.core_contracts",
                    "sha256": hashlib.sha256(
                        (ROOT / "src/control-model/core-contracts.json").read_bytes()
                    ).hexdigest(),
                },
                manifest["core_model"],
            )
            doctor = subprocess.run(
                [sys.executable, "installers/doctor.py", "--agent", "codex", "--scope", "project", "--target", str(target)],
                cwd=ROOT, text=True, capture_output=True, check=False,
            )
            self.assertEqual(0, doctor.returncode, doctor.stderr or doctor.stdout)
            self.assertIn("✓ rd-skills installed", doctor.stdout)
            self.assertIn("✓ expected configuration found", doctor.stdout)
            self.assertIn("✓ installation healthy", doctor.stdout)
            self.assertNotIn("tool_allowlist=", doctor.stdout)
            self.assertNotIn("diff_input_mode=", doctor.stdout)
            self.assertNotIn("validation_mode=", doctor.stdout)
            self.assertNotIn("utility_no_edit=", doctor.stdout)

            verbose_doctor = subprocess.run(
                [
                    sys.executable,
                    "installers/doctor.py",
                    "--agent",
                    "codex",
                    "--scope",
                    "project",
                    "--target",
                    str(target),
                    "--verbose",
                ],
                cwd=ROOT,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(
                0,
                verbose_doctor.returncode,
                verbose_doctor.stderr or verbose_doctor.stdout,
            )
            self.assertIn("installed role prompts match current sources", verbose_doctor.stdout)
            self.assertNotIn("tool_allowlist=", verbose_doctor.stdout)
            self.assertNotIn("diff_input_mode=", verbose_doctor.stdout)
            self.assertNotIn("validation_mode=", verbose_doctor.stdout)
            self.assertNotIn("utility_no_edit=", verbose_doctor.stdout)
            uninstall = subprocess.run(
                [sys.executable, "installers/uninstall.py", "--agent", "codex", "--scope", "project", "--target", str(target)],
                cwd=ROOT, text=True, capture_output=True, check=False,
            )
            self.assertEqual(0, uninstall.returncode, uninstall.stderr or uninstall.stdout)
            self.assertFalse((target / ".agents/skills/.changeforge-install-manifest.json").exists())

    def test_doctor_rejects_tampered_installed_core_model_digest(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            target = Path(raw) / "project"
            install = subprocess.run(
                [
                    sys.executable,
                    "installers/install.py",
                    "--agent",
                    "codex",
                    "--scope",
                    "project",
                    "--target",
                    str(target),
                ],
                cwd=ROOT,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(0, install.returncode, install.stderr or install.stdout)
            manifest_path = (
                target / ".agents/skills/.changeforge-install-manifest.json"
            )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["core_model"]["sha256"] = "0" * 64
            manifest_path.write_text(
                json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )

            doctor = subprocess.run(
                [
                    sys.executable,
                    "installers/doctor.py",
                    "--agent",
                    "codex",
                    "--scope",
                    "project",
                    "--target",
                    str(target),
                ],
                cwd=ROOT,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertNotEqual(0, doctor.returncode, doctor.stderr or doctor.stdout)
            self.assertIn(
                "installed core model digest does not match the validated build",
                doctor.stdout,
            )

    def test_doctor_rejects_missing_or_tampered_role_prompts(self) -> None:
        for host, relative, skill, role in (
            ("codex", ".agents/skills", "engineering-control-plane", "main-control-agent"),
            ("claude", ".claude/skills", "engineering-change-analysis", "analysis-agent"),
            ("copilot", ".github/skills", "backend-change-builder", "task-agent"),
            ("antigravity", ".agents/skills", "ai-code-review-refactor", "review-agent"),
            ("cline", ".cline/skills", "quality-test-gate", "task-agent"),
        ):
            with self.subTest(host=host), tempfile.TemporaryDirectory() as raw:
                target = Path(raw) / "project"
                args = ["--agent", host, "--scope", "project", "--target", str(target)]
                install = subprocess.run(
                    [sys.executable, "installers/install.py", *args],
                    cwd=ROOT, text=True, capture_output=True, check=False,
                )
                self.assertEqual(0, install.returncode, install.stderr)
                self.assertFalse(list(target.rglob("agents")))
                skills = target / relative
                prompt = skills / skill / "references" / f"{role}.md"
                if host == "cline":
                    prompt.unlink()
                else:
                    prompt.write_text("user-modified prompt", encoding="utf-8")
                doctor = subprocess.run(
                    [sys.executable, "installers/doctor.py", *args],
                    cwd=ROOT, text=True, capture_output=True, check=False,
                )
                self.assertNotEqual(0, doctor.returncode)
                self.assertIn("missing or stale role prompt", doctor.stderr)
                self.assertIn(f"{role}.md", doctor.stderr)

    def test_doctor_ignores_unrelated_user_profile(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            target = Path(raw) / "project"
            install = subprocess.run(
                [sys.executable, "installers/install.py", "--agent", "codex", "--scope", "project", "--target", str(target)],
                cwd=ROOT, text=True, capture_output=True, check=False,
            )
            self.assertEqual(0, install.returncode, install.stderr or install.stdout)
            (target / ".codex/agents").mkdir(parents=True)
            (target / ".codex/agents/user-owned.toml").write_text(
                'name = "user-owned"\n', encoding="utf-8"
            )
            doctor = subprocess.run(
                [sys.executable, "installers/doctor.py", "--agent", "codex", "--scope", "project", "--target", str(target)],
                cwd=ROOT, text=True, capture_output=True, check=False,
            )
            self.assertEqual(0, doctor.returncode, doctor.stderr or doctor.stdout)


if __name__ == "__main__":
    unittest.main()
