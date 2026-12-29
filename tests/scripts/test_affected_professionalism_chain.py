from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.scripts.affected_test_support import (
    REPOSITORY_FIXTURE_IGNORE,
    affected_professionalism_context as _context,
    affected_professionalism_tooling,
)


ROOT = Path(__file__).resolve().parents[2]
EVALUATOR, _, CORE = affected_professionalism_tooling()


class AffectedProfessionalismChainTests(unittest.TestCase):
    def test_real_eight_producer_chain_accepts_isolated_partial_evidence_once(self) -> None:
        direct_package_id = "engineering-change-analysis"
        selected_ids = [
            "audit-skill-content",
            "eval-skill-professionalism",
            "eval-professional-benchmarks",
            "eval-routing",
            "validate-professional-routing",
            "eval-professional-samples",
            "eval-pressure-behavior",
            "validate-professionalism-regression",
        ]
        context = json.loads(_context(ids=[direct_package_id]))
        context["head_sha"] = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
        with tempfile.TemporaryDirectory() as raw:
            repository = Path(raw) / "repository"
            shutil.copytree(
                ROOT,
                repository,
                ignore=REPOSITORY_FIXTURE_IGNORE,
            )
            panel = EVALUATOR._load_evaluator(
                EVALUATOR.EXPERT_PANEL_REVIEW,
                "affected-professional-real-chain-expected-bindings",
            )
            expected_bindings = (
                panel.professional_carry.professional_review_bindings(
                    panel._professional_package_targets(root=repository)
                )
            )
            expected_direct_fresh = sorted(
                {
                    direct_package_id,
                    *(
                        skill_id
                        for skill_id, binding in expected_bindings.items()
                        if direct_package_id
                        in binding["dependency_material_bindings"]
                    ),
                }
            )
            contract = json.loads(
                (repository / "src/control-model/core-contracts.json").read_text()
            )
            # Authoring evaluates the full affected closure. The separate
            # Formal review-cost ceiling must not truncate that closure or
            # turn stale evidence into carry authorization.
            baseline_path = "evals/expert-panel/professional-completeness.json"
            baseline_bytes = (repository / baseline_path).read_bytes()
            baseline = json.loads(baseline_bytes.decode("utf-8"))
            expected_stale = (
                baseline["schema_version"]
                != panel.panel_attestation.ATTESTATION_SCHEMA_VERSION
                or baseline["review_contract_fingerprint"]
                != panel._professional_evidence_review_contract_fingerprint()
            )
            if not expected_stale:
                import hashlib

                try:
                    panel.prepare_professional_completeness_packet_v3(
                        review_id="affected-professionalism-expected-stale",
                        created_on=str(
                            context.get("reviewed_at") or "2026-08-10"
                        ),
                        baseline_attestation_path=ROOT / baseline_path,
                        baseline_attestation_sha256=hashlib.sha256(
                            baseline_bytes
                        ).hexdigest(),
                        root=ROOT,
                        validation_root=ROOT,
                    )
                except (OSError, ValueError) as exc:
                    if panel.attestation_currentness_drift(exc):
                        expected_stale = True
                    else:
                        raise
            if not expected_stale:
                # Global contract currentness does not make every package's
                # prior source and adjacency evidence eligible for carry.
                decoded = panel.panel_attestation.parse_attestation_storage_selector_bytes(
                    baseline_bytes
                )
                eligible = set()
                for finding in decoded["findings"]:
                    skill_id = finding["skill_id"]
                    binding = expected_bindings[skill_id]
                    dependencies = finding["result"]["review_dependencies"]
                    required = binding["adjacency"]["required_candidate_ids"]
                    added = set(dependencies["reviewer_added_candidate_ids_union"])
                    # Promotion to required invalidates the baseline's
                    # relationship partition for the entire plan.
                    if added.intersection(required):
                        expected_stale = True
                        break
                    dependency_ids = set(required) | added
                    if (
                        all(finding[key] == binding[key] for key in (
                            "package_material_binding", "review_unit_binding",
                            "required_expertise_tags",
                        ))
                        and dependencies["required_candidate_ids"] == required
                        and set(dependencies["dependency_candidate_ids"]) == dependency_ids
                        and finding["dependency_ids"] == sorted(dependency_ids)
                        and all(
                            decoded["dependency_material_catalog"].get(candidate)
                            == expected_bindings[candidate]["package_material_binding"]
                            for candidate in dependency_ids
                        )
                        and finding["result"]["final_disposition"]
                        == "accepted-current-professional-completeness"
                        and dependencies["evidence_complete"] is True
                    ):
                        eligible.add(skill_id)
            if expected_stale:
                expected_fresh = expected_direct_fresh
                expected_carried = []
                expected_unevaluated = sorted(
                    set(expected_bindings) - set(expected_fresh)
                )
            else:
                if decoded["review_cost_input"]["plan_lineage_depth"] >= (
                    panel.PROFESSIONAL_COMPLETENESS_MAX_PLAN_LINEAGE_DEPTH
                ):
                    eligible.clear()
                self.assertTrue(eligible, "integration fixture needs current carry evidence")
                direct_package_id = min(eligible)
                context["professionalism"]["direct_package_ids"] = [direct_package_id]
                expected_direct_fresh = {
                    direct_package_id,
                    *(
                        skill_id
                        for skill_id, binding in expected_bindings.items()
                        if direct_package_id in binding["dependency_material_bindings"]
                    ),
                }
                initially_fresh = set(expected_bindings) - eligible
                expected_fresh = sorted(
                    expected_direct_fresh | initially_fresh
                )
                expected_carried = sorted(eligible - expected_direct_fresh)
                self.assertTrue(expected_carried, "fixture needs unaffected carry evidence")
                expected_unevaluated = []
            audit_fixture = repository / "scripts/fixture-pass-content-audit.py"
            audit_fixture.write_text(
                "from pathlib import Path\n"
                "path = Path('reports/skill-content-audit.json')\n"
                "path.write_text(path.read_text(encoding='utf-8'), encoding='utf-8')\n",
                encoding="utf-8",
            )
            audit_producer = next(
                row
                for row in contract["principle_acceptance_contract"]["producers"]
                if row["id"] == "audit-skill-content"
            )
            audit_producer["argv"] = [
                "python3",
                "scripts/fixture-pass-content-audit.py",
            ]
            markdown_before = {
                path.relative_to(repository).as_posix(): path.read_bytes()
                for path in (repository / "reports").glob("*.md")
            }
            result = CORE.evaluate_affected(
                repository,
                contract,
                selected_ids,
                affected_context=context,
                source_repository=ROOT,
            )
            regression = json.loads(
                (
                    repository / "reports/professionalism-regression-report.json"
                ).read_text()
            )
            affected_reports = {
                name: json.loads((repository / "reports" / name).read_text())
                for name in (
                    "skill-professionalism-eval.json",
                    "skill-professionalism-depth.json",
                    "professional-coverage-matrix.json",
                )
            }
            markdown_after = {
                path.relative_to(repository).as_posix(): path.read_bytes()
                for path in (repository / "reports").glob("*.md")
            }
        self.assertEqual("pass", result["status"], result)
        self.assertEqual(8, result["command_execution_count"])
        professionalism = next(
            row
            for row in result["producers"]
            if row["id"] == "eval-skill-professionalism"
        )
        self.assertEqual("pass", professionalism["status"])
        self.assertEqual(0, professionalism["exit_code"])
        self.assertEqual(
            sorted(f"reports/{name}" for name in affected_reports),
            sorted(report["path"] for report in professionalism["reports"]),
        )
        self.assertTrue(
            all(report["fresh"] for report in professionalism["reports"])
        )
        self.assertEqual(
            1,
            sum(
                row["id"] == "validate-professionalism-regression"
                for row in result["producers"]
            ),
        )
        self.assertFalse(
            any(
                row["producer"] == "validate-professionalism-regression"
                for row in result["outcomes"]
            )
        )
        execution_scopes = {
            json.dumps(payload["execution_scope"], sort_keys=True)
            for payload in affected_reports.values()
        }
        self.assertEqual(1, len(execution_scopes))
        execution_scope = next(iter(affected_reports.values()))[
            "execution_scope"
        ]
        self.assertEqual("affected", execution_scope["mode"])
        self.assertEqual(
            [direct_package_id],
            execution_scope["direct_package_ids"],
        )
        self.assertEqual(expected_fresh, execution_scope["fresh_package_ids"])
        if not expected_stale:
            self.assertIn(
                direct_package_id,
                set(execution_scope["fresh_package_ids"]) - initially_fresh,
            )
        self.assertEqual(
            expected_carried,
            execution_scope["carried_package_ids"],
        )
        self.assertEqual(
            expected_unevaluated, execution_scope["unevaluated_package_ids"]
        )
        self.assertEqual(
            (
                len(expected_fresh),
                len(expected_carried),
                len(expected_unevaluated),
            ),
            (
                len(execution_scope["fresh_package_ids"]),
                len(execution_scope["carried_package_ids"]),
                len(execution_scope["unevaluated_package_ids"]),
            ),
        )
        self.assertEqual(expected_stale, execution_scope["baseline_stale_no_carry"])
        self.assertIn(
            direct_package_id,
            execution_scope["fresh_package_ids"],
        )
        self.assertEqual(execution_scope, regression["execution_scope"])
        self.assertEqual("affected-partial-json", regression["evidence_scope"])
        self.assertEqual(markdown_before, markdown_after)
