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
from validation_utils import ValidationProblem, role_prompt_asset_errors, runtime_reference_record_target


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
            ("请检查 AGENTS.md 中是否有过时规则。", "review-agent"),
            ("$maintain-project-guidance 只读检查 AGENTS.md，禁止修改。", "review-agent"),
            ("Review only. Check AGENTS.md for expired exceptions.", "review-agent"),
            ("Update AGENTS.md. Review only, do not edit.", "review-agent"),
            ("Update AGENTS.md without changing any files.", "review-agent"),
            ("Update AGENTS.md. Do not write to any files.", "review-agent"),
            ("Update AGENTS.md. Do not modify it.", "review-agent"),
            ("$maintain-project-guidance audit the current exceptions.", "review-agent"),
            ("更新项目指令，但只读检查，禁止修改。", "review-agent"),
            ("Create module-level agent instructions for packages/A.", "task-agent"),
            ("Write package-level agent instructions for packages/B.", "task-agent"),
            ("Update AGENTS.md. Do not edit README.md.", "task-agent"),
            ("Update AGENTS.md. Do not edit README.md or AGENTS.md.", "review-agent"),
            ("Update AGENTS.md. Do not edit README.md or CLAUDE.md.", "task-agent"),
            ("Update AGENTS.md. Do not edit any files except README.md or AGENTS.md.", "task-agent"),
            ("Update AGENTS.md. Do not edit project Skills.", "task-agent"),
            ("Update project Skills without modifying AGENTS.md.", "task-agent"),
            ("更新项目指令，禁止修改项目本地技能。", "task-agent"),
            ("更新项目本地技能，禁止修改项目指令。", "task-agent"),
            ("Update AGENTS.md. Do not edit any project files.", "review-agent"),
            ("更新项目指令，禁止修改任何文件。", "review-agent"),
            ("更新项目指令，禁止改动任何文件。", "review-agent"),
            ("更新项目指令，不能修改任何文件。", "review-agent"),
            ("更新项目指令，不能修改项目中的任何文件。", "review-agent"),
            ("Update AGENTS.md and project Skills. Do not change AGENTS.md.", "task-agent"),
            ("Read-only review AGENTS.md, then update project Skills.", "task-agent"),
            ("Read-only review AGENTS.md, then update AGENTS.md.", "task-agent"),
            ("只读审查项目指令，再修改项目指令。", "task-agent"),
            ("Update AGENTS.md. Do not change anything else.", "task-agent"),
            ("Update AGENTS.md. Do not edit any files except AGENTS.md.", "task-agent"),
            ("Update project Skills. Do not edit any files except AGENTS.md.", "review-agent"),
            ("Update AGENTS.md. Do not edit any files in .github/skills.", "task-agent"),
            ("Update project Skills. Do not edit any files in .github/skills.", "review-agent"),
            ("Update AGENTS.md and project Skills. Do not edit either.", "review-agent"),
            ("Update AGENTS.md. Do not edit .github/skills.", "task-agent"),
            ("Update AGENTS.md. Do not edit CLAUDE.md.", "task-agent"),
            ("Update AGENTS.md. Do not edit project instructions.", "review-agent"),
            ("Review effective rules in CLAUDE.md.", "review-agent"),
            ("Review the effective rules in ./AGENTS.md.", "review-agent"),
            ("Review the effective rules in packages/payments/AGENTS.md.", "review-agent"),
            ("Update AGENTS.md. Do not edit any files under docs/.", "task-agent"),
            ("Update docs/AGENTS.md. Do not edit any files under docs/.", "review-agent"),
            ("Update docs/AGENTS.md. Do not edit AGENTS.md.", "task-agent"),
            ("Update packages/支付和结算/AGENTS.md. Do not edit packages/支付和结算/AGENTS.md.", "review-agent"),
            ("Update AGENTS.md. Do not edit any files under 支付与结算/.", "task-agent"),
            ("更新项目指令，不能修改 README.md 或项目指令。", "review-agent"),
            ("Update AGENTS.md. Do not edit any files under the affected module.", "review-agent"),
            ("Update .github/skills/foo/SKILL.md. Do not edit .github/skills/bar/SKILL.md.", "task-agent"),
            ("Update .github/skills/foo/SKILL.md. Do not edit .github/skills/foo/SKILL.md.", "review-agent"),
            ("Update .github/skills/foo/SKILL.md. Do not edit project Skills.", "review-agent"),
            ("Update .github/skills/foo/SKILL.md. Do not edit any files except .github/skills/bar/.",
             "review-agent"),
            ("Check .github/copilot-instructions.md for stale rules.", "review-agent"),
            ("审查 .github/skills 中生效的规则。", "review-agent"),
            ("/maintain-project-guidance 进行项目指导维护。", "task-agent"),
            ("Update AGENTS.md to describe read-only access.", "task-agent"),
            ("Read-only: update AGENTS.md.", "review-agent"),
        ):
            with self.subTest(task=task):
                actual = self.route_result(task)
                self.assertEqual((OWNER, role), (actual["primary_skill"], actual["start_profile"]))
                self.assertEqual([], actual["layer3_skills"])

    def test_other_deliverables_keep_their_existing_owner(self):
        for task, owner in (
            ("Implement an accepted backend service calculation change. Do not update project agent instructions.",
             "backend-change-builder"),
            ("Update AGENTS.md examples in README.md only. Do not change agent guidance.",
             "change-documentation-gate"),
            ("Update .github/skills/foo/SKILL.md examples in README.md only.", "change-documentation-gate"),
            ("Update project Skills CI tests in rd-skills.", "quality-test-gate"),
            ("Follow AGENTS.md and implement an accepted backend service fix.",
             "backend-change-builder"),
            ("Update documentation about project Skills without changing runtime behavior.",
             "change-documentation-gate"),
            ("Implement an accepted repository-owned installer change for project Skills.",
             "repository-tooling-change-builder"),
            ("Implement an accepted repository-owned generator source change for rd-skills.",
             "repository-tooling-change-builder"),
            ("Implement an accepted repository build configuration change for CI compilation only.",
             "repository-tooling-change-builder"),
        ):
            with self.subTest(task=task):
                self.assertEqual(owner, self.route_result(task)["primary_skill"])
        for task in (
            "Do not migrate AGENTS.md.",
            "Do not update AGENTS.md.",
            "Check AGENTS.md first, then implement an accepted backend service fix.",
            "Review AGENTS.md before fixing the backend service bug.",
            "Update project Skills installation tests in rd-skills.",
            "Update the .github/skills installer.",
            "Review the CLAUDE.md examples in README.md.",
            "/maintain-project-guidance review the README examples.",
            "Update project instructions for end users in README.md.",
            "检查项目指令后修复后端服务。",
            "更新项目指令说明文档。",
        ):
            with self.subTest(task=task):
                self.assertNotEqual(OWNER, self.route_result(task)["primary_skill"])

    def test_quality_review_paths_are_delivered_even_without_contract_changes(self):
        # Inspect the actual records a standalone or assigned reader can see.
        # This protects coverage of cues, not a model's interpretation of them.
        with tempfile.TemporaryDirectory() as temp:
            package = Path(temp).resolve() / OWNER
            shutil.copytree(ROOT / "skills" / OWNER, package)
            index = package / f"references/runtime/reference-records/{OWNER}.json"
            records = {r["path"]: r for r in json.loads(index.read_text())["reference_records"]}
            for kind, cues, exclusion_scope in (
                ("instruction", ("ambiguity", "duplication"), "No project instructions are in scope"),
                ("workflow", ("rationale", "when to switch"), "No workflow is in scope"),
            ):
                path = f"references/{kind}-decisions.md"
                record = records[path]
                for cue in ("Create", "migrate", "substantively revise", "review", "quality",
                            "unchanged contract", *cues):
                    self.assertIn(cue, record["load_when"], path)
                for exclusion in (exclusion_scope, "typo", "current evidence"):
                    self.assertIn(exclusion, record["do_not_load_when"], path)
            self.assertNotIn("inspection", records["references/change-and-recovery.md"]["load_when"])

            def read(path):
                return runtime_reference_record_target(
                    package, records[path], expected_professional_skill=OWNER, context=path,
                ).read_text(encoding="utf-8")

            required = "references/instruction-decisions.md"
            step = dict(primary_skill=OWNER, profile="review-agent", layer3_skills=[],
                        professional_references=[required], layer3_references=[],
                        goal="Check for ambiguous or repeated instructions. No contract changed.")
            assignment = validate_and_render_fixture_capsule(step, professional_root=package)
            self.assertIn(str(package / required), assignment)
            self.assertIn("**Clarity.**", read(required))
            (package / required).unlink()
            # Source registration and the rendered path survive the deletion.
            self.assertEqual(assignment, validate_and_render_fixture_capsule(step, professional_root=package))
            with self.assertRaisesRegex(ValidationProblem, "missing regular file"):
                read(required)
            self.assertIn("**Rationale.**", read("references/workflow-decisions.md"))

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
