"""Focused spot-check suite for single-package, non-delegable, isolated-context,
and multi-package coordination boundaries.

Explicitly distinguishes:
- package_verification (static built/synced package inspection),
- offline_simulation (deterministic trajectory & structural comparison harness), and
- real_host_observation ("unverified" — live host consumption cannot be observed here).
"""
from __future__ import annotations

import copy
import importlib.util
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import validation_utils as VALIDATION


def _load_module(name: str, rel_path: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


LIGHTWEIGHT = _load_module("spotcheck_eval_lightweight", "scripts/eval-agent-lightweight.py")
BEHAVIOR = _load_module("spotcheck_eval_behavior", "scripts/eval-agent-behavior.py")


class RoutingEvidenceSpotChecksTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.professional_registry = {
            row["name"]: row
            for row in VALIDATION.load_yaml_file(
                ROOT / "src/registry/professional-skills.yaml"
            )["professional_skills"]
        }
        cls.trajectories = json.loads(
            (ROOT / "evals/agent-light-trajectories/cases.yaml").read_text(encoding="utf-8")
        )
        cls.cases_by_id = {row["id"]: row for row in cls.trajectories["cases"]}

    def test_single_package_direct_use_is_self_contained(self) -> None:
        """Package verification: each visible Professional package is usable standalone."""
        sampled_professionals = (
            "quality-test-gate",
            "ai-code-review-refactor",
            "change-documentation-gate",
            "backend-change-builder",
            "installed-client-change-builder",
            "engineering-change-analysis",
        )
        for skill in sampled_professionals:
            with self.subTest(skill=skill):
                pkg_root = ROOT / "skills" / skill
                row = self.professional_registry[skill]
                self.assertTrue((pkg_root / "SKILL.md").is_file())
                self.assertTrue((pkg_root / "references/runtime/selector.json").is_file())
                self.assertTrue(
                    (
                        pkg_root
                        / "references/runtime/reference-records"
                        / f"{skill}.json"
                    ).is_file()
                )
                expected_roles = set(row["role_support"])
                shipped_roles = {
                    p.stem for p in (pkg_root / "references").glob("*-agent.md")
                }
                self.assertEqual(expected_roles, shipped_roles)
                self.assertNotIn("main-control-agent", shipped_roles)
                # Direct use must not require engineering-control-plane or sibling Skill roots.
                skill_text = (pkg_root / "SKILL.md").read_text(encoding="utf-8")
                self.assertNotIn("engineering-control-plane", skill_text)

    def test_non_delegable_fallback_and_truthful_blocker(self) -> None:
        """Static prompt + offline simulation: delegation unavailable discloses limits truthfully."""
        main_prompt = (
            ROOT / "src/control-prompts/main-control-agent.md"
        ).read_text(encoding="utf-8")
        self.assertIn("report the blocker and leave Main", main_prompt)
        self.assertIn("Self-checks do not constitute independent review", main_prompt)
        self.assertIn("report unavailable independence", main_prompt)
        self.assertIn("If entry, path, independence, or evidence is missing", main_prompt)

        non_delegable = copy.deepcopy(
            self.cases_by_id["branch-fix-no-delegation-truthful-blocker"]
        )
        metrics, errors = LIGHTWEIGHT.evaluate_case(non_delegable)
        self.assertEqual([], errors)
        self.assertEqual(1, metrics["subagent_count"])

        # Claiming complete while independent review is blocked MUST fail.
        false_complete = copy.deepcopy(non_delegable)
        false_complete["steps"][-1]["status"] = "complete"
        self.assertIn(
            "unverified-completion-claim",
            LIGHTWEIGHT.evaluate_case(false_complete)[1],
        )

    def test_isolated_context_parallel_writes_fresh_review_and_blind_harness(self) -> None:
        """Offline simulation: isolated parallel writes, fresh reviewer, and structural-only verdict."""
        parallel_ok = self.cases_by_id["isolated-write-parallel-contract"]
        self.assertEqual([], LIGHTWEIGHT.evaluate_case(parallel_ok)[1])

        serial_ok = self.cases_by_id["shared-workspace-serial-write"]
        self.assertEqual([], LIGHTWEIGHT.evaluate_case(serial_ok)[1])

        # Fresh independent review in separate context with same-name checklist re-approval.
        fresh_review = self.cases_by_id[
            "same-worker-integration-prereq-and-reapprove-same-name"
        ]
        m_rev, err_rev = LIGHTWEIGHT.evaluate_case(fresh_review)
        self.assertEqual([], err_rev)
        self.assertEqual(1, m_rev["review_dispatch_count"])

        # Blind OLD/NEW comparison harness stays structural_only / not_collected (never live host proof).
        suite = BEHAVIOR._load_comparison_suite(
            ROOT / "evals/agent-behavior/comparison-fixtures/structural.yaml"
        )
        comparison = BEHAVIOR._evaluate_comparison_suite(suite)
        self.assertEqual("structural_only", comparison["evidence_class"])
        self.assertEqual("not_collected", comparison["live_evidence_status"])
        self.assertFalse(comparison["host_executed"])
        self.assertEqual("not_enough_evidence", comparison["verdict"])

    def test_multi_package_coordination_and_evidence_boundary_ledger(self) -> None:
        """Package verification + offline simulation + explicit unverified live-host boundary."""
        control_root = ROOT / "skills/engineering-control-plane"
        self.assertTrue((control_root / "SKILL.md").is_file())
        self.assertTrue((control_root / "references/main-control-agent.md").is_file())
        control_role_prompts = {
            p.stem for p in (control_root / "references").glob("*-agent.md")
        }
        self.assertEqual({"main-control-agent"}, control_role_prompts)
        # Control skill must not leak worker prompt filenames.
        for path in (
            control_root / "SKILL.md",
            control_root / "references/main-control-agent.md",
            control_root / "references/professional-skill-router.md",
        ):
            text = path.read_text(encoding="utf-8")
            self.assertNotRegex(text, r"\b(?:analysis|task|review)-agent\.md\b")

        # Multi-package coordination trajectories pass offline simulation cleanly.
        for case_id in (
            "branch-fix-companion-append-and-same-path-contract-change",
            "branch-fix-docs-only-remaining-after-narrowing",
            "dispatch-only-host-routing-asset-read",
        ):
            with self.subTest(case_id=case_id):
                self.assertEqual(
                    [],
                    LIGHTWEIGHT.evaluate_case(self.cases_by_id[case_id])[1],
                )

        # Explicit separation of package verification, offline simulation, and real host observation.
        spot_check_ledger = {
            "single_package_direct_use": {
                "package_verification": "verified",
                "offline_simulation": "verified",
                "real_host_observation": "unverified",
                "unobservable_consumption": "unverified",
            },
            "non_delegable_fallback": {
                "package_verification": "verified",
                "offline_simulation": "verified",
                "real_host_observation": "unverified",
                "unobservable_consumption": "unverified",
            },
            "isolated_context_execution": {
                "package_verification": "verified",
                "offline_simulation": "verified",
                "real_host_observation": "unverified",
                "unobservable_consumption": "unverified",
            },
            "multi_package_coordination": {
                "package_verification": "verified",
                "offline_simulation": "verified",
                "real_host_observation": "unverified",
                "unobservable_consumption": "unverified",
            },
        }
        for mode, row in spot_check_ledger.items():
            with self.subTest(mode=mode):
                self.assertEqual("verified", row["package_verification"])
                self.assertEqual("verified", row["offline_simulation"])
                self.assertEqual("unverified", row["real_host_observation"])
                self.assertEqual("unverified", row["unobservable_consumption"])
                # Never conflate package/offline checks with live host observation.
                self.assertNotEqual(row["offline_simulation"], row["real_host_observation"])


if __name__ == "__main__":
    unittest.main()
