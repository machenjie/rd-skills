"""Project guidance delivery and route contracts. No live inference in CI."""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from deterministic_route_oracle import route
from fixture_capsule_contract import FixtureCapsuleError, validate_and_render_fixture_capsule
from validation_utils import role_prompt_asset_errors


OWNER = "maintain-project-guidance"


class ProjectGuidanceTests(unittest.TestCase):
    def route_result(self, task):
        return route(task, main_execution={
            "producer": "main-control-agent", "task_id": "project-guidance-test",
        })["route_result"]

    def test_natural_and_explicit_requests_keep_their_role(self):
        for task, role in (
            ("$maintain-project-guidance", "task-agent"),
            ("Migrate the project agent instructions.", "task-agent"),
            ("请帮我维护这个项目的 Agent 指令。", "task-agent"),
            ("Use maintain-project-guidance to audit AGENTS.md.", "review-agent"),
            ("用 maintain-project-guidance 审查项目指导。", "review-agent"),
            ("Check AGENTS.md for expired exceptions.", "review-agent"),
        ):
            with self.subTest(task=task):
                actual = self.route_result(task)
                self.assertEqual((OWNER, role), (actual["primary_skill"], actual["start_profile"]))
                self.assertEqual([], actual["layer3_skills"])

    def test_other_deliverables_keep_their_existing_owner(self):
        for task, owner in (
            ("Implement an accepted backend service calculation change. Do not update project agent instructions.",
             "backend-change-builder"),
            ("Update documentation about project Skills without changing runtime behavior.",
             "change-documentation-gate"),
            ("Implement an accepted repository-owned generator source change for rd-skills.",
             "repository-tooling-change-builder"),
            ("Implement an accepted repository build configuration change for CI compilation only.",
             "repository-tooling-change-builder"),
        ):
            with self.subTest(task=task):
                self.assertEqual(owner, self.route_result(task)["primary_skill"])
        for task in (
            "Do not migrate AGENTS.md.",
            "Check AGENTS.md first, then implement an accepted backend service fix.",
            "Review AGENTS.md before fixing the backend service bug.",
            "Update project Skills installation tests in rd-skills.",
            "Update project instructions for end users in README.md.",
            "检查项目指令后修复后端服务。",
            "更新项目指令说明文档。",
        ):
            with self.subTest(task=task):
                self.assertNotEqual(OWNER, self.route_result(task)["primary_skill"])

    def test_standalone_package_and_authorized_handoff(self):
        with tempfile.TemporaryDirectory() as temp:
            package = Path(temp).resolve() / OWNER
            shutil.copytree(ROOT / "skills" / OWNER, package)
            assets = {p.relative_to(package).as_posix(): p.read_bytes()
                      for p in package.rglob("*") if p.is_file()}
            self.assertEqual([], role_prompt_asset_errors(OWNER, assets))
            self.assertNotIn("references/main-control-agent.md", assets)
            root = assets["SKILL.md"].decode()
            for boundary in ("Separate maintainer capabilities", "independent acceptance",
                             "Separate rule approval", "Pause only affected actions",
                             "isolate unresolved candidates", "explicit empty lists",
                             "Report missing material"):
                self.assertIn(boundary, root)
            selector = json.loads(assets["references/runtime/selector.json"])
            self.assertEqual(OWNER, selector["professional_skill"])
            companion = "repository-impact-inspection"
            self.assertIn(f"references/layer3/{companion}.md", assets)
            for role in ("task-agent", "review-agent"):
                self.assertIn(f"references/{role}.md", assets)
                step = dict(primary_skill=OWNER, profile=role, layer3_skills=[companion],
                            goal="Check project agent instructions for drift.")
                unresolved = validate_and_render_fixture_capsule(step, professional_root=package)
                for owner in (OWNER, companion):
                    index = f"references/runtime/reference-records/{owner}.json"
                    self.assertIn(str(package / index), unresolved)
                    records = json.loads(assets[index])["reference_records"]
                    self.assertTrue(records)
                    for record in records:
                        self.assertIn(role, record["required_by"])
                        self.assertIn(record["path"], assets)
                step.update(professional_references=[], layer3_references=[])
                empty = validate_and_render_fixture_capsule(step, professional_root=package)
                self.assertIn("References exact: []; skip Reference selection.", empty)
                self.assertNotIn("reference-records/", empty)
                step.update(layer3_skills=[], professional_references=["references/workflow-decisions.md"])
                exact = validate_and_render_fixture_capsule(step, professional_root=package)
                self.assertIn("Layer 3 exact: []", exact)
                self.assertIn(str(package / "references/workflow-decisions.md"), exact)
                self.assertNotIn("reference-records/", exact)
                with self.assertRaises(FixtureCapsuleError):
                    validate_and_render_fixture_capsule(dict(step, professional_references=["missing.md"]))
            del assets["references/task-agent.md"]
            self.assertTrue(role_prompt_asset_errors(OWNER, assets))
