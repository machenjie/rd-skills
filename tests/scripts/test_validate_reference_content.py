from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import re
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from . import expert_panel_source_test_support as source_support


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "validate-reference-content.py"
_MISSING = object()
PANEL = source_support.PANEL


def _current_semantic_compact_fixture(auditor) -> tuple[dict, bytes]:
    root_content = auditor._collect_root_content()
    reference_content = auditor._collect_reference_content()
    audit = source_support.current_semantic_fixture_audit(
        auditor._semantic_application_audit_view(root_content, reference_content)
    )
    packet = PANEL.prepare_semantic_disposition_packet(
        audit=PANEL._semantic_audit_for_axis_rereview(
            audit,
            ["root", "reference"],
        ),
        review_id="reference-content-current-semantic-fixture",
        created_on="2026-08-13",
    )
    PANEL.validate_semantic_packet_current(packet, audit)
    authorities = PANEL._semantic_candidate_authorities(packet)
    dispositions = {
        f"{axis}:{entry['candidate_id']}": entry["disposition"]
        for axis in PANEL.SEMANTIC_AXES
        for entry in audit[f"{axis}_content"]["semantic_advisories"][
            "disposition_contract"
        ]["entries"]
    }
    reviewers = [
        {
            "voter_id": f"reference-content-semantic-voter-{index}",
            "agent_id": f"reference-content-semantic-agent-{index}",
            "role": f"reference-content-semantic-role-{index}",
            "expertise": ["semantic disposition governance"],
            "independent_review": True,
        }
        for index in range(1, PANEL.PANEL_SIZE + 1)
    ]
    value = {
        "schema_version": PANEL.panel_attestation.ATTESTATION_SCHEMA_VERSION,
        "kind": PANEL.panel_attestation.SEMANTIC_DISPOSITION_ATTESTATION_KIND,
        "axis": PANEL.panel_attestation.SEMANTIC_DISPOSITION_AXIS,
        "review_id": "reference-content-current-semantic-fixture",
        "decided_on": "2026-08-13",
        "source_fingerprints": copy.deepcopy(packet["source_fingerprints"]),
        "review_contract_fingerprint": PANEL._canonical_json_sha256(
            packet["panel_contract"]
        ),
        "reviewers": reviewers,
        "findings": [
            {
                "target_id": target["target_id"],
                "axis": target["axis"],
                "candidate_binding_fingerprint": authorities[
                    target["target_id"]
                ]["candidate_binding_fingerprint"],
                "votes": [
                    {
                        "voter_id": reviewer["voter_id"],
                        "disposition": dispositions[target["target_id"]],
                        "rationale": (
                            "The current candidate retains its independently "
                            "reviewed bounded disposition."
                        ),
                        "authority_or_condition": (
                            "The current source owner retains authority."
                        ),
                        "decision_owner": "current-source-owner",
                        "mitigation": (
                            "Repeat review after source or contract drift."
                        ),
                        "review_after": None,
                    }
                    for reviewer in reviewers
                ],
                "result": {},
            }
            for target in packet["semantic_targets"]
        ],
        "summary": {},
        "verdict": "",
        "rationale": [
            "Every current Semantic target received three complete votes."
        ],
    }
    finalized = PANEL.panel_attestation.finalize_attestation(
        value,
        expected_path=(
            PANEL.panel_attestation.SEMANTIC_DISPOSITION_ATTESTATION_PATH
        ),
        expected_semantic_current_bindings=authorities,
    )
    raw = PANEL.panel_attestation.canonical_attestation_bytes(
        finalized,
        expected_path=(
            PANEL.panel_attestation.SEMANTIC_DISPOSITION_ATTESTATION_PATH
        ),
        expected_semantic_current_bindings=authorities,
    )
    return audit, raw


def _registry_declaration(field: str) -> tuple[int, str]:
    registry_field = "type" if field == "reference_type" else field
    lines = (ROOT / "src/registry/foundation-skills.yaml").read_text(
        encoding="utf-8"
    ).splitlines()
    for line_number, line in enumerate(lines, start=1):
        match = re.match(rf"^\s*{re.escape(registry_field)}:\s*(.+?)\s*$", line)
        if match is None:
            continue
        raw = match.group(1).strip()
        parsed = json.loads(raw) if raw.startswith(("\"", "[")) else raw
        value = (
            json.dumps(parsed, ensure_ascii=True, separators=(",", ":"))
            if isinstance(parsed, list)
            else parsed
        )
        if field == "reference_type" and value != "targeted":
            continue
        return line_number, value
    raise AssertionError(f"missing Registry declaration for {registry_field}")


def _effective_preface(
    *,
    reference_type="missing",
    load_when="missing",
    do_not_load_when="missing",
    required_by="resolved",
    required_output="resolved",
    source="reference-index",
) -> dict:
    fields = {}
    for field, status in (
        ("reference_type", reference_type),
        ("load_when", load_when),
        ("do_not_load_when", do_not_load_when),
        ("required_by", required_by),
        ("required_output", required_output),
    ):
        resolved = status == "resolved"
        line, value = _registry_declaration(field)
        fields[field] = {
            "status": status,
            "value": value if resolved else None,
            "source": source if resolved else None,
            "evidence": (
                [
                    {
                        "source": source,
                        "path": "src/registry/foundation-skills.yaml",
                        "line": line,
                        "value": value,
                        "accepted": True,
                    }
                ]
                if resolved
                else []
            ),
        }
    return {**fields, "conflicts": []}


