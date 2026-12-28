from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = ROOT

# Exact Professional inventory from commit 3f3998a6, the last 27-Skill Runtime.
# The other three layers are unchanged in the 27-to-26 transition and are
# independently guarded by the production classifier's closed fingerprints.
HISTORICAL_RUNTIME_27_PROFESSIONAL_SKILLS = frozenset(
    {
        "acceptance-criteria-builder",
        "ai-code-review-refactor",
        "architecture-impact-reviewer",
        "backend-change-builder",
        "change-documentation-gate",
        "change-intake-compiler",
        "data-api-contract-changer",
        "data-middleware-change-builder",
        "delivery-release-gate",
        "domain-impact-modeler",
        "engineering-artifact-review",
        "engineering-change-analysis",
        "experience-impact-modeler",
        "frontend-change-builder",
        "high-risk-design-review",
        "incident-response-coordinator",
        "installed-client-change-builder",
        "integration-change-builder",
        "logging-design-gate",
        "platform-infrastructure-change-builder",
        "quality-test-gate",
        "reliability-observability-gate",
        "repository-tooling-change-builder",
        "routing-quality-review",
        "security-privacy-gate",
        "task-dag-planner",
    }
)


# Installed identity captured from the project installer at fdfcc488.
# The older runtime-27 instead contained routing-quality-review.
PRE_GUIDANCE_PROFESSIONALS = frozenset({
    "acceptance-criteria-builder",
    "ai-code-review-refactor",
    "architecture-impact-reviewer",
    "backend-change-builder",
    "change-documentation-gate",
    "change-intake-compiler",
    "data-api-contract-changer",
    "data-middleware-change-builder",
    "delivery-release-gate",
    "domain-impact-modeler",
    "engineering-artifact-review",
    "engineering-change-analysis",
    "experience-impact-modeler",
    "frontend-change-builder",
    "high-risk-design-review",
    "incident-response-coordinator",
    "installed-client-change-builder",
    "integration-change-builder",
    "library-tool-product-builder",
    "logging-design-gate",
    "platform-infrastructure-change-builder",
    "quality-test-gate",
    "reliability-observability-gate",
    "repository-tooling-change-builder",
    "security-privacy-gate",
    "task-dag-planner",
})
PRE_GUIDANCE_INVENTORY = {
    "architecture": "hookless-control-plane-v1",
    "compiled_layer3_format": "ai-consumption-v1",
    "profile": "recommended",
    "installed_control_skills": ["engineering-control-plane"],
    "installed_professional_skills": sorted(PRE_GUIDANCE_PROFESSIONALS),
    "installed_foundation_skills": [],
    "installed_domain_skills": [],
    "installed_skills": sorted(PRE_GUIDANCE_PROFESSIONALS | {"engineering-control-plane"}),
}