def _load_module():
    spec = importlib.util.spec_from_file_location("validate_reference_content_test", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _semantic(candidates=None) -> dict:
    candidates = list(candidates or [])
    families = (
        "unconditional_absolute_candidate",
        "fixed_number_candidate",
        "exact_normalized_duplicate_block",
        "templated_block_candidate",
    )
    by_finding = {}
    for finding in families:
        rows = [item for item in candidates if item["finding"] == finding]
        by_finding[finding] = {
            "raw": len(rows),
            "detector_downgraded": sum(
                item["governance_status"] == "detector-downgraded" for item in rows
            ),
            "untriaged": sum(item["governance_status"] == "untriaged" for item in rows),
            "needs_confirmation": sum(
                item["governance_status"] == "needs-confirmation" for item in rows
            ),
            "rewrite": sum(item.get("disposition") == "rewrite" for item in rows),
            "valid_contextual_rule": sum(
                item.get("disposition") == "valid-contextual-rule" for item in rows
            ),
            "false_positive": sum(
                item.get("disposition") == "false-positive" for item in rows
            ),
            "time_bounded_exception": sum(
                item.get("disposition") == "time-bounded-exception" for item in rows
            ),
            "unresolved": sum(bool(item["unresolved"]) for item in rows),
            "resolved": sum(bool(item["resolved"]) for item in rows),
            "p0_unresolved": sum(item["unresolved"] and item["priority"] == "P0" for item in rows),
            "p1_unresolved": sum(item["unresolved"] and item["priority"] == "P1" for item in rows),
            "p2_unresolved": sum(item["unresolved"] and item["priority"] == "P2" for item in rows),
        }
    totals = {
        field: sum(by_finding[finding][field] for finding in families)
        for field in next(iter(by_finding.values()))
    }
    entries = [item["disposition_record"] for item in candidates if item.get("disposition_record")]
    return {
        "schema_version": 8,
        "detector_contract": {
            "contract_version": "reference-semantic-detector-contract-v1",
            "algorithm": "sha256-canonical-json-v1",
            "value": _load_module()._load_auditor()._reference_semantic_detector_fingerprint(),
        },
        "finding_families": list(families),
        "summary": {
            "raw_candidates": totals["raw"],
            "detector_downgraded_candidates": totals["detector_downgraded"],
            "untriaged_candidates": totals["untriaged"],
            "needs_confirmation_candidates": totals["needs_confirmation"],
            "rewrite_candidates": totals["rewrite"],
            "valid_contextual_rule_candidates": totals["valid_contextual_rule"],
            "false_positive_candidates": totals["false_positive"],
            "time_bounded_exception_candidates": totals["time_bounded_exception"],
            "unresolved_candidates": totals["unresolved"],
            "resolved_candidates": totals["resolved"],
            "p0_unresolved_candidates": totals["p0_unresolved"],
            "p1_unresolved_candidates": totals["p1_unresolved"],
            "p2_unresolved_candidates": totals["p2_unresolved"],
            "by_finding": by_finding,
            "group_metrics": {
                finding: {
                    "groups": len(
                        [item for item in candidates if item["finding"] == finding]
                    ),
                    "occurrences": sum(
                        item.get("occurrence_count", 0)
                        for item in candidates
                        if item["finding"] == finding
                    ),
                    "tokens": sum(
                        item.get("total_tokens", 0)
                        for item in candidates
                        if item["finding"] == finding
                    ),
                }
                for finding in (
                    "exact_normalized_duplicate_block",
                    "templated_block_candidate",
                )
            },
            "strict_unresolved": {
                "fixed_number_candidates": by_finding["fixed_number_candidate"]["unresolved"],
                "templated_block_groups": by_finding["templated_block_candidate"]["unresolved"],
                "unconditional_absolute_p0_p1_candidates": (
                    by_finding["unconditional_absolute_candidate"]["p0_unresolved"]
                    + by_finding["unconditional_absolute_candidate"]["p1_unresolved"]
                ),
                "p2_rewrite_advisories": sum(
                    item.get("disposition") == "rewrite"
                    and item.get("priority") == "P2"
                    and item["finding"]
                    not in {"fixed_number_candidate", "exact_normalized_duplicate_block", "templated_block_candidate"}
                    for item in candidates
                ),
            },
        },
        "candidates": candidates,
        "disposition_contract": {
            "schema_version": 3,
            "source": "config/skill-content-exceptions.yaml",
            "configured_count": len(entries),
            "applied_count": len(entries),
            "entries": entries,
            "errors": [],
            "common_errors": [],
            "surface_errors": {
                "control": [],
                "professional": [],
                "foundation": [],
                "domain": [],
            },
            "group_scope": "Group candidate IDs use the literal scope 'group'.",
        },
        "limitations": ["Synthetic semantic contract fixture."],
    }


def _disposition(candidate: dict, value: str, *, priority: str = "P1") -> dict:
    entry = {
        "candidate_id": candidate["candidate_id"],
        "finding": candidate["finding"],
        "path": candidate["path"],
        "source_selector": copy.deepcopy(candidate["source_selector"]),
        "skill_owner": candidate["skill_owner"],
        "priority": priority,
        "disposition": value,
        "reason": "Current source evidence supports this explicit governance decision.",
        "authority_or_condition": "Repository governance policy owns the declared condition.",
        "decision_owner": "Repository governance owner",
        "evidence": {
            "fingerprint": candidate["evidence_fingerprint"],
            "content_fingerprint": candidate["content_fingerprint"],
            "rationale": "Current candidate identity and source membership were inspected.",
        },
        "mitigation": "Re-evaluate the rule when its source contract or membership changes.",
        "review_after": "2026-08-01" if value == "time-bounded-exception" else None,
    }
    contracts = __import__("expert_panel_contracts")
    entry["record_fingerprint"] = contracts.semantic_disposition_record_fingerprint(
        "reference", entry
    )
    return entry


def _content(
    *, references=None, missing=None, orphans=None, templates=None, advisories=None,
    semantic_advisories=_MISSING,
):
    references = copy.deepcopy(list(references or []))
    for item in references:
        item.setdefault("layer", "foundation")
        item.setdefault("owner", "owner")
        item.setdefault("effective_preface", _effective_preface())
        for field in ("required_by", "required_output"):
            value = item["effective_preface"][field]
            if value["status"] != "resolved":
                continue
            value["source"] = "local"
            for evidence in value["evidence"]:
                evidence["source"] = "local"
                evidence["path"] = item["path"]
    effective_reference_types = sum(
        item.get("exists")
        and item["effective_preface"]["reference_type"]["status"] == "resolved"
        for item in references
    )
    effective_load_when = sum(
        item.get("exists")
        and item["effective_preface"]["load_when"]["status"] == "resolved"
        for item in references
    )
    effective_do_not_load_when = sum(
        item.get("exists")
        and item["effective_preface"]["do_not_load_when"]["status"] == "resolved"
        for item in references
    )
    effective_required_by = sum(
        item.get("exists")
        and item["effective_preface"]["required_by"]["status"] == "resolved"
        for item in references
    )
    effective_required_output = sum(
        item.get("exists")
        and item["effective_preface"]["required_output"]["status"] == "resolved"
        for item in references
    )
    existing_references = [item for item in references if item.get("exists")]
    missing_effective_reference_types = sum(
        item["effective_preface"]["reference_type"]["status"] == "missing"
        for item in existing_references
    )
    missing_effective_load_when = sum(
        item["effective_preface"]["load_when"]["status"] == "missing"
        for item in existing_references
    )
    missing_effective_do_not_load_when = sum(
        item["effective_preface"]["do_not_load_when"]["status"] == "missing"
        for item in existing_references
    )
    missing_effective_required_by = sum(
        item["effective_preface"]["required_by"]["status"] == "missing"
        for item in existing_references
    )
    missing_effective_required_output = sum(
        item["effective_preface"]["required_output"]["status"] == "missing"
        for item in existing_references
    )
    effective_preface_invalid = sum(
        item["effective_preface"][field]["status"] == "invalid"
        for item in existing_references
        for field in (
            "reference_type",
            "load_when",
            "do_not_load_when",
            "required_by",
            "required_output",
        )
    )
    conflicts = [
        {"layer": item["layer"], "owner": item["owner"], "path": item["path"], **conflict}
        for item in references
        for conflict in item["effective_preface"].get("conflicts", [])
    ]
    content = {
        "schema_version": 5,
        "preface_contract": {
            "schema_version": 3,
            "source_precedence": ["local", "reference-index", "parent-root"],
            "fields": [
                "reference_type",
                "load_when",
                "do_not_load_when",
                "required_by",
                "required_output",
            ],
            "source_fingerprint": {
                "algorithm": "sha256",
                "value": "a" * 64,
                "document_count": 1,
            },
            "errors": [],
            "conflicts": conflicts,
        },
        "summary": {
            "physical_markdown_references": len(references),
            "effective_reference_types": effective_reference_types,
            "missing_effective_reference_types": missing_effective_reference_types,
            "effective_load_when": effective_load_when,
            "missing_effective_load_when": missing_effective_load_when,
            "effective_do_not_load_when": effective_do_not_load_when,
            "missing_effective_do_not_load_when": missing_effective_do_not_load_when,
            "effective_required_by": effective_required_by,
            "missing_effective_required_by": missing_effective_required_by,
            "effective_required_output": effective_required_output,
            "missing_effective_required_output": missing_effective_required_output,
            "effective_preface_conflicts": len(conflicts),
            "effective_preface_contract_errors": 0,
            "effective_preface_invalid": effective_preface_invalid,
        },
        "references": references,
        "missing": list(missing or []),
        "orphans": list(orphans or []),
        "template_assets": list(templates or []),
        "advisories": {
            "non_template_multiple_h1": [],
            "non_template_empty_headings": [],
            "non_template_invalid_decision_section_headings": [],
            "targeted_over_60_lines": [],
            "mode_contract_over_80_lines": [],
            "decision_items_over_15": [],
            **dict(advisories or {}),
        },
        "semantic_advisories": (
            _semantic() if semantic_advisories is _MISSING else semantic_advisories
        ),
    }
    auditor = _load_module()._load_auditor()
    content["surface_validation"] = auditor._reference_surface_validation(content)
    return content


class ValidateReferenceContentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.module = _load_module()

    def test_router_contract_failure_blocks_default_and_strict_modes(self) -> None:
        content = _content(advisories={"router_contract_errors": [{
            "layer": "control", "owner": "engineering-control-plane",
            "path": "src/control-skills/engineering-control-plane/references/professional-skill-router.md",
            "message": "authoring router extra or duplicate declared rows",
        }]})
        for strict in (False, True):
            with self.subTest(strict=strict):
                counts, errors = self.module._evaluate(content, strict=strict)
                self.assertEqual(1, counts["router_contract_errors"])
                self.assertIn("closed authoring router contract error(s): 1", errors)

    def test_default_allows_reported_template_exceptions(self) -> None:
        content = _content(
            references=[
                {
                    "path": "src/control/references/template.md",
                    "exists": True,
                    "kind": "template",
                    "h1_status": "multiple",
                    "has_reference_type_preface": False,
                    "has_load_when_preface": False,
                    "has_do_not_load_when_preface": False,
                }
            ],
            templates=[
                {"path": "src/control/references/template.md", "indexed": True},
                {"path": "src/foundation/_template/references/checklist.md", "indexed": False},
            ],
        )
        counts, errors = self.module._evaluate(content, strict=False)
        self.assertEqual([], errors)
        self.assertEqual(1, counts["template_multiple_h1"])
        self.assertEqual(1, counts["unindexed_template_assets"])

    def test_default_hard_failures_have_stable_order(self) -> None:
        content = _content(
            references=[
                {
                    "path": "missing-h1.md",
                    "exists": True,
                    "kind": "targeted",
                    "h1_status": "missing",
                    "has_reference_type_preface": True,
                    "has_load_when_preface": True,
                    "has_do_not_load_when_preface": True,
                }
            ],
            missing=[{"path": "missing.md"}],
            orphans=[{"path": "orphan.md"}],
            advisories={
                "non_template_multiple_h1": [{"path": "multiple.md"}],
                "non_template_empty_headings": [{"path": "empty.md"}],
                "non_template_invalid_decision_section_headings": [
                    {"path": "generic.md"}
                ],
            },
        )
        _counts, errors = self.module._evaluate(content, strict=False)
        self.assertEqual(
            [
                "missing indexed reference(s): 1",
                "non-template orphan reference(s): 1",
                "indexed reference(s) missing H1: 1",
                "non-template reference(s) with multiple H1: 1",
                "non-template reference(s) with empty heading: 1",
                "non-template reference(s) with invalid decision-section heading: 1",
            ],
            errors,
        )

    def test_strict_promotes_advisories_without_weakening_thresholds(self) -> None:
        self.assertEqual(60, self.module.TARGETED_LINE_LIMIT)
        self.assertEqual(80, self.module.MODE_CONTRACT_LINE_LIMIT)
        self.assertEqual(15, self.module.DECISION_ITEM_LIMIT)
        content = _content(
            references=[
                {
                    "path": "targeted.md",
                    "exists": True,
                    "kind": "targeted",
                    "h1_status": "exactly-one",
                    "has_reference_type_preface": False,
                    "has_load_when_preface": False,
                    "has_do_not_load_when_preface": False,
                }
            ],
            advisories={
                "targeted_over_60_lines": [{"path": "targeted.md", "line_count": 61}],
                "mode_contract_over_80_lines": [{"path": "mode.md", "line_count": 81}],
                "decision_items_over_15": [{"path": "decisions.md", "decision_item_count": 16}],
            },
        )
        _default_counts, default_errors = self.module._evaluate(content, strict=False)
        counts, strict_errors = self.module._evaluate(content, strict=True)
        self.assertEqual([], default_errors)
        self.assertEqual(1, counts["missing_reference_type"])
        self.assertEqual(
            [
                "indexed reference(s) missing effective reference type: 1",
                "indexed reference(s) missing effective load condition: 1",
                "indexed reference(s) missing effective do-not-load condition: 1",
                "targeted reference(s) over 60 lines: 1",
                "mode-contract reference(s) over 80 lines: 1",
                "reference(s) with a Gate/Checklist/Decision section over 15 items: 1",
            ],
            strict_errors,
        )

    def test_strict_uses_effective_preface_without_redefining_local_counts(self) -> None:
        fresh = self.module._fresh_reference_content()
        reference = copy.deepcopy(
            next(
                item
                for item in fresh["references"]
                if item["owner"] == "cache-design"
                and item["path"].endswith("/references/checklist.md")
            )
        )
        content = _content(references=[reference])
        counts, errors = self.module._evaluate(content, strict=True)
        self.assertEqual([], errors)
        self.assertEqual(1, counts["missing_reference_type"])
        self.assertEqual(0, counts["missing_effective_reference_type"])

    def test_registry_provenance_rejects_same_value_from_another_entry(self) -> None:
        content = self.module._fresh_reference_content()
        item = next(
            row
            for row in content["references"]
            if row["owner"] == "engineering-control-plane"
            and row["path"].endswith("/references/direct-task-template.md")
        )
        evidence = item["effective_preface"]["reference_type"]["evidence"][0]
        registry_lines = (ROOT / evidence["path"]).read_text(
            encoding="utf-8"
        ).splitlines()
        replacement_line = next(
            line_number
            for line_number, line in enumerate(registry_lines, start=1)
            if line.strip() == "type: template" and line_number != evidence["line"]
        )
        evidence["line"] = replacement_line

        _counts, errors = self.module._effective_preface_contract(content)
        self.assertTrue(
            any(
                "canonical Registry owner/path/field declaration" in error
                for error in errors
            ),
            errors,
        )

    def test_effective_preface_schema_and_contract_errors_fail_by_default(self) -> None:
        content = _content()
        content["preface_contract"]["schema_version"] = 0
        content["preface_contract"]["errors"] = [
            {
                "code": "duplicate-index-row",
                "source": "reference-index",
                "path": "src/skills/owner/references/index.md",
                "line": 7,
                "message": "duplicate",
            }
        ]
        content["summary"]["effective_preface_contract_errors"] = 1
        counts, errors = self.module._evaluate(content, strict=False)
        self.assertEqual(1, counts["effective_preface_contract_errors"])
        self.assertTrue(any("schema_version must equal 3" in item for item in errors))
        self.assertIn("effective preface contract error(s): 1", errors)

    def test_effective_preface_conflict_is_a_default_hard_failure(self) -> None:
        local = {
            "source": "local",
            "path": "src/skills/owner/references/targeted.md",
            "line": 2,
            "value": "targeted",
            "accepted": True,
        }
        indexed = {
            "source": "reference-index",
            "path": "src/registry/foundation-skills.yaml",
            "line": 7,
            "value": "mode-contract",
            "accepted": True,
        }
        conflict = {
            "field": "reference_type",
            "code": "inconsistent-source-evidence",
            "message": "type conflict",
            "evidence": [local, indexed],
        }
        effective = _effective_preface()
        effective["reference_type"] = {
            "status": "conflict",
            "value": None,
            "source": None,
            "evidence": [local, indexed],
        }
        effective["conflicts"] = [conflict]
        content = _content(
            references=[
                {
                    "path": "src/skills/owner/references/targeted.md",
                    "exists": True,
                    "kind": "targeted",
                    "h1_status": "exactly-one",
                    "has_reference_type_preface": True,
                    "has_load_when_preface": False,
                    "has_do_not_load_when_preface": False,
                    "effective_preface": effective,
                }
            ]
        )
        counts, errors = self.module._evaluate(content, strict=False)
        self.assertEqual(1, counts["effective_preface_conflicts"])
        self.assertIn("effective preface conflict(s): 1", errors)

    def test_canonical_recompute_rejects_forged_selected_value(self) -> None:
        target = "src/skills/owner/references/targeted.md"
        effective = _effective_preface(
            reference_type="resolved",
            load_when="resolved",
            do_not_load_when="resolved",
            source="local",
        )
        for field in ("reference_type", "load_when", "do_not_load_when"):
            effective[field]["evidence"][0]["path"] = target
        effective["reference_type"]["value"] = "mode-contract"
        content = _content(
            references=[
                {
                    "path": target,
                    "exists": True,
                    "kind": "targeted",
                    "h1_status": "exactly-one",
                    "has_reference_type_preface": True,
                    "has_load_when_preface": True,
                    "has_do_not_load_when_preface": True,
                    "effective_preface": effective,
                }
            ]
        )
        _counts, errors = self.module._evaluate(content, strict=False)
        self.assertTrue(
            any("does not match canonical evidence resolution" in item for item in errors),
            errors,
        )

    def test_canonical_recompute_rejects_hidden_duplicate_and_generic_acceptance(self) -> None:
        target = "src/skills/owner/references/targeted.md"
        effective = _effective_preface(
            reference_type="resolved",
            load_when="resolved",
            source="local",
        )
        for field in ("reference_type", "load_when"):
            effective[field]["evidence"][0]["path"] = target
        effective["reference_type"]["evidence"].append(
            {
                "source": "local",
                "path": target,
                "line": 8,
                "value": "mode-contract",
                "accepted": True,
            }
        )
        effective["load_when"] = {
            "status": "resolved",
            "value": "when needed",
            "source": "local",
            "evidence": [
                {
                    "source": "local",
                    "path": target,
                    "line": 9,
                    "value": "when needed",
                    "accepted": True,
                }
            ],
        }
        content = _content(
            references=[
                {
                    "path": target,
                    "exists": True,
                    "kind": "targeted",
                    "h1_status": "exactly-one",
                    "has_reference_type_preface": True,
                    "has_load_when_preface": True,
                    "has_do_not_load_when_preface": False,
                    "effective_preface": effective,
                }
            ]
        )
        _counts, errors = self.module._evaluate(content, strict=False)
        self.assertTrue(any("canonical declaration" in item for item in errors), errors)
        self.assertTrue(
            any("canonical evidence resolution" in item for item in errors), errors
        )
        self.assertTrue(
            any("does not match per-reference conflicts" in item for item in errors),
            errors,
        )

    def test_canonical_recompute_rejects_source_specific_path_claim(self) -> None:
        target = "src/skills/owner/references/targeted.md"
        effective = _effective_preface(reference_type="resolved", source="local")
        effective["reference_type"]["evidence"][0]["path"] = (
            "src/skills/owner/references/index.md"
        )
        content = _content(
            references=[
                {
                    "path": target,
                    "exists": True,
                    "kind": "targeted",
                    "h1_status": "exactly-one",
                    "has_reference_type_preface": True,
                    "has_load_when_preface": False,
                    "has_do_not_load_when_preface": False,
                    "effective_preface": effective,
                }
            ]
        )
        _counts, errors = self.module._evaluate(content, strict=False)
        self.assertTrue(
            any("does not match the canonical local document" in item for item in errors),
            errors,
        )

    def test_source_fingerprint_shape_is_fail_closed(self) -> None:
        content = _content()
        content["preface_contract"]["source_fingerprint"]["value"] = "not-a-hash"
        _counts, errors = self.module._evaluate(content, strict=False)
        self.assertTrue(any("must be a lowercase SHA-256" in item for item in errors), errors)

    def test_count_output_is_deterministic(self) -> None:
        content = _content()
        first_counts, _errors = self.module._evaluate(content, strict=True)
        second_counts = dict(reversed(list(first_counts.items())))
        self.assertEqual(
            self.module._format_counts(first_counts, strict=True),
            self.module._format_counts(second_counts, strict=True),
        )

    def test_semantic_unresolved_candidates_are_default_advisories_and_strict_gates(self) -> None:
        auditor = self.module._load_auditor()
        documents = [
            {
                "path": "rule.md",
                "layer": "foundation",
                "owner": "rule-owner",
                "kind": "targeted",
                "text": "# Rule\n\n- Every external mutation must retain an owner.\n- Complete recovery within 30 minutes.\n",
            },
        ] + [
            {
                "path": path,
                "layer": "foundation",
                "owner": owner,
                "kind": "targeted",
                "text": "# Evidence\n\n## Tool Permission Boundary\n\n| Action | Boundary record |\n| --- | --- |\n| Read | Inspect current source |\n| Validate | Record command and result |\n| Mutate | Require bounded authority |\n",
            }
            for path, owner in (("a.md", "alpha"), ("b.md", "beta"))
        ]
        semantic = auditor._collect_reference_semantic_advisories(
            documents, disposition_entries=[], evaluation_date=date(2026, 7, 12)
        )
        content = _content(semantic_advisories=semantic)
        counts, default_errors = self.module._evaluate(content, strict=False)
        _strict_counts, strict_errors = self.module._evaluate(content, strict=True)
        self.assertEqual([], default_errors)
        self.assertTrue(any("unresolved fixed-number" in item for item in strict_errors))
        self.assertTrue(any("unresolved templated-block" in item for item in strict_errors))
        self.assertTrue(any("unresolved P0/P1 unconditional" in item for item in strict_errors))
        self.assertGreaterEqual(counts["semantic_unresolved_candidates"], 3)
        self.assertEqual(1, counts["fixed_number_unresolved_candidates"])
        self.assertIn(
            "semantic-governance raw=",
            "\n".join(self.module._format_counts(counts, strict=True)),
        )

    def test_semantic_schema_is_a_default_hard_failure(self) -> None:
        for malformed, expected in (
            (None, "semantic_advisories must be a current mapping"),
            ({}, "schema_version must equal 8"),
            (
                {**_semantic(), "finding_families": ["fixed_number_candidate"]},
                "finding_families must exactly match",
            ),
        ):
            content = _content(semantic_advisories=malformed)
            _counts, errors = self.module._evaluate(content, strict=False)
            self.assertTrue(any(expected in error for error in errors), errors)

    def test_semantic_v7_detector_contract_is_closed_and_current(self) -> None:
        auditor = self.module._load_auditor()
        semantic = auditor._collect_reference_semantic_advisories(
            [], disposition_entries=[], evaluation_date=date(2026, 7, 12)
        )
        counts, errors = self.module._evaluate(
            _content(semantic_advisories=semantic), strict=False
        )
        self.assertEqual([], errors)
        self.assertEqual(0, counts["semantic_raw_candidates"])
        for mutate in (
            lambda value: value["detector_contract"].__setitem__("extra", True),
            lambda value: value["detector_contract"].__setitem__("algorithm", "sha256"),
            lambda value: value["detector_contract"].__setitem__("value", "0" * 64),
        ):
            malformed = copy.deepcopy(semantic)
            mutate(malformed)
            _counts, mutation_errors = self.module._evaluate(
                _content(semantic_advisories=malformed), strict=False
            )
            self.assertTrue(
                any("detector_contract" in item for item in mutation_errors),
                mutation_errors,
            )

    def test_semantic_v7_rejects_every_legacy_or_unknown_field(self) -> None:
        auditor = self.module._load_auditor()
        document = {
            "path": "rule.md",
            "layer": "foundation",
            "owner": "rule-owner",
            "kind": "targeted",
            "text": "# Rule\n\n- Every external mutation must retain an owner.\n",
        }
        base = auditor._collect_reference_semantic_advisories(
            [document], disposition_entries=[], evaluation_date=date(2026, 7, 12)
        )
        mutations = (
            lambda report: report.__setitem__("exception_contract", {}),
            lambda report: report["summary"].__setitem__("actionable_candidates", 1),
            lambda report: report["candidates"][0].__setitem__("legacy_field", True),
            lambda report: report["candidates"][0]["occurrences"][0].__setitem__(
                "legacy_field", True
            ),
            lambda report: report["disposition_contract"].__setitem__(
                "legacy_field", True
            ),
            lambda report: report["disposition_contract"].__setitem__(
                "evaluated_on", "2026-07-12"
            ),
        )
        for mutate in mutations:
            malformed = copy.deepcopy(base)
            mutate(malformed)
            _counts, errors = self.module._evaluate(
                _content(semantic_advisories=malformed), strict=False
            )
            self.assertTrue(any("exactly" in item for item in errors), errors)

        entry = _disposition(base["candidates"][0], "false-positive")
        governed = auditor._collect_reference_semantic_advisories(
            [document], disposition_entries=[entry], evaluation_date=date(2026, 7, 12)
        )
        governed["disposition_contract"]["entries"][0]["owner"] = "legacy-owner"
        _counts, errors = self.module._evaluate(
            _content(semantic_advisories=governed), strict=False
        )
        self.assertTrue(any("unknown field" in item for item in errors), errors)

    def test_semantic_v6_rejects_noncanonical_paths_after_id_recomputation(self) -> None:
        auditor = self.module._load_auditor()
        semantic = auditor._collect_reference_semantic_advisories(
            [{
                "path": "rule.md",
                "layer": "foundation",
                "owner": "rule-owner",
                "kind": "targeted",
                "text": "# Rule\n\n- Complete recovery within 30 minutes.\n",
            }],
            disposition_entries=[],
            evaluation_date=date(2026, 7, 12),
        )
        for path in ("../escape.md", "./dot.md", "a\\b.md", "/abs.md", "C:/abs.md"):
            malformed = copy.deepcopy(semantic)
            candidate = malformed["candidates"][0]
            candidate["path"] = path
            candidate["scope"] = path
            candidate["occurrences"][0]["path"] = path
            payload = (
                "reference-semantic-candidate-v1\0"
                + candidate["finding"]
                + "\0"
                + path
                + "\0"
                + candidate["fingerprint"]
            )
            candidate["candidate_id"] = hashlib.sha256(payload.encode()).hexdigest()
            _counts, errors = self.module._evaluate(
                _content(semantic_advisories=malformed), strict=False
            )
            self.assertTrue(
                any("canonical relative POSIX path" in item for item in errors),
                errors,
            )

    def test_semantic_v6_rejects_unknown_absolute_downgrade_reason(self) -> None:
        auditor = self.module._load_auditor()
        semantic = auditor._collect_reference_semantic_advisories(
            [{
                "path": "conditional.md",
                "layer": "foundation",
                "owner": "conditional-owner",
                "kind": "targeted",
                "text": "# Rule\n\n- If compatibility is proven, all callers retain the bridge.\n",
            }],
            disposition_entries=[],
            evaluation_date=date(2026, 7, 12),
        )
        candidate = semantic["candidates"][0]
        candidate["occurrences"][0]["downgrade_reason"] = "unknown_reason"
        candidate["downgrade_reasons"] = ["unknown_reason"]
        _counts, errors = self.module._evaluate(
            _content(semantic_advisories=semantic), strict=False
        )
        self.assertTrue(any("downgrade_reason is not declared" in item for item in errors))

    def test_semantic_count_arithmetic_and_candidates_must_match(self) -> None:
        auditor = self.module._load_auditor()
        semantic = auditor._collect_reference_semantic_advisories(
            [{
                "path": "number.md",
                "layer": "foundation",
                "owner": "number-owner",
                "kind": "targeted",
                "text": "# Number\n\n- Complete recovery within 30 minutes.\n",
            }],
            disposition_entries=[],
            evaluation_date=date(2026, 7, 12),
        )
        semantic["summary"]["raw_candidates"] = 2
        content = _content(semantic_advisories=semantic)
        _counts, errors = self.module._evaluate(content, strict=False)
        self.assertIn(
            "semantic_advisories.summary.raw_candidates does not match candidates",
            errors,
        )

    def test_semantic_v6_rejects_reverse_candidate_and_disposition_order(self) -> None:
        auditor = self.module._load_auditor()
        documents = [
            {
                "path": path,
                "layer": "foundation",
                "owner": owner,
                "kind": "targeted",
                "text": text,
            }
            for path, owner, text in (
                (
                    "a.md",
                    "alpha",
                    "# Alpha\n\n- Every external write must retain a current owner.\n",
                ),
                (
                    "b.md",
                    "beta",
                    "# Beta\n\n- Every destructive operation must retain rollback evidence.\n",
                ),
            )
        ]
        evaluated_on = date(2026, 7, 12)
        base = auditor._collect_reference_semantic_advisories(
            documents, disposition_entries=[], evaluation_date=evaluated_on
        )
        reversed_candidates = copy.deepcopy(base)
        reversed_candidates["candidates"].reverse()
        _counts, candidate_errors = self.module._evaluate(
            _content(semantic_advisories=reversed_candidates), strict=False
        )
        self.assertIn(
            "semantic_advisories.candidates must be canonically sorted",
            candidate_errors,
        )

        entries = sorted(
            [_disposition(item, "false-positive") for item in base["candidates"]],
            key=lambda item: item["candidate_id"],
        )
        governed = auditor._collect_reference_semantic_advisories(
            documents, disposition_entries=entries, evaluation_date=evaluated_on
        )
        governed["disposition_contract"]["entries"].reverse()
        _counts, disposition_errors = self.module._evaluate(
            _content(semantic_advisories=governed),
            strict=False,
            evaluation_date=evaluated_on,
        )
        self.assertTrue(
            any(
                "entries must be sorted by candidate_id" in error
                for error in disposition_errors
            ),
            disposition_errors,
        )

    def test_semantic_v6_rejects_bool_for_every_count_and_index_field(self) -> None:
        def assert_rejected(report: dict, mutate, expected: str) -> None:
            malformed = copy.deepcopy(report)
            mutate(malformed)
            _counts, errors = self.module._evaluate(
                _content(semantic_advisories=malformed), strict=False
            )
            self.assertTrue(any(expected in error for error in errors), errors)

        empty = _semantic()
        top_count_fields = sorted(
            set(empty["summary"])
            - {"by_finding", "group_metrics", "strict_unresolved"}
        )
        for field in top_count_fields:
            with self.subTest(surface="summary", field=field):
                assert_rejected(
                    empty,
                    lambda report, field=field: report["summary"].__setitem__(
                        field, False
                    ),
                    f"summary.{field} must be a non-negative integer",
                )
        for finding, row in empty["summary"]["by_finding"].items():
            for field in row:
                with self.subTest(surface="by_finding", finding=finding, field=field):
                    assert_rejected(
                        empty,
                        lambda report, finding=finding, field=field: report["summary"]
                        ["by_finding"][finding].__setitem__(field, False),
                        f"by_finding.{finding}.{field} must be a non-negative integer",
                    )
        for finding, row in empty["summary"]["group_metrics"].items():
            for field in row:
                with self.subTest(surface="group_metrics", finding=finding, field=field):
                    assert_rejected(
                        empty,
                        lambda report, finding=finding, field=field: report["summary"]
                        ["group_metrics"][finding].__setitem__(field, False),
                        f"group_metrics.{finding}.{field} must be a non-negative integer",
                    )
        for field in empty["summary"]["strict_unresolved"]:
            with self.subTest(surface="strict_unresolved", field=field):
                assert_rejected(
                    empty,
                    lambda report, field=field: report["summary"]
                    ["strict_unresolved"].__setitem__(field, False),
                    f"strict_unresolved.{field} must be a non-negative integer",
                )
        for field in ("configured_count", "applied_count"):
            with self.subTest(surface="disposition_contract", field=field):
                assert_rejected(
                    empty,
                    lambda report, field=field: report["disposition_contract"].__setitem__(
                        field, False
                    ),
                    f"disposition_contract.{field} must be a non-negative integer",
                )

        auditor = self.module._load_auditor()
        documents = [
            {
                "path": "rule.md",
                "layer": "foundation",
                "owner": "rule-owner",
                "kind": "targeted",
                "text": "# Rule\n\n- Every external mutation must retain an owner.\n",
            },
            *[
                {
                    "path": path,
                    "layer": "foundation",
                    "owner": owner,
                    "kind": "targeted",
                    "text": "# Evidence\n\n## Tool Permission Boundary\n\n| Action | Boundary record |\n| --- | --- |\n| Read | Inspect current source |\n| Validate | Record command and result |\n| Mutate | Require bounded authority |\n",
                }
                for path, owner in (("a.md", "alpha"), ("b.md", "beta"))
            ],
        ]
        populated = auditor._collect_reference_semantic_advisories(
            documents, disposition_entries=[], evaluation_date=date(2026, 7, 12)
        )
        sentence_index = next(
            index
            for index, item in enumerate(populated["candidates"])
            if item["finding"] == "unconditional_absolute_candidate"
        )
        group_index = next(
            index
            for index, item in enumerate(populated["candidates"])
            if item["finding"] == "templated_block_candidate"
        )
        candidate_mutations = (
            (
                lambda report: report["candidates"][sentence_index].__setitem__(
                    "tokens", False
                ),
                f"candidates[{sentence_index}].tokens must be a non-negative integer",
            ),
            (
                lambda report: report["candidates"][sentence_index].__setitem__(
                    "total_tokens", False
                ),
                f"candidates[{sentence_index}].total_tokens must be a non-negative integer",
            ),
            (
                lambda report: report["candidates"][sentence_index].__setitem__(
                    "occurrence_count", True
                ),
                f"candidates[{sentence_index}].occurrence_count must be a non-negative integer",
            ),
            (
                lambda report: report["candidates"][sentence_index]["occurrences"][
                    0
                ].__setitem__("tokens", False),
                f"candidates[{sentence_index}].occurrences[0].tokens must be a non-negative integer",
            ),
            (
                lambda report: report["candidates"][sentence_index]["occurrences"][
                    0
                ]["lines"].__setitem__("start", True),
                f"candidates[{sentence_index}].occurrences[0].lines must be a positive ordered range",
            ),
            (
                lambda report: report["candidates"][sentence_index]["occurrences"][
                    0
                ]["lines"].__setitem__("end", False),
                f"candidates[{sentence_index}].occurrences[0].lines must be a positive ordered range",
            ),
            (
                lambda report: report["candidates"][group_index].__setitem__(
                    "distinct_path_count", False
                ),
                f"candidates[{group_index}].distinct_path_count must be a non-negative integer",
            ),
            (
                lambda report: report["candidates"][group_index].__setitem__(
                    "owner_count", False
                ),
                f"candidates[{group_index}].owner_count must be a non-negative integer",
            ),
        )
        for mutate, expected in candidate_mutations:
            with self.subTest(surface=expected):
                assert_rejected(populated, mutate, expected)

    def test_stale_two_family_semantic_report_hard_fails(self) -> None:
        semantic = _semantic()
        semantic["schema_version"] = 2
        semantic["finding_families"] = [
            "unconditional_absolute_candidate",
            "fixed_number_candidate",
        ]
        semantic["summary"]["by_finding"] = {
            key: semantic["summary"]["by_finding"][key]
            for key in semantic["finding_families"]
        }
        semantic["summary"].pop("group_metrics")
        _counts, errors = self.module._evaluate(
            _content(semantic_advisories=semantic), strict=False
        )
        self.assertTrue(any("schema_version must equal 8" in item for item in errors))
        self.assertTrue(any("finding_families must exactly match" in item for item in errors))
        self.assertTrue(any("group_metrics does not match" in item for item in errors))

    def test_duplicate_group_metrics_reconcile_candidates(self) -> None:
        auditor = self.module._load_auditor()
        documents = [
            {
                "path": path,
                "layer": "foundation",
                "owner": owner,
                "kind": "targeted",
                "text": "# Evidence\n\n## Tool Permission Boundary\n\n| Action | Boundary record |\n| --- | --- |\n| Read | Inspect current source |\n| Validate | Record command and result |\n| Mutate | Require bounded authority |\n",
            }
            for path, owner in (("a.md", "alpha"), ("b.md", "beta"))
        ]
        semantic = auditor._collect_reference_semantic_advisories(
            documents, disposition_entries=[], evaluation_date=date(2026, 7, 12)
        )
        candidate_index = next(
            index
            for index, item in enumerate(semantic["candidates"])
            if item["finding"] == "templated_block_candidate"
        )
        candidate = semantic["candidates"][candidate_index]
        counts, errors = self.module._evaluate(
            _content(semantic_advisories=semantic), strict=False
        )
        self.assertEqual([], errors)
        self.assertEqual(1, counts["templated_block_unresolved_groups"])
        self.assertEqual(2, counts["templated_block_occurrences"])
        self.assertEqual(candidate["total_tokens"], counts["templated_block_tokens"])

        mutations = (
            (
                lambda item: item["occurrences"][0].__setitem__(
                    "tokens", item["occurrences"][0]["tokens"] + 1
                ),
                "total_tokens does not match occurrences",
            ),
            (
                lambda item: item.__setitem__(
                    "canonical_occurrence",
                    {"path": "b.md", "lines": {"start": 4, "end": 9}},
                ),
                "fields must exactly match",
            ),
            (
                lambda item: item.__setitem__("distinct_path_count", 7),
                "distinct_path_count does not match occurrences",
            ),
            (
                lambda item: item.__setitem__("owner_count", 7),
                "owner_count does not match occurrences",
            ),
            (
                lambda item: item["occurrences"].__setitem__(
                    1, copy.deepcopy(item["occurrences"][0])
                ),
                "duplicates a path/range occurrence",
            ),
            (
                lambda item: item.__setitem__("fingerprint", "not-a-sha256"),
                "fingerprint must be lowercase sha256",
            ),
            (
                lambda item: item.__setitem__("content_fingerprint", "b" * 64),
                "content_fingerprint does not match normalized content",
            ),
            (
                lambda item: item["occurrences"][0].__setitem__(
                    "content_fingerprint", "b" * 64
                ),
                "content_fingerprint does not match normalized content",
            ),
        )
        for mutate, expected in mutations:
            malformed = copy.deepcopy(semantic)
            mutate(malformed["candidates"][candidate_index])
            _counts, errors = self.module._evaluate(
                _content(semantic_advisories=malformed), strict=False
            )
            self.assertTrue(any(expected in item for item in errors), errors)

    def test_semantic_disposition_contract_is_current_expiring_and_mutation_safe(self) -> None:
        auditor = self.module._load_auditor()
        document = {
            "path": "rule.md",
            "layer": "foundation",
            "owner": "rule-owner",
            "kind": "targeted",
            "text": "# Rule\n\n- Every external mutation must retain a current owner and rollback record.\n",
        }
        evaluated_on = date(2026, 7, 12)
        base = auditor._collect_reference_semantic_advisories(
            [document], disposition_entries=[], evaluation_date=evaluated_on
        )
        candidate = base["candidates"][0]
        entry = _disposition(candidate, "time-bounded-exception")
        semantic = auditor._collect_reference_semantic_advisories(
            [document], disposition_entries=[entry], evaluation_date=evaluated_on
        )
        counts, errors = self.module._evaluate(
            _content(semantic_advisories=semantic),
            strict=False,
            evaluation_date=evaluated_on,
        )
        self.assertEqual([], errors)
        self.assertEqual(1, counts["semantic_disposition_configured"])
        self.assertEqual(1, counts["semantic_disposition_applied"])
        self.assertEqual(1, counts["semantic_resolved_candidates"])

        _counts, before_expiry_errors = self.module._evaluate(
            _content(semantic_advisories=semantic),
            strict=False,
            evaluation_date=date(2026, 7, 31),
        )
        self.assertEqual([], before_expiry_errors)

        _counts, expired_errors = self.module._evaluate(
            _content(semantic_advisories=semantic),
            strict=False,
            evaluation_date=date(2026, 8, 1),
        )
        self.assertTrue(any("strictly after" in item for item in expired_errors))

        for mutate, expected in (
            (
                lambda report: report["candidates"][0].__setitem__(
                    "fingerprint", "b" * 64
                ),
                "fingerprint must be lowercase|candidate_id does not match|stable identity|fingerprint does not match normalized text evidence",
            ),
            (
                lambda report: report["candidates"][0].__setitem__(
                    "skill_owner", "mutated-owner"
                ),
                "skill_owner must match|skill_owner does not match",
            ),
            (
                lambda report: report["candidates"][0]["disposition_record"].__setitem__(
                    "reason", "Mutated candidate exception rationale."
                ),
                "record_fingerprint does not match|metadata was mutated",
            ),
        ):
            malformed = copy.deepcopy(semantic)
            mutate(malformed)
            _counts, mutation_errors = self.module._evaluate(
                _content(semantic_advisories=malformed),
                strict=False,
                evaluation_date=evaluated_on,
            )
            self.assertTrue(
                any(re.search(expected, item) for item in mutation_errors),
                mutation_errors,
            )

        missing = copy.deepcopy(base)
        missing.pop("disposition_contract")
        _counts, missing_errors = self.module._evaluate(
            _content(semantic_advisories=missing),
            strict=False,
            evaluation_date=evaluated_on,
        )
        self.assertTrue(
            any("disposition_contract must be a mapping" in item for item in missing_errors)
        )

    def test_control_disposition_error_does_not_block_professional_reference(self) -> None:
        auditor = self.module._load_auditor()
        documents = [
            {
                "path": "src/control-skills/control/references/rule.md",
                "layer": "control",
                "owner": "control",
                "kind": "targeted",
                "text": (
                    "# Rule\n\n"
                    "- Every external mutation must retain a current owner and rollback record.\n"
                ),
            },
            {
                "path": "src/professional-skills/professional/references/rule.md",
                "layer": "professional",
                "owner": "professional",
                "kind": "targeted",
                "text": (
                    "# Rule\n\n"
                    "- Every external deletion must retain a current owner and recovery record.\n"
                ),
            },
        ]
        initial = auditor._collect_reference_semantic_advisories(
            documents,
            disposition_entries=[],
            evaluation_date=date(2026, 7, 12),
        )
        candidates = {item["layer"]: item for item in initial["candidates"]}
        control_entry = _disposition(candidates["control"], "valid-contextual-rule")
        control_entry["skill_owner"] = "wrong-control-owner"
        professional_entry = _disposition(
            candidates["professional"], "valid-contextual-rule"
        )
        governed = auditor._collect_reference_semantic_advisories(
            documents,
            disposition_entries=sorted(
                [control_entry, professional_entry],
                key=lambda item: item["candidate_id"],
            ),
            evaluation_date=date(2026, 7, 12),
        )
        contract = governed["disposition_contract"]
        self.assertEqual([], contract["common_errors"])
        self.assertTrue(contract["surface_errors"]["control"])
        self.assertEqual([], contract["surface_errors"]["professional"])
        governed_by_layer = {item["layer"]: item for item in governed["candidates"]}
        self.assertIsNone(governed_by_layer["control"]["disposition"])
        self.assertEqual(
            "valid-contextual-rule",
            governed_by_layer["professional"]["disposition"],
        )

    def test_group_disposition_error_is_attributed_to_every_member_surface(self) -> None:
        auditor = self.module._load_auditor()
        candidate = {
            "candidate_id": "a" * 64,
            "layer": "group",
            "path": "group",
            "occurrences": [
                {"layer": "professional", "path": "professional.md"},
                {"layer": "foundation", "path": "foundation.md"},
            ],
        }
        entry = {"candidate_id": candidate["candidate_id"], "path": "group"}
        message = "reference_semantic_dispositions.entries[0]: invalid group evidence"
        common, surfaces = auditor._reference_disposition_error_attribution(
            [message],
            [entry],
            [candidate],
        )
        self.assertEqual([], common)
        self.assertEqual([message], surfaces["professional"])
        self.assertEqual([message], surfaces["foundation"])
        self.assertEqual([], surfaces["control"])
        self.assertEqual([], surfaces["domain"])

    def test_surface_validation_tampering_fails_closed(self) -> None:
        content = _content()
        content["surface_validation"]["surfaces"]["foundation"]["status"] = "fail"
        _counts, errors = self.module._evaluate(content, strict=False)
        self.assertTrue(
            any("does not match canonical source attribution" in item for item in errors),
            errors,
        )

    def test_fresh_collection_is_report_free_and_separate_from_current_application(self) -> None:
        report_paths = (
            ROOT / "reports" / "skill-content-audit.json",
            ROOT / "reports" / "skill-content-audit.md",
        )

        def hashes():
            return [hashlib.sha256(path.read_bytes()).hexdigest() for path in report_paths]

        before = hashes()
        auditor = self.module._load_auditor()
        with (
            mock.patch.object(self.module, "_load_auditor", return_value=auditor),
            mock.patch.object(
                auditor,
                "_collect_reference_content",
                wraps=auditor._collect_reference_content,
            ) as collect_reference,
            mock.patch.object(
                auditor,
                "_collect_semantic_content_with_application",
                side_effect=AssertionError("nonformal Reference validation consumed application state"),
            ) as collect_application,
        ):
            content = self.module._fresh_reference_content()
        collect_reference.assert_called_once_with()
        collect_application.assert_not_called()
        after = hashes()
        _counts, errors = self.module._evaluate(
            content,
            strict=False,
            validate_readability_sources=True,
        )
        self.assertEqual([], errors)
        self.assertEqual(before, after)

        _root, _reference, checked_in_application = (
            auditor._collect_semantic_content_with_application()
        )
        checked_in = json.loads(
            (
                ROOT
                / PANEL.panel_attestation.SEMANTIC_DISPOSITION_ATTESTATION_PATH
            ).read_text(encoding="utf-8")
        )
        self.assertEqual(2, checked_in["schema_version"])
        checked_in_target_ids = [
            finding["target_id"] for finding in checked_in["findings"]
        ]
        self.assertTrue(checked_in_target_ids)
        self.assertEqual(
            len(checked_in_target_ids),
            len(set(checked_in_target_ids)),
        )
        self.assertEqual(1, checked_in_application["schema_version"])
        if checked_in_application["status"] == "current":
            self.assertIsNone(checked_in_application["error"])
            self.assertEqual(
                len(checked_in_target_ids),
                checked_in_application["target_count"],
            )
            self.assertEqual(
                len(checked_in_target_ids),
                checked_in_application["applied_count"],
            )
        else:
            self.assertEqual("invalid", checked_in_application["status"])
            self.assertEqual(0, checked_in_application["target_count"])
            self.assertEqual(0, checked_in_application["applied_count"])
            self.assertEqual(
                "semantic-decision-application-invalid",
                checked_in_application["error"]["id"],
            )
            self.assertTrue(
                PANEL.attestation_currentness_drift(
                    PANEL.PanelReviewError(checked_in_application["error"]["message"])
                ),
                checked_in_application["error"]["message"],
            )
        self.assertEqual(
            0,
            checked_in_application["completed_rewrite_count"],
        )

        audit, compact = _current_semantic_compact_fixture(auditor)
        compact_value = json.loads(compact)
        expected_current_count = len(
            PANEL.prepare_semantic_disposition_packet(
                audit=PANEL._semantic_audit_for_axis_rereview(
                    audit, ["root", "reference"]
                ),
                review_id="reference-content-current-semantic-fixture-count",
                created_on="2026-08-13",
            )["semantic_targets"]
        )
        self.assertEqual(
            expected_current_count,
            len(compact_value["findings"]),
        )
        with tempfile.TemporaryDirectory() as raw:
            fixture_root = Path(raw)
            fixed = (
                fixture_root
                / PANEL.panel_attestation.SEMANTIC_DISPOSITION_ATTESTATION_PATH
            )
            fixed.parent.mkdir(parents=True)
            fixed.write_bytes(compact)
            # Only the synthetic positive case uses the closed fixture. The
            # live-source drift checks above keep every current candidate.
            with (
                mock.patch.object(PANEL, "ROOT", fixture_root),
                mock.patch.object(auditor, "_collect_root_content", return_value=copy.deepcopy(audit["root_content"])),
                mock.patch.object(auditor, "_collect_reference_content", return_value=copy.deepcopy(audit["reference_content"])),
            ):
                _root, _reference, application = (
                    auditor._collect_semantic_content_with_application()
                )
        self.assertEqual("current", application["status"])
        self.assertIsNone(application["error"])
        self.assertEqual(expected_current_count, application["target_count"])
        self.assertEqual(expected_current_count, application["applied_count"])
        self.assertEqual(0, application["completed_rewrite_count"])
        self.assertEqual(before, hashes())

    def test_android_intent_boundary_is_limited_to_untrusted_entry(self) -> None:
        path = (
            ROOT
            / "src/domain-extensions/android-platform-extension/references/"
            "components-permissions-and-background-contracts.md"
        )
        text = " ".join(path.read_text(encoding="utf-8").split())
        self.assertIn(
            "Load this Reference only when external Android entry or continued "
            "execution authority changes or is under explicit read-only "
            "assessment.",
            text,
        )
        self.assertIn(
            "Inventory Intent filters, App Links, custom schemes, exported "
            "components, caller-controlled extras, and the destination task/account.",
            text,
        )
        self.assertIn(
            "Default components to private; justify every exported surface and "
            "validate input before privileged work.",
            text,
        )
        self.assertNotIn(
            "Treat every Intent, deep link, and exported component as an "
            "external entry boundary",
            text,
        )

    def test_dbus_controls_are_split_by_contract_kind(self) -> None:
        path = (
            ROOT
            / "src/domain-extensions/linux-desktop-platform-extension/"
            "references/dbus-portal-and-session-integration-contracts.md"
        )
        text = " ".join(path.read_text(encoding="utf-8").split())
        for required in (
            "For D-Bus methods, validate arguments and caller authorization",
            "For D-Bus signals, validate payload and sender identity where "
            "available, and define subscription lifetime",
            "For D-Bus properties, define read/write authorization, value "
            "validation, change-notification and cache behavior, and object "
            "and session lifetime",
        ):
            with self.subTest(required=required):
                self.assertIn(required, text)
        self.assertNotIn(
            "Treat every D-Bus method, signal, and property as an IPC "
            "contract with input validation, authorization, timeout, "
            "cancellation, disconnect, and retry rules",
            text,
        )

    def test_powershell_mutation_and_repeat_proof_is_safely_scoped(self) -> None:
        path = (
            ROOT
            / "src/foundation/capabilities/powershell-professional-usage/"
            "references/remoting-provider-and-administration-contracts.md"
        )
        text = " ".join(path.read_text(encoding="utf-8").split())
        for required in (
            "Repeat-safety classification, desired-state predicate",
            "Real provider changes require an explicitly authorized, "
            "isolated, recoverable test provider",
            "run once from the authorized initial state and capture the "
            "resulting state. Run again from that post-first-run state",
            "a valid second run causes no unintended mutation and retains "
            "passing post-state checks",
            "For an intentionally non-idempotent operation, run it once to "
            "verify its effect and post-state. Rollback, compensation, or "
            "reconciliation proof replaces a second invocation",
        ):
            with self.subTest(required=required):
                self.assertIn(required, text)
        self.assertNotIn(
            "Run provider mutations against the real provider",
            text,
        )
        self.assertNotIn(
            "Execute administrative work twice from the same initial target "
            "state",
            text,
        )

    def test_swift_unowned_and_existential_probes_are_separated(self) -> None:
        path = (
            ROOT
            / "src/foundation/capabilities/swift-professional-usage/"
            "references/value-memory-and-type-contracts.md"
        )
        text = " ".join(path.read_text(encoding="utf-8").split())
        for required in (
            "choose `weak` for valid absence and `unowned` only when every "
            "affected reachable access is protected by a live-referent "
            "lifetime invariant",
            "exercise invalid lifetime only in an isolated expected-crash "
            "harness",
            "For other `unowned` uses, prove the lifetime invariant and "
            "teardown without deliberately dereferencing after deallocation",
            "Separately store the protocol existential and cross an "
            "associated-type boundary",
        ):
            with self.subTest(required=required):
                self.assertIn(required, text)
        self.assertNotIn(
            "Store the protocol existential, cross an associated-type "
            "boundary, and exercise the invalid lifetime of every `unowned` "
            "access",
            text,
        )

    def test_authentication_security_jwt_verifier_source_contract(self) -> None:
        path = (
            ROOT
            / "src/foundation/capabilities/authentication-security/references/evidence-patterns.md"
        )
        rows = [
            line
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.startswith("| JWT or opaque token validation |")
        ]
        self.assertEqual(1, len(rows))
        row = rows[0].casefold()
        groups = (
            (
                "JWT: configured algorithm allowlist",
                "bound to expected key types/keys",
                "issuer/audience/time checks",
                "trusted `kid`",
                "negatives for header-selected algorithm/key changes",
            ),
            (
                "Opaque/reference: provider introspection",
                "active/client/resource/scope/time",
                "cache",
                "failure behavior",
            ),
            (
                "Does not prove other consumers/providers share policy",
                "introspection availability",
            ),
        )
        for group in groups:
            expected = tuple(term.casefold() for term in group)
            with self.subTest(anchor=expected[0]):
                self.assertTrue(all(term in row for term in expected))
                without_anchor = row.replace(expected[0], "", 1)
                self.assertFalse(all(term in without_anchor for term in expected))

    def test_git_bisection_requires_scoped_evidence_and_checkout_recovery(self) -> None:
        root = ROOT / "src/foundation/capabilities/git-professional-usage"
        self.assertIn("Isolate a failure by bisecting", (root / "SKILL.md").read_text())
        evidence = " ".join((root / "references/evidence-patterns.md").read_text().split())
        for boundary, anchors in (
            ("safe checkout", ("authorized clean worktree", "no active bisect")),
            ("endpoints", ("good ancestor", "target failure", "git bisect start <bad> <good>")),
            ("endpoint cleanup", ("before starting bisect", "on early failure", "original checkout")),
            ("classification", ("bad for the target failure", "good for a confirmed pass")),
            ("uncertain signal", ("fluctuate", "git bisect skip", "unrelated failure prevents testing", "remaining candidates")),
            ("causality", ("relevant parents", "cannot establish the cause")),
            ("cleanup", ("interruption", "session you started", "git bisect reset", "HEAD, branch, index and worktree")),
        ):
            with self.subTest(boundary=boundary):
                for anchor in anchors:
                    self.assertIn(anchor, evidence)
        self.assertLess(evidence.index("before starting bisect"), evidence.index("git bisect start"))

    def test_background_transfer_evidence_preserves_identity_and_completion_order(self) -> None:
        references = ROOT / "src/domain-extensions/ios-ipados-platform-extension/references"
        name = "lifecycle-scenes-and-background-contracts"
        decision = " ".join((references / f"{name}.md").read_text().split())
        evidence = " ".join(
            (references / f"{name}-implementation-and-review-evidence.md").read_text().split()
        )
        carried, proof = evidence.split("## Implementation and Review Evidence")
        for term in ("session identifier", "task", "durable operation", "account"):
            self.assertIn(term, decision)
            self.assertIn(term, carried)
        for term in ("process loss", "duplicate event", "delay persistence",
                     "once on the main thread", "after event delivery and persistence"):
            self.assertIn(term, proof.casefold())

    def test_dto_field_names_follow_the_published_wire_contract(self) -> None:
        root = ROOT / "src/foundation/capabilities/dto-schema-design"
        rules = (root / "SKILL.md").read_text().partition("## High-Value Rules")[2]
        rules = rules.partition("## Anti-Patterns")[0]
        self.assertNotIn("Use `camelCase` for JSON/GraphQL", rules)
        for term in ("protocol", "published wire names", "field identifiers", "accepted input aliases",
                     "new names where the contract leaves a choice"):
            self.assertIn(term, rules.casefold())
        evidence = (root / "references/evidence-patterns.md").read_text()
        key_check = evidence.partition("## Changed DTO To Validation Map")[2].partition("```yaml")[0]
        for term in ("exact serialized keys", "account_id", "accountId", "decode", "aliases"):
            self.assertIn(term, key_check)

    def test_production_migration_requires_an_operator_beyond_design_and_readiness(self) -> None:
        root = ROOT / "src/foundation/capabilities"
        benchmarks = "references/benchmarks-and-patterns.md"
        checklist = "references/checklist.md"
        for owner, documents in (
            ("search-analytics-design", ("SKILL.md", benchmarks, checklist)),
            ("relational-database", (benchmarks, checklist)),
            ("kubernetes-gateway", (benchmarks,)),
            ("release-rollback", (benchmarks,)),
        ):
            for document in documents:
                with self.subTest(owner=owner, document=document):
                    text = " ".join((root / owner / document).read_text().split())
                    self.assertNotRegex(
                        text,
                        r"execution (?:assigned to|to|remains with) `(?:data-migration-design|delivery-release-gate)`"
                        r"|`(?:data-migration-design|delivery-release-gate)` owns? actual [^.]*execution",
                    )
                    self.assertIn("`data-migration-design`", text)
                    self.assertRegex(text, r"separately authorized operator [^.]*production")
                    if owner == "search-analytics-design":
                        for term in ("`delivery-release-gate`", "readiness", "`ai-product-extension`",
                                     "lifecycle acceptance", "backfill", "cutover", "deployment"):
                            self.assertIn(term, text)
                        if document == benchmarks:
                            self.assertIn("acceptance does not authorize deployment", text)

    def test_indexed_claims_have_reference_level_proof(self) -> None:
        for owner, reference, terms in (
            ("async-job-design", "checklist", ("expired lease", "older payload")),
            ("async-job-design", "evidence-patterns", ("queue saturation", "recovery")),
            ("degradation-circuit-breaking", "checklist", ("cancellation", "retries", "resources")),
            ("interaction-state-modeling", "checklist", ("optimistic", "rollback", "forbidden")),
            ("indexing-query-optimization", "checklist", ("n+1", "query count", "per request")),
            ("state-machine-modeling", "checklist", ("forbidden", "stored", "combinations")),
            ("transaction-consistency", "evidence-patterns", ("rollback", "earlier writes")),
        ):
            path = ROOT / "src/foundation/capabilities" / owner / "references" / f"{reference}.md"
            text = " ".join(path.read_text().casefold().split())
            with self.subTest(owner=owner, reference=reference):
                for term in terms:
                    self.assertIn(term, text)

    def test_n2_positive_and_negative_reference_conditions_are_complements(self) -> None:
        from validation_utils import load_yaml_file

        prof = {
            row["name"]: row
            for row in load_yaml_file(ROOT / "src/registry/professional-skills.yaml")["professional_skills"]
        }
        found = {
            row["name"]: row
            for row in load_yaml_file(ROOT / "src/registry/foundation-skills.yaml")["foundation_skills"]
        }
        dom = {
            row["name"]: row
            for row in load_yaml_file(ROOT / "src/registry/domain-skills.yaml")["domain_skills"]
        }
        cases = (
            (prof, "quality-test-gate", "references/test-output-and-gates.md", "artifact-provenance", "artifact-provenance"),
            (found, "interaction-state-modeling", "references/checklist.md", "partial success", "partial success"),
            (found, "interaction-state-modeling", "references/checklist.md", "forbidden states", "forbidden-state"),
            (found, "interaction-state-modeling", "references/checklist.md", "partial success", "awaits proof"),
            (found, "state-machine-modeling", "references/checklist.md", "forbidden states", "forbidden-state"),
            (found, "unit-testing", "references/checklist.md", "negative-proof", "forbidden-state"),
            (prof, "acceptance-criteria-builder", "references/evidence-patterns.md", "criteria-to-validation proof", "body evidence contract"),
            (prof, "change-documentation-gate", "references/evidence-patterns.md", "rendered/link/spec validation", "rendered/link/spec validation"),
            (found, "cache-design", "references/benchmarks-and-patterns.md", "invalidation", "invalidation timing"),
            (found, "cache-design", "references/benchmarks-and-patterns.md", "fallback", "settled"),
            (found, "cache-design", "references/benchmarks-and-patterns.md", "key scope", "key scope"),
            (found, "cache-design", "references/benchmarks-and-patterns.md", "freshness", "freshness"),
            (found, "cache-design", "references/benchmarks-and-patterns.md", "shared-edge", "shared-edge"),
            (found, "model-boundary-mapping", "references/checklist.md", "null semantics", "mapping semantics"),
            (found, "model-boundary-mapping", "references/checklist.md", "ownership", "ownership"),
            (found, "model-boundary-mapping", "references/checklist.md", "generated boundaries", "generated boundaries"),
            (found, "nosql-database", "references/checklist.md", "quotas", "quota"),
            (found, "nosql-database", "references/checklist.md", "access paths", "access paths"),
            (found, "nosql-database", "references/checklist.md", "capacity", "capacity"),
            (found, "transaction-consistency", "references/evidence-patterns.md", "rollback", "each claim"),
            (found, "cli-daemon-interface-design", "references/benchmarks-and-patterns.md", "grammar", "interface"),
            (found, "cli-daemon-interface-design", "references/benchmarks-and-patterns.md", "TTY", "interface"),
            (found, "tenant-isolation", "references/data-storage-cache-and-search-isolation.md", "cross-tenant negative evidence", "negative evidence covers affected surfaces"),
            (found, "tenant-isolation", "references/async-queue-and-execution-context-isolation.md", "cross-tenant negative evidence", "negative evidence covers affected surfaces"),
            (found, "tenant-isolation", "references/operations-telemetry-and-lifecycle-isolation.md", "cross-tenant negative evidence", "negative evidence covers affected surfaces"),
            (found, "logging-error-handling", "references/checklist.md", "redaction", "redaction"),
            (found, "logging-error-handling", "references/checklist.md", "audit", "audit"),
            (found, "logging-error-handling", "references/benchmarks-and-patterns.md", "correlation", "correlation"),
            (found, "logging-error-handling", "references/benchmarks-and-patterns.md", "redaction", "redaction"),
            (found, "logging-error-handling", "references/benchmarks-and-patterns.md", "error mapping", "error mapping"),
            (found, "logging-error-handling", "references/benchmarks-and-patterns.md", "fields", "fields"),
            (found, "logging-error-handling", "references/benchmarks-and-patterns.md", "levels", "levels"),
            (found, "logging-error-handling", "references/benchmarks-and-patterns.md", "client contract", "client contract"),
            (found, "java-jvm-professional-usage", "references/benchmarks-and-patterns.md", "advice reachability", "advice reachability"),
            (found, "java-jvm-professional-usage", "references/benchmarks-and-patterns.md", "null", "null"),
            (found, "java-jvm-professional-usage", "references/benchmarks-and-patterns.md", "type", "type"),
            (found, "java-jvm-professional-usage", "references/benchmarks-and-patterns.md", "scoped state", "scoped state"),
            (found, "java-jvm-professional-usage", "references/benchmarks-and-patterns.md", "interruption", "interruption"),
            (found, "java-jvm-professional-usage", "references/benchmarks-and-patterns.md", "executors", "executors"),
            (found, "degradation-circuit-breaking", "references/evidence-patterns.md", "resilience", "resilience"),
            (found, "async-job-design", "references/evidence-patterns.md", "failure-path", "failure-path"),
            (found, "form-validation-design", "references/checklist.md", "session protection", "session-protection"),
            (found, "skill-authoring-expert", "references/evidence-patterns.md", "deterministic positive and negative proof", "deterministic proof"),
            (found, "indexing-query-optimization", "references/evidence-patterns.md", "benchmark", "benchmark"),
            (dom, "android-platform-extension", "references/components-permissions-and-background-contracts.md", "exported-component permission", "explicit read-only assessment"),
            (dom, "android-platform-extension", "references/storage-and-keystore-contracts.md", "keystore", "explicit read-only assessment"),
            (dom, "ios-ipados-platform-extension", "references/entry-capabilities-and-entitlements-contracts.md", "entitlement", "explicit read-only assessment"),
            (dom, "ios-ipados-platform-extension", "references/data-keychain-and-extension-contracts.md", "keychain", "explicit read-only assessment"),
            (dom, "linux-desktop-platform-extension", "references/dbus-portal-and-session-integration-contracts.md", "portal", "explicit read-only assessment"),
            (dom, "linux-desktop-platform-extension", "references/desktop-entry-mime-and-keyring-contracts.md", "keyring", "explicit read-only assessment"),
            (dom, "android-platform-extension", "references/accessibility-representation-input-and-scaling.md", "talkback", "explicit read-only assessment"),
            (dom, "ios-ipados-platform-extension", "references/ui-form-factor-and-accessibility-contracts.md", "voiceover", "explicit read-only assessment"),
            (dom, "linux-desktop-platform-extension", "references/accessibility-platform-deltas.md", "AT-SPI", "explicit read-only assessment"),
        )
        for registry, owner, ref_path, load_term, skip_term in cases:
            with self.subTest(owner=owner, ref_path=ref_path, load_term=load_term):
                entry = next(
                    item for item in registry[owner]["reference_index"] if item["path"] == ref_path
                )
                self.assertIn(load_term.casefold(), entry["load_when"].casefold())
                self.assertIn(skip_term.casefold(), entry["do_not_load_when"].casefold())

        # Unchanged-claim proof references must not skip solely because nothing changed.
        for owner, ref_path in (
            ("accessibility-inclusive-design", "references/accessibility-verification-evidence.md"),
            ("web-platform-professional-usage", "references/browser-compatibility-and-verification-evidence.md"),
        ):
            with self.subTest(unchanged_claim_proof=(owner, ref_path)):
                entry = next(
                    item for item in found[owner]["reference_index"] if item["path"] == ref_path
                )
                self.assertNotIn("no changed", entry["do_not_load_when"].casefold())

        # Inline markdown prefaces on cache-design and tenant-isolation must agree with registry.
        cache_md = (
            ROOT / "src/foundation/capabilities/cache-design/references/benchmarks-and-patterns.md"
        ).read_text(encoding="utf-8").casefold()
        self.assertIn("invalidation timing", cache_md)
        self.assertIn("already settled", cache_md)
        for ref_name in (
            "data-storage-cache-and-search-isolation.md",
            "async-queue-and-execution-context-isolation.md",
            "operations-telemetry-and-lifecycle-isolation.md",
        ):
            tenant_md = (
                ROOT / "src/foundation/capabilities/tenant-isolation/references" / ref_name
            ).read_text(encoding="utf-8").casefold()
            self.assertIn("cross-tenant negative evidence", tenant_md)

        # Platform decision prefaces must permit explicit read-only assessment.
        for rel_path in (
            "src/domain-extensions/android-platform-extension/references/compatibility-packaging-and-performance-contracts.md",
            "src/domain-extensions/android-platform-extension/references/jetpack-compose-contracts.md",
            "src/domain-extensions/android-platform-extension/references/accessibility-representation-input-and-scaling.md",
            "src/domain-extensions/ios-ipados-platform-extension/references/ui-form-factor-and-accessibility-contracts.md",
            "src/domain-extensions/ios-ipados-platform-extension/references/compatibility-signing-and-distribution-contracts.md",
            "src/domain-extensions/linux-desktop-platform-extension/references/packaging-installation-and-update-contracts.md",
            "src/domain-extensions/linux-desktop-platform-extension/references/desktop-environment-input-and-localization-contracts.md",
            "src/domain-extensions/linux-desktop-platform-extension/references/accessibility-platform-deltas.md",
            "src/domain-extensions/android-platform-extension/references/components-permissions-and-background-contracts.md",
            "src/domain-extensions/android-platform-extension/references/storage-and-keystore-contracts.md",
            "src/domain-extensions/ios-ipados-platform-extension/references/lifecycle-scenes-and-background-contracts.md",
            "src/domain-extensions/ios-ipados-platform-extension/references/entry-capabilities-and-entitlements-contracts.md",
            "src/domain-extensions/ios-ipados-platform-extension/references/data-keychain-and-extension-contracts.md",
        ):
            ref_md = " ".join((ROOT / rel_path).read_text(encoding="utf-8").split()).casefold()
            self.assertIn("explicit read-only assessment", ref_md)

        # Professional references/index.md files must close P2-3 overlaps cleanly.
        index_checks = (
            ("delivery-release-gate", "references/release-evidence-patterns.md", "artifact proof"),
            ("domain-impact-modeler", "business-invariant-evidence.md", "forbidden-state"),
            ("change-intake-compiler", "references/evidence-patterns.md", "raw-input-to-field mapping"),
            ("change-documentation-gate", "references/evidence-patterns.md", "rendered/link/spec validation"),
            ("change-documentation-gate", "references/evidence-patterns.md", "consumer-impact proof"),
            ("data-middleware-change-builder", "references/evidence-patterns.md", "artifact"),
            ("reliability-observability-gate", "references/evidence-patterns.md", "artifact"),
            ("security-privacy-gate", "references/evidence-patterns.md", "scanner"),
        )
        for owner, ref_needle, skip_term in index_checks:
            with self.subTest(index_owner=owner, ref_needle=ref_needle, skip_term=skip_term):
                idx_lines = (
                    ROOT / "src/professional-skills" / owner / "references/index.md"
                ).read_text(encoding="utf-8").splitlines()
                row = next(line for line in idx_lines if ref_needle in line)
                skip_col = row.split("|")[3].casefold()
                self.assertIn(skip_term.casefold(), skip_col)

    def test_p2_3_professional_registry_load_skip_complements(self) -> None:
        from validation_utils import load_yaml_file

        prof = {
            row["name"]: row
            for row in load_yaml_file(ROOT / "src/registry/professional-skills.yaml")["professional_skills"]
        }
        cases = (
            ("delivery-release-gate", "references/release-evidence-patterns.md", "artifact proof", "artifact proof"),
            ("domain-impact-modeler", "references/business-invariant-evidence.md", "forbidden outcomes", "forbidden-state"),
            ("change-intake-compiler", "references/evidence-patterns.md", "raw-input-to-field mapping", "raw-input-to-field mapping"),
            ("change-documentation-gate", "references/evidence-patterns.md", "consumer-impact proof", "consumer-impact proof"),
            ("data-middleware-change-builder", "references/evidence-patterns.md", "artifacts", "artifact"),
            ("reliability-observability-gate", "references/evidence-patterns.md", "artifacts", "artifact"),
            ("security-privacy-gate", "references/evidence-patterns.md", "scanner", "scanner"),
            ("library-tool-product-builder", "references/artifact-consumer-verification.md", "external consumer proof", "external consumer proof"),
            ("frontend-change-builder", "references/frontend-quality-and-validation-evidence.md", "state, testability", "state, testability"),
        )
        for owner, ref_path, load_term, skip_term in cases:
            with self.subTest(owner=owner, ref_path=ref_path):
                entry = next(
                    item for item in prof[owner]["reference_index"] if item["path"] == ref_path
                )
                self.assertIn(load_term.casefold(), entry["load_when"].casefold())
                self.assertIn(skip_term.casefold(), entry["do_not_load_when"].casefold())


if __name__ == "__main__":
    unittest.main()