def load_install_helper():
    name = "changeforge_install_safety_tests"
    spec = importlib.util.spec_from_file_location(
        name,
        ROOT / "installers" / "changeforge_install.py",
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def load_cli(helper, script: str):
    name = f"changeforge_{script}_cli_safety_tests"
    spec = importlib.util.spec_from_file_location(
        name,
        ROOT / "installers" / f"{script}.py",
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    with mock.patch.dict(sys.modules, {"changeforge_install": helper}):
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return module


class HooklessInstallerSafetyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._original_dont_write_bytecode = sys.dont_write_bytecode
        sys.dont_write_bytecode = True
        cls.addClassCleanup(
            setattr,
            sys,
            "dont_write_bytecode",
            cls._original_dont_write_bytecode,
        )
        cls.helper = load_install_helper()
        cls.install_cli = load_cli(cls.helper, "install")
        cls.upgrade_cli = load_cli(cls.helper, "upgrade")
        cls.doctor_cli = load_cli(cls.helper, "doctor")
        cls.uninstall_cli = load_cli(cls.helper, "uninstall")
        cls._source_skill_relatives = {
            key: path.relative_to(cls.helper.ROOT)
            for key, path in cls.helper.SOURCE_SKILL_ROOTS.items()
        }
        cls._runtime_build = cls._temporary_recommended_build()
        cls.runtime_root = cls._runtime_build.__enter__()
        cls.addClassCleanup(cls._runtime_build.__exit__, None, None, None)

    def test_installer_has_one_runtime_and_bounded_legacy_input_counts(self) -> None:
        self.assertEqual("recommended", self.helper.RUNTIME_PROFILE)
        self.assertEqual(len(self.helper.SOURCE_SKILL_INVENTORY["professional"]) + 1, self.helper.RUNTIME_SKILL_COUNT)
        self.assertEqual(
            {"recommended": self.helper.RUNTIME_SKILL_COUNT},
            self.helper.CURRENT_RUNTIME_PROFILE_COUNTS,
        )
        self.assertEqual(
            {"recommended": 27, "full": 40, "dev": 190},
            self.helper.HISTORICAL_PROFILE_COUNTS,
        )
        self.assertFalse(hasattr(self.helper, "PROFILES"))

    def test_host_product_surfaces_are_closed_and_compatible_with_delivery(self) -> None:
        contract = self.helper.read_host_product_surfaces()

        self.assertEqual(1, contract["schema_version"])
        self.assertEqual(set(self.helper.AGENTS), set(contract["surfaces"]))
        for host, surface in contract["surfaces"].items():
            self.assertEqual(
                "zip-packages" if host == "openai-api" else "skills-only",
                surface["artifact_delivery"],
            )
            self.assertNotIn("host_enforcement_id", surface)
        self.assertEqual(
            "$engineering-control-plane",
            contract["surfaces"]["codex"]["invocation"],
        )
        self.assertEqual(
            "/engineering-control-plane",
            contract["surfaces"]["claude"]["invocation"],
        )
        self.assertEqual(
            "/engineering-control-plane",
            contract["surfaces"]["copilot"]["invocation"],
        )
        self.assertIsNone(contract["surfaces"]["cline"]["invocation"])
        self.assertEqual(
            "not-established",
            contract["surfaces"]["cline"]["full_workflow"],
        )
        self.assertIsNone(contract["surfaces"]["openai-api"]["invocation"])
        self.assertEqual(
            "integration-owned",
            contract["surfaces"]["openai-api"]["full_workflow"],
        )

    def test_host_product_surface_loader_rejects_workflow_without_live_invocation(self) -> None:
        contract = {
            "schema_version": 1,
            "kind": "rd-skills-host-product-surfaces",
            "surfaces": {
                agent: dict(surface)
                for agent, surface in self.helper.read_host_product_surfaces()[
                    "surfaces"
                ].items()
            },
        }
        contract["surfaces"]["cline"]["full_workflow"] = "available"
        with tempfile.TemporaryDirectory() as raw:
            source = Path(raw) / "host-product-surfaces.json"
            source.write_text(json.dumps(contract), encoding="utf-8")
            with mock.patch.object(self.helper, "HOST_PRODUCT_SURFACES_SOURCE", source):
                with self.assertRaisesRegex(
                    self.helper.InstallError,
                    "full workflow requires Skill delivery",
                ):
                    self.helper.read_host_product_surfaces()

    def test_host_product_surface_loader_rejects_live_invocation_above_host_ceiling(self) -> None:
        for agent in ("cline", "openai-api"):
            with self.subTest(agent=agent), tempfile.TemporaryDirectory() as raw:
                contract = {
                    "schema_version": 1,
                    "kind": "rd-skills-host-product-surfaces",
                    "surfaces": {
                        name: dict(surface)
                        for name, surface in self.helper.read_host_product_surfaces()[
                            "surfaces"
                        ].items()
                    },
                }
                contract["surfaces"][agent]["live_skill_invocation"] = "supported"
                contract["surfaces"][agent]["invocation"] = "/engineering-control-plane"
                source = Path(raw) / "host-product-surfaces.json"
                source.write_text(json.dumps(contract), encoding="utf-8")
                with mock.patch.object(
                    self.helper,
                    "HOST_PRODUCT_SURFACES_SOURCE",
                    source,
                ):
                    with self.assertRaisesRegex(
                        self.helper.InstallError,
                        "exceeds host skill-loading ceiling",
                    ):
                        self.helper.read_host_product_surfaces()

    def test_public_installer_help_and_obsolete_profile_rejection_are_profile_free(self) -> None:
        for script in ("install", "upgrade", "doctor"):
            with self.subTest(script=script):
                help_result = subprocess.run(
                    [sys.executable, str(ROOT / "installers" / f"{script}.py"), "--help"],
                    cwd=ROOT,
                    env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
                    text=True,
                    capture_output=True,
                    check=False,
                )
                self.assertEqual(0, help_result.returncode, help_result.stderr)
                self.assertNotIn("--profile", help_result.stdout)
                if script == "doctor":
                    self.assertIn("--verbose", help_result.stdout)
                with tempfile.TemporaryDirectory() as raw:
                    project = Path(raw) / "project"
                    before = self._tree_snapshot(Path(raw))
                    obsolete = subprocess.run(
                        [
                            sys.executable,
                            str(ROOT / "installers" / f"{script}.py"),
                            "--agent",
                            "codex",
                            "--scope",
                            "project",
                            "--target",
                            str(project),
                            "--profile",
                            "full",
                        ],
                        cwd=ROOT,
                        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
                        text=True,
                        capture_output=True,
                        check=False,
                    )
                    self.assertEqual(2, obsolete.returncode)
                    self.assertIn("unrecognized arguments: --profile full", obsolete.stderr)
                    self.assertEqual(before, self._tree_snapshot(Path(raw)))

    @staticmethod
    def _authoritative_layer_names() -> dict[str, set[str]]:
        from tests.scripts.test_build_safety import BUILD

        registries = BUILD._load_registries()
        return {
            layer: {str(entry["name"]) for entry in entries}
            for layer, entries in registries.items()
        }

    def _install_current_project(self, project: Path) -> tuple[Path, Path]:
        skills, profiles = self._install_current_project_for("codex", project)
        assert profiles is not None
        return skills, profiles

    def _install_current_project_for(
        self,
        agent: str,
        project: Path,
    ) -> tuple[Path, Path | None]:
        with (
            mock.patch.object(
                sys,
                "argv",
                [
                    "install.py",
                    "--agent",
                    agent,
                    "--scope",
                    "project",
                    "--target",
                    str(project),
                ],
            ),
            redirect_stdout(io.StringIO()),
            redirect_stderr(io.StringIO()),
        ):
            self.assertEqual(0, self.install_cli.main())
        targets = self.helper.resolve_targets(agent, "project", project)
        return targets.skills, targets.profiles

    def _run_lifecycle_cli(
        self, command: str, agent: str, fixture: Path, *options: str,
        project: bool = True, succeeds: bool = True,
    ) -> str:
        args = [sys.executable, f"installers/{command}.py", "--agent", agent]
        if project:
            args.extend(["--scope", "project", "--target", str(fixture / "project")])
        else:
            args.extend(["--scope", "user"])
        result = subprocess.run(
            [*args, *options],
            cwd=self.runtime_root,
            env={**os.environ, "HOME": str(fixture), "USERPROFILE": str(fixture)},
            text=True, capture_output=True,
        )
        output = result.stdout + result.stderr
        if succeeds:
            self.assertEqual(0, result.returncode, output)
        else:
            self.assertNotEqual(0, result.returncode, output)
        return output

    def test_antigravity_user_lifecycle_accepts_both_names(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            fixture = Path(raw)
            config = fixture / ".gemini/config"
            manifest = config / "skills" / self.helper.MANIFEST_NAME
            user_agent = config / "agents/personal.md"
            user_agent.parent.mkdir(parents=True)
            user_agent.write_bytes(b"personal agent")

            self._run_lifecycle_cli("install", "agy", fixture, project=False)
            sole_owner = json.loads(manifest.read_text(encoding="utf-8"))
            self.assertEqual("antigravity", sole_owner["agent"])
            self.assertEqual("user", sole_owner["scope"])
            self.assertEqual(self.helper.RUNTIME_SKILL_COUNT, len(sole_owner["installed_skills"]))
            self.assertFalse(any("agent_profile" in key for key in sole_owner))
            self.assertEqual([user_agent], list(user_agent.parent.iterdir()))
            self._run_lifecycle_cli("doctor", "antigravity", fixture, project=False)
            self._run_lifecycle_cli("upgrade", "agy", fixture, project=False)
            self._run_lifecycle_cli("uninstall", "antigravity", fixture, project=False)
            self.assertFalse(manifest.exists())
            self.assertFalse((config / "skills/engineering-control-plane").exists())
            self.assertEqual([user_agent], list(user_agent.parent.iterdir()))
            self.assertEqual(b"personal agent", user_agent.read_bytes())

    def test_shared_project_lifecycle_preserves_each_surviving_owner(self) -> None:
        for first, joined in (("codex", "agy"), ("agy", "codex")):
            with self.subTest(first=first), tempfile.TemporaryDirectory() as raw:
                fixture = Path(raw)
                project = fixture / "project"
                skills = project / ".agents/skills"
                manifest = skills / self.helper.MANIFEST_NAME
                main_skill = skills / "engineering-control-plane/SKILL.md"
                profile = {
                    "codex": project / ".codex/agents/main-control-agent.toml",
                    "agy": project / ".agents/agents/main-control-agent.md",
                }
                personal = skills / "personal/SKILL.md"
                personal.parent.mkdir(parents=True)
                personal.write_bytes(b"personal skill")
                user_agent = profile[joined].with_name("personal.md")
                user_agent.parent.mkdir(parents=True, exist_ok=True)
                user_agent.write_bytes(b"personal agent")

                self._run_lifecycle_cli("install", first, fixture)
                single_manifest = manifest.read_bytes()
                original_skill = main_skill.read_bytes()
                # An extra file deep in a managed package must survive a refused join.
                extra = main_skill.parent / "references/local-note.md"
                extra.write_bytes(b"local note")
                self._run_lifecycle_cli("install", joined, fixture, "--force", succeeds=False)
                self.assertEqual(single_manifest, manifest.read_bytes())
                self.assertFalse(profile[joined].exists())
                self.assertEqual(b"local note", extra.read_bytes())
                extra.unlink()

                self._run_lifecycle_cli("install", joined, fixture)
                for owner in (first, joined):
                    self.assertFalse(profile[owner].exists())
                    self._run_lifecycle_cli("doctor", owner, fixture)
                self.assertEqual(original_skill, main_skill.read_bytes())
                self._run_lifecycle_cli("install", joined, fixture)
                dual_manifest = manifest.read_bytes()
                dual = json.loads(dual_manifest)
                self.assertNotIn(dual.get("agent"), ("codex", "antigravity"))
                self.assertEqual({"codex", "antigravity"}, set(dual["owners"]))
                refused = self._run_lifecycle_cli("upgrade", first, fixture, succeeds=False)
                self.assertIn("--all-owners", refused)
                self.assertEqual(dual_manifest, manifest.read_bytes())
                self.assertEqual(original_skill, main_skill.read_bytes())
                self._run_lifecycle_cli("upgrade", first, fixture, "--all-owners")
                for owner in (first, joined):
                    self._run_lifecycle_cli("doctor", owner, fixture)

                self._run_lifecycle_cli("uninstall", first, fixture)
                self.assertFalse(profile[first].exists())
                self.assertFalse(profile[joined].exists())
                self.assertEqual(original_skill, main_skill.read_bytes())
                survivor = json.loads(manifest.read_bytes())
                self.assertEqual("codex" if joined == "codex" else "antigravity", survivor["agent"])
                self._run_lifecycle_cli("doctor", joined, fixture)
                self._run_lifecycle_cli("uninstall", joined, fixture)
                self.assertFalse(manifest.exists())
                self.assertFalse(main_skill.parent.exists())
                self.assertFalse(profile[joined].exists())
                self.assertEqual(b"personal skill", personal.read_bytes())
                self.assertEqual(b"personal agent", user_agent.read_bytes())

    def _load_interactive_installer(self):
        terminal_menu = load_cli(self.helper, "terminal_menu")
        with mock.patch.dict(sys.modules, {
            "install": self.install_cli,
            "terminal_menu": terminal_menu,
            "uninstall": self.uninstall_cli,
        }):
            return load_cli(self.helper, "interactive")

    def test_interactive_pair_conflict_preserves_unrelated_selected_installation(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            fixture = Path(raw).resolve()
            project = fixture / "project"
            self._run_lifecycle_cli("install", "claude", fixture)
            conflict = project / ".agents/skills/engineering-control-plane"
            conflict.mkdir(parents=True)
            (conflict / "SKILL.md").write_bytes(b"user-owned skill")
            before = self._tree_snapshot(project)
            interactive = self._load_interactive_installer()
            run_step = interactive.run_step

            def use_existing_build(label, command, **options):
                if command != ["scripts/build.py"]:
                    run_step(label, command, **options)

            with (
                mock.patch.object(interactive, "run_step", side_effect=use_existing_build),
                redirect_stdout(io.StringIO()),
                self.assertRaisesRegex(self.helper.InstallError, "unmanaged rd-skills-named artifacts"),
            ):
                interactive.apply("install", "project", project, ["claude", "codex", "antigravity"])
            self.assertEqual(before, self._tree_snapshot(project))

    def test_interactive_pair_uninstall_checks_last_owner_before_first_removal(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            fixture = Path(raw).resolve()
            project = fixture / "project"
            for agent in ("codex", "agy"):
                self._run_lifecycle_cli("install", agent, fixture)
            skill = project / ".agents/skills/engineering-control-plane"
            shutil.rmtree(skill)
            skill.write_bytes(b"unexpected file in managed Skill path")
            before = self._tree_snapshot(project)
            interactive = self._load_interactive_installer()

            with (
                redirect_stdout(io.StringIO()),
                self.assertRaisesRegex(self.helper.InstallError, "managed Skill path is not a directory"),
            ):
                interactive.apply("uninstall", "project", project, ["codex", "antigravity"])
            self.assertEqual(before, self._tree_snapshot(project))

    def test_failed_project_publication_restores_profiles_and_can_retry(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            targets = self.helper.InstallTargets(root / "skills", root / "agents")
            targets.skills.mkdir()
            targets.profiles.mkdir()
            manifest = targets.skills / self.helper.MANIFEST_NAME
            manifest.write_bytes(b'{"previous": true}')
            profile = targets.profiles / "review-agent.md"
            profile.write_bytes(b"previous")
            source = root / "built.md"
            source.write_bytes(b"updated")
            replace = Path.replace

            def fail_manifest(path, destination):
                if destination == manifest:
                    raise OSError("simulated publish failure")
                return replace(path, destination)

            updated = {"updated": True}
            with mock.patch.object(Path, "replace", fail_manifest), self.assertRaises(OSError):
                self.helper.apply_project_changes(targets, {profile: source}, updated)
            self.assertEqual(b"previous", profile.read_bytes())
            self.assertEqual(b'{"previous": true}', manifest.read_bytes())
            self.assertEqual([profile], list(targets.profiles.iterdir()))
            self.helper.apply_project_changes(targets, {profile: source}, updated)
            self.assertEqual(b"updated", profile.read_bytes())
            self.assertEqual(updated, json.loads(manifest.read_bytes()))

    def _make_legacy_install(
        self,
        project: Path,
        profile: str,
        *,
        agent: str = "codex",
    ) -> tuple[Path, Path | None, dict]:
        skills, profiles = self._install_current_project_for(agent, project)
        layers = {layer: set(names) for layer, names in self.helper.PHASE2_LAYER_INVENTORIES.items()}
        for name in self._authoritative_layer_names()["professional"] - layers["professional"]:
            shutil.rmtree(skills / name)
        self.assertEqual(
            layers["professional"] | {"routing-quality-review"},
            HISTORICAL_RUNTIME_27_PROFESSIONAL_SKILLS,
        )
        historical_layers = {
            **layers,
            "professional": set(HISTORICAL_RUNTIME_27_PROFESSIONAL_SKILLS),
        }
        expected = {
            "recommended": historical_layers["control"] | historical_layers["professional"],
            "full": historical_layers["control"] | historical_layers["professional"] | historical_layers["domain"],
            "dev": set().union(*historical_layers.values()),
        }[profile]
        for name in sorted(expected):
            skill = skills / name
            if not skill.exists():
                skill.mkdir()
                (skill / "SKILL.md").write_text(f"# legacy {name}\n", encoding="utf-8")
        manifest_path = skills / self.helper.MANIFEST_NAME
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if profiles is not None:
            self._add_legacy_profile_files(profiles, manifest)
        manifest.update(
            {
                "profile": profile,
                "installed_skills": sorted(expected),
                "installed_control_skills": sorted(historical_layers["control"]),
                "installed_professional_skills": sorted(historical_layers["professional"]),
                "installed_foundation_skills": (
                    sorted(historical_layers["foundation"]) if profile == "dev" else []
                ),
                "installed_domain_skills": (
                    sorted(historical_layers["domain"]) if profile in {"full", "dev"} else []
                ),
            }
        )
        manifest_path.write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        return skills, profiles, manifest

    def _add_legacy_profile_files(self, profiles: Path, manifest: dict) -> None:
        profiles.mkdir(parents=True, exist_ok=True)
        files = self.helper.expected_legacy_profile_files(manifest["agent"])
        digests = {}
        for name in files:
            data = f"# old rd-skills {name}".encode("utf-8")
            (profiles / name).write_bytes(data)
            digests[name.split(".", 1)[0]] = hashlib.sha256(data).hexdigest()
        manifest.update(
            agent_profile_target=str(profiles),
            installed_agent_profiles=list(self.helper.LEGACY_ROLE_NAMES),
            installed_agent_profile_files=sorted(files),
            installed_agent_profile_sha256=digests,
        )

    def test_legacy_migration_preserves_changed_and_unmanaged_agents(self) -> None:
        for command in ("install", "upgrade", "uninstall"):
            with self.subTest(command=command), tempfile.TemporaryDirectory() as raw:
                fixture = Path(raw).resolve()
                skills, profiles = self._install_current_project(fixture / "project")
                path = skills / self.helper.MANIFEST_NAME
                manifest = json.loads(path.read_text(encoding="utf-8"))
                self._add_legacy_profile_files(profiles, manifest)
                path.write_text(json.dumps(manifest), encoding="utf-8")
                changed = profiles / "main-control-agent.toml"
                changed.write_bytes(b"user changes with runtime-backed evidence and Analysis Worker")
                personal = profiles / "personal.toml"
                personal.write_bytes(b"personal agent")
                before = self._tree_snapshot(fixture)
                self._run_lifecycle_cli(command, "codex", fixture, "--dry-run")
                self.assertEqual(before, self._tree_snapshot(fixture))
                result = self._run_lifecycle_cli(command, "codex", fixture)
                self.assertIn("preserving changed or unverified legacy file", result)
                self.assertEqual({personal, changed}, set(profiles.iterdir()))
                self.assertEqual(b"user changes with runtime-backed evidence and Analysis Worker", changed.read_bytes())
                self.assertEqual(b"personal agent", personal.read_bytes())
                if command != "uninstall":
                    updated = json.loads(path.read_text(encoding="utf-8"))
                    self.assertFalse(any("agent_profile" in key for key in updated))
                    if command == "upgrade":
                        backup = Path(updated["backup_path"]) / "profiles"
                        self.assertEqual(3, len(list(backup.iterdir())))
                else:
                    self.assertFalse(path.exists())

    def _make_unsupported_current_retired_profile_install(
        self,
        project: Path,
        profile: str,
    ) -> tuple[Path, Path, dict]:
        if profile not in {"full", "dev"}:
            raise AssertionError(f"unsupported test profile: {profile}")
        skills, profiles = self._install_current_project(project)
        layers = self._authoritative_layer_names()
        layer3 = set(layers["domain"])
        if profile == "dev":
            layer3 |= layers["foundation"]
        for name in sorted(layer3):
            skill = skills / name
            skill.mkdir()
            (skill / "SKILL.md").write_text(
                f"# unsupported current-generation {name}\n",
                encoding="utf-8",
            )
        expected = layers["control"] | layers["professional"] | layer3
        manifest_path = skills / self.helper.MANIFEST_NAME
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest.update(
            {
                "profile": profile,
                "installed_skills": sorted(expected),
                "installed_control_skills": sorted(layers["control"]),
                "installed_professional_skills": sorted(layers["professional"]),
                "installed_foundation_skills": (
                    sorted(layers["foundation"]) if profile == "dev" else []
                ),
                "installed_domain_skills": sorted(layers["domain"]),
            }
        )
        manifest_path.write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        return skills, profiles, manifest

    def test_coherent_current_layer_full_and_dev_are_not_supported_generations(self) -> None:
        for profile, expected_count in (("full", sum(len(self.helper.SOURCE_SKILL_INVENTORY[k]) for k in ("control", "professional", "domain"))), ("dev", sum(map(len, self.helper.SOURCE_SKILL_INVENTORY.values())))):
            with self.subTest(profile=profile), tempfile.TemporaryDirectory() as raw:
                project = Path(raw) / "project"
                skills, profiles, manifest = (
                    self._make_unsupported_current_retired_profile_install(
                        project,
                        profile,
                    )
                )
                self.assertEqual(expected_count, len(manifest["installed_skills"]))

                with self.assertRaisesRegex(
                    self.helper.InstallError,
                    f"supported {profile} generation",
                ):
                    self.helper.classify_installed_manifest(
                        manifest,
                        agent="codex",
                        scope="project",
                        targets=self.helper.InstallTargets(
                            skills=skills,
                            profiles=profiles,
                        ),
                    )

    def test_coherent_current_layer_full_and_dev_fail_all_consumers_before_mutation(self) -> None:
        consumers = (
            ("install", self.install_cli, True),
            ("upgrade", self.upgrade_cli, True),
            ("uninstall", self.uninstall_cli, False),
            ("doctor", self.doctor_cli, False),
        )
        for profile in ("full", "dev"):
            with self.subTest(profile=profile), tempfile.TemporaryDirectory() as raw:
                project = Path(raw) / "project"
                self._make_unsupported_current_retired_profile_install(
                    project,
                    profile,
                )
                before = self._tree_snapshot(project)
                for operation, cli, supports_force in consumers:
                    with self.subTest(profile=profile, operation=operation):
                        argv = [
                            f"{operation}.py",
                            "--agent",
                            "codex",
                            "--scope",
                            "project",
                            "--target",
                            str(project),
                        ]
                        if supports_force:
                            argv.append("--force")
                        stderr = io.StringIO()
                        with (
                            mock.patch.object(sys, "argv", argv),
                            redirect_stdout(io.StringIO()),
                            redirect_stderr(stderr),
                        ):
                            self.assertEqual(1, cli.main())
                        self.assertIn(
                            f"supported {profile} generation",
                            stderr.getvalue(),
                        )
                        self.assertEqual(before, self._tree_snapshot(project))

    def test_historical_recommended_classification_is_shared_by_target_hosts(self) -> None:
        for agent in ("codex", "claude", "copilot", "cline"):
            with self.subTest(agent=agent), tempfile.TemporaryDirectory() as raw:
                project = Path(raw) / "project"
                skills, profiles, manifest = self._make_legacy_install(
                    project,
                    "recommended",
                    agent=agent,
                )
                classified = self.helper.classify_installed_manifest(
                    manifest,
                    agent=agent,
                    scope="project",
                    targets=self.helper.InstallTargets(
                        skills=skills,
                        profiles=profiles,
                    ),
                )

                self.assertEqual(
                    self.helper.HISTORICAL_INVENTORY_GENERATION,
                    classified.inventory_generation,
                )
                self.assertTrue(classified.migration_required)
                self.assertEqual(27, len(classified.skill_names))
                self.assertIn("routing-quality-review", classified.skill_names)

    def test_current_recommended_does_not_depend_on_historical_bridge_guard(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            project = Path(raw) / "project"
            skills, profiles = self._install_current_project(project)
            manifest = json.loads(
                (skills / self.helper.MANIFEST_NAME).read_text(encoding="utf-8")
            )
            targets = self.helper.InstallTargets(skills=skills, profiles=profiles)

            with mock.patch.dict(
                self.helper.HISTORICAL_UNCHANGED_LAYER_SHA256,
                {"control": "0" * 64},
            ):
                classified = self.helper.classify_installed_manifest(
                    manifest,
                    agent="codex",
                    scope="project",
                    targets=targets,
                )

            self.assertEqual(
                self.helper.CURRENT_INVENTORY_GENERATION,
                classified.inventory_generation,
            )
            self.assertFalse(classified.migration_required)

    def test_copilot_upgrade_dry_run_loads_current_build_authority_for_manifest_classification(
        self,
    ) -> None:
        authority = self.helper._load_current_build_authority()
        self.assertTrue(callable(authority._load_registries))

        with tempfile.TemporaryDirectory() as raw:
            project = Path(raw) / "project"
            skills, profiles = self._install_current_project_for("copilot", project)
            assert profiles is not None
            manifest = json.loads(
                (skills / self.helper.MANIFEST_NAME).read_text(encoding="utf-8")
            )
            classified = self.helper.classify_installed_manifest(
                manifest,
                agent="copilot",
                scope="project",
                targets=self.helper.InstallTargets(skills=skills, profiles=profiles),
            )
            self.assertEqual(
                self.helper.CURRENT_INVENTORY_GENERATION,
                classified.inventory_generation,
            )

            before = self._tree_snapshot(project)
            stdout = io.StringIO()
            stderr = io.StringIO()
            with (
                mock.patch.object(
                    sys,
                    "argv",
                    [
                        "upgrade.py",
                        "--agent",
                        "copilot",
                        "--scope",
                        "project",
                        "--target",
                        str(project),
                        "--dry-run",
                    ],
                ),
                redirect_stdout(stdout),
                redirect_stderr(stderr),
            ):
                self.assertEqual(0, self.upgrade_cli.main(), stderr.getvalue())
            self.assertEqual(before, self._tree_snapshot(project))
            self.assertIn("upgrade: dry run", stdout.getvalue())

    def test_historical_bridge_fails_closed_when_frozen_identity_drifts(self) -> None:
        current = self._authoritative_layer_names()
        historical = self.helper._historical_runtime_27_skill_inventories(current)
        self.assertEqual({"recommended": 27, "full": 40, "dev": 190}, {
            name: len(values) for name, values in historical["profiles"].items()
        })
        self.assertNotIn("numerical-correctness", historical["layers"]["foundation"])
        corrupted = set(self.helper.PHASE2_LAYER_INVENTORIES["domain"]) | {"future-domain-skill"}
        with mock.patch.dict(self.helper.PHASE2_LAYER_INVENTORIES, {"domain": corrupted}):
            with self.assertRaisesRegex(self.helper.InstallError, "historical Runtime inventory bridge is stale for the domain Registry"):
                self.helper._historical_runtime_27_skill_inventories(current)

    def test_pre_guidance_upgrade_preserves_project_and_ownership(self) -> None:
        """Replay frozen receipt fields, including the two-owner upgrade path."""
        for host in ("codex", "antigravity", "claude", "cline", "copilot", "shared"):
            with self.subTest(host=host), tempfile.TemporaryDirectory() as raw:
                project = Path(raw) / "project"
                shared = host == "shared"
                agent = "codex" if shared else host
                targets = self.helper.resolve_targets(agent, "project", project)
                skills = targets.skills
                skills.mkdir(parents=True)
                instructions = project / "AGENTS.md"
                instructions.write_text("handwritten")
                personal = skills / "local" / "SKILL.md"
                personal.parent.mkdir()
                personal.write_text("project workflow")
                # Minimal old payload. The installer takes ownership from the receipt.
                for name in PRE_GUIDANCE_INVENTORY["installed_skills"]:
                    (skills / name).mkdir()
                    (skills / name / "SKILL.md").write_text("old")
                old = dict(PRE_GUIDANCE_INVENTORY, agent=agent, scope="project",
                           target_path=str(skills))
                result = self.helper.classify_installed_manifest(
                    old, agent=agent, scope="project", targets=targets,
                )
                self.assertTrue(result.migration_required)
                self.assertEqual("runtime-coverage-27", result.inventory_generation)
                for field in ("installed_foundation_skills", "installed_domain_skills"):
                    incomplete = old.copy()
                    del incomplete[field]
                    with self.assertRaises(self.helper.InstallError):
                        self.helper.classify_installed_manifest(
                            incomplete, agent=agent, scope="project", targets=targets,
                        )
                for field in ("installed_skills", "installed_professional_skills"):
                    forged = dict(old, **{field: ["foreign", *old[field][1:]]})
                    with self.assertRaises(self.helper.InstallError):
                        self.helper.classify_installed_manifest(
                            forged, agent=agent, scope="project", targets=targets,
                        )
                if shared:
                    # Shared owners must agree on the same build. Project the
                    # old identities needed by project_owners, not a full build.
                    digest = "27d4b6bd2bbccb6f336040fa75939103576021d302204c4c3cba5cbae87e8460"
                    old.update(
                        source_version="0.1.0",
                        core_model={"sha256": "ac393966d98dd53634b84353bd11c26b17edd4a5a4a2e3bc2786d66ce367d439"},
                        authoritative_build_inputs={"sha256": digest},
                        runtime_asset_bindings={
                            name: {"authoritative_build_inputs_sha256": digest}
                            for name in PRE_GUIDANCE_PROFESSIONALS
                        },
                    )
                    peer = dict(old, agent="antigravity", source_version="incompatible")
                    old = {"architecture": self.helper.SHARED_PROJECT_MANIFEST,
                           "owners": {"codex": old, "antigravity": peer}}
                    with self.assertRaisesRegex(self.helper.InstallError, "disagree on source_version"):
                        self.helper.project_owners(old, agent, "project", project)
                    peer["source_version"] = "0.1.0"
                receipt = skills / self.helper.MANIFEST_NAME
                receipt.write_text(json.dumps(old))
                options = ["--all-owners"] if shared else []
                package = skills / "maintain-project-guidance"
                package.mkdir()
                (package / "SKILL.md").write_text("name collision")
                before = self._tree_snapshot(project)
                self.assertIn("unmanaged conflicts", self._run_lifecycle_cli(
                    "upgrade", agent, Path(raw), *options, succeeds=False,
                ))
                self.assertEqual(before, self._tree_snapshot(project))
                package.rename(skills / "relocated")
                self._run_lifecycle_cli("upgrade", agent, Path(raw), *options)
                self.assertTrue((package / "references/task-agent.md").is_file())
                if shared:
                    self._run_lifecycle_cli("uninstall", "agy", Path(raw))
                    self.assertTrue((package / "SKILL.md").is_file())
                current = json.loads(receipt.read_text())
                self.assertEqual(set(PRE_GUIDANCE_INVENTORY["installed_skills"]) | {package.name},
                                 set(current["installed_skills"]))
                self._run_lifecycle_cli("uninstall", agent, Path(raw))
                self.assertFalse(package.exists())
                self.assertFalse(receipt.exists())
                self.assertEqual("handwritten", instructions.read_text())
                self.assertEqual("project workflow", personal.read_text())
                self.assertEqual("name collision", (skills / "relocated/SKILL.md").read_text())

    def test_phase2_recommended_is_exact_historical_generation(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            project = Path(raw) / "project"
            skills, profiles = self._install_current_project(project)
            manifest = json.loads((skills / self.helper.MANIFEST_NAME).read_text())
            layers = self.helper.PHASE2_LAYER_INVENTORIES
            manifest["installed_professional_skills"] = sorted(layers["professional"])
            manifest["installed_skills"] = sorted(layers["professional"] | layers["control"])
            targets = self.helper.InstallTargets(skills=skills, profiles=profiles)
            result = self.helper.classify_installed_manifest(manifest, agent="codex", scope="project", targets=targets)
            self.assertEqual("runtime-26", result.inventory_generation)
            self.assertTrue(result.migration_required)
            manifest["installed_skills"].append("unknown-package")
            with self.assertRaises(self.helper.InstallError):
                self.helper.classify_installed_manifest(manifest, agent="codex", scope="project", targets=targets)

    def _runtime_23_copilot_manifest(self, profile: str, home: Path) -> dict:
        # Exact layer differences between the e5436893 and Phase 2 registries.
        phase2 = self.helper.PHASE2_LAYER_INVENTORIES
        professional = phase2["professional"] - {
            "incident-response-coordinator", "installed-client-change-builder",
            "platform-infrastructure-change-builder", "repository-tooling-change-builder",
        } | {"routing-quality-review"}
        foundation = phase2["foundation"] - {
            "accessibility-inclusive-design", "audit-evidence-integrity",
            "client-application-testing", "client-lifecycle-state-restoration",
            "cryptography-key-lifecycle", "csharp-dotnet-professional-usage",
            "distributed-workflow-consistency", "filesystem-process-safety",
            "infrastructure-as-code-safety", "kotlin-professional-usage",
            "nodejs-runtime-professional-usage", "offline-sync-conflict-resolution",
            "powershell-professional-usage", "privacy-data-lifecycle",
            "swift-professional-usage", "tenant-isolation", "web-platform-professional-usage",
        } if profile == "dev" else set()
        domain = {
            "ai-product-extension", "bigdata-product-extension", "iot-embedded-extension",
            "low-level-systems-extension", "mobile-product-extension",
            "payment-trading-extension", "web3-product-extension",
        } if profile in {"full", "dev"} else set()
        return {
            "architecture": "hookless-control-plane-v1",
            "compiled_layer3_format": "ai-consumption-v1",
            "agent": "copilot",
            "scope": "user",
            "profile": profile,
            "target_path": str(home / ".copilot/skills"),
            "agent_profile_target": str(home / ".copilot/agents"),
            "installed_skills": sorted(phase2["control"] | professional | foundation | domain),
            "installed_control_skills": sorted(phase2["control"]),
            "installed_professional_skills": sorted(professional),
            "installed_foundation_skills": sorted(foundation),
            "installed_domain_skills": sorted(domain),
            "installed_agent_profiles": list(self.helper.LEGACY_ROLE_NAMES),
            "installed_agent_profile_files": sorted(self.helper.expected_legacy_profile_files("copilot")),
        }

    def test_runtime_23_manifests_require_exact_layers_and_total(self) -> None:
        home = Path("/unused/runtime-23-home")
        targets = self.helper.InstallTargets(home / ".copilot/skills", home / ".copilot/agents")
        for profile, count, layer, owned, replacement in (
            ("recommended", 23, "professional", "routing-quality-review", "repository-tooling-change-builder"),
            ("full", 30, "domain", "mobile-product-extension", "android-platform-extension"),
            ("dev", 163, "foundation", "ci-cd", "audit-evidence-integrity"),
        ):
            with self.subTest(profile=profile):
                manifest = self._runtime_23_copilot_manifest(profile, home)
                classified = self.helper.classify_installed_manifest(
                    manifest, agent="copilot", scope="user", targets=targets,
                )
                self.assertEqual(count, len(classified.skill_names))
                self.assertTrue(classified.migration_required)
                total = manifest["installed_skills"]
                manifest["installed_skills"] = sorted(set(total) - {owned} | {replacement})
                with self.assertRaisesRegex(self.helper.InstallError, f"supported {profile} generation"):
                    self.helper.classify_installed_manifest(
                        manifest, agent="copilot", scope="user", targets=targets,
                    )
                layer_field = f"installed_{layer}_skills"
                manifest[layer_field] = sorted(set(manifest[layer_field]) - {owned} | {replacement})
                with self.assertRaisesRegex(self.helper.InstallError, f"supported {profile} generation"):
                    self.helper.classify_installed_manifest(
                        manifest, agent="copilot", scope="user", targets=targets,
                    )

    def test_copilot_user_install_migrates_runtime_23_full(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            home = Path(raw).resolve()
            manifest = self._runtime_23_copilot_manifest("full", home)
            skills = Path(manifest["target_path"])
            agents = Path(manifest["agent_profile_target"])
            agents.mkdir(parents=True)
            for name in manifest["installed_agent_profile_files"]:
                (agents / name).write_text("legacy Agent Profile\n", encoding="utf-8")
            for name in manifest["installed_skills"]:
                (skills / name).mkdir(parents=True)
                (skills / name / "SKILL.md").write_text(f"# {name}\n", encoding="utf-8")
            manifest_path = skills / self.helper.MANIFEST_NAME
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            mixed = skills / "mobile-product-extension/user-note.txt"
            mixed.write_bytes(b"mixed-in bytes\n")
            unrelated = skills / "personal-skill/SKILL.md"
            unrelated.parent.mkdir()
            unrelated.write_bytes(b"unrelated Skill\n")
            before = self._tree_snapshot(home)

            self._run_lifecycle_cli("install", "copilot", home, "--dry-run", project=False)
            self.assertIn("migration required", self._run_lifecycle_cli(
                "doctor", "copilot", home, project=False, succeeds=False,
            ))
            self._run_lifecycle_cli("upgrade", "copilot", home, "--dry-run", project=False)
            self.assertIn("would remove 30 Skill(s)", self._run_lifecycle_cli(
                "uninstall", "copilot", home, "--dry-run", project=False,
            ))
            self.assertEqual(before, self._tree_snapshot(home))

            self._run_lifecycle_cli("install", "copilot", home, "--backup", project=False)
            updated = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(self.helper.RUNTIME_PROFILE, updated["profile"])
            self.assertEqual(self.helper.RUNTIME_SKILL_COUNT, len(updated["installed_skills"]))
            retired = set(manifest["installed_skills"]) - set(updated["installed_skills"])
            self.assertTrue(all(not (skills / name).exists() for name in retired))
            self.assertEqual(b"unrelated Skill\n", unrelated.read_bytes())
            backup = Path(updated["backup_path"])
            self.assertEqual(b"mixed-in bytes\n", (backup / "skills" / mixed.relative_to(skills)).read_bytes())
            self._run_lifecycle_cli("doctor", "copilot", home, project=False)

    def test_phase2_upgrade_preserves_unowned_content_and_rejects_snapshot_drift(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            project = Path(raw) / "project"
            skills, profiles = self._install_current_project(project)
            manifest_path = skills / self.helper.MANIFEST_NAME
            manifest = json.loads(manifest_path.read_text())
            layers = self.helper.PHASE2_LAYER_INVENTORIES
            for name in set(manifest["installed_professional_skills"]) - layers["professional"]:
                shutil.rmtree(skills / name)
            manifest["installed_professional_skills"] = sorted(layers["professional"])
            manifest["installed_skills"] = sorted(layers["professional"] | layers["control"])
            manifest_path.write_text(json.dumps(manifest))
            unowned = skills / "user-skill"
            unowned.mkdir()
            (unowned / "SKILL.md").write_bytes(b"user owned\n")
            targets = self.helper.InstallTargets(skills=skills, profiles=profiles)
            corrupted = set(layers["professional"]) | {"unknown-package"}
            with mock.patch.dict(layers, {"professional": corrupted}):
                with self.assertRaisesRegex(self.helper.InstallError, "Phase 2 Runtime inventory bridge is stale"):
                    self.helper.classify_installed_manifest(manifest, agent="codex", scope="project", targets=targets)
            with (
                mock.patch.object(sys, "argv", ["upgrade.py", "--agent", "codex", "--scope", "project", "--target", str(project)]),
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()),
            ):
                self.assertEqual(0, self.upgrade_cli.main())
            upgraded = json.loads(manifest_path.read_text())
            classified = self.helper.classify_installed_manifest(upgraded, agent="codex", scope="project", targets=targets)
            self.assertEqual(self.helper.CURRENT_INVENTORY_GENERATION, classified.inventory_generation)
            self.assertIn("library-tool-product-builder", classified.skill_names)
            self.assertEqual(b"user owned\n", (unowned / "SKILL.md").read_bytes())

    def test_historical_recommended_dry_run_reports_retired_skill_without_mutation(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            project = Path(raw) / "project"
            self._make_legacy_install(project, "recommended")
            before = self._tree_snapshot(project)
            output = io.StringIO()

            with (
                mock.patch.object(
                    sys,
                    "argv",
                    [
                        "upgrade.py",
                        "--agent",
                        "codex",
                        "--scope",
                        "project",
                        "--target",
                        str(project),
                        "--dry-run",
                    ],
                ),
                redirect_stdout(output),
                redirect_stderr(io.StringIO()),
            ):
                self.assertEqual(0, self.upgrade_cli.main())

            self.assertEqual(before, self._tree_snapshot(project))
            self.assertIn("upgrade: removed: routing-quality-review", output.getvalue())

    def test_historical_copilot_recommended_upgrade_backs_up_retired_skill_and_preserves_unrelated_content(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            project = Path(raw) / "project"
            skills, profiles, _manifest = self._make_legacy_install(
                project,
                "recommended",
                agent="copilot",
            )
            assert profiles is not None
            retired = skills / "routing-quality-review"
            mixed_bytes = b"preserve from retired managed directory\n"
            (retired / "user-note.bin").write_bytes(mixed_bytes)
            root_file = skills / "USER-NOTES.txt"
            root_file.write_bytes(b"preserve root\n")
            user_skill = skills / "user-owned-skill"
            user_skill.mkdir()
            (user_skill / "SKILL.md").write_bytes(b"# preserve Skill\n")
            user_profile = profiles / "user-owned.agent.md"
            user_profile.write_bytes(b"# preserve Profile\n")

            with (
                mock.patch.object(
                    sys,
                    "argv",
                    [
                        "upgrade.py",
                        "--agent",
                        "copilot",
                        "--scope",
                        "project",
                        "--target",
                        str(project),
                    ],
                ),
                mock.patch.object(self.helper, "utc_stamp", return_value="copilot"),
                redirect_stdout(io.StringIO()),
                redirect_stderr(io.StringIO()),
            ):
                self.assertEqual(0, self.upgrade_cli.main())

            installed = json.loads(
                (skills / self.helper.MANIFEST_NAME).read_text(encoding="utf-8")
            )
            backup = Path(installed["backup_path"])
            self.assertEqual(self.helper.RUNTIME_SKILL_COUNT, len(installed["installed_skills"]))
            self.assertNotIn("routing-quality-review", installed["installed_skills"])
            self.assertFalse(retired.exists())
            self.assertEqual(
                mixed_bytes,
                (
                    backup
                    / "skills"
                    / "routing-quality-review"
                    / "user-note.bin"
                ).read_bytes(),
            )
            self.assertEqual(b"preserve root\n", root_file.read_bytes())
            self.assertEqual(
                b"# preserve Skill\n",
                (user_skill / "SKILL.md").read_bytes(),
            )
            self.assertEqual(b"# preserve Profile\n", user_profile.read_bytes())

    def test_historical_inventory_drift_matrix_fails_before_mutation_even_with_force(self) -> None:
        scenarios = ("extra", "missing", "replacement", "duplicate", "unsafe", "hybrid")
        for scenario in scenarios:
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as raw:
                project = Path(raw) / "project"
                skills, _profiles, _manifest = self._make_legacy_install(
                    project, "recommended"
                )
                manifest_path = skills / self.helper.MANIFEST_NAME
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                if scenario == "extra":
                    manifest["installed_skills"].append("safe-extra-skill")
                elif scenario == "missing":
                    manifest["installed_skills"].remove("routing-quality-review")
                elif scenario == "replacement":
                    manifest["installed_skills"].remove("routing-quality-review")
                    manifest["installed_skills"].append("safe-replacement-skill")
                elif scenario == "duplicate":
                    manifest["installed_skills"].append(manifest["installed_skills"][0])
                elif scenario == "unsafe":
                    manifest["installed_skills"].append("../outside")
                else:
                    manifest["installed_professional_skills"].remove(
                        "routing-quality-review"
                    )
                manifest_path.write_text(
                    json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8",
                )
                before = self._tree_snapshot(project)

                with (
                    mock.patch.object(
                        sys,
                        "argv",
                        [
                            "upgrade.py",
                            "--agent",
                            "codex",
                            "--scope",
                            "project",
                            "--target",
                            str(project),
                            "--force",
                        ],
                    ),
                    redirect_stdout(io.StringIO()),
                    redirect_stderr(io.StringIO()),
                ):
                    self.assertEqual(1, self.upgrade_cli.main())

                self.assertEqual(before, self._tree_snapshot(project))

    def test_full_and_dev_upgrade_migrate_with_backup_preservation_and_idempotence(self) -> None:
        layers = self._authoritative_layer_names()
        runtime = layers["control"] | layers["professional"]
        for profile in ("full", "dev"):
            with self.subTest(profile=profile), tempfile.TemporaryDirectory() as raw:
                project = Path(raw) / "project"
                skills, profiles, legacy_manifest = self._make_legacy_install(project, profile)
                self.assertEqual(
                    self.helper.HISTORICAL_PROFILE_COUNTS[profile],
                    len(legacy_manifest["installed_skills"]),
                )
                retired = set(legacy_manifest["installed_skills"]) - runtime
                self.assertTrue(retired)
                mixed_name = sorted(retired)[0]
                mixed_bytes = b"user-owned bytes inside managed legacy Skill\n"
                (skills / mixed_name / "user-note.bin").write_bytes(mixed_bytes)
                root_bytes = b"unmanaged root file\n"
                (skills / "USER-NOTES.txt").write_bytes(root_bytes)
                sibling_bytes = b"# user Skill\n"
                user_skill = skills / "user-owned-skill"
                user_skill.mkdir()
                (user_skill / "SKILL.md").write_bytes(sibling_bytes)
                profile_bytes = b'user owned = true\n'
                (profiles / "user-owned.toml").write_bytes(profile_bytes)

                with (
                    mock.patch.object(
                        sys,
                        "argv",
                        [
                            "upgrade.py",
                            "--agent",
                            "codex",
                            "--scope",
                            "project",
                            "--target",
                            str(project),
                        ],
                    ),
                    mock.patch.object(
                        self.helper,
                        "utc_stamp",
                        side_effect=("first", "second"),
                    ),
                    redirect_stdout(io.StringIO()),
                    redirect_stderr(io.StringIO()),
                ):
                    self.assertEqual(0, self.upgrade_cli.main())
                    installed = json.loads(
                        (skills / self.helper.MANIFEST_NAME).read_text(encoding="utf-8")
                    )
                    self.assertEqual("recommended", installed["profile"])
                    self.assertEqual(runtime, set(installed["installed_skills"]))
                    self.assertEqual(self.helper.RUNTIME_SKILL_COUNT, len(installed["installed_skills"]))
                    self.assertFalse(any("agent_profile" in key for key in installed))
                    self.assertEqual({"user-owned.toml"}, {path.name for path in profiles.iterdir()})
                    backup = Path(installed["backup_path"])
                    self.assertEqual(
                        mixed_bytes,
                        (backup / "skills" / mixed_name / "user-note.bin").read_bytes(),
                    )
                    self.assertTrue(all(not (skills / name).exists() for name in retired))
                    self.assertEqual(root_bytes, (skills / "USER-NOTES.txt").read_bytes())
                    self.assertEqual(sibling_bytes, (user_skill / "SKILL.md").read_bytes())
                    self.assertEqual(profile_bytes, (profiles / "user-owned.toml").read_bytes())

                    self.assertEqual(0, self.upgrade_cli.main())
                    second = json.loads(
                        (skills / self.helper.MANIFEST_NAME).read_text(encoding="utf-8")
                    )
                    self.assertEqual(runtime, set(second["installed_skills"]))
                    self.assertEqual(root_bytes, (skills / "USER-NOTES.txt").read_bytes())
                    self.assertEqual(sibling_bytes, (user_skill / "SKILL.md").read_bytes())
                    self.assertEqual(profile_bytes, (profiles / "user-owned.toml").read_bytes())

    def test_safe_but_forged_or_duplicate_legacy_inventory_fails_before_mutation_even_with_force(self) -> None:
        for scenario in ("safe-forged", "duplicate"):
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as raw:
                project = Path(raw) / "project"
                skills, _profiles, _manifest = self._make_legacy_install(project, "full")
                manifest_path = skills / self.helper.MANIFEST_NAME
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                if scenario == "safe-forged":
                    removed = manifest["installed_skills"].pop()
                    manifest["installed_skills"].append("safe-forged-skill")
                    forged = skills / "safe-forged-skill"
                    forged.mkdir()
                    (forged / "SKILL.md").write_text("# forged\n", encoding="utf-8")
                    self.assertTrue((skills / removed).is_dir())
                else:
                    manifest["installed_skills"].append(manifest["installed_skills"][0])
                manifest_path.write_text(
                    json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8",
                )
                before = self._tree_snapshot(project)
                with (
                    mock.patch.object(
                        sys,
                        "argv",
                        [
                            "upgrade.py",
                            "--agent",
                            "codex",
                            "--scope",
                            "project",
                            "--target",
                            str(project),
                            "--force",
                        ],
                    ),
                    redirect_stdout(io.StringIO()),
                    redirect_stderr(io.StringIO()),
                ):
                    self.assertEqual(1, self.upgrade_cli.main())
                self.assertEqual(before, self._tree_snapshot(project))

    def test_doctor_reports_historical_recommended_as_migration_required_without_build_lookup(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            project = Path(raw) / "project"
            self._make_legacy_install(project, "recommended")
            output = io.StringIO()
            with (
                mock.patch.object(
                    sys,
                    "argv",
                    [
                        "doctor.py",
                        "--agent",
                        "codex",
                        "--scope",
                        "project",
                        "--target",
                        str(project),
                    ],
                ),
                mock.patch.object(
                    self.doctor_cli,
                    "validated_built_core_model",
                    side_effect=AssertionError("retired build lookup is forbidden"),
                ) as resolve_source,
                redirect_stdout(output),
                redirect_stderr(io.StringIO()),
            ):
                self.assertEqual(1, self.doctor_cli.main())
            resolve_source.assert_not_called()
            self.assertIn("migration required", output.getvalue().lower())

    def test_doctor_healthy_output_is_concise_unless_verbose(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            project = Path(raw) / "project"
            self._install_current_project(project)

            def run_doctor(*extra_args: str) -> tuple[int, str, str]:
                stdout = io.StringIO()
                stderr = io.StringIO()
                with (
                    mock.patch.object(
                        sys,
                        "argv",
                        [
                            "doctor.py",
                            "--agent",
                            "codex",
                            "--scope",
                            "project",
                            "--target",
                            str(project),
                            *extra_args,
                        ],
                    ),
                    redirect_stdout(stdout),
                    redirect_stderr(stderr),
                ):
                    result = self.doctor_cli.main()
                return result, stdout.getvalue(), stderr.getvalue()

            result, normal, stderr = run_doctor()
            self.assertEqual(0, result, stderr or normal)
            self.assertIn("✓ rd-skills installed", normal)
            self.assertIn("✓ expected configuration found", normal)
            self.assertIn("✓ installation healthy", normal)
            self.assertIn("Next:", normal)
            self.assertIn(
                "does not prove your AI coding tool loaded rd-skills",
                normal,
            )
            self.assertNotIn("tool_allowlist=", normal)
            self.assertNotIn("diff_input_mode=", normal)
            self.assertNotIn("validation_mode=", normal)
            self.assertNotIn("utility_no_edit=", normal)
            self.assertNotIn("digest", normal.lower())

            result, verbose, stderr = run_doctor("--verbose")
            self.assertEqual(0, result, stderr or verbose)
            self.assertIn("installed role prompts match current sources", verbose)
            self.assertNotIn("tool_allowlist=", verbose)
            self.assertNotIn("diff_input_mode=", verbose)
            self.assertNotIn("validation_mode=", verbose)
            self.assertNotIn("utility_no_edit=", verbose)
            self.assertIn("installed inventory", verbose)
            self.assertIn("source binding", verbose)
            self.assertIn("core_model_sha256=", verbose)

    def test_doctor_next_step_is_host_aware(self) -> None:
        expected = {
            "codex": ("$engineering-control-plane",),
            "claude": ("/engineering-control-plane",),
            "copilot": ("Copilot CLI",),
            "cline": ("full rd-skills workflow", "not established"),
            "openai-api": ("packages were generated and verified",),
        }
        for agent, phrases in expected.items():
            with self.subTest(agent=agent):
                output = io.StringIO()
                with redirect_stdout(output):
                    self.doctor_cli._print_success(agent)
                rendered = output.getvalue()
                self.assertIn("Next:", rendered)
                for phrase in phrases:
                    self.assertIn(phrase, rendered)
                if agent in {"cline", "openai-api"}:
                    self.assertNotIn("run the first task", rendered)

    def test_legacy_dry_run_is_zero_mutation_and_uninstall_accepts_exact_legacy_set(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            project = Path(raw) / "project"
            skills, profiles, legacy = self._make_legacy_install(project, "full")
            root_file = skills / "USER-NOTES.txt"
            root_file.write_bytes(b"preserve root\n")
            user_skill = skills / "user-owned-skill"
            user_skill.mkdir()
            (user_skill / "SKILL.md").write_bytes(b"# preserve Skill\n")
            user_profile = profiles / "user-owned.toml"
            user_profile.write_bytes(b"preserve = true\n")
            before = self._tree_snapshot(project)

            with (
                mock.patch.object(
                    sys,
                    "argv",
                    [
                        "upgrade.py",
                        "--agent",
                        "codex",
                        "--scope",
                        "project",
                        "--target",
                        str(project),
                        "--dry-run",
                    ],
                ),
                redirect_stdout(io.StringIO()),
                redirect_stderr(io.StringIO()),
            ):
                self.assertEqual(0, self.upgrade_cli.main())
            self.assertEqual(before, self._tree_snapshot(project))

            with (
                mock.patch.object(
                    sys,
                    "argv",
                    [
                        "uninstall.py",
                        "--agent",
                        "codex",
                        "--scope",
                        "project",
                        "--target",
                        str(project),
                    ],
                ),
                redirect_stdout(io.StringIO()),
                redirect_stderr(io.StringIO()),
            ):
                self.assertEqual(0, self.uninstall_cli.main())
            self.assertFalse((skills / self.helper.MANIFEST_NAME).exists())
            self.assertTrue(
                all(not (skills / name).exists() for name in legacy["installed_skills"])
            )
            self.assertEqual(b"preserve root\n", root_file.read_bytes())
            self.assertEqual(b"# preserve Skill\n", (user_skill / "SKILL.md").read_bytes())
            self.assertEqual(b"preserve = true\n", user_profile.read_bytes())

    def test_legacy_manifest_identity_and_nested_symlink_fail_before_mutation_even_with_force(self) -> None:
        for scenario in ("architecture", "agent", "scope", "target", "nested-symlink"):
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as raw:
                project = Path(raw) / "project"
                skills, _profiles, legacy = self._make_legacy_install(project, "dev")
                manifest_path = skills / self.helper.MANIFEST_NAME
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                outside = Path(raw) / "outside.bin"
                outside.write_bytes(b"outside must remain\n")
                if scenario == "architecture":
                    manifest["architecture"] = "safe-but-unknown-architecture"
                elif scenario == "agent":
                    manifest["agent"] = "claude"
                elif scenario == "scope":
                    manifest["scope"] = "user"
                elif scenario == "target":
                    manifest["target_path"] = str(Path(raw) / "safe-other-target")
                else:
                    runtime = self._authoritative_layer_names()["control"] | self._authoritative_layer_names()["professional"]
                    retired = sorted(set(legacy["installed_skills"]) - runtime)[0]
                    (skills / retired / "outside-link").symlink_to(outside)
                manifest_path.write_text(
                    json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8",
                )
                before = self._tree_snapshot(project)
                with (
                    mock.patch.object(
                        sys,
                        "argv",
                        [
                            "upgrade.py",
                            "--agent",
                            "codex",
                            "--scope",
                            "project",
                            "--target",
                            str(project),
                            "--force",
                        ],
                    ),
                    redirect_stdout(io.StringIO()),
                    redirect_stderr(io.StringIO()),
                ):
                    self.assertEqual(1, self.upgrade_cli.main())
                self.assertEqual(before, self._tree_snapshot(project))
                self.assertEqual(b"outside must remain\n", outside.read_bytes())

    def test_upgrade_backup_failure_and_unmanaged_conflict_are_non_mutating(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            project = Path(raw) / "project"
            self._make_legacy_install(project, "full")
            before = self._tree_snapshot(project)
            with (
                mock.patch.object(
                    sys,
                    "argv",
                    [
                        "upgrade.py",
                        "--agent",
                        "codex",
                        "--scope",
                        "project",
                        "--target",
                        str(project),
                    ],
                ),
                mock.patch.object(
                    self.helper.shutil,
                    "copytree",
                    side_effect=OSError("synthetic backup failure"),
                ),
                redirect_stdout(io.StringIO()),
                redirect_stderr(io.StringIO()),
            ):
                self.assertEqual(1, self.upgrade_cli.main())
            self.assertEqual(before, self._tree_snapshot(project))

        with tempfile.TemporaryDirectory() as raw:
            project = Path(raw) / "project"
            conflict = project / ".agents/skills/engineering-control-plane"
            conflict.mkdir(parents=True)
            (conflict / "SKILL.md").write_bytes(b"# user conflict\n")
            before = self._tree_snapshot(project)
            with (
                mock.patch.object(
                    sys,
                    "argv",
                    [
                        "install.py",
                        "--agent",
                        "codex",
                        "--scope",
                        "project",
                        "--target",
                        str(project),
                    ],
                ),
                redirect_stdout(io.StringIO()),
                redirect_stderr(io.StringIO()),
            ):
                self.assertEqual(1, self.install_cli.main())
            self.assertEqual(before, self._tree_snapshot(project))

    def test_cline_runtime_manifest_has_current_skills_and_no_agent_profiles(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            project = Path(raw) / "project"
            with (
                mock.patch.object(
                    sys,
                    "argv",
                    [
                        "install.py",
                        "--agent",
                        "cline",
                        "--scope",
                        "project",
                        "--target",
                        str(project),
                    ],
                ),
                redirect_stdout(io.StringIO()),
                redirect_stderr(io.StringIO()),
            ):
                self.assertEqual(0, self.install_cli.main())
            manifest = json.loads(
                (
                    project
                    / ".cline/skills"
                    / self.helper.MANIFEST_NAME
                ).read_text(encoding="utf-8")
            )
            self.assertEqual("recommended", manifest["profile"])
            self.assertEqual(self.helper.RUNTIME_SKILL_COUNT, len(manifest["installed_skills"]))
            self.assertFalse(any("agent_profile" in key for key in manifest))

    def test_install_rejects_invalid_role_templates_before_mutation(self) -> None:
        with self._temporary_recommended_build(copy_dist=("codex/project",)) as root:
            source = root / "dist/codex/project/.agents/skills/recommended"
            control = source / "engineering-control-plane/references/main-control-agent.md"
            package = source / "backend-change-builder"
            for scenario, target, replacement in (
                ("missing-control-template", control, None),
                ("worker-in-control", control.parent / "task-agent.md",
                 (package / "references/task-agent.md").read_bytes()),
                ("missing-local-template", package / "references/task-agent.md", None),
                ("unsupported-role", package / "references/analysis-agent.md",
                 (source / "engineering-change-analysis/references/analysis-agent.md").read_bytes()),
                ("missing-local-locator", package / "SKILL.md",
                 (package / "SKILL.md").read_bytes().replace(b"references/task-agent.md", b"elsewhere.md")),
            ):
                with self.subTest(scenario=scenario):
                    original = target.read_bytes() if target.exists() else None
                    self.assertNotEqual(replacement, original)
                    if replacement is None:
                        target.unlink()
                    else:
                        target.write_bytes(replacement)
                    try:
                        with self.assertRaisesRegex(self.helper.InstallError, "role prompt"):
                            self.helper.validate_role_prompts(source)
                        for command, cli in (("install", self.install_cli), ("upgrade", self.upgrade_cli)):
                            self._assert_cli_freshness_failure_before_mutation(cli, command, root, scenario)
                    finally:
                        if original is None:
                            target.unlink()
                        else:
                            target.write_bytes(original)

    def test_install_and_upgrade_preflight_rejects_overlap_without_mutation(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            host_project = root / "dist" / "codex" / "project"
            source = host_project / ".agents" / "skills" / "recommended"
            source.mkdir(parents=True)
            (source / "source-marker.txt").write_text("source\n", encoding="utf-8")

            safe_profile_target = root / "installed" / "profiles"
            scenarios = {
                "project target is dist host project": self.helper.InstallTargets(
                    skills=host_project / ".agents" / "skills",
                    profiles=None,
                ),
                "user target is built Skill source": self.helper.InstallTargets(
                    skills=source,
                    profiles=safe_profile_target,
                ),
            }

            for operation, cli in (
                ("install", self.install_cli),
                ("upgrade", self.upgrade_cli),
            ):
                for label, targets in scenarios.items():
                    with self.subTest(operation=operation, label=label):
                        self._assert_cli_overlap_is_non_mutating(
                            cli,
                            operation,
                            root,
                            host_project,
                            source,
                            targets,
                        )

    def _assert_cli_overlap_is_non_mutating(
        self,
        cli,
        operation: str,
        root: Path,
        host_project: Path,
        source: Path,
        targets,
    ) -> None:
        before = self._tree_snapshot(root)
        with (
            mock.patch.object(
                sys,
                "argv",
                [
                    f"{operation}.py",
                    "--agent",
                    "codex",
                    "--scope",
                    "project",
                    "--target",
                    str(host_project),
                ],
            ),
            mock.patch.object(
                cli,
                "resolve_source_profile_dir",
                return_value=source,
            ),
            mock.patch.object(
                cli,
                "resolve_targets",
                return_value=targets,
            ),
            mock.patch.object(cli, "validate_built_source") as built,
            mock.patch.object(cli, "read_manifest") as read_manifest,
            mock.patch.object(cli, "backup_existing") as backup,
            mock.patch.object(cli, "cleanup_legacy_residue") as cleanup,
            mock.patch.object(cli, "replace_skills") as replace_skills,
            mock.patch.object(cli, "write_json") as write_json,
            redirect_stderr(io.StringIO()),
        ):
            self.assertEqual(1, cli.main())

        built.assert_not_called()
        read_manifest.assert_not_called()
        backup.assert_not_called()
        cleanup.assert_not_called()
        replace_skills.assert_not_called()
        write_json.assert_not_called()
        self.assertEqual(before, self._tree_snapshot(root))

    def test_install_preflight_checks_symlink_resolved_overlap(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            source = root / "dist" / "skills" / "recommended"
            source.mkdir(parents=True)
            target_alias = root / "target-alias"
            target_alias.symlink_to(source, target_is_directory=True)
            before = self._tree_snapshot(root)

            with self.assertRaises(self.helper.InstallError):
                self.helper.validate_install_path_separation(
                    source,
                    self.helper.InstallTargets(skills=target_alias, profiles=None),
                )

            self.assertEqual(before, self._tree_snapshot(root))

    @staticmethod
    def _tree_snapshot(root: Path) -> tuple[tuple[str, str, bytes | str], ...]:
        entries: list[tuple[str, str, bytes | str]] = []
        for path in sorted([root, *root.rglob("*")]):
            relative = str(path.relative_to(root)) or "."
            if path.is_symlink():
                entries.append((relative, "symlink", str(path.readlink())))
            elif path.is_dir():
                entries.append((relative, "directory", ""))
            else:
                entries.append((relative, "file", path.read_bytes()))
        return tuple(entries)

    @staticmethod
    def _rewrite_professional_runtime_identity(
        skills: Path,
        manifest_path: Path,
        professional: str,
        *,
        build_identity: str,
        build_identity_algorithm: str,
        inline_identity_contract: str,
        inline_identity_version: int,
    ) -> None:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        binding = manifest["runtime_asset_bindings"][professional]
        current_build_identity = binding["build_identity"]
        professional_root = skills / professional
        integrity_path = professional_root / "references/runtime/integrity-manifest.json"
        integrity = json.loads(integrity_path.read_text(encoding="utf-8"))
        for row in integrity["assets"]:
            asset = professional_root / row["path"]
            payload = asset.read_bytes().replace(
                current_build_identity.encode("ascii"),
                build_identity.encode("ascii"),
            )
            asset.write_bytes(payload)
            row["sha256"] = hashlib.sha256(payload).hexdigest()
            row["size"] = len(payload)
        integrity["build_identity"] = build_identity
        semantics = {
            key: value
            for key, value in integrity.items()
            if key != "integrity_manifest_sha256"
        }
        integrity["integrity_manifest_sha256"] = hashlib.sha256(
            json.dumps(
                semantics,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        integrity_bytes = json.dumps(
            integrity,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        integrity_path.write_bytes(integrity_bytes)
        binding.update(
            {
                "build_identity": build_identity,
                "build_identity_algorithm": build_identity_algorithm,
                "inline_identity_contract": inline_identity_contract,
                "inline_identity_version": inline_identity_version,
                "integrity_manifest_full_bytes_sha256": hashlib.sha256(
                    integrity_bytes
                ).hexdigest(),
            }
        )
        manifest_path.write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )

    @classmethod
    @contextmanager
    def _temporary_recommended_build(cls, *, copy_dist: tuple[str, ...] = ()):
        from tests.scripts.test_build_safety import BUILD, BuildSafetyTests

        case = BuildSafetyTests()
        with tempfile.TemporaryDirectory(
            prefix="changeforge-hookless-installer-safety-"
        ) as raw:
            root = (Path(raw) / "repo").resolve()
            if root.is_relative_to(SOURCE_ROOT.resolve()):
                raise AssertionError(
                    "temporary Runtime fixture must be outside the source tree"
                )
            if copy_dist:
                # Mutation tests need independent inputs and only the complete
                # deliveries their consumer reads. Keep the class build intact.
                shutil.copytree(
                    cls.runtime_root,
                    root,
                    ignore=lambda directory, names: (
                        {"dist"} if Path(directory) == cls.runtime_root else set()
                    ),
                )
                for delivery in copy_dist:
                    relative = Path("dist") / delivery
                    shutil.copytree(cls.runtime_root / relative, root / relative)
            else:
                case._copy_source(root)
                ignored = shutil.ignore_patterns("__pycache__", "*.pyc")
                shutil.copytree(
                    SOURCE_ROOT / "scripts",
                    root / "scripts",
                    dirs_exist_ok=True,
                    ignore=ignored,
                )
                for name in ("installers", "tests", "evals"):
                    shutil.copytree(
                        SOURCE_ROOT / name,
                        root / name,
                        ignore=ignored,
                    )
                with case._layout(root):
                    result = BUILD.build_profile("recommended")
                if result != {
                    "profile": "recommended",
                    "top_level_count": cls.helper.RUNTIME_SKILL_COUNT,
                    "compiled_layer3_reference_count": len(cls.helper.SOURCE_SKILL_INVENTORY["foundation"]) + len(cls.helper.SOURCE_SKILL_INVENTORY["domain"]) - 9,
                    "zip_count": cls.helper.RUNTIME_SKILL_COUNT,
                }:
                    raise AssertionError(
                        f"unexpected canonical Runtime build result: {result}"
                    )
            with (
                mock.patch.multiple(
                    cls.helper,
                    ROOT=root,
                    CORE_CONTRACTS_SOURCE=(
                        root / "src/control-model/core-contracts.json"
                    ),
                    SOURCE_SKILL_ROOTS={
                        key: root / relative
                        for key, relative in cls._source_skill_relatives.items()
                    },
                ),
            ):
                yield root

    def _assert_cli_freshness_failure_before_mutation(
        self,
        cli,
        operation: str,
        root: Path,
        scenario: str,
    ) -> None:
        source = root / "dist/codex/project/.agents/skills/recommended"
        project = root / f"{scenario}-{operation}-target"
        project.mkdir()
        sentinel = project / "sentinel.txt"
        sentinel.write_text("unchanged\n", encoding="utf-8")
        targets = self.helper.InstallTargets(
            skills=project / ".agents/skills",
            profiles=project / ".codex/agents",
        )
        before = self._tree_snapshot(project)
        with (
            mock.patch.object(
                sys,
                "argv",
                [
                    f"{operation}.py",
                    "--agent",
                    "codex",
                    "--scope",
                    "project",
                    "--target",
                    str(project),
                ],
            ),
            mock.patch.object(cli, "resolve_source_profile_dir", return_value=source),
            mock.patch.object(cli, "resolve_targets", return_value=targets),
            mock.patch.object(cli, "read_manifest", return_value={}) as read_manifest,
            mock.patch.object(cli, "backup_existing") as backup,
            mock.patch.object(cli, "cleanup_legacy_residue", return_value=[]) as cleanup,
            mock.patch.object(cli, "replace_skills") as replace_skills,
            mock.patch.object(cli, "write_json") as write_json,
            redirect_stderr(io.StringIO()),
        ):
            self.assertEqual(1, cli.main())

        read_manifest.assert_not_called()
        backup.assert_not_called()
        cleanup.assert_not_called()
        replace_skills.assert_not_called()
        write_json.assert_not_called()
        self.assertEqual(before, self._tree_snapshot(project))

    def test_install_and_upgrade_reject_unfresh_build_before_target_mutation(self) -> None:
        with self._temporary_recommended_build(copy_dist=("codex/project",)) as root:
            manifest_path = (
                root
                / "dist/codex/project/.agents/skills/recommended"
                / self.helper.BUILD_MANIFEST_NAME
            )
            original_manifest = manifest_path.read_bytes()
            source_path = root / "src/registry/control-skills.yaml"
            original_source = source_path.read_bytes()
            for scenario in ("stale", "missing", "malformed"):
                manifest_path.write_bytes(original_manifest)
                source_path.write_bytes(original_source)
                if scenario == "stale":
                    source_path.write_bytes(original_source + b"\n# stale\n")
                else:
                    manifest = json.loads(original_manifest)
                    if scenario == "missing":
                        manifest.pop("authoritative_build_inputs")
                    else:
                        manifest["authoritative_build_inputs"] = "malformed"
                    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
                for operation, cli in (
                    ("install", self.install_cli),
                    ("upgrade", self.upgrade_cli),
                ):
                    with self.subTest(scenario=scenario, operation=operation):
                        self._assert_cli_freshness_failure_before_mutation(
                            cli,
                            operation,
                            root,
                            scenario,
                        )

    def test_install_and_upgrade_reject_runtime_bundle_mutations_before_target_mutation(self) -> None:
        with self._temporary_recommended_build(copy_dist=("codex/project",)) as root:
            source = root / "dist/codex/project/.agents/skills/recommended"
            professional = source / "engineering-change-analysis"
            selector = professional / "references/runtime/selector.json"
            asset = professional / "SKILL.md"
            build_manifest_path = source / self.helper.BUILD_MANIFEST_NAME
            originals = {
                selector: selector.read_bytes(),
                asset: asset.read_bytes(),
                build_manifest_path: build_manifest_path.read_bytes(),
            }
            for scenario in (
                "missing-marker",
                "malformed-marker",
                "legacy-v1-marker",
                "noncanonical-alias",
                "wrong-v2",
                "mutated-asset",
            ):
                for path, raw_bytes in originals.items():
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(raw_bytes)
                if scenario == "missing-marker":
                    payload = json.loads(selector.read_text(encoding="utf-8"))
                    payload.pop("professional_skill")
                    selector.write_text(json.dumps(payload), encoding="utf-8")
                elif scenario == "malformed-marker":
                    payload = json.loads(selector.read_text(encoding="utf-8"))
                    payload["build"] = "not-a-build"
                    selector.write_text(json.dumps(payload), encoding="utf-8")
                elif scenario == "legacy-v1-marker":
                    payload = json.loads(selector.read_text(encoding="utf-8"))
                    payload["build"] = "0" * 32
                    selector.write_text(json.dumps(payload), encoding="utf-8")
                elif scenario == "noncanonical-alias":
                    payload = json.loads(selector.read_text(encoding="utf-8"))
                    payload["build"] = "AAECAwQFBgcICQoLDA0ODB"
                    selector.write_text(json.dumps(payload), encoding="utf-8")
                elif scenario == "wrong-v2":
                    manifest = json.loads(build_manifest_path.read_text(encoding="utf-8"))
                    manifest["runtime_asset_bindings"]["engineering-change-analysis"][
                        "build_identity"
                    ] = "A" * 22
                    build_manifest_path.write_text(
                        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                        encoding="utf-8",
                    )
                else:
                    asset.write_bytes(originals[asset] + b"\nmutated\n")
                for operation, cli in (
                    ("install", self.install_cli),
                    ("upgrade", self.upgrade_cli),
                ):
                    with self.subTest(scenario=scenario, operation=operation):
                        self._assert_cli_freshness_failure_before_mutation(
                            cli,
                            operation,
                            root,
                            f"runtime-{scenario}",
                        )

    def test_coherent_v1_source_rejects_but_managed_v1_install_upgrades_to_current_identity(
        self,
    ) -> None:
        professional = "engineering-change-analysis"
        with self._temporary_recommended_build(copy_dist=("codex/project",)) as root:
            source = root / "dist/codex/project/.agents/skills/recommended"
            manifest_path = source / self.helper.BUILD_MANIFEST_NAME
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            full_digest = manifest["authoritative_build_inputs"]["sha256"]
            self._rewrite_professional_runtime_identity(
                source,
                manifest_path,
                professional,
                build_identity=full_digest[:32],
                build_identity_algorithm="sha256-prefix-128-lowerhex",
                inline_identity_contract="changeforge.runtime-inline-identity/v1",
                inline_identity_version=1,
            )
            for operation, cli in (
                ("install", self.install_cli),
                ("upgrade", self.upgrade_cli),
            ):
                with self.subTest(operation=operation):
                    self._assert_cli_freshness_failure_before_mutation(
                        cli,
                        operation,
                        root,
                        "runtime-coherent-v1",
                    )

        with tempfile.TemporaryDirectory() as raw:
            project = Path(raw) / "project"
            skills, _profiles = self._install_current_project(project)
            install_manifest_path = skills / self.helper.MANIFEST_NAME
            install_manifest = json.loads(
                install_manifest_path.read_text(encoding="utf-8")
            )
            full_digest = install_manifest["authoritative_build_inputs"]["sha256"]
            self._rewrite_professional_runtime_identity(
                skills,
                install_manifest_path,
                professional,
                build_identity=full_digest[:32],
                build_identity_algorithm="sha256-prefix-128-lowerhex",
                inline_identity_contract="changeforge.runtime-inline-identity/v1",
                inline_identity_version=1,
            )
            legacy_install_manifest = json.loads(
                install_manifest_path.read_text(encoding="utf-8")
            )
            with self.assertRaisesRegex(
                self.helper.InstallError,
                "invalid Professional-local Runtime bundle",
            ):
                self.helper.validate_runtime_asset_bundles(
                    skills,
                    legacy_install_manifest,
                )

            output = io.StringIO()
            with (
                mock.patch.object(
                    sys,
                    "argv",
                    [
                        "upgrade.py",
                        "--agent",
                        "codex",
                        "--scope",
                        "project",
                        "--target",
                        str(project),
                    ],
                ),
                redirect_stdout(output),
                redirect_stderr(output),
            ):
                self.assertEqual(0, self.upgrade_cli.main(), output.getvalue())
            upgraded = json.loads(install_manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(
                "changeforge.runtime-inline-identity/v4",
                upgraded["runtime_asset_bindings"][professional][
                    "inline_identity_contract"
                ],
            )
            with (
                mock.patch.object(
                    sys,
                    "argv",
                    [
                        "doctor.py",
                        "--agent",
                        "codex",
                        "--scope",
                        "project",
                        "--target",
                        str(project),
                    ],
                ),
                redirect_stdout(output),
                redirect_stderr(output),
            ):
                self.assertEqual(0, self.doctor_cli.main(), output.getvalue())

    def test_doctor_rejects_mixed_installed_runtime_marker_and_asset_bytes(self) -> None:
        for scenario in (
            "legacy-v1-marker",
            "noncanonical-alias",
            "wrong-v2-marker",
            "mutated-asset",
        ):
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as raw:
                project = Path(raw) / "project"
                skills, _profiles = self._install_current_project(project)
                professional = skills / "engineering-change-analysis"
                if scenario != "mutated-asset":
                    selector = professional / "references/runtime/selector.json"
                    payload = json.loads(selector.read_text(encoding="utf-8"))
                    if scenario == "legacy-v1-marker":
                        payload["build"] = "0" * 32
                    elif scenario == "noncanonical-alias":
                        payload["build"] = "AAECAwQFBgcICQoLDA0ODB"
                    else:
                        payload["build"] = "A" * 22
                    selector.write_text(
                        json.dumps(
                            payload,
                            ensure_ascii=False,
                            sort_keys=True,
                            separators=(",", ":"),
                        )
                        + "\n",
                        encoding="utf-8",
                    )
                else:
                    entrypoint = professional / "SKILL.md"
                    entrypoint.write_bytes(entrypoint.read_bytes() + b"\nmutated\n")
                output = io.StringIO()
                with (
                    mock.patch.object(
                        sys,
                        "argv",
                        [
                            "doctor.py",
                            "--agent",
                            "codex",
                            "--scope",
                            "project",
                            "--target",
                            str(project),
                        ],
                    ),
                    redirect_stdout(output),
                    redirect_stderr(output),
                ):
                    self.assertEqual(1, self.doctor_cli.main())
                self.assertIn("invalid Professional-local Runtime bundle", output.getvalue())

    def test_project_user_mixed_roots_and_subdirectory_cwd_never_cross_compose(self) -> None:
        expected_professional_count = len(self._authoritative_layer_names()["professional"])
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            project = root / "project"
            project_skills, _project_profiles = self._install_current_project(project)
            fake_home = root / "home"
            fake_home.mkdir()
            user_skills = fake_home / ".agents/skills"
            user_profiles = fake_home / ".codex/agents"
            with (
                mock.patch.object(Path, "home", return_value=fake_home),
                mock.patch.dict(
                    self.helper.DEFAULT_SKILL_TARGETS,
                    {("codex", "user"): user_skills},
                ),
                mock.patch.dict(
                    self.helper.DEFAULT_PROFILE_TARGETS,
                    {("codex", "user"): user_profiles},
                ),
                mock.patch.object(
                    sys,
                    "argv",
                    ["install.py", "--agent", "codex", "--scope", "user"],
                ),
                redirect_stdout(io.StringIO()),
                redirect_stderr(io.StringIO()),
            ):
                self.assertEqual(0, self.install_cli.main())

            project_manifest = json.loads(
                (project_skills / self.helper.MANIFEST_NAME).read_text(encoding="utf-8")
            )
            user_manifest = json.loads(
                (user_skills / self.helper.MANIFEST_NAME).read_text(encoding="utf-8")
            )
            self.assertEqual(
                expected_professional_count,
                self.helper.validate_runtime_asset_bundles(
                    project_skills, project_manifest
                ),
            )
            self.assertEqual(
                expected_professional_count,
                self.helper.validate_runtime_asset_bundles(user_skills, user_manifest),
            )

            nested = project / "nested/cwd"
            nested.mkdir(parents=True)
            previous_cwd = Path.cwd()
            try:
                os.chdir(nested)
                with (
                    mock.patch.object(
                        sys,
                        "argv",
                        [
                            "doctor.py",
                            "--agent",
                            "codex",
                            "--scope",
                            "project",
                            "--target",
                            str(project),
                        ],
                    ),
                    redirect_stdout(io.StringIO()),
                    redirect_stderr(io.StringIO()),
                ):
                    self.assertEqual(0, self.doctor_cli.main())
            finally:
                os.chdir(previous_cwd)

            user_selector = (
                user_skills
                / "engineering-change-analysis/references/runtime/selector.json"
            )
            payload = json.loads(user_selector.read_text(encoding="utf-8"))
            payload["build"] = "0" * 32
            user_selector.write_text(
                json.dumps(
                    payload,
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                )
                + "\n",
                encoding="utf-8",
            )
            self.assertEqual(
                expected_professional_count,
                self.helper.validate_runtime_asset_bundles(
                    project_skills, project_manifest
                ),
            )
            with self.assertRaisesRegex(
                self.helper.InstallError,
                "invalid Professional-local Runtime bundle",
            ):
                self.helper.validate_runtime_asset_bundles(user_skills, user_manifest)

    def test_openai_accepts_complete_build_and_rejects_modified_package_bytes(self) -> None:
        bundles = self.runtime_root / "dist/openai-api/zips/recommended"
        self.assertEqual(self.helper.RUNTIME_SKILL_COUNT, self.helper.validate_openai_bundles(bundles))
        runtime = self.runtime_root / "dist/universal/skills/recommended"
        build = self.helper.read_build_manifest(runtime)
        for skill, member, error in (
            ("engineering-control-plane", "references/main-control-agent.md", "missing or stale role prompt"),
            ("engineering-control-plane", "references/task-agent.md", "unsupported role prompt"),
            ("engineering-control-plane", "references/./task-agent.md", "role prompt"),
            ("engineering-control-plane", "references//task-agent.md", "role prompt"),
            ("engineering-change-analysis", "references/analysis-agent.md", "missing or stale role prompt"),
            ("engineering-change-analysis", "references/task-agent.md", "unsupported role prompt"),
            ("engineering-change-analysis", "SKILL.md", "invalid Professional-local Runtime bundle"),
        ):
            with self.subTest(skill=skill, member=member), tempfile.TemporaryDirectory() as raw:
                target = Path(raw) / f"{skill}.zip"
                with zipfile.ZipFile(bundles / target.name) as original, zipfile.ZipFile(target, "w") as changed:
                    for name in original.namelist():
                        content = original.read(name)
                        if name == f"{skill}/{member}":
                            content += b"modified"
                        changed.writestr(name, content)
                    if f"{skill}/{member}" not in original.namelist():
                        changed.writestr(f"{skill}/{member}", (runtime / "backend-change-builder" / member).read_bytes())
                with self.assertRaisesRegex(self.helper.InstallError, error):
                    self.helper._validate_openai_bundle(target, build)

    def test_openai_rejects_unfresh_build_manifest_without_bundle_mutation(self) -> None:
        with self._temporary_recommended_build(copy_dist=("universal", "openai-api")) as root:
            bundles = root / "dist/openai-api/zips/recommended"
            manifest_path = (
                root
                / "dist/universal/skills/recommended"
                / self.helper.BUILD_MANIFEST_NAME
            )
            original_manifest = manifest_path.read_bytes()
            source_path = root / "src/registry/control-skills.yaml"
            original_source = source_path.read_bytes()
            before = self._tree_snapshot(bundles)
            for scenario in ("stale", "missing", "malformed"):
                manifest_path.write_bytes(original_manifest)
                source_path.write_bytes(original_source)
                if scenario == "stale":
                    source_path.write_bytes(original_source + b"\n# stale\n")
                else:
                    manifest = json.loads(original_manifest)
                    if scenario == "missing":
                        manifest.pop("authoritative_build_inputs")
                    else:
                        manifest["authoritative_build_inputs"] = "malformed"
                    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
                with self.subTest(scenario=scenario), self.assertRaisesRegex(
                    self.helper.InstallError,
                    "authoritative build input",
                ):
                    self.helper.validate_openai_bundles(bundles)
                self.assertEqual(before, self._tree_snapshot(bundles))

    def test_legacy_migration_rejects_live_and_dangling_links_before_mutation(self) -> None:
        for live in (False, True):
            with self.subTest(live=live), tempfile.TemporaryDirectory() as raw:
                project = Path(raw).resolve() / "project"
                skills, profiles, _ = self._make_legacy_install(project, "recommended")
                outside = project / "outside.toml"
                if live:
                    outside.write_bytes(b"user file")
                path = profiles / "analysis-agent.toml"
                path.unlink()
                path.symlink_to(outside)
                before = self._tree_snapshot(project)
                for operation in ("install", "upgrade", "uninstall"):
                    self._run_lifecycle_cli(operation, "codex", project.parent, succeeds=False)
                    self.assertEqual(before, self._tree_snapshot(project))

    def test_skills_only_lifecycle_ignores_unowned_agent_root_symlinks(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            fixture = Path(raw).resolve()
            config = fixture / "project/.codex"
            config.mkdir(parents=True)
            outside = fixture / "outside-agents"
            outside.mkdir()
            personal = outside / "main-control-agent.toml"
            personal.write_bytes(b"runtime-backed evidence and Analysis Worker")
            (config / "agents").symlink_to(outside, target_is_directory=True)
            for operation in ("install", "doctor", "upgrade", "uninstall"):
                self._run_lifecycle_cli(operation, "codex", fixture)
                self.assertTrue((config / "agents").is_symlink())
                self.assertEqual([personal], list(outside.iterdir()))
                self.assertEqual(b"runtime-backed evidence and Analysis Worker", personal.read_bytes())

    def test_legacy_receipt_rejects_redirected_agent_roots_before_migration(self) -> None:
        for live in (False, True):
            with self.subTest(live=live), tempfile.TemporaryDirectory() as raw:
                fixture = Path(raw).resolve()
                project = fixture / "project"
                _, agents, _ = self._make_legacy_install(project, "recommended")
                outside = fixture / "outside-agents"
                agents.rename(outside if live else fixture / "previous")
                agents.symlink_to(outside, target_is_directory=True)
                before = self._tree_snapshot(fixture)
                for operation in ("upgrade", "uninstall"):
                    result = self._run_lifecycle_cli(operation, "codex", fixture, succeeds=False)
                    self.assertIn("symlink", result)
                    self.assertEqual(before, self._tree_snapshot(fixture))

    def test_unowned_role_symlinks_are_not_reported_as_residue(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            project = Path(raw) / "project"
            skills = project / ".agents" / "skills"
            agents = project / ".codex" / "agents"
            skills.mkdir(parents=True)
            agents.mkdir(parents=True)
            outside = Path(raw) / "outside.toml"
            profile = agents / "analysis-agent.toml"
            profile.symlink_to(outside)

            residue = self.helper.legacy_residue_paths(
                "codex",
                "project",
                project,
                skills,
            )

            self.assertNotIn("analysis-agent.toml", {path.name for path in residue})
            self.assertTrue(profile.is_symlink())
            self.assertFalse(outside.exists())

    def test_manifest_symlinks_are_rejected_without_external_write(self) -> None:
        for live in (False, True):
            with self.subTest(live=live), tempfile.TemporaryDirectory() as raw:
                root = Path(raw)
                skills = root / "skills"
                skills.mkdir()
                outside = root / "outside.json"
                original = '{"preserve": true}\n'
                if live:
                    outside.write_text(original, encoding="utf-8")
                manifest = skills / self.helper.MANIFEST_NAME
                manifest.symlink_to(outside)

                with self.assertRaises(self.helper.InstallError):
                    self.helper.read_manifest(skills)
                with self.assertRaises(self.helper.InstallError):
                    self.helper.write_json(manifest, {"unsafe": True})

                if live:
                    self.assertEqual(original, outside.read_text(encoding="utf-8"))
                else:
                    self.assertFalse(outside.exists())

    def test_build_manifest_requires_ai_consumption_layer3_format(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            source = Path(raw) / "recommended"
            source.mkdir()
            manifest_path = source / self.helper.BUILD_MANIFEST_NAME
            valid = {
                "architecture": "hookless-control-plane-v1",
                "compiled_layer3_format": self.helper.COMPILED_LAYER3_FORMAT,
            }
            manifest_path.write_text(json.dumps(valid), encoding="utf-8")
            self.assertEqual(valid, self.helper.read_build_manifest(source))

            for value in (None, "authoring-root-v1"):
                with self.subTest(value=value):
                    invalid = dict(valid)
                    if value is None:
                        invalid.pop("compiled_layer3_format")
                    else:
                        invalid["compiled_layer3_format"] = value
                    manifest_path.write_text(json.dumps(invalid), encoding="utf-8")
                    with self.assertRaisesRegex(
                        self.helper.InstallError,
                        "compiled_layer3_format must equal",
                    ):
                        self.helper.read_build_manifest(source)

    def test_backup_root_and_action_symlinks_are_rejected(self) -> None:
        for location in ("root", "action"):
            for live in (False, True):
                with (
                    self.subTest(location=location, live=live),
                    tempfile.TemporaryDirectory() as raw,
                ):
                    root = Path(raw)
                    skills = root / "skills"
                    managed = skills / "engineering-control-plane"
                    managed.mkdir(parents=True)
                    (managed / "SKILL.md").write_text("managed\n", encoding="utf-8")
                    outside = root / "outside"
                    if live:
                        outside.mkdir()
                    backup_root = skills / self.helper.BACKUP_DIR_NAME
                    if location == "root":
                        backup_root.symlink_to(outside, target_is_directory=True)
                    else:
                        backup_root.mkdir()
                        (backup_root / "install-fixed").symlink_to(
                            outside,
                            target_is_directory=True,
                        )
                    targets = self.helper.InstallTargets(skills=skills, profiles=None)

                    with (
                        mock.patch.object(self.helper, "utc_stamp", return_value="fixed"),
                        self.assertRaises(self.helper.InstallError),
                    ):
                        self.helper.backup_existing(
                            targets,
                            {"engineering-control-plane"},
                            set(),
                            "install",
                            False,
                        )

                    self.assertFalse((outside / "skills").exists())
                    if not live:
                        self.assertFalse(outside.exists())

    def test_legacy_leaf_symlinks_are_unlinked_without_following(self) -> None:
        for live in (False, True):
            with self.subTest(live=live), tempfile.TemporaryDirectory() as raw:
                project = Path(raw) / "project"
                skills = project / ".agents" / "skills"
                hooks = project / ".codex" / "hooks"
                skills.mkdir(parents=True)
                hooks.mkdir(parents=True)
                outside = Path(raw) / "outside.py"
                if live:
                    outside.write_text("preserve\n", encoding="utf-8")
                legacy = hooks / "changeforge_hook.py"
                legacy.symlink_to(outside)

                removed = self.helper.cleanup_legacy_residue(
                    "codex",
                    "project",
                    project,
                    skills,
                    False,
                )

                self.assertIn("changeforge_hook.py", {path.name for path in removed})
                self.assertFalse(legacy.is_symlink())
                if live:
                    self.assertEqual("preserve\n", outside.read_text(encoding="utf-8"))
                else:
                    self.assertFalse(outside.exists())

    def test_legacy_ancestor_symlinks_cannot_escape_project(self) -> None:
        for live in (False, True):
            with self.subTest(live=live), tempfile.TemporaryDirectory() as raw:
                project = Path(raw) / "project"
                skills = project / ".agents" / "skills"
                config = project / ".codex"
                skills.mkdir(parents=True)
                config.mkdir(parents=True)
                outside = Path(raw) / "outside-hooks"
                if live:
                    outside.mkdir()
                    (outside / "changeforge_hook.py").write_text(
                        "preserve\n",
                        encoding="utf-8",
                    )
                (config / "hooks").symlink_to(outside, target_is_directory=True)

                with self.assertRaises(self.helper.InstallError):
                    self.helper.cleanup_legacy_residue(
                        "codex",
                        "project",
                        project,
                        skills,
                        False,
                    )

                self.assertTrue((config / "hooks").is_symlink())
                if live:
                    self.assertEqual(
                        "preserve\n",
                        (outside / "changeforge_hook.py").read_text(encoding="utf-8"),
                    )
                else:
                    self.assertFalse(outside.exists())

    def test_unmarked_copilot_plain_md_profiles_are_preserved(self) -> None:
        for live in (False, True):
            with self.subTest(live=live), tempfile.TemporaryDirectory() as raw:
                project = Path(raw) / "project"
                skills = project / ".github" / "skills"
                agents = project / ".github" / "agents"
                skills.mkdir(parents=True)
                agents.mkdir(parents=True)
                outside = Path(raw) / "outside-profile.md"
                if live:
                    outside.write_text("preserve\n", encoding="utf-8")
                legacy = agents / "analysis-agent.md"
                legacy.symlink_to(outside)

                removed = self.helper.cleanup_legacy_residue(
                    "copilot",
                    "project",
                    project,
                    skills,
                    False,
                )

                self.assertNotIn("analysis-agent.md", {path.name for path in removed})
                self.assertTrue(legacy.is_symlink())
                if live:
                    self.assertEqual("preserve\n", outside.read_text(encoding="utf-8"))
                else:
                    self.assertFalse(outside.exists())

    def test_marked_copilot_agent_without_a_receipt_is_preserved(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            project = Path(raw) / "project"
            skills = project / ".github" / "skills"
            agents = project / ".github" / "agents"
            skills.mkdir(parents=True)
            agents.mkdir(parents=True)
            legacy = agents / "task-agent.md"
            legacy.write_text(
                "# ChangeForge legacy profile\nDeclared tool boundary: edit\n",
                encoding="utf-8",
            )

            removed = self.helper.cleanup_legacy_residue(
                "copilot",
                "project",
                project,
                skills,
                False,
            )

            self.assertNotIn("task-agent.md", {path.name for path in removed})
            self.assertTrue(legacy.exists())

    def test_unmarked_legacy_named_profile_is_preserved(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            project = Path(raw) / "project"
            skills = project / ".agents" / "skills"
            agents = project / ".codex" / "agents"
            skills.mkdir(parents=True)
            agents.mkdir(parents=True)
            user_profile = agents / "analysis-worker.toml"
            user_profile.write_text(
                'name = "analysis-worker"\n# User-owned unrelated profile\n',
                encoding="utf-8",
            )

            removed = self.helper.cleanup_legacy_residue(
                "codex",
                "project",
                project,
                skills,
                False,
            )

            self.assertNotIn("analysis-worker.toml", {path.name for path in removed})
            self.assertTrue(user_profile.is_file())

    def test_built_skill_source_rejects_nested_symlinks(self) -> None:
        with tempfile.TemporaryDirectory(
            dir=self.runtime_root / "dist",
            prefix="nested-symlink-source-",
        ) as raw, tempfile.TemporaryDirectory() as outside_raw:
            source = Path(raw)
            outside = Path(outside_raw) / "external-skill"
            outside.mkdir()
            (outside / "SKILL.md").write_text("# external\n", encoding="utf-8")
            (outside / "secret.txt").write_text("must not copy\n", encoding="utf-8")
            (source / "external-skill").symlink_to(outside, target_is_directory=True)

            with self.assertRaises(self.helper.InstallError):
                self.helper.validate_built_source(source)

    def test_symlinked_shared_hook_config_aborts_before_legacy_cleanup(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            project = Path(raw) / "project"
            skills = project / ".agents" / "skills"
            hooks = project / ".codex" / "hooks"
            skills.mkdir(parents=True)
            hooks.mkdir(parents=True)
            legacy = hooks / "changeforge_hook.py"
            legacy.write_text("preserve until preflight passes\n", encoding="utf-8")
            outside = Path(raw) / "outside-hooks.json"
            original = json.dumps(
                {
                    "hooks": {
                        "Before": [
                            {"hooks": [{"command": "python changeforge_hook.py"}]}
                        ]
                    }
                }
            )
            outside.write_text(original, encoding="utf-8")
            (project / ".codex" / "hooks.json").symlink_to(outside)

            with self.assertRaises(self.helper.InstallError):
                self.helper.cleanup_legacy_residue(
                    "codex",
                    "project",
                    project,
                    skills,
                    False,
                )

            self.assertTrue(legacy.is_file())
            self.assertEqual(original, outside.read_text(encoding="utf-8"))

    def test_openai_bundle_rejects_unsafe_paths_and_bad_crc(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            valid = root / "backend-change-builder.zip"
            shutil.copy2(self.runtime_root / "dist/openai-api/zips/recommended" / valid.name, valid)
            self.helper._validate_openai_bundle(valid)

            for index, unsafe in enumerate(
                ("skill/../outside.txt", "skill/..\\outside.txt"),
                start=1,
            ):
                with self.subTest(unsafe=unsafe):
                    path = root / f"unsafe-{index}" / "skill.zip"
                    path.parent.mkdir()
                    with zipfile.ZipFile(path, "w") as archive:
                        archive.writestr("skill/SKILL.md", "valid\n")
                        archive.writestr(unsafe, "escape\n")
                    with self.assertRaisesRegex(self.helper.InstallError, "unsafe path"):
                        self.helper._validate_openai_bundle(path)

            corrupt = root / "corrupt" / "skill.zip"
            corrupt.parent.mkdir()
            payload = b"UNIQUE_CRC_PAYLOAD_12345"
            with zipfile.ZipFile(corrupt, "w", compression=zipfile.ZIP_STORED) as archive:
                archive.writestr("skill/SKILL.md", payload)
            data = bytearray(corrupt.read_bytes())
            offset = data.find(payload)
            self.assertGreaterEqual(offset, 0)
            data[offset] ^= 0x01
            corrupt.write_bytes(data)
            with self.assertRaisesRegex(self.helper.InstallError, "CRC"):
                self.helper._validate_openai_bundle(corrupt)

    def test_doctor_detects_control_reference_drift_and_user_target_stays_isolated(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            project = root / "proj"
            project.mkdir()
            skills, _ = self._install_current_project(project)
            router = skills / "engineering-control-plane/references/professional-skill-router.md"
            self.assertTrue(router.is_file())
            saved = router.read_bytes()
            router.unlink()
            try:
                out = io.StringIO()
                with (
                    mock.patch.object(
                        sys,
                        "argv",
                        ["doctor.py", "--agent", "codex", "--scope", "project", "--target", str(project)],
                    ),
                    redirect_stdout(out),
                    redirect_stderr(io.StringIO()),
                ):
                    rc = self.doctor_cli.main()
                self.assertEqual(1, rc)
                self.assertIn("professional-skill-router.md", out.getvalue())
            finally:
                router.write_bytes(saved)

            # Explicit --scope user --target isolates profiles & legacy config away from real $HOME.
            custom_user = root / "custom-user-skills"
            for agent in ("codex", "claude", "copilot", "antigravity", "cline"):
                targets = self.helper.resolve_targets(agent, "user", custom_user)
                self.assertEqual(custom_user.resolve(), targets.skills)
                self.assertIsNone(targets.profiles)
                self.assertIsNone(self.helper._legacy_config_root(agent, "user", custom_user))


if __name__ == "__main__":
    unittest.main()
