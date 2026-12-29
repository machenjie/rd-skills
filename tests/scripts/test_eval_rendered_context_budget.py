from __future__ import annotations

import importlib.util
import copy
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "eval-rendered-context-budget.py"
TEST_TIMEOUT_CLASS = "source-validation"
FULL_TEST_RESOURCE_CLASS = "heavy-tokenizer"


def _load_module():
    scripts_dir = str(ROOT / "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    spec = importlib.util.spec_from_file_location(
        "eval_rendered_context_budget_tests",
        SCRIPT,
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


EVAL = _load_module()
SOURCE_ROOT = ROOT
FOCUS_BASELINE_REF = "3e3c54aa108ea23287ad2b752a4b36c73486643f"
FOCUS_BASELINE_SHA256 = (
    "85e4090f5f3f59be900af0e0ec288d68bb448c3c7a7ad69bd87bec887b4a6b2a"
)


def _load_built_link_validator():
    path = ROOT / "scripts/validate-built-skill-reference-links.py"
    spec = importlib.util.spec_from_file_location(
        "eval_rendered_built_link_validator_tests", path
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


BUILT_LINK_VALIDATOR = _load_built_link_validator()

import build as BUILD  # noqa: E402
import validation_utils as VALIDATION  # noqa: E402

from fixture_capsule_contract import (
    FixtureCapsuleError,
    runtime_layer3_reference_path,
    validate_and_render_fixture_capsule,
)


def _build_runtime_subject(subject: Path) -> None:
    for relative in ("src", "scripts", "evals", "reports", "tests"):
        shutil.copytree(
            SOURCE_ROOT / relative,
            subject / relative,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"),
        )
    shutil.copy2(SOURCE_ROOT / "pyproject.toml", subject / "pyproject.toml")

    build_source_root = BUILD.ROOT

    def rebased(path: Path) -> Path:
        return subject / path.relative_to(build_source_root)

    with mock.patch.multiple(
        BUILD,
        ROOT=subject,
        SRC_DIR=rebased(BUILD.SRC_DIR),
        REGISTRY_DIR=rebased(BUILD.REGISTRY_DIR),
        DIST_DIR=subject / "dist",
        UNIVERSAL_SKILLS_ROOT=rebased(BUILD.UNIVERSAL_SKILLS_ROOT),
        OPENAI_ZIP_DIR=rebased(BUILD.OPENAI_ZIP_DIR),
        CONTROL_PROMPT_SOURCE=rebased(BUILD.CONTROL_PROMPT_SOURCE),
        CORE_CONTRACTS_PATH=rebased(BUILD.CORE_CONTRACTS_PATH),
        LAYER_SOURCE_ROOTS={
            layer: rebased(path)
            for layer, path in BUILD.LAYER_SOURCE_ROOTS.items()
        },
        AGENT_SKILL_ROOTS=tuple(rebased(path) for path in BUILD.AGENT_SKILL_ROOTS),
    ):
        result = BUILD.build_profile(BUILD.RUNTIME_PROFILE)
    if result["top_level_count"] != 28 or {p.stem for p in (subject / "dist/universal/skills/recommended/engineering-control-plane/references").glob("*-agent.md")} != {"main-control-agent"}:
        raise AssertionError(f"temporary Runtime build is incomplete: {result}")


def _focus_baseline_document() -> dict[str, object]:
    result = subprocess.run(
        [
            "git",
            "show",
            f"{FOCUS_BASELINE_REF}:evals/agent-light-trajectories/cases.yaml",
        ],
        cwd=SOURCE_ROOT,
        text=True,
        capture_output=True,
        check=True,
    )
    document = json.loads(result.stdout)
    cases = document["task_focus_cases"]
    canonical = json.dumps(
        cases,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    if hashlib.sha256(canonical.encode("utf-8")).hexdigest() != FOCUS_BASELINE_SHA256:
        raise AssertionError("branch-independent task-focus baseline is stale")
    return {"task_focus_cases": cases}


def setUpModule() -> None:
    global ROOT
    runtime = tempfile.TemporaryDirectory(
        prefix=".rendered-context-subject-",
    )
    subject = Path(runtime.name).resolve()
    if subject.resolve().is_relative_to(SOURCE_ROOT.resolve()):
        runtime.cleanup()
        raise AssertionError("temporary Runtime subject must be outside the repository")
    evaluation_context = None
    try:
        _build_runtime_subject(subject)
        lightweight = subprocess.run(
            [
                sys.executable,
                "scripts/eval-agent-lightweight.py",
                "--reports-dir",
                str(subject / "reports"),
            ],
            cwd=subject,
            text=True,
            capture_output=True,
            check=False,
        )
        if lightweight.returncode != 0:
            raise AssertionError(
                "temporary lightweight prerequisite failed:\n"
                f"stdout:\n{lightweight.stdout}\n"
                f"stderr:\n{lightweight.stderr}"
            )
        evaluation_context = EVAL._subject_configuration(
            subject,
            subject / "evals/agent-light-trajectories/cases.yaml",
            subject / "reports/hookless-control-plane-eval.json",
        )
        evaluation_context.__enter__()
        ROOT = subject
    except BaseException:
        if evaluation_context is not None:
            evaluation_context.__exit__(*sys.exc_info())
        runtime.cleanup()
        raise

    def cleanup() -> None:
        global ROOT
        RenderedContextBudgetTests._rendered_report_cache = None
        ROOT = SOURCE_ROOT
        evaluation_context.__exit__(None, None, None)
        runtime.cleanup()

    unittest.addModuleCleanup(cleanup)


AUTHORITATIVE_DAG_INPUTS = [
    "Accepted, artifact-reviewed authoritative Task DAG and downstream "
    "Task Capsule",
    "Current source, tests, routed Professional Skill, and named Layer 3 "
    "guidance",
]
AUTHORITATIVE_DAG_EVIDENCE_BY_CASE = {
    "isolated-write-parallel-contract": (
        "Accepted, artifact-reviewed authoritative Task DAG selects three "
        "downstream integration tasks and final review."
    ),
    "shared-workspace-serial-write": (
        "Accepted, artifact-reviewed authoritative Task DAG selects two "
        "serialized downstream tasks and final review."
    ),
}
AUTHORITATIVE_DAG_NODES = {
    ("isolated-write-parallel-contract", 2): (
        "implementation-task",
        "Accepted authoritative Task DAG node and engineering-artifact-review "
        "pass.",
    ),
    ("isolated-write-parallel-contract", 3): (
        "implementation-task",
        "Accepted authoritative Task DAG node and engineering-artifact-review "
        "pass.",
    ),
    ("isolated-write-parallel-contract", 20): (
        "integration-task",
        "Completed authoritative Task DAG predecessor outputs and their "
        "current evidence.",
    ),
    ("shared-workspace-serial-write", 2): (
        "implementation-task",
        "Accepted authoritative Task DAG node and engineering-artifact-review "
        "pass.",
    ),
    ("shared-workspace-serial-write", 12): (
        "implementation-task",
        "Accepted authoritative Task DAG dependency plus completed predecessor "
        "output and current evidence.",
    ),
}

_DOMINANCE_MEMBER_KINDS = (
    "professional",
    "layer3",
    "active_reference",
)


def _dominance_membership_sha256(members: list[str]) -> str:
    return hashlib.sha256(
        json.dumps(
            members,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()


def _dominance_member_maxima(
    records: object,
    *,
    member_kind: str,
    placement: str,
) -> dict[str, int]:
    if not isinstance(records, list):
        raise ValueError(f"{placement} {member_kind} records are invalid")
    maxima: dict[str, int] = {}
    ordered_members: list[str] = []
    expected_fields = (
        {
            "member",
            "maximum_tokens",
            "canonical_reduction_key_sha256",
            "render_signature_sha256",
        }
        if placement == "frontier"
        else {"member", "maximum_tokens"}
    )
    for record in records:
        if not isinstance(record, dict) or set(record) != expected_fields:
            raise ValueError(f"{placement} {member_kind} witness schema is invalid")
        member = record.get("member")
        maximum_tokens = record.get("maximum_tokens")
        if not isinstance(member, str) or not member:
            raise ValueError(f"{placement} {member_kind} member is invalid")
        if (
            not isinstance(maximum_tokens, int)
            or isinstance(maximum_tokens, bool)
            or maximum_tokens < 0
        ):
            raise ValueError(f"{placement} {member_kind} maximum is invalid")
        if member in maxima:
            raise ValueError(f"{placement} {member_kind} duplicate member")
        if placement == "frontier" and any(
            re.fullmatch(r"[0-9a-f]{64}", str(record[field])) is None
            for field in (
                "canonical_reduction_key_sha256",
                "render_signature_sha256",
            )
        ):
            raise ValueError(f"{placement} {member_kind} witness hash is invalid")
        ordered_members.append(member)
        maxima[member] = maximum_tokens
    if ordered_members != sorted(ordered_members):
        raise ValueError(f"{placement} {member_kind} members are not sorted")
    return maxima


def _reconstruct_budget_dominance_relation(row: object) -> dict[str, object]:
    if not isinstance(row, dict):
        raise ValueError("dominance budget row is invalid")
    soft_target = row.get("soft_target")
    if not isinstance(soft_target, int) or isinstance(soft_target, bool):
        raise ValueError("dominance soft target is invalid")
    frontier_counts = row.get("frontier_counts")
    outside_counts = row.get("outside_counts")
    frontier_witnesses = row.get("frontier_witnesses")
    outside = row.get("outside")
    for name, value in (
        ("frontier_counts", frontier_counts),
        ("outside_counts", outside_counts),
        ("frontier_witnesses", frontier_witnesses),
        ("outside", outside),
    ):
        if not isinstance(value, dict) or set(value) != set(_DOMINANCE_MEMBER_KINDS):
            raise ValueError(f"dominance {name} member set is invalid")

    frontier: dict[str, list[str]] = {}
    safe_complement: dict[str, list[str]] = {}
    universe: dict[str, list[str]] = {}
    maxima: dict[str, dict[str, int]] = {}
    for member_kind in _DOMINANCE_MEMBER_KINDS:
        frontier_maxima = _dominance_member_maxima(
            frontier_witnesses[member_kind],
            member_kind=member_kind,
            placement="frontier",
        )
        outside_maxima = _dominance_member_maxima(
            outside[member_kind],
            member_kind=member_kind,
            placement="outside",
        )
        if frontier_counts[member_kind] != len(frontier_maxima):
            raise ValueError(f"frontier {member_kind} count mismatch")
        if outside_counts[member_kind] != len(outside_maxima):
            raise ValueError(f"outside {member_kind} count mismatch")
        overlap = set(frontier_maxima) & set(outside_maxima)
        if overlap:
            raise ValueError(f"{member_kind} duplicate member across placements")
        if any(value <= soft_target for value in frontier_maxima.values()):
            raise ValueError(f"frontier {member_kind} member is on the wrong side")
        if any(value > soft_target for value in outside_maxima.values()):
            raise ValueError(f"outside {member_kind} member is on the wrong side")
        combined = {**frontier_maxima, **outside_maxima}
        frontier[member_kind] = sorted(frontier_maxima)
        safe_complement[member_kind] = sorted(outside_maxima)
        universe[member_kind] = sorted(combined)
        maxima[member_kind] = combined
    return {
        "soft_target": soft_target,
        "frontier": frontier,
        "safe_complement": safe_complement,
        "universe": universe,
        "maxima": maxima,
    }


def _reconstruct_global_dominance_relation(
    task_relation: object,
    review_relation: object,
    projected: object,
) -> dict[str, object]:
    if not isinstance(task_relation, dict) or not isinstance(review_relation, dict):
        raise ValueError("budget dominance relation is invalid")
    if not isinstance(projected, dict):
        raise ValueError("global dominance projection is invalid")
    expected_projection_fields = {
        "frontier_counts",
        "frontier",
        "safe_complement_counts",
        "safe_complement",
    }
    if set(projected) != expected_projection_fields:
        raise ValueError("global dominance projection schema is invalid")
    for field in expected_projection_fields:
        value = projected[field]
        if not isinstance(value, dict) or set(value) != set(_DOMINANCE_MEMBER_KINDS):
            raise ValueError(f"global {field} member set is invalid")

    reconstructed_frontier: dict[str, list[str]] = {}
    reconstructed_complement: dict[str, list[str]] = {}
    reconstructed_universe: dict[str, list[str]] = {}
    projected_digests: dict[str, str] = {}
    reconstructed_digests: dict[str, str] = {}
    for member_kind in _DOMINANCE_MEMBER_KINDS:
        universe = sorted(
            set(task_relation["universe"][member_kind])
            | set(review_relation["universe"][member_kind])
        )
        frontier = sorted(
            set(task_relation["frontier"][member_kind])
            | set(review_relation["frontier"][member_kind])
        )
        complement = sorted(set(universe) - set(frontier))
        projected_frontier = projected["frontier"][member_kind]
        projected_complement = projected["safe_complement"][member_kind]
        if not isinstance(projected_frontier, list) or not isinstance(
            projected_complement, list
        ):
            raise ValueError(f"global {member_kind} lists are invalid")
        if projected_frontier != sorted(projected_frontier) or projected_complement != sorted(
            projected_complement
        ):
            raise ValueError(f"global {member_kind} lists are not sorted")
        if len(projected_frontier) != len(set(projected_frontier)) or len(
            projected_complement
        ) != len(set(projected_complement)):
            raise ValueError(f"global {member_kind} list contains duplicate member")
        if projected["frontier_counts"][member_kind] != len(projected_frontier):
            raise ValueError(f"global frontier {member_kind} count mismatch")
        if projected["safe_complement_counts"][member_kind] != len(
            projected_complement
        ):
            raise ValueError(f"global complement {member_kind} count mismatch")
        if set(projected_frontier) & set(projected_complement):
            raise ValueError(f"global {member_kind} overlap")
        if set(projected_frontier) | set(projected_complement) != set(universe):
            raise ValueError(f"global {member_kind} is nonexhaustive")
        reconstructed_frontier[member_kind] = frontier
        reconstructed_complement[member_kind] = complement
        reconstructed_universe[member_kind] = universe
        for placement, expected, actual in (
            ("frontier", frontier, projected_frontier),
            ("safe_complement", complement, projected_complement),
        ):
            key = f"{placement}_{member_kind}"
            reconstructed_digests[key] = _dominance_membership_sha256(expected)
            projected_digests[key] = _dominance_membership_sha256(actual)
    if projected_digests != reconstructed_digests:
        raise ValueError("global membership digest/list mismatch")
    return {
        "frontier": reconstructed_frontier,
        "safe_complement": reconstructed_complement,
        "universe": reconstructed_universe,
        "membership_sha256": reconstructed_digests,
    }


class RenderedContextBudgetTests(unittest.TestCase):
    def test_simulated_host_is_checkout_stable_and_reads_actual_subject_assets(self) -> None:
        def evaluate():
            with mock.patch.object(EVAL, '_evaluate_admissible_context_compositions', return_value={'errors': []}), mock.patch.object(
                EVAL, '_budget_governance_report', return_value={'conformance_failures': []}
            ):
                return EVAL.evaluate()

        first = evaluate()
        with tempfile.TemporaryDirectory() as temporary:
            second_root = Path(temporary) / 'another-long-checkout-location' / 'subject'
            for relative in ('src', 'dist', 'evals/agent-light-trajectories'):
                shutil.copytree(ROOT / relative, second_root / relative)
            lightweight = second_root / 'reports/hookless-control-plane-eval.json'
            lightweight.parent.mkdir(parents=True)
            shutil.copy2(EVAL.LIGHTWEIGHT_REPORT, lightweight)
            fixtures = second_root / 'evals/agent-light-trajectories/cases.yaml'
            with EVAL._subject_configuration(second_root, fixtures, lightweight):
                second = evaluate()
                self.assertEqual(first['component_catalog'], second['component_catalog'])
                self.assertEqual(first['cases'], second['cases'])
                self.assertEqual('simulated-installed-host', second['assignment_host']['scope'])
                # The simulated locator cannot mask missing or escaped actual bodies.
                missing = second_root / 'dist/universal/skills/recommended/delivery-release-gate/references/layer3/release-rollback/references/evidence-patterns.md'
                missing.unlink()
                rejected = evaluate()
                self.assertEqual('fail', rejected['status'])
                self.assertTrue(any('evidence-patterns.md.path is a missing regular file' in error for error in rejected['errors']), rejected['errors'])
                document = json.loads(fixtures.read_text())
                case = next(row for row in document['cases'] if row['id'] == 'release-rollback')
                case['steps'][0]['layer3_references'] = ['../outside.md']
                fixtures.write_text(json.dumps(document))
                rejected = evaluate()
                self.assertEqual('fail', rejected['status'])
                self.assertTrue(any('exact nested Layer 3 Reference' in error for error in rejected['errors']))

    def _assert_reference_bodies(self, step, components):
        # Assert the fixture's exact paths per owner, not just a combined count.
        root = Path(next(item["path"] for item in components if item["kind"] == "primary_skill")).parent
        expected_l3_refs = step.get("layer3_references")
        if expected_l3_refs is None and isinstance(step.get("layer3_references_by_owner"), dict):
            expected_l3_refs = [
                p
                for refs in step["layer3_references_by_owner"].values()
                if isinstance(refs, list)
                for p in refs
            ]
        for expected_refs, kinds in (
            (step.get("professional_references") or [], {"targeted_reference", "mode_reference"}),
            (expected_l3_refs or [], {"layer3_reference"}),
        ):
            self.assertCountEqual(
                expected_refs,
                [Path(item["path"]).relative_to(root).as_posix()
                 for item in components if item["kind"] in kinds],
            )

    def test_evaluator_preserves_reference_tristate_and_accounts_for_owner_indexes(self) -> None:
        document = json.loads(EVAL.FIXTURES.read_text(encoding="utf-8"))
        case = next(case for case in document["cases"] if case["id"] == "data-migration")
        original = copy.deepcopy(case["steps"][0])
        original.pop("layer3_references_by_owner", None)
        named = (['references/checklist.md'], original['layer3_references'])
        states = [(None, None), ([], []), named, (None, named[1]),
                  (named[0], None), ([], None), (None, [])]
        steps = []
        for professional, layer3 in states:
            step = copy.deepcopy(original)
            step.update(professional_references=professional, layer3_references=layer3)
            steps.append(step)
        # Per-owner settled empty [] settles the remaining owners cleanly.
        per_owner_settled = copy.deepcopy(original)
        per_owner_settled.update(
            professional_references=named[0],
            layer3_references=named[1],
            layer3_references_by_owner={
                "data-migration-design": [],
                "transaction-consistency": list(named[1]),
                "release-rollback": [],
            },
        )
        steps.append(per_owner_settled)
        missing = copy.deepcopy(original)
        missing.pop('professional_references'); missing.pop('layer3_references')
        steps.append(missing)
        absent = copy.deepcopy(missing)
        absent.pop("layer3_skills")
        # Exact layer3_references=[] while layer3_skills is unresolved is a selection conflict.
        with self.assertRaises(EVAL.FixtureCapsuleError):
            EVAL.validate_and_render_fixture_capsule(
                dict(original, layer3_skills=None, layer3_references=[], professional_references=named[0])
            )
        steps.extend([absent, dict(original, layer3_skills=None, layer3_references=None,
                                   professional_references=named[0]),
                      dict(missing, layer3_skills=[])])
        case['steps'] = steps
        with tempfile.TemporaryDirectory() as temporary:
            fixture = Path(temporary) / 'references.json'
            fixture.write_text(json.dumps(document), encoding='utf-8')
            # The real dispatch reader, file resolution, measurements, report and
            # aggregate run; unrelated exhaustive dominance and budget policy do not.
            with mock.patch.object(EVAL, 'FIXTURES', fixture), mock.patch.object(
                EVAL, '_evaluate_admissible_context_compositions', return_value={'errors': []}
            ), mock.patch.object(EVAL, '_budget_governance_report', return_value={'conformance_failures': []}):
                report = EVAL.evaluate()
        measured = next(case for case in report['cases'] if case['id'] == 'data-migration')['measurements']
        catalog = {item['id']: item for item in report['component_catalog']}
        self.assertEqual(len(steps) * len(EVAL.HOST_PROMPT_ROOTS), len(measured))
        for measurement in measured:
            step = steps[measurement['step']]
            expected_owners = ([step['primary_skill']] if step.get('professional_references') is None else [])
            l3_refs = step.get('layer3_references')
            by_owner = step.get('layer3_references_by_owner')
            if by_owner is not None:
                for owner in step.get('layer3_skills') or []:
                    if owner not in by_owner or by_owner[owner] is None:
                        expected_owners.append(owner)
            elif l3_refs is None:
                expected_owners.extend(step.get('layer3_skills') or [])
            elif l3_refs:
                covered = {Path(p).parts[2] for p in l3_refs}
                expected_owners.extend(owner for owner in (step.get('layer3_skills') or []) if owner not in covered)
            components = [catalog[component_id] for component_id in measurement['component_ids']]
            indexes = [item for item in components if item['kind'] == 'reference_index']
            self.assertEqual(expected_owners, measurement['unresolved_reference_owners'])
            self.assertEqual(expected_owners, [Path(item['path']).stem for item in indexes])
            self.assertTrue(all(item['tokens'] > 0 for item in indexes))
            self.assertEqual(step.get('professional_references'), measurement['professional_references'])
            self.assertEqual(step.get('layer3_references'), measurement['layer3_references'])
            unresolved = step.get('layer3_skills') is None
            selectors = [item for item in components if item['kind'] == 'layer3_selector']
            self.assertEqual(step.get('layer3_skills'), measurement['layer3_skills'])
            self.assertEqual(int(unresolved), len(selectors))
            if unresolved:
                self.assertGreater(selectors[0]['tokens'], 0)
                self.assertTrue(selectors[0]['path'].endswith('/references/runtime/selector.json'))
                self.assertNotIn("Layer 3 exact: []", validate_and_render_fixture_capsule(step))
            self.assertEqual(not unresolved and not expected_owners, measurement['reference_selection_complete'])
            self._assert_reference_bodies(step, components)
        self.assertEqual('fail', report['status'])
        self.assertTrue(any('Reference body selection remains unresolved' in error for error in report['errors']))
        self.assertTrue(any('Layer 3 selection remains unresolved' in error for error in report['errors']))

    def test_worker_context_preserves_assigned_knowledge_and_consumption_rules(self) -> None:
        captures = []
        measure = EVAL._measure_context
        fixtures = json.loads(EVAL.FIXTURES.read_text(encoding="utf-8"))
        assignments = {
            f"fixture:{case['id']}:step:{index}:canonical-capsule": step
            for case in fixtures["cases"]
            for index, step in enumerate(case["steps"]) if step.get("action") == "dispatch"
        }

        def capture(components, **kwargs):
            result = measure(components, **kwargs)
            if components[0]["kind"] == "worker_prompt" and any(
                component["kind"] == "dispatch_capsule" for component in components
            ):
                captures.append((components, result))
            return result

        # Use real fixture compositions and built content. This proves static
        # delivery, not live consumption, reload behavior, or a Skill tool call.
        with mock.patch.object(EVAL, "_measure_context", side_effect=capture), mock.patch.object(
            EVAL, "_evaluate_admissible_context_compositions", side_effect=StopIteration
        ):
            with self.assertRaises(StopIteration):
                EVAL.evaluate()

        covered = set()
        seen = []
        for components, measurement in captures:
            with self.subTest(host=measurement["host"], role=measurement["role"]):
                profile_text = components[0]["_text"]
                self.assertTrue(components[0]["path"].endswith(
                    f"/{measurement['primary_skill']}/references/{measurement['role']}.md"
                ))
                self.assertIn("If assigned, inherit Primary, Layer 3 and Host paths without rerouting", profile_text)
                reuse_rule = (
                    "Reuse supplied content. A path, summary, receipt or another Agent's read"
                    if measurement["role"] == "task-agent"
                    else "Reuse supplied content; path, summary, receipt, or another Agent's read"
                )
                self.assertIn(
                    reuse_rule + " does not prove local body availability. "
                    "Load missing assets when relevant without catalog preload.",
                    profile_text,
                )
                self.assertIn("including []", profile_text)
                self.assertIn("When standalone, Main means this session", profile_text)
                capsule = next(item for item in components if item["kind"] == "dispatch_capsule")
                assignment = capsule["_text"]
                expected = assignments[capsule["path"]]
                seen.append((measurement["host"], capsule["path"]))
                self.assertEqual(expected["profile"], measurement["role"])
                self.assertEqual(expected["primary_skill"], measurement["primary_skill"])
                self.assertEqual(1, assignment.count(f"Role: {measurement['role']}\n"))
                self.assertNotRegex(assignment, r"(?:analysis|task|review)-agent\.md")
                self.assertIn("Layer 3 exact:", assignment)
                self.assertIn("Return selection-changing evidence to your coordinator", profile_text)
                primary = [item for item in components if item["kind"] == "primary_skill"]
                self.assertEqual(1, len(primary))
                self.assertIn(
                    f"Primary Professional Skill: {EVAL.FIXTURE_HOST_SKILLS_ROOT / measurement['primary_skill'] / 'SKILL.md'}",
                    assignment,
                )
                self.assertTrue(primary[0]["path"].endswith(
                    f"/{measurement['primary_skill']}/SKILL.md"
                ))
                layer3 = [item for item in components if item["kind"] == "layer3"]
                self.assertEqual(expected.get("layer3_skills", []), measurement["layer3_skills"])
                self.assertEqual(measurement["layer3_skills"], [
                    Path(item["path"]).stem for item in layer3
                ])
                professional_root = EVAL.ROOT / Path(primary[0]["path"]).parent
                self.assertTrue((professional_root / "SKILL.md").is_file())
                for item in layer3:
                    asset = EVAL.ROOT / item["path"]
                    self.assertTrue(asset.is_file())
                    self.assertTrue(asset.is_relative_to(professional_root))
                self._assert_reference_bodies(expected, components)
                for item in components:
                    if item["kind"] == "dispatch_capsule":
                        continue
                    asset = EVAL.ROOT / item["path"]
                    self.assertEqual(asset.read_text(encoding="utf-8"), item["_text"], item["path"])
                    if item["kind"] != "worker_prompt":
                        relative = asset.relative_to(professional_root)
                        self.assertIn(str(EVAL.FIXTURE_HOST_SKILLS_ROOT / measurement["primary_skill"] / relative), assignment)
                knowledge_paths = [item["path"] for item in [*primary, *layer3]]
                self.assertEqual(len(knowledge_paths), len(set(knowledge_paths)))
                covered.add((measurement["role"], bool(layer3)))
        self.assertCountEqual(seen, [(host, path) for host in EVAL.HOST_PROMPT_ROOTS for path in assignments])
        self.assertTrue({
            ("analysis-agent", False),
            ("analysis-agent", True),
            ("task-agent", False),
            ("task-agent", True),
            ("review-agent", False),
        } <= covered, covered)

    def test_metadata_only_dispatch_renders_without_business_mode(self) -> None:
        measurements = []
        measure = EVAL._measure_context

        def capture(components, **kwargs):
            result = measure(components, **kwargs)
            if any(
                component["path"] == (
                    "fixture:dispatch-only-host-routing-asset-read:step:0:canonical-capsule"
                )
                for component in components
            ):
                measurements.append(result)
            return result

        # Render the real fixtures and artifacts; the unrelated exhaustive
        # combination phase is covered separately by the full budget gate.
        with mock.patch.object(EVAL, "_measure_context", side_effect=capture), mock.patch.object(
            EVAL, "_evaluate_admissible_context_compositions", side_effect=StopIteration
        ):
            with self.assertRaises(StopIteration):
                EVAL.evaluate()

        self.assertEqual(len(EVAL.HOST_PROMPT_ROOTS), len(measurements))
        for measurement in measurements:
            self.assertEqual("analysis-agent", measurement["role"])
            self.assertIsNone(measurement["mode"])
            self.assertEqual([], measurement["layer3_skills"])
            self.assertEqual([], measurement["professional_references"])

    def _assert_canonical_runtime_receipt(self, receipt: dict[str, object]) -> None:
        manifest = json.loads(
            (
                ROOT
                / "dist/universal/skills/recommended/"
                / ".changeforge-build-manifest.json"
            ).read_text(encoding="utf-8")
        )
        self.assertEqual(
            EVAL.runtime_asset_build_identity(
                manifest["authoritative_build_inputs"]["sha256"]
            ),
            receipt["build"],
        )
        self.assertEqual([], EVAL.layer3_selector_runtime_selection_receipt_errors(
            receipt, expected_owner=receipt["selection_owner"], expected_profile=receipt["profile"],
            expected_professional=receipt["professional_skill"], expected_selection_kind=receipt["selection_kind"],
            expected_selected_layer3=receipt["selected_layer3"], expected_build_identity=receipt["build"],
        ))

    def _assert_semantic_budget_witness(
        self,
        components: list[dict[str, object]],
        *,
        budget_class: str,
        expected_components: list[tuple[str, str]],
    ) -> dict[str, object]:
        self.assertEqual(
            expected_components,
            [(str(item["kind"]), str(item["path"])) for item in components],
        )
        self.assertTrue(all(str(item["_text"]).strip() for item in components))
        measurement = EVAL._measure_context(
            components,
            budget_class=budget_class,
        )
        self.assertEqual(
            sum(int(item["tokens"]) for item in components),
            measurement["sum_component_tokens"],
        )
        self.assertEqual(
            EVAL.count_o200k_base_tokens(
                "\n\n".join(str(item["_text"]).rstrip() for item in components)
            ),
            measurement["total_tokens"],
        )
        limits = EVAL.CONTEXT_BUDGET_LIMITS[budget_class]
        self.assertEqual(limits["soft_target"], measurement["soft_target"])
        self.assertEqual(limits["hard_ceiling"], measurement["hard_ceiling"])
        self.assertTrue(measurement["within_hard_ceiling"])
        self.assertLessEqual(measurement["total_tokens"], limits["hard_ceiling"])
        return measurement

    @staticmethod
    def _native_dispatch_probe() -> tuple[dict[str, object], dict[str, object]]:
        document = json.loads(EVAL.FIXTURES.read_text(encoding="utf-8"))
        case = copy.deepcopy(
            next(item for item in document["cases"] if item["id"] == "single-module-feature")
        )
        runtime_manifest = json.loads(
            (
                ROOT
                / "dist/universal/skills"
                / EVAL.RUNTIME_NAME
                / ".changeforge-build-manifest.json"
            ).read_text(encoding="utf-8")
        )
        return case, runtime_manifest

    @staticmethod
    def _copy_native_dispatch_subject(
        target: Path, primary: str, step: dict[str, object]
    ) -> None:
        for host, relative in {
            "codex": "dist/codex/project/.agents/skills/recommended/engineering-control-plane/references/main-control-agent.md",
            "claude": "dist/claude/project/.claude/skills/recommended/engineering-control-plane/references/main-control-agent.md",
            "copilot": "dist/copilot/project/.github/skills/recommended/engineering-control-plane/references/main-control-agent.md",
        }.items():
            del host
            destination = target / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / relative, destination)
        common = (
            "engineering-control-plane/SKILL.md",
            "engineering-control-plane/references/professional-skill-router.md",
        )
        for relative in common:
            destination = target / "dist/universal/skills/recommended" / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(
                ROOT / "dist/universal/skills/recommended" / relative,
                destination,
            )
        router_source = (
            "src/control-skills/engineering-control-plane/references/"
            "professional-skill-router.md"
        )
        router_destination = target / router_source
        router_destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / router_source, router_destination)
        runtime_source = (
            ROOT
            / "dist/universal/skills/recommended"
            / primary
            / "references/runtime"
        )
        runtime_destination = (
            target
            / "dist/universal/skills/recommended"
            / primary
            / "references/runtime"
        )
        shutil.copytree(runtime_source, runtime_destination, dirs_exist_ok=True)
        professional_source = (
            ROOT / "dist/universal/skills/recommended" / primary / "SKILL.md"
        )
        professional_destination = (
            target / "dist/universal/skills/recommended" / primary / "SKILL.md"
        )
        professional_destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(professional_source, professional_destination)
        relative = (
            f"dist/universal/skills/{EVAL.RUNTIME_NAME}/"
            ".changeforge-build-manifest.json"
        )
        destination = target / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / relative, destination)
        for name in (
            "professional-skills.yaml",
            "foundation-skills.yaml",
            "domain-skills.yaml",
            "release-routing-scenarios.yaml",
        ):
            relative = f"src/registry/{name}"
            destination = target / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / relative, destination)
        fixture_relative = "evals/agent-light-trajectories/cases.yaml"
        fixture_destination = target / fixture_relative
        fixture_destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / fixture_relative, fixture_destination)
        reference_paths = [
            str(path) for path in step.get("professional_references", [])
        ]
        reference_paths.extend(
            str(record_path) for record_path in step.get("layer3_references", [])
        )
        for record_path in reference_paths:
            binding, _owner, _source_path = EVAL._runtime_reference_native_binding(
                ROOT,
                primary,
                record_path,
            )
            source = ROOT / binding["physical_path"]
            destination = target / binding["physical_path"]
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)

    @staticmethod
    def _write_legacy_native_selector(
        target: Path,
        primary: str,
        release_scenario: dict[str, object],
    ) -> Path:
        runtime_root = (
            target
            / "dist/universal/skills/recommended"
            / primary
            / "references/runtime"
        )
        selector = json.loads((runtime_root / "selector.json").read_text(encoding="utf-8"))
        selector.pop("build")
        for decision in selector["decisions"]:
            decision["provenance"]["release_scenario"] = copy.deepcopy(
                release_scenario
            )
        legacy_path = (
            target
            / "dist/universal/skills/recommended/engineering-control-plane/"
            "references/selectors"
            / f"{primary}.json"
        )
        legacy_path.parent.mkdir(parents=True, exist_ok=True)
        legacy_path.write_text(
            json.dumps(
                selector,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            )
            + "\n",
            encoding="utf-8",
        )
        for binding in [*selector["decisions"], selector["complete"]]:
            source = runtime_root / binding["path"]
            destination = legacy_path.parent / binding["path"]
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
        return legacy_path























    _rendered_report_cache: dict[str, object] | None = None

    @classmethod
    def _rendered_report(cls) -> dict[str, object]:
        """Evaluate the unmodified module Runtime once for its read-only assertions."""
        if cls._rendered_report_cache is None:
            cls._rendered_report_cache = EVAL.evaluate()
        return cls._rendered_report_cache

    @classmethod
    def _admissible_report(cls) -> dict[str, object]:
        return cls._rendered_report()["admissible_context_compositions"]




    def test_route_obligation_pressure_is_named_and_fails_closed(self) -> None:
        obligations = {
            "primary_professional_skill": "quality-test-gate",
            "implementation_layer3": ["regression-testing"],
            "domain": ["bigdata-product-extension"],
            "required_review_skills": ["ai-code-review-refactor"],
        }
        budget = EVAL.CONTEXT_BUDGET_LIMITS["task"]["hard_ceiling"]
        components = [
            EVAL._component(
                "route-obligations",
                "decision-eval/route-obligations.json",
                json.dumps(obligations, sort_keys=True),
            ),
            EVAL._component(
                "pressure",
                "decision-eval/token-pressure.txt",
                "overflow-pressure-evidence " * (budget * 2),
            ),
        ]
        result = EVAL.evaluate_route_obligation_context(
            components,
            required_route_obligations=obligations,
            budget_class="task",
        )
        self.assertEqual("context-token-budget-overflow", result["failure_id"])
        self.assertEqual("fail-closed", result["outcome"])
        self.assertFalse(result["continue_allowed"])
        self.assertTrue(result["route_obligations_preserved"])

        dropped = copy.deepcopy(obligations)
        dropped["implementation_layer3"] = []
        mismatch = EVAL.evaluate_route_obligation_context(
            [
                EVAL._component(
                    "route-obligations",
                    "decision-eval/route-obligations.json",
                    json.dumps(dropped, sort_keys=True),
                )
            ],
            required_route_obligations=obligations,
            budget_class="task",
        )
        self.assertEqual("context-route-obligation-mismatch", mismatch["failure_id"])
        self.assertEqual("fail-closed", mismatch["outcome"])
        self.assertFalse(mismatch["continue_allowed"])

    def test_budget_taxonomy_and_limits_come_only_from_core(self) -> None:
        contract = EVAL.CONTEXT_BUDGET_MODEL
        self.assertEqual(3, contract["schema_version"])
        self.assertEqual(
            {
                "authoring",
                "resident_runtime",
                "dispatch_composition",
                "runtime_dynamic_context",
            },
            set(contract["context_taxonomy"]),
        )
        self.assertEqual(
            [
                "main_prompt",
                "control_skill",
                "professional_skill",
                "foundation",
                "domain",
            ],
            contract["context_taxonomy"]["authoring"]["classes"],
        )
        dynamic = contract["context_taxonomy"]["runtime_dynamic_context"]
        self.assertTrue(dynamic["observation_only"])
        self.assertTrue(dynamic["host_compaction_out_of_scope"])
        self.assertEqual(
            {
                key: (
                    value["soft_target"],
                    value["hard_ceiling"],
                    value["calibration_status"],
                )
                for key, value in contract["budget_classes"].items()
            },
            {
                key: (
                    value["soft_target"],
                    value["hard_ceiling"],
                    value["calibration_status"],
                )
                for key, value in EVAL.CONTEXT_BUDGET_LIMITS.items()
            },
        )
        for source in contract["budget_classes"].values():
            self.assertEqual("provisional-migration-value", source["calibration_status"])
            self.assertNotIn("capacity_ceiling", source)
            self.assertNotIn("minimum_headroom_ratio", source)
            self.assertNotIn("minimum_release_margin_tokens", source)
        self.assertEqual(
            EVAL.CONTEXT_BUDGET_MODEL["duplicate_rule_token_ratio_max"],
            EVAL.DUPLICATE_TOKEN_RATIO_MAX,
        )

        measurement = EVAL._measure_context(
            [EVAL._component("synthetic", "synthetic.md", "bounded context")],
            budget_class="main",
        )
        measurement.update({"host": "test", "runtime": "test"})
        maximum = EVAL._maximum_summary(measurement, include_dispatch=False)
        assert maximum is not None
        self.assertEqual(
            contract["budget_classes"]["main"]["soft_target"],
            maximum["soft_target"],
        )
        self.assertEqual(
            contract["budget_classes"]["main"]["hard_ceiling"],
            maximum["hard_ceiling"],
        )
        self.assertEqual(
            maximum["soft_target"] - maximum["tokens"],
            maximum["soft_margin_tokens"],
        )
        self.assertEqual(
            maximum["hard_ceiling"] - maximum["tokens"],
            maximum["hard_margin_tokens"],
        )

    def test_budget_contract_rejects_incomplete_or_reversed_limits(self) -> None:
        mutations = []
        missing = copy.deepcopy(EVAL.CONTEXT_BUDGET_MODEL)
        del missing["budget_classes"]["main"]["soft_target"]
        mutations.append(missing)
        wrong_type = copy.deepcopy(EVAL.CONTEXT_BUDGET_MODEL)
        wrong_type["budget_classes"]["main"]["hard_ceiling"] = True
        mutations.append(wrong_type)
        reversed_limits = copy.deepcopy(EVAL.CONTEXT_BUDGET_MODEL)
        reversed_limits["budget_classes"]["main"]["soft_target"] = (
            reversed_limits["budget_classes"]["main"]["hard_ceiling"]
        )
        mutations.append(reversed_limits)

        for mutation in mutations:
            with self.subTest(mutation=mutation):
                with self.assertRaises(ValueError):
                    EVAL.derived_context_budget_limits(mutation)

    def test_soft_overage_is_advisory_and_hard_overage_fails_conformance(self) -> None:
        limits = EVAL.CONTEXT_BUDGET_LIMITS["task"]
        for tokens, expected in (
            (limits["soft_target"], (True, True, None)),
            (limits["soft_target"] + 1, (False, True, "growth-advisory")),
            (limits["hard_ceiling"], (False, True, "growth-advisory")),
            (limits["hard_ceiling"] + 1, (False, False, "hard-ceiling-exceeded")),
        ):
            with self.subTest(tokens=tokens), mock.patch.object(
                EVAL, "count_o200k_base_tokens", return_value=tokens
            ):
                measurement = EVAL._measure_context(
                    [EVAL._component("synthetic", "synthetic.md", "context")],
                    budget_class="task",
                )
            self.assertEqual(expected[0], measurement["within_soft_target"])
            self.assertEqual(expected[1], measurement["within_hard_ceiling"])
            self.assertEqual(expected[2], measurement["budget_signal"])

    def test_calibration_distribution_is_nearest_rank_and_budget_independent(self) -> None:
        contract = EVAL.CONTEXT_BUDGET_MODEL
        mutated = copy.deepcopy(contract)
        mutated["budget_classes"]["task"]["soft_target"] = 1
        mutated["budget_classes"]["task"]["hard_ceiling"] = 2
        values = [10, 20, 30, 40, 50]
        self.assertEqual(
            {
                "count": 5,
                "p50": 30,
                "p90": 50,
                "p95": 50,
                "p99": 50,
                "max": 50,
            },
            EVAL._token_distribution(values),
        )
        self.assertEqual(
            EVAL._calibration_selection_identity(values, contract),
            EVAL._calibration_selection_identity(values, mutated),
        )
        args = EVAL._args(["--mode", "calibration", "--reports-dir", "/tmp/reports"])
        self.assertEqual("calibration", args.mode)

    def test_selection_identity_binds_candidates_not_distribution_summaries(self) -> None:
        admissible_values = [10, 20, 30, 40, 50, 60]

        def admissible(mapping_digest: str) -> dict[str, object]:
            return {
                "dominance_frontier": {
                    "mapping_digest": mapping_digest,
                    "mapping_row_count": len(admissible_values)
                    * len(EVAL.ADMISSIBLE_BUDGET_CLASSES),
                    "budget_classes": {
                        budget_class: {
                            "token_distribution": EVAL._token_distribution(
                                admissible_values
                            )
                        }
                        for budget_class in EVAL.ADMISSIBLE_BUDGET_CLASSES
                    },
                },
                "max_by_budget_class": {
                    budget_class: {"tokens": max(admissible_values)}
                    for budget_class in EVAL.ADMISSIBLE_BUDGET_CLASSES
                },
            }

        def report(
            *,
            mapping_digest: str,
            main_tokens: list[int],
        ) -> dict[str, object]:
            def component(kind: str, path: str, tokens: int) -> dict[str, object]:
                return {
                    "kind": kind,
                    "path": path,
                    "sha256": hashlib.sha256(path.encode("utf-8")).hexdigest(),
                    "tokens": tokens,
                }

            return EVAL._budget_governance_report(
                mode="calibration",
                main_contexts=[
                    {
                        "budget_class": "main",
                        "host": f"host-{index}",
                        "runtime": "recommended",
                        "components": [
                            component("control_prompt", f"main-{index}", tokens)
                        ],
                        "total_tokens": tokens,
                    }
                    for index, tokens in enumerate(main_tokens)
                ],
                dispatch_measurements=[
                    {
                        "budget_class": "utility",
                        "host": "codex",
                        "runtime": "recommended",
                        "step": index,
                        "role": "task-agent",
                        "mode": "utility",
                        "primary_skill": None,
                        "layer3_skills": [],
                        "layer3_references": [],
                        "professional_references": [],
                        "canonical_capsule_sha256": f"capsule-{index}",
                        "components": [
                            component("dispatch_assignment", f"utility-{index}", tokens)
                        ],
                        "total_tokens": tokens,
                    }
                    for index, tokens in enumerate(main_tokens)
                ],
                admissible_context_compositions=admissible(mapping_digest),
            )

        baseline_tokens = [1, 2, 3, 4, 5, 6]
        changed_internal_tokens = [0, 1, 3, 4, 5, 6]
        self.assertEqual(
            EVAL._token_distribution(baseline_tokens),
            EVAL._token_distribution(changed_internal_tokens),
        )
        baseline = report(mapping_digest="a" * 64, main_tokens=baseline_tokens)
        changed_members = report(
            mapping_digest="b" * 64,
            main_tokens=baseline_tokens,
        )
        changed_internal_rows = report(
            mapping_digest="a" * 64,
            main_tokens=changed_internal_tokens,
        )
        baseline_identity = baseline["selection_contract"][
            "selection_identity_sha256"
        ]
        self.assertNotEqual(
            baseline_identity,
            changed_members["selection_contract"]["selection_identity_sha256"],
        )
        self.assertNotEqual(
            baseline_identity,
            changed_internal_rows["selection_contract"][
                "selection_identity_sha256"
            ],
        )

    @staticmethod
    def _single_candidate_compositions(
        tokens_by_class: dict[str, int],
    ) -> dict[str, object]:
        return {
            "dominance_frontier": {
                "mapping_digest": "0" * 64,
                "mapping_row_count": len(EVAL.ADMISSIBLE_BUDGET_CLASSES),
                "budget_classes": {
                    budget_class: {
                        "token_distribution": EVAL._token_distribution(
                            [tokens_by_class[budget_class]]
                        )
                    }
                    for budget_class in EVAL.ADMISSIBLE_BUDGET_CLASSES
                }
            },
            "max_by_budget_class": {
                budget_class: {"tokens": tokens_by_class[budget_class]}
                for budget_class in EVAL.ADMISSIBLE_BUDGET_CLASSES
            },
        }

    def test_governance_checks_complete_dispatch_and_admissible_maxima(self) -> None:
        tokens_by_class = {key: 1 for key in EVAL.ADMISSIBLE_BUDGET_CLASSES}
        tokens_by_class["analysis"] = 4951

        def report(mode: str, dispatch: list[dict[str, object]]) -> dict[str, object]:
            return EVAL._budget_governance_report(
                mode=mode,
                main_contexts=[],
                dispatch_measurements=dispatch,
                admissible_context_compositions=self._single_candidate_compositions(
                    tokens_by_class
                ),
            )

        baseline = report("calibration", [])
        for tokens in (4999, 5000, 5001):
            with self.subTest(tokens=tokens):
                dispatch = [
                    {"budget_class": "analysis", "total_tokens": value}
                    for value in (1, tokens, 2)
                ]
                expected = [] if tokens <= 5000 else [{
                    "budget_class": "analysis",
                    "tokens": 5001,
                    "hard_ceiling": 5000,
                    "overage_tokens": 1,
                }]
                calibration = report("calibration", dispatch)
                conformance = report("conformance", dispatch)
                self.assertEqual([], calibration["conformance_failures"])
                self.assertEqual(expected, calibration["hard_ceiling_overages"])
                self.assertEqual(expected, conformance["conformance_failures"])
                self.assertEqual(baseline["distributions"], calibration["distributions"])
                self.assertEqual(
                    baseline["selection_contract"], calibration["selection_contract"]
                )
                self.assertEqual(tokens, conformance["growth_advisories"][0]["tokens"])

        tokens_by_class.update(analysis=5001, review=4016)
        combined = report(
            "conformance",
            [
                {"budget_class": "review", "total_tokens": 4001},
                {"budget_class": "analysis", "total_tokens": 6116},
            ],
        )
        self.assertEqual(
            [("analysis", 6116), ("review", 4016)],
            [
                (row["budget_class"], row["tokens"])
                for row in combined["conformance_failures"]
            ],
        )

    def test_calibration_keeps_above_hard_candidates_without_changing_selection(self) -> None:
        tokens_by_class = {
            budget_class: 1 for budget_class in EVAL.CONTEXT_BUDGET_LIMITS
        }
        tokens_by_class["task"] = (
            EVAL.CONTEXT_BUDGET_LIMITS["task"]["hard_ceiling"] + 1
        )
        admissible = self._single_candidate_compositions(tokens_by_class)
        kwargs = {
            "main_contexts": [
                {
                    "budget_class": "main",
                    "host": "codex",
                    "runtime": "recommended",
                    "components": [
                        {
                            "kind": "control_prompt",
                            "path": "main",
                            "sha256": "1" * 64,
                            "tokens": tokens_by_class["main"],
                        }
                    ],
                    "total_tokens": tokens_by_class["main"],
                }
            ],
            "dispatch_measurements": [
                {
                    "budget_class": "utility",
                    "host": "codex",
                    "runtime": "recommended",
                    "step": 1,
                    "role": "task-agent",
                    "mode": "utility",
                    "primary_skill": None,
                    "layer3_skills": [],
                    "layer3_references": [],
                    "professional_references": [],
                    "canonical_capsule_sha256": "2" * 64,
                    "components": [
                        {
                            "kind": "dispatch_assignment",
                            "path": "utility",
                            "sha256": "3" * 64,
                            "tokens": tokens_by_class["utility"],
                        }
                    ],
                    "total_tokens": tokens_by_class["utility"],
                }
            ],
            "admissible_context_compositions": admissible,
        }

        calibration = EVAL._budget_governance_report(mode="calibration", **kwargs)
        conformance = EVAL._budget_governance_report(mode="conformance", **kwargs)

        self.assertEqual(
            tokens_by_class["task"], calibration["distributions"]["task"]["max"]
        )
        self.assertEqual([], calibration["conformance_failures"])
        self.assertEqual(1, len(calibration["hard_ceiling_overages"]))
        self.assertEqual(
            calibration["selection_contract"]["selection_count"],
            conformance["selection_contract"]["selection_count"],
        )
        self.assertEqual(
            calibration["selection_contract"]["selection_identity_sha256"],
            conformance["selection_contract"]["selection_identity_sha256"],
        )
        self.assertEqual(
            calibration["hard_ceiling_overages"],
            conformance["conformance_failures"],
        )




    def test_layer3_runtime_reference_record_path_safety(self) -> None:
        self.assertEqual(
            "references/layer3/transaction-consistency/references/evidence-patterns.md",
            runtime_layer3_reference_path(
                "references/layer3/transaction-consistency/references/evidence-patterns.md"
            ),
        )
        invalid = (
            "/references/layer3/transaction-consistency/references/evidence-patterns.md",
            "references\\layer3\\transaction-consistency\\references\\evidence-patterns.md",
            "../references/layer3/transaction-consistency/references/evidence-patterns.md",
            "references/layer3/transaction-consistency/./evidence-patterns.md",
            "references/layer3/transaction-consistency/references/index.md",
            "references/layer3/transaction-consistency/references/catalog.md",
            "references/layer3/transaction-consistency/references/evidence-patterns.md?raw=1",
            "references/layer3/transaction-consistency/references/evidence-patterns.md#section",
            "references/layer3/transaction-consistency/references/*.md",
            "references/layer3/transaction-consistency/references/nested/evidence-patterns.md",
            "transaction-consistency/references/evidence-patterns.md",
        )
        for record_path in invalid:
            with self.subTest(record_path=record_path):
                with self.assertRaises(FixtureCapsuleError):
                    runtime_layer3_reference_path(record_path)

    def test_duplicate_blocks_count_only_extra_cross_component_copy(self) -> None:
        repeated = (
            "Never preload Layer 3 guidance or open a generated index before the "
            "capsule names the exact task-relevant item."
        )
        components = [
            EVAL._component("one", "one.md", repeated),
            EVAL._component("two", "two.md", repeated),
            EVAL._component("three", "three.md", "A distinct short statement."),
        ]

        result = EVAL._duplicate_block_metrics(components)

        self.assertEqual(EVAL.count_o200k_base_tokens(repeated.casefold()), result["duplicate_rule_tokens"])
        self.assertEqual(1, len(result["duplicate_blocks"]))
        self.assertEqual(1, result["duplicate_blocks"][0]["extra_copy_count"])
        self.assertEqual(2, result["duplicate_blocks"][0]["occurrence_count"])
        self.assertEqual(2, len(result["duplicate_blocks"][0]["sources"]))

    def test_duplicate_blocks_count_extra_copy_inside_one_component(self) -> None:
        repeated = (
            "Never preload Layer 3 guidance or open a generated index before the "
            "capsule names the exact task-relevant item."
        )
        component = EVAL._component(
            "one",
            "one.md",
            f"{repeated}\n\n{repeated}\n",
        )

        result = EVAL._duplicate_block_metrics([component])

        self.assertEqual(
            EVAL.count_o200k_base_tokens(repeated.casefold()),
            result["duplicate_rule_tokens"],
        )
        self.assertEqual(2, result["duplicate_blocks"][0]["occurrence_count"])
        self.assertEqual(
            [{"component": "one:one.md", "occurrences": 2}],
            result["duplicate_blocks"][0]["sources"],
        )

    def test_duplicate_rule_p0_data_migration_witness_has_zero_layer3_control_copy(self) -> None:
        document = json.loads(EVAL.FIXTURES.read_text(encoding="utf-8"))
        case = next(
            case
            for _group, case in EVAL._fixture_cases(document)
            if case["id"] == "data-migration"
        )
        dispatch_index, dispatch = next(
            (index, step)
            for index, step in enumerate(case["steps"])
            if step.get("action") == "dispatch"
        )
        self.assertEqual(
            ["data-migration-design", "transaction-consistency", "release-rollback"],
            dispatch["layer3_skills"],
        )
        self.assertEqual("task-agent", dispatch["profile"])
        self.assertEqual("data-middleware-change-builder", dispatch["primary_skill"])
        capsule = EVAL._component(
            "dispatch_assignment",
            f"fixture:data-migration:step:{dispatch_index}:canonical-capsule",
            EVAL.validate_and_render_fixture_capsule(dispatch),
        )
        foundation_items = {
            item.name: item
            for item in BUILD._load_items(
                "foundation", BUILD._load_registries()["foundation"]
            )
        }
        components = [
            EVAL._file_component(
                "worker_prompt",
                ROOT / "dist/codex/project/.agents/skills/recommended/data-middleware-change-builder/references/task-agent.md",
            ),
            EVAL._file_component(
                "primary_skill",
                ROOT
                / "dist/universal/skills/recommended/"
                "data-middleware-change-builder/SKILL.md",
            ),
            *[
                EVAL._component(
                    "layer3",
                    f"source-projection:{name}",
                    BUILD._render_layer3_reference(
                        foundation_items[name],
                        EVAL.runtime_asset_build_identity(
                            json.loads(
                                (
                                    ROOT
                                    / "dist/universal/skills/recommended/"
                                    / ".changeforge-build-manifest.json"
                                ).read_text(encoding="utf-8")
                            )["authoritative_build_inputs"]["sha256"]
                        ),
                    ),
                )
                for name in dispatch["layer3_skills"]
            ],
            capsule,
        ]
        measurement = EVAL._measure_context(
            components,
            budget_class="task",
        )
        self.assertLessEqual(
            measurement["total_tokens"],
            EVAL.CONTEXT_BUDGET_LIMITS["task"]["hard_ceiling"],
        )
        self.assertEqual(0, measurement["duplicate_rule_tokens"])
        self.assertEqual(0.0, measurement["duplicate_rule_token_ratio"])
        self.assertEqual([], measurement["duplicate_blocks"])
        affected_family_ratios = []
        for name in (
            "data-migration-design",
            "release-rollback",
            "version-compatibility",
            "permission-boundary-modeling",
        ):
            family_components = [
                *components[:2],
                EVAL._component(
                    "layer3",
                    f"source-projection:{name}",
                    BUILD._render_layer3_reference(
                        foundation_items[name],
                        EVAL.runtime_asset_build_identity(
                            json.loads(
                                (
                                    ROOT
                                    / "dist/universal/skills/recommended/"
                                    / ".changeforge-build-manifest.json"
                                ).read_text(encoding="utf-8")
                            )["authoritative_build_inputs"]["sha256"]
                        ),
                    ),
                ),
                capsule,
            ]
            affected_family_ratios.append(
                EVAL._measure_context(
                    family_components,
                    budget_class="task",
                )["duplicate_rule_token_ratio"]
            )
        self.assertLess(max(affected_family_ratios), 0.01)












    @staticmethod
    def _ab_subject(total_tokens: int) -> dict[str, object]:
        fixed_component_tokens = {
            "always_loaded": 20,
            "dispatch_instructions": 10,
            "professional": 15,
            "layer3": 10,
            "selector": 5,
            "reference_partition": 0,
            "targeted_reference": 10,
        }
        transfer_tokens = total_tokens - sum(fixed_component_tokens.values())
        synthetic_transfer_components = {
            "task_capsule": transfer_tokens // 2,
            "implementation_handoff": transfer_tokens - transfer_tokens // 2,
        }
        component_tokens = {
            **fixed_component_tokens,
            "cross_agent_transfer": sum(synthetic_transfer_components.values()),
        }
        subject = {
            "identity": {
                "measurement_source": "isolated-built-subject",
                "evaluator_sha256": "1" * 64,
                "lightweight_evaluator_sha256": "8" * 64,
                "native_fixture_sha256": "2" * 64,
                "native_schema": {
                    "fixture_schema_version": 2,
                    "trajectory_case_count": 1,
                    "task_focus_case_count": 1,
                    "capsule_contracts": [],
                },
                "native_validator_sha256": "7" * 64,
                "canonical_corpus_digest": "9" * 64,
                "tokenizer": "o200k_base",
                "source_commit": "3" * 40,
                "authoritative_build_inputs": {"sha256": "4" * 64},
                "runtime_manifest": {
                    "runtime": EVAL.RUNTIME_NAME,
                    "sha256": "5" * 64,
                    "authoritative_build_inputs": {"sha256": "4" * 64},
                },
            },
            "cases": [
                {
                    "id": "measured-case",
                    "route_obligations": {
                        "professional": ["repository-tooling-change-builder"],
                        "layer3": ["targeted-validation-selection"],
                        "domain": [],
                        "review": ["quality-test-gate"],
                    },
                    "component_tokens": component_tokens,
                    "structural": {
                        "selector_load_count": 1,
                        "reference_partition_load_count": 0,
                        "envelope_count": 1,
                        "reference_load_count": 1,
                        "reference_tokens": 10,
                        "handoff_count": 1,
                        "handoff_tokens": component_tokens["cross_agent_transfer"],
                        "same_assignment_duplicate_read_count": 0,
                        "end_to_end_context_occurrence_count": 4,
                    },
                    "total_task_tokens": sum(component_tokens.values()),
                    "native_sources": {
                        "selection_authority_bundles": [
                            {
                                "schema": "combined-router/v1",
                                "effective_ordered_layer3": [
                                    "targeted-validation-selection"
                                ],
                            }
                        ]
                    },
                }
            ],
        }
        logical = subject["cases"][0]
        subject["cases"] = []
        for host in EVAL.FOCUS_PROFILE_HOSTS:
            row = copy.deepcopy(logical)
            row["id"] = f"measured-case::{host}"
            row["logical_case_id"] = "measured-case"
            row["host"] = host
            row["native_sources"]["selection_authority_bundles"][0]["host"] = host
            row["native_sources"]["components"] = []
            row["native_sources"]["selection_asset_component_tokens"] = {
                "always_loaded": 0,
                "selector": 0,
                "reference_partition": 0,
            }
            subject["cases"].append(row)
        subject["identity"].update(
            {
                "logical_case_count": 1,
                "host_pair_count": len(EVAL.FOCUS_PROFILE_HOSTS),
                "host_order": list(EVAL.FOCUS_PROFILE_HOSTS),
            }
        )
        return subject

    @staticmethod
    def _focus_row(case: dict[str, object], subject: str = "candidate") -> dict[str, object]:
        case_id = str(case["id"])
        return {
            "canonical_id": case_id,
            f"{subject}_native_id": case_id,
            f"{subject}_native_sha256": hashlib.sha256(
                json.dumps(
                    case,
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest(),
            "state": "raw-route-equal",
            "semantic_obligation": EVAL._focus_semantic_obligation(case),
            "route_obligations": {
                "professional": [],
                "layer3": [],
                "domain": [],
                "review": [],
                "references": [],
                "not_applicable_basis": "task-focus case contains no Task dispatch",
            },
        }

    @staticmethod
    def _focus_case(scenario: str) -> dict[str, object]:
        document = json.loads(EVAL.FIXTURES.read_text(encoding="utf-8"))
        return copy.deepcopy(
            next(
                case
                for case in document["task_focus_cases"]
                if case["scenario"] == scenario
            )
        )

    @staticmethod
    def _copy_focus_subject(target: Path) -> None:
        copied = (
            "src/control-model/core-contracts.json",
            "src/control-prompts/task-agent.md",
            "src/control-skills/engineering-control-plane/references/implementation-handoff-template.md",
        )
        for relative in copied:
            destination = target / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes((ROOT / relative).read_bytes())
        for skill, roles in BUILD.role_prompt_delivery().items():
            for role in roles:
                for host in EVAL.HOST_PROMPT_ROOTS:
                    source = EVAL._profile_path(host, skill, role)
                    destination = target / source.relative_to(ROOT)
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    destination.write_bytes(source.read_bytes())
        relative = (
            f"dist/universal/skills/{EVAL.RUNTIME_NAME}/"
            ".changeforge-build-manifest.json"
        )
        destination = target / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes((ROOT / relative).read_bytes())








    @staticmethod
    def _quality_evidence(
        verdict: str,
        *,
        evidence_class: str = "live_agent",
        live_status: str = "collected",
        kind: str = "blind-old-new-agent-behavior",
    ) -> dict[str, object]:
        return {
            "evaluation_kind": kind,
            "evidence_class": evidence_class,
            "live_evidence_status": live_status,
            "verdict": verdict,
            "old": {"cost_metrics": {"tokens": 100, "turns": 2, "elapsed_ms": 50}},
            "new": {"cost_metrics": {"tokens": 75, "turns": 2, "elapsed_ms": 40}},
        }







    @staticmethod
    def _host_complete_ab_subject(total_tokens: int) -> dict[str, object]:
        return RenderedContextBudgetTests._ab_subject(total_tokens)

































    def test_layer3_resolution_follows_runtime_manifest(self) -> None:
        self.assertNotEqual(
            (SOURCE_ROOT / "dist").resolve(),
            (ROOT / "dist").resolve(),
        )
        self.assertEqual(
            (ROOT / "dist/universal/skills").resolve(),
            EVAL.DIST_SKILLS.resolve(),
        )
        errors: list[str] = []
        runtime_manifest = EVAL._load_runtime_manifest(errors)
        self.assertEqual([], errors)
        assert runtime_manifest is not None
        manifests = {EVAL.RUNTIME_NAME: runtime_manifest}

        def owner_reference_id(
            profile: str,
            primary: str,
            owner: str,
            reference_stem: str,
        ) -> str:
            partition = json.loads(
                (
                    EVAL.DIST_SKILLS
                    / profile
                    / primary
                    / "references/runtime/reference-records"
                    / f"{owner}.json"
                ).read_text(encoding="utf-8")
            )
            self.assertEqual({"reference_records"}, set(partition))
            records = {
                json.dumps(record, sort_keys=True, separators=(",", ":"))
                for record in partition["reference_records"]
                if Path(record["path"]).stem == reference_stem
            }
            self.assertEqual(1, len(records))
            record = json.loads(records.pop())
            return str(record["path"])

        self.assertEqual(
            EVAL.COMPILED_LAYER3_FORMAT,
            runtime_manifest["compiled_layer3_format"],
        )
        recommended = EVAL._layer3_path(
            "recommended",
            "engineering-change-analysis",
            "failure-diagnosis",
            manifests["recommended"],
        )
        self.assertIn("references/layer3", recommended.as_posix())

        payment_references = {
            profile: owner_reference_id(
                profile,
                "engineering-change-analysis",
                "payment-trading-extension",
                "financial-role-and-state-authority",
            )
            for profile in (EVAL.RUNTIME_NAME,)
        }

        rows = (
            ("recommended", "engineering-change-analysis", "test-strategy", "references/layer3/test-strategy/references/checklist.md"),
            ("recommended", "engineering-change-analysis", "payment-trading-extension", payment_references["recommended"]),
            ("recommended", "high-risk-design-review", "module-boundary-design", "references/layer3/module-boundary-design/references/benchmarks-and-enforcement.md"),
            ("recommended", "security-privacy-gate", "web-security", "references/layer3/web-security/references/checklist.md"),
            ("recommended", "security-privacy-gate", "ai-product-extension", "references/layer3/ai-product-extension/references/checklist.md"),
            ("recommended", "backend-change-builder", "ai-product-extension", "references/layer3/ai-product-extension/references/checklist.md"),
            ("recommended", "frontend-change-builder", "ai-product-extension", "references/layer3/ai-product-extension/references/checklist.md"),
            ("recommended", "data-middleware-change-builder", "ai-product-extension", "references/layer3/ai-product-extension/references/checklist.md"),
            ("recommended", "integration-change-builder", "ai-product-extension", "references/layer3/ai-product-extension/references/checklist.md"),
            ("recommended", "installed-client-change-builder", "ai-product-extension", "references/layer3/ai-product-extension/references/checklist.md"),
            ("recommended", "ai-code-review-refactor", "ai-product-extension", "references/layer3/ai-product-extension/references/checklist.md"),
            ("recommended", "delivery-release-gate", "release-rollback", "references/layer3/release-rollback/references/benchmarks-and-patterns.md"),
            ("recommended", "delivery-release-gate", "release-rollback", "references/layer3/release-rollback/references/evidence-patterns.md"),
        )
        for profile, primary, owner, record_path in rows:
            with self.subTest(profile=profile, owner=owner):
                record, resolved = EVAL._runtime_reference_record_and_target(
                    EVAL.DIST_SKILLS / profile / primary,
                    primary,
                    record_path,
                )
                self.assertEqual(record_path, record["path"])
                self.assertEqual(
                    EVAL.DIST_SKILLS / profile / primary / record_path,
                    resolved,
                )
                self.assertTrue(resolved.is_file())

        foundation_id = "references/layer3/transaction-consistency/references/evidence-patterns.md"
        _record, recommended_nested = EVAL._runtime_reference_record_and_target(
            EVAL.DIST_SKILLS / "recommended" / "data-middleware-change-builder",
            "data-middleware-change-builder",
            foundation_id,
        )
        self.assertIn("references/layer3/transaction-consistency", recommended_nested.as_posix())

        domain_ids = {
            profile: owner_reference_id(
                profile,
                "data-middleware-change-builder",
                "bigdata-product-extension",
                "consumer-and-schema-contracts",
            )
            for profile in (EVAL.RUNTIME_NAME,)
        }
        _record, recommended_domain = EVAL._runtime_reference_record_and_target(
            EVAL.DIST_SKILLS / "recommended" / "data-middleware-change-builder",
            "data-middleware-change-builder",
            domain_ids["recommended"],
        )
        self.assertIn("references/layer3/bigdata-product-extension", recommended_domain.as_posix())
        self.assertTrue(recommended_domain.is_file())

    def test_task_context_loads_two_foundation_references_without_an_index(self) -> None:
        report = self._rendered_report()
        catalog = {item["id"]: item for item in report["component_catalog"]}
        foundation = EVAL.load_yaml_file(
            ROOT / "src/registry/foundation-skills.yaml"
        )
        foundation_names = {
            row["name"] for row in foundation["foundation_skills"]
        }
        case = next(
            item for item in report["cases"] if item["id"] == "release-rollback"
        )
        measurements = [
            item
            for item in case["measurements"]
            if item["role"] == "task-agent"
            and item["loaded_layer3_reference_count"] == 2
        ]
        self.assertCountEqual(
            EVAL.HOST_PROMPT_ROOTS, [row["host"] for row in measurements]
        )
        for measurement in measurements:
            with self.subTest(
                host=measurement["host"],
                runtime_name=measurement["runtime"],
            ):
                logical_ids = measurement["loaded_layer3_reference_logical_ids"]
                self.assertEqual(2, len(logical_ids))
                self.assertTrue(
                    all(
                        Path(logical_id).parts[2] in foundation_names
                        for logical_id in logical_ids
                    )
                )
                nested = [
                    catalog[component_id]
                    for component_id in measurement["component_ids"]
                    if catalog[component_id]["kind"] == "layer3_reference"
                ]
                self.assertEqual(2, len(nested))
                self.assertEqual(2, len({item["path"] for item in nested}))
                self.assertTrue(
                    all(
                        not item["path"].endswith(("/index.md", "/catalog.md"))
                        for item in nested
                    )
                )

    def test_domain_root_and_checklist_use_runtime_compiled_delivery(self) -> None:
        report = self._rendered_report()
        catalog = {item["id"]: item for item in report["component_catalog"]}
        case = next(
            item
            for item in report["cases"]
            if item["id"] == "source-backed-payment-retry-proof"
        )
        measurements = [
            item
            for item in case["measurements"]
            if item["runtime"] == EVAL.RUNTIME_NAME
        ]
        self.assertEqual(len(EVAL.HOST_PROMPT_ROOTS), len(measurements))
        for measurement in measurements:
            with self.subTest(
                host=measurement["host"],
                runtime_name=measurement["runtime"],
            ):
                selected = [
                    catalog[component_id]
                    for component_id in measurement["component_ids"]
                ]
                domain_roots = [
                    item
                    for item in selected
                    if item["kind"] == "layer3"
                    and "payment-trading-extension" in item["path"]
                ]
                domain_checklists = [
                    item
                    for item in selected
                    if item["kind"] == "layer3_reference"
                    and item["path"].endswith(
                        "/payment-trading-extension/references/duplicate-financial-effect-control.md"
                    )
                ]
                self.assertEqual(1, len(domain_roots))
                self.assertEqual(1, len(domain_checklists))
                self.assertFalse(
                    any(item["path"].endswith("/index.md") for item in selected)
                )
                self.assertIn("/references/layer3/", domain_roots[0]["path"])
                self.assertIn(
                    "/references/layer3/", domain_checklists[0]["path"]
                )
                self.assertTrue(measurement["within_duplicate_budget"])

    def test_context_manifest_loader_requires_ai_consumption_format(self) -> None:
        self.assertEqual("recommended", EVAL.RUNTIME_NAME)
        self.assertFalse(hasattr(EVAL, "BUILD_PROFILES"))
        with tempfile.TemporaryDirectory() as raw:
            dist = Path(raw)
            profile_root = dist / "recommended"
            profile_root.mkdir(parents=True)
            manifest_path = profile_root / ".changeforge-build-manifest.json"
            for value in (None, "authoring-root-v1"):
                with self.subTest(value=value):
                    manifest = {"profile": "recommended"}
                    if value is not None:
                        manifest["compiled_layer3_format"] = value
                    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
                    with mock.patch.object(EVAL, "DIST_SKILLS", dist):
                        errors: list[str] = []
                        runtime_manifest = EVAL._load_runtime_manifest(errors)
                    self.assertIsNone(runtime_manifest)
                    self.assertTrue(
                        any("compiled_layer3_format must equal" in error for error in errors),
                        errors,
                    )
        manifest = json.loads(
            (
                EVAL.DIST_SKILLS
                / EVAL.RUNTIME_NAME
                / ".changeforge-build-manifest.json"
            ).read_text(encoding="utf-8")
        )
        manifest["top_level_skills"].append(manifest["foundation_skills"][0])
        with tempfile.TemporaryDirectory() as raw:
            dist = Path(raw)
            runtime_root = dist / EVAL.RUNTIME_NAME
            runtime_root.mkdir(parents=True)
            (runtime_root / ".changeforge-build-manifest.json").write_text(
                json.dumps(manifest), encoding="utf-8"
            )
            with mock.patch.object(EVAL, "DIST_SKILLS", dist):
                errors = []
                runtime_manifest = EVAL._load_runtime_manifest(errors)
        self.assertIsNone(runtime_manifest)
        self.assertTrue(any("no Foundation or Domain" in error for error in errors))

    def test_layer3_skill_resolution_requires_exactly_one_delivery_path(self) -> None:
        base = {
            "compiled_layer3_references": {"primary": []},
            "top_level_skills": [],
        }
        with self.assertRaisesRegex(ValueError, "exactly one compiled or top-level"):
            EVAL._layer3_path("test", "primary", "owner", copy.deepcopy(base))

        dual = copy.deepcopy(base)
        dual["compiled_layer3_references"]["primary"] = ["owner"]
        dual["top_level_skills"] = ["owner"]
        with self.assertRaisesRegex(ValueError, "exactly one compiled or top-level"):
            EVAL._layer3_path("test", "primary", "owner", dual)

    def test_runtime_reference_resolution_uses_record_path_without_fallback(self) -> None:
        self.assertFalse(hasattr(EVAL, "_layer3_reference_path"))
        self.assertFalse(hasattr(EVAL, "_professional_reference_path"))
        record_path = "references/layer3/owner/references/checklist.md"
        with tempfile.TemporaryDirectory() as raw:
            professional_root = Path(raw) / "primary"
            partition_root = professional_root / "references/runtime/reference-records"
            partition_root.mkdir(parents=True)
            fallback = professional_root / "references/checklist.md"
            fallback.parent.mkdir(parents=True, exist_ok=True)
            fallback.write_text("must not be used\n", encoding="utf-8")
            record = {
                "do_not_load_when": "not test", "load_when": "test",
                "path": record_path, "required_by": ["task-agent"],
                "required_output": ["boundary-decision"], "type": "targeted",
            }
            (partition_root / "owner.json").write_text(
                json.dumps({"reference_records": [record]}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "missing regular file"):
                EVAL._runtime_reference_record_and_target(
                    professional_root,
                    "primary",
                    record_path,
                )

    def test_fixture_capsule_renderer_is_not_built(self) -> None:
        self.assertEqual(
            [],
            list((ROOT / "dist").rglob("fixture_capsule_contract.py")),
        )

    def _bounded_reference_compositions(self, owners):
        authority = EVAL._selector_authority()
        documents = EVAL.layer3_selector_control_projections(authority)
        selected_documents = {
            key: document for key, document in documents.items()
            if document["professional_skill"] in owners
        }
        original_classes = EVAL._admissible_selector_equivalence_classes

        def empty_selection_classes(authority, projection, build_identity):
            # This fixture bounds Layer 3 expansion; real Reference envelopes,
            # path bindings, staged plans and render candidates remain active.
            narrowed = copy.deepcopy(projection)
            narrowed["selectors"] = []
            return original_classes(authority, narrowed, build_identity)

        primary_rows = EVAL._registry_rows_by_name(
            EVAL.load_yaml_file(EVAL.PROFESSIONAL_REGISTRY), "professional_skills"
        )
        expected = {}
        for owner in owners:
            for entry in primary_rows[owner]["reference_index"]:
                if entry["type"] == "index":
                    continue
                # The uncached path binder is the independent expected binding.
                try:
                    _, target = EVAL._runtime_reference_target_for_authoring_entry(
                        EVAL.RUNTIME_NAME, owner, owner, entry
                    )
                except ValueError:
                    continue
                expected[(owner, entry["path"])] = target.resolve()
        observed = set()
        original_frontier = EVAL._dominance_frontier_projection

        def inspect_candidates(**kwargs):
            for candidates in kwargs["canonical_candidates"].values():
                for candidate in candidates.values():
                    self.assertEqual(
                        [component["path"] for component in candidate["components"]],
                        candidate["loaded_paths"],
                    )
                    references = {
                        tuple(reference)
                        for reference in candidate["stage_loaded_references"]
                    }
                    actual_paths = {
                        (ROOT / component["path"]).resolve()
                        for component in candidate["components"]
                        if component["kind"] == "targeted_reference"
                    }
                    self.assertEqual(
                        {expected[reference] for reference in references},
                        actual_paths,
                    )
                    observed.update(references)
            return original_frontier(**kwargs)

        manifest = json.loads((EVAL.DIST_SKILLS / EVAL.RUNTIME_NAME /
                               ".changeforge-build-manifest.json").read_text())
        cases = EVAL._fixture_cases(json.loads(EVAL.FIXTURES.read_text()))
        with mock.patch.object(EVAL, "layer3_selector_control_projections",
                               return_value=selected_documents), mock.patch.object(
            EVAL, "_admissible_selector_equivalence_classes",
            side_effect=empty_selection_classes,
        ), mock.patch.object(EVAL, "_dominance_frontier_projection",
                             side_effect=inspect_candidates):
            result = EVAL._evaluate_admissible_context_compositions(
                cases=cases, runtime_manifests={EVAL.RUNTIME_NAME: manifest}
            )
        return result, observed

    def test_admissible_binding_cache_preserves_professional_entry_and_subject_identity(self) -> None:
        owners = {"logging-design-gate", "reliability-observability-gate"}
        result, observed = self._bounded_reference_compositions(owners)
        self.assertEqual(owners, {owner for owner, _path in observed})
        self.assertGreater(len(observed), len(owners))
        self.assertEqual([], [error for error in result["errors"]
                              if "coverage missing" not in error
                              and " measurement" not in error])
        # Same logical source and build identity in a distinct subject must
        # resolve that subject's files, never targets retained from the first.
        with tempfile.TemporaryDirectory() as raw:
            skills = Path(raw) / "skills"
            runtime = skills / EVAL.RUNTIME_NAME
            runtime.mkdir(parents=True)
            original = EVAL.DIST_SKILLS / EVAL.RUNTIME_NAME
            shutil.copy2(original / ".changeforge-build-manifest.json", runtime)
            for owner in owners:
                shutil.copytree(original / owner, runtime / owner)
            with mock.patch.object(EVAL, "DIST_SKILLS", skills):
                second, second_observed = self._bounded_reference_compositions(owners)
            self.assertEqual(observed, second_observed)
            self.assertEqual(result["inventory"], second["inventory"])

    def test_admissible_binding_cache_revalidates_next_evaluation(self) -> None:
        owner = "logging-design-gate"
        initial, observed = self._bounded_reference_compositions({owner})
        self.assertTrue(observed)
        self.assertFalse(any("Runtime" in error for error in initial["errors"]))
        partition_path = EVAL.DIST_SKILLS / EVAL.RUNTIME_NAME / owner / (
            "references/runtime/reference-records"
        ) / f"{owner}.json"
        original = partition_path.read_bytes()
        manifest_path = EVAL.DIST_SKILLS / EVAL.RUNTIME_NAME / ".changeforge-build-manifest.json"
        original_manifest = manifest_path.read_bytes()
        try:
            for field, value, error in (
                ("load_when", "changed binding fixture", "does not bind one Runtime record"),
                ("path", "../outside.md", "malformed"),
            ):
                with self.subTest(field=field):
                    partition = json.loads(original)
                    partition["reference_records"][0][field] = value
                    partition_path.write_text(json.dumps(partition))
                    if field == "path":
                        manifest = json.loads(original_manifest)
                        manifest["authoritative_build_inputs"]["sha256"] = "f" * 64
                        manifest_path.write_text(json.dumps(manifest))
                    result, _ = self._bounded_reference_compositions({owner})
                    self.assertTrue(any(error in message for message in result["errors"]),
                                    result["errors"])
        finally:
            partition_path.write_bytes(original)
            manifest_path.write_bytes(original_manifest)

    def _small_frontier_arguments(self):
        captured = []
        original = EVAL._dominance_frontier_projection

        def capture(**kwargs):
            captured.append(copy.deepcopy(kwargs))
            return original(**kwargs)

        with mock.patch.object(EVAL, "_dominance_frontier_projection", side_effect=capture):
            self._bounded_reference_compositions(
                {"logging-design-gate", "reliability-observability-gate"}
            )
        self.assertEqual(1, len(captured))
        return captured[0]

    def test_frontier_token_reuse_matches_whole_rendering_at_boundaries(self) -> None:
        def measured(texts):
            return EVAL._render_signature_tokens(
                {"components": [{"_text": text} for text in texts]}
            )

        for left in ("# A.", "trailing\r\n", "x!!!", "x/ ", "<|endoftext|>", "x中文"):
            for right in ("# B", "next", "<!--", "0", "/", "/a", " ", "\r\n", "", "中文"):
                texts = [left, right, "last."]
                rendered = "\n\n".join(text.rstrip() for text in texts)
                with self.subTest(texts=texts):
                    self.assertEqual(EVAL.count_o200k_base_tokens(rendered), measured(texts))

        limit = EVAL.CONTEXT_BUDGET_LIMITS["task"]["hard_ceiling"]
        prefix = "# X.\n\nx"
        for expected in (limit - 1, limit, limit + 1):
            suffix = " x" * (expected - EVAL.count_o200k_base_tokens(prefix))
            self.assertEqual(expected, EVAL.count_o200k_base_tokens(prefix + suffix))
            self.assertEqual(expected, measured(["# X.", "x" + suffix]))

    def test_frontier_unknown_tokenizer_uses_whole_rendering(self) -> None:
        self.addCleanup(EVAL._known_frontier_tokenizer.cache_clear)
        encoding = EVAL._o200k_base_encoding()
        for name, pattern in (("other", encoding._pat_str), ("o200k_base", "changed")):
            EVAL._known_frontier_tokenizer.cache_clear()
            with mock.patch.object(EVAL, "_o200k_base_encoding") as get_encoding, mock.patch.object(
                EVAL, "count_o200k_base_tokens", wraps=EVAL.count_o200k_base_tokens
            ) as count:
                get_encoding.return_value.name = name
                get_encoding.return_value._pat_str = pattern
                EVAL._render_signature_tokens(
                    {"components": [{"_text": "A."}, {"_text": "# B"}]}
                )
                count.assert_called_once_with("A.\n\n# B")

    def test_frontier_preserves_complete_mapping_order_and_soft_target_ties(self) -> None:
        def digest(value):
            return hashlib.sha256(EVAL._canonical_json_text(value).encode()).hexdigest()

        candidates = {name: {} for name in EVAL.ADMISSIBLE_BUDGET_CLASSES}
        rows = candidates["task"]
        for owner, stage, text in (
            ("owner-2", 1, "x"),
            ("owner", 2, "x x"),
            ("owner", 10, "y y"),
            ("owner", 3, "x"),
        ):
            refs = ((owner, "reference.md"),)
            key = (owner, "task", "main", 1, 1, 0, refs, stage, refs, ())
            component = EVAL._component("fixture", "input.md", text)
            rows[key] = {
                "professional_skill": owner,
                "selected_layer3": ["shared"],
                "stage_loaded_references": refs,
                "components": [component],
                "render_signature": ((component["kind"], component["sha256"]),),
            }

        expected = hashlib.sha256()
        winners = []
        for key in sorted(rows, key=repr):
            tokens = rows[key]["components"][0]["tokens"]
            signature = digest(rows[key]["render_signature"])
            if tokens > 1:
                winners.append((tokens, digest(key), signature))
            record = {
                "budget_class": "task",
                "canonical_reduction_key": key,
                "render_signature_sha256": signature,
                "tokens": tokens,
            }
            expected.update((EVAL._canonical_json_text(record) + "\n").encode())

        with mock.patch.dict(EVAL.CONTEXT_BUDGET_LIMITS["task"], soft_target=1), mock.patch.object(
            EVAL, "_sha256_text", wraps=EVAL._sha256_text
        ) as hashed:
            actual = EVAL._dominance_frontier_projection(
                canonical_candidates=candidates, authority={}, control_projections={}
            )
        self.assertEqual(expected.hexdigest(), actual["mapping_digest"])
        self.assertEqual(len(rows), actual["mapping_row_count"])
        role = actual["budget_classes"]["task"]
        self.assertEqual(2, role["over_target_candidate_count"])
        self.assertEqual(
            [{"member": "owner-2", "maximum_tokens": 1}],
            role["outside"]["professional"],
        )
        witness, = role["frontier_witnesses"]["layer3"]
        self.assertEqual(
            max(winners),
            (witness["maximum_tokens"], witness["canonical_reduction_key_sha256"],
             witness["render_signature_sha256"]),
        )
        calls = Counter(call.args[0] for call in hashed.call_args_list)
        for key, row in rows.items():
            self.assertEqual(
                int(row["components"][0]["tokens"] > 1),
                calls[EVAL._canonical_json_text(key)],
            )
            self.assertEqual(1, calls[EVAL._canonical_json_text(row["render_signature"])])

    def test_parallel_frontier_preserves_complete_serial_projection(self) -> None:
        arguments = self._small_frontier_arguments()
        exact = EVAL._render_signature_tokens

        def serial_rows(rows, *, signature_tokens, executor):
            for key, candidate in sorted(rows.items(), key=lambda item: repr(item[0])):
                signature = candidate["render_signature"]
                if signature not in signature_tokens:
                    signature_tokens[signature] = EVAL.count_o200k_base_tokens(
                        "\n\n".join(
                            item["_text"].rstrip() for item in candidate["components"]
                        )
                    )
                yield key, candidate, signature_tokens[signature]

        with mock.patch.object(EVAL, "_measured_frontier_candidates", side_effect=serial_rows):
            expected = EVAL._dominance_frontier_projection(**arguments)
        unique_signatures = {
            candidate["render_signature"]
            for rows in arguments["canonical_candidates"].values()
            for candidate in rows.values()
        }
        for workers in (1, 2, 4):
            calls = Counter()
            lock = threading.Lock()

            def measured(candidate):
                with lock:
                    calls[candidate["render_signature"]] += 1
                return exact(candidate)

            with self.subTest(workers=workers), mock.patch.object(
                EVAL, "FRONTIER_TOKEN_WORKERS", workers
            ), mock.patch.object(EVAL, "FRONTIER_TOKEN_CHUNK_SIZE", 2), mock.patch.object(
                EVAL, "_render_signature_tokens", side_effect=measured
            ):
                actual = EVAL._dominance_frontier_projection(**arguments)
            # Full equality includes mapping digest, distributions, memberships,
            # source bindings and every witness. Each invocation starts fresh.
            self.assertEqual(expected, actual)
            self.assertEqual(Counter({signature: 1 for signature in unique_signatures}), calls)

    def test_parallel_frontier_bounds_work_and_preserves_ordered_identity(self) -> None:
        def candidate(texts):
            components = [EVAL._component("fixture", f"fixture:{index}", text)
                          for index, text in enumerate(texts)]
            return {"components": components,
                    "render_signature": tuple((item["kind"], item["sha256"])
                                              for item in components)}

        values = [candidate([text]) for text in (
            "warm – <|endoftext|> 中文", "first batch", "slow", "fast", "changed text"
        )]
        values.extend([values[0], candidate(["alpha ", "beta"]),
                       candidate(["beta", "alpha "])])
        rows = {(index,): value for index, value in enumerate(values)}
        exact = EVAL._render_signature_tokens
        expected = [(key, value, exact(value)) for key, value in rows.items()]
        gate = threading.Event()
        lock = threading.Lock()
        completed = []
        calls = Counter()

        def measured(value):
            text = value["components"][0]["_text"]
            if text == "slow":
                self.assertTrue(gate.wait(5), "second chunk did not complete")
            result = exact(value)
            with lock:
                calls[value["render_signature"]] += 1
                completed.append(text)
            if text == "fast":
                gate.set()
            return result

        class ObservedExecutor(ThreadPoolExecutor):
            def __init__(self, **kwargs):
                super().__init__(**kwargs)
                self.pending = 0
                self.maximum_pending = 0
                self.chunk_sizes = []

            def submit(self, fn, *args, **kwargs):
                with lock:
                    self.pending += 1
                    self.maximum_pending = max(self.maximum_pending, self.pending)
                    self.chunk_sizes.append(len(args[0]))
                future = super().submit(fn, *args, **kwargs)

                def finished(_future):
                    with lock:
                        self.pending -= 1

                future.add_done_callback(finished)
                return future

        cache = {}
        with mock.patch.object(EVAL, "FRONTIER_TOKEN_WORKERS", 2), mock.patch.object(
            EVAL, "FRONTIER_TOKEN_CHUNK_SIZE", 1
        ), mock.patch.object(EVAL, "_render_signature_tokens", side_effect=measured):
            with ObservedExecutor(max_workers=2) as executor:
                actual = list(EVAL._measured_frontier_candidates(
                    rows, signature_tokens=cache, executor=executor
                ))
                repeated_budget = list(EVAL._measured_frontier_candidates(
                    {(8,): values[2], (9,): values[3]},
                    signature_tokens=cache, executor=executor,
                ))
        self.assertEqual(expected, actual)
        self.assertEqual([exact(values[2]), exact(values[3])],
                         [row[2] for row in repeated_budget])
        self.assertLess(completed.index("fast"), completed.index("slow"))
        self.assertEqual(Counter({value["render_signature"]: 1 for value in values}), calls)
        self.assertEqual(0, executor.pending)
        self.assertLessEqual(executor.maximum_pending, 2)
        self.assertTrue(executor.chunk_sizes)
        self.assertLessEqual(max(executor.chunk_sizes), 1)

    def test_parallel_frontier_worker_failure_does_not_publish_partial_report(self) -> None:
        arguments = self._small_frontier_arguments()
        first_rows = next(rows for rows in arguments["canonical_candidates"].values() if rows)
        signatures = list(dict.fromkeys(candidate["render_signature"] for _key, candidate
                                       in sorted(first_rows.items(), key=lambda item: repr(item[0]))))
        self.assertGreater(len(signatures), 1)
        failure_signature = signatures[1]
        exact = EVAL._render_signature_tokens

        def failed(candidate):
            if candidate["render_signature"] == failure_signature:
                raise ValueError("exact tokenizer worker failure")
            return exact(candidate)

        with mock.patch.object(EVAL, "_render_signature_tokens", side_effect=failed):
            cache = {}
            with ThreadPoolExecutor(max_workers=EVAL.FRONTIER_TOKEN_WORKERS) as executor:
                with self.assertRaisesRegex(ValueError, "exact tokenizer worker failure"):
                    list(EVAL._measured_frontier_candidates(
                        first_rows, signature_tokens=cache, executor=executor
                    ))
            self.assertEqual({}, cache)
            with mock.patch.object(EVAL, "evaluate", side_effect=lambda _mode:
                                   EVAL._dominance_frontier_projection(**arguments)), mock.patch.object(
                EVAL, "_write_reports"
            ) as write_reports, redirect_stderr(io.StringIO()):
                self.assertEqual(1, EVAL.main([]))
            write_reports.assert_not_called()

    def test_admissible_composition_inventory_is_source_derived(self) -> None:
        composition = self._admissible_report()
        authority = EVAL._selector_authority()
        projections = EVAL.layer3_selector_control_projections(authority)

        self.assertEqual(
            "changeforge.admissible-context-composition-eval/v1",
            composition["contract"],
        )
        self.assertFalse(composition["parallel_catalog"])
        self.assertEqual(
            authority["inventory"],
            composition["selector_authority_inventory"],
        )
        self.assertEqual(len(projections), composition["inventory"]["professional_count"])
        self.assertEqual(
            sum(len(item["selection_surfaces"]) for item in projections.values()),
            composition["inventory"]["owner_surface_count"],
        )
        self.assertGreater(
            composition["inventory"]["legal_selection_equivalence_class_count"],
            composition["inventory"]["owner_surface_count"],
        )
        self.assertGreater(composition["inventory"]["positive_selector_case_count"], 0)
        self.assertEqual(
            composition["inventory"]["positive_selector_case_count"],
            composition["inventory"]["nearest_negative_case_count"],
        )
        self.assertGreater(composition["inventory"]["professional_reference_count"], 0)
        self.assertGreater(
            composition["inventory"]["professional_reference_conflict_count"],
            0,
        )
        self.assertGreater(composition["inventory"]["nested_reference_count"], 0)
        self.assertGreater(
            composition["inventory"]["legal_nested_reference_combination_count"],
            composition["inventory"]["nested_reference_count"],
        )
        self.assertGreater(composition["inventory"]["dominated_reference_subset_count"], 0)
        self.assertEqual(
            composition["inventory"]["candidate_composition_count"],
            composition["inventory"]["coverage_mapping_count"],
        )
        self.assertLess(
            composition["inventory"]["canonical_representative_count"],
            composition["inventory"]["coverage_mapping_count"],
        )
        self.assertLessEqual(
            composition["inventory"]["exact_measurement_count"],
            composition["inventory"]["canonical_representative_count"],
        )
        self.assertEqual(
            {
                "src/registry/professional-skills.yaml",
                "src/registry/foundation-skills.yaml",
                "src/registry/domain-skills.yaml",
            },
            set(composition["source_scope"]["registries"]),
        )

    def test_admissible_compositions_cover_required_owner_and_layer_shapes(self) -> None:
        composition = self._admissible_report()

        self.assertEqual(
            {
                "analysis_foundation_domain",
                "analyzed_task_three_layer3",
                "review_domain_foundation",
                "nested_targeted_references",
                "direct_main_owner",
                "initial_analysis_main_owner",
                "analyzed_brief_owner",
            },
            {
                key
                for key, covered in composition["required_coverage"].items()
                if covered
            },
        )
        counts = composition["inventory"]["layer3_cardinality_counts"]
        self.assertTrue({"0", "1", "2", "3", "4"} <= {key for key, count in counts.items() if count})
        obligations = composition["obligation_preservation"]
        self.assertTrue(obligations["professional_preserved"])
        self.assertTrue(obligations["domain_authorization_preserved"])
        self.assertTrue(obligations["review_selection_independent"])
        self.assertTrue(obligations["receipts_replayed"])
        self.assertTrue(obligations["route_once_input_only"])
        self.assertTrue(obligations["staged_reference_obligations_preserved"])
        self.assertEqual(0, obligations["routing_classification_calls"])
        inventory = composition["inventory"]
        self.assertGreater(inventory["stage_measurement_count"], 0)
        self.assertGreater(inventory["valid_carried_predecessor_count"], 0)
        self.assertEqual(0, inventory["carrier_failure_count"])
        self.assertEqual(0, inventory["dropped_reference_obligation_count"])
        self.assertEqual(0, inventory["required_output_receipt_failure_count"])
        self.assertGreater(inventory["required_output_receipt_count"], 0)
        self.assertGreaterEqual(inventory["maximum_selected_reference_count"], 4)

    def test_admissible_compositions_fail_closed_without_truncation(self) -> None:
        forbidden = self._admissible_report()["forbidden_combinations"]

        self.assertNotIn("maximum_layer3", forbidden)
        self.assertNotIn("overflow_failure_id", forbidden)
        self.assertNotIn("over_max_rejection_count", forbidden)
        self.assertGreater(forbidden["unauthorized_exact_rejection_count"], 0)
        self.assertGreater(forbidden["duplicate_exact_rejection_count"], 0)
        self.assertEqual(0, forbidden["silent_truncation_count"])
        self.assertFalse(self._admissible_report()["preselected_zero_overhead_extrapolatable"])
        self.assertEqual(0, forbidden["nearest_negative_leak_count"])
        self.assertEqual(0, forbidden["reference_conflict_leak_count"])
        self.assertEqual(0, forbidden["index_or_catalog_load_count"])
        inventory = self._admissible_report()["inventory"]
        self.assertEqual(1, inventory["maximum_loaded_reference_count"])
        self.assertEqual(0, inventory["four_plus_reference_measurement_count"])
        self.assertGreaterEqual(inventory["maximum_selected_reference_count"], 4)
        self.assertEqual(0, inventory["path_excluded_composition_count"])


    def test_admissible_composition_worst_cases_report_current_frontier(self) -> None:
        composition = self._admissible_report()
        targets = {
            budget_class: EVAL.CONTEXT_BUDGET_LIMITS[budget_class]["soft_target"]
            for budget_class in EVAL.ADMISSIBLE_BUDGET_CLASSES
        }

        for budget_class, target in targets.items():
            with self.subTest(budget_class=budget_class):
                maximum = composition["max_by_budget_class"][budget_class]
                self.assertEqual(
                    maximum["tokens"] <= target,
                    maximum["within_soft_target"],
                )
                self.assertEqual([], composition["errors"])
                self.assertTrue(maximum["route_obligations_preserved"])
                self.assertLessEqual(
                    len(maximum["stage_loaded_references"]), 1
                )
                self.assertFalse(
                    any(
                        path.endswith(("/index.md", "/catalog.md"))
                        for path in maximum["loaded_paths"]
                    )
                )

    def test_dominance_relation_oracle_rejects_counterfactuals(self) -> None:
        member_kinds = ("professional", "layer3", "active_reference")

        def witness(member: str, maximum_tokens: int) -> dict[str, object]:
            return {
                "member": member,
                "maximum_tokens": maximum_tokens,
                "canonical_reduction_key_sha256": "a" * 64,
                "render_signature_sha256": "b" * 64,
            }

        row = {
            "soft_target": 100,
            "frontier_counts": {kind: 2 for kind in member_kinds},
            "outside_counts": {kind: 2 for kind in member_kinds},
            "frontier_witnesses": {
                kind: [witness(f"{kind}-frontier-a", 101), witness(f"{kind}-frontier-b", 102)]
                for kind in member_kinds
            },
            "outside": {
                kind: [
                    {"member": f"{kind}-safe-a", "maximum_tokens": 99},
                    {"member": f"{kind}-safe-b", "maximum_tokens": 100},
                ]
                for kind in member_kinds
            },
        }
        relation = _reconstruct_budget_dominance_relation(row)
        projection = {
            "frontier_counts": {
                kind: len(relation["frontier"][kind]) for kind in member_kinds
            },
            "frontier": copy.deepcopy(relation["frontier"]),
            "safe_complement_counts": {
                kind: len(relation["safe_complement"][kind])
                for kind in member_kinds
            },
            "safe_complement": copy.deepcopy(relation["safe_complement"]),
        }
        _reconstruct_global_dominance_relation(relation, relation, projection)

        mutations: list[tuple[str, object, str]] = []
        deleted = copy.deepcopy(row)
        deleted["frontier_witnesses"]["professional"].pop()
        mutations.append(("delete", deleted, "count"))
        duplicate = copy.deepcopy(row)
        duplicate["outside"]["layer3"].append(
            copy.deepcopy(duplicate["outside"]["layer3"][0])
        )
        mutations.append(("duplicate", duplicate, "duplicate"))
        boundary = copy.deepcopy(row)
        boundary["frontier_witnesses"]["active_reference"][0]["maximum_tokens"] = 100
        mutations.append(("equal-target-frontier", boundary, "wrong side"))
        over_target = copy.deepcopy(row)
        over_target["outside"]["active_reference"][0]["maximum_tokens"] = 101
        mutations.append(("over-target-complement", over_target, "wrong side"))
        bad_witness = copy.deepcopy(row)
        bad_witness["frontier_witnesses"]["professional"][0][
            "canonical_reduction_key_sha256"
        ] = "invalid"
        mutations.append(("witness", bad_witness, "witness"))
        bad_count = copy.deepcopy(row)
        bad_count["outside_counts"]["professional"] = 3
        mutations.append(("count", bad_count, "count"))
        bad_member = copy.deepcopy(row)
        bad_member["outside"]["professional"][0]["member"] = ""
        mutations.append(("member", bad_member, "member"))
        for name, mutated, error in mutations:
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, error):
                _reconstruct_budget_dominance_relation(mutated)

        overlap = copy.deepcopy(projection)
        overlap["safe_complement"]["professional"].append(
            overlap["frontier"]["professional"][0]
        )
        overlap["safe_complement"]["professional"].sort()
        overlap["safe_complement_counts"]["professional"] += 1
        with self.assertRaisesRegex(ValueError, "overlap"):
            _reconstruct_global_dominance_relation(relation, relation, overlap)

        nonexhaustive = copy.deepcopy(projection)
        nonexhaustive["safe_complement"]["professional"].pop()
        nonexhaustive["safe_complement_counts"]["professional"] -= 1
        with self.assertRaisesRegex(ValueError, "nonexhaustive"):
            _reconstruct_global_dominance_relation(
                relation, relation, nonexhaustive
            )

        unsorted = copy.deepcopy(projection)
        unsorted["frontier"]["layer3"].reverse()
        with self.assertRaisesRegex(ValueError, "sorted"):
            _reconstruct_global_dominance_relation(relation, relation, unsorted)

        digest_mismatch = copy.deepcopy(projection)
        for placement_a, placement_b in (
            ("frontier", "safe_complement"),
        ):
            first = digest_mismatch[placement_a]["active_reference"].pop(0)
            second = digest_mismatch[placement_b]["active_reference"].pop(0)
            digest_mismatch[placement_a]["active_reference"].append(second)
            digest_mismatch[placement_b]["active_reference"].append(first)
            digest_mismatch[placement_a]["active_reference"].sort()
            digest_mismatch[placement_b]["active_reference"].sort()
        with self.assertRaisesRegex(ValueError, "digest/list mismatch"):
            _reconstruct_global_dominance_relation(
                relation, relation, digest_mismatch
            )

    def test_dominance_relation_test_is_not_an_authoritative_build_input(self) -> None:
        relative = Path("tests/scripts/test_eval_rendered_context_budget.py")
        workspace_before = (ROOT / relative).read_bytes()
        source_snapshot = VALIDATION.authoritative_build_input_snapshot(ROOT)
        with tempfile.TemporaryDirectory() as raw:
            subject = Path(raw) / "subject"
            for include_root in source_snapshot["include_roots"]:
                shutil.copytree(ROOT / include_root, subject / include_root)
            for include_file in source_snapshot["include_files"]:
                destination = subject / include_file
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(ROOT / include_file, destination)
            target = subject / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(workspace_before)
            before = VALIDATION.authoritative_build_input_snapshot(subject)
            target.write_bytes(workspace_before + b"\n# temporary dominance oracle mutation\n")
            after = VALIDATION.authoritative_build_input_snapshot(subject)
            included = subject / source_snapshot["include_files"][0]
            included.write_bytes(included.read_bytes() + b"\n")
            included_after = VALIDATION.authoritative_build_input_snapshot(subject)

        identity_fields = (
            "schema_version",
            "kind",
            "algorithm",
            "record_format",
            "include_roots",
            "include_files",
            "exclusions",
            "file_count",
            "sha256",
        )
        self.assertEqual(
            {field: before[field] for field in identity_fields},
            {field: after[field] for field in identity_fields},
        )
        self.assertEqual(source_snapshot["sha256"], before["sha256"])
        self.assertEqual(
            VALIDATION.runtime_asset_build_identity(before["sha256"]),
            VALIDATION.runtime_asset_build_identity(after["sha256"]),
        )
        self.assertNotEqual(after["sha256"], included_after["sha256"])
        self.assertNotEqual(
            VALIDATION.runtime_asset_build_identity(after["sha256"]),
            VALIDATION.runtime_asset_build_identity(included_after["sha256"]),
        )
        relative_text = relative.as_posix()
        self.assertNotIn(relative_text, before["include_files"])
        self.assertFalse(
            any(
                relative_text == root or relative_text.startswith(f"{root}/")
                for root in before["include_roots"]
            )
        )
        self.assertEqual(workspace_before, (ROOT / relative).read_bytes())

    def test_global_dominance_frontier_is_complete_and_source_derived(self) -> None:
        composition = self._admissible_report()
        frontier = composition["dominance_frontier"]

        for budget_class, row in frontier["budget_classes"].items():
            self.assertGreater(row["candidate_count"], 0)
            self.assertGreater(row["exact_render_signature_count"], 0)
            self.assertLessEqual(
                row["exact_render_signature_count"], row["candidate_count"]
            )
            self.assertGreaterEqual(row["over_target_candidate_count"], 0)
            self.assertLessEqual(
                row["over_target_candidate_count"], row["candidate_count"]
            )

        budget_relations = {
            budget_class: _reconstruct_budget_dominance_relation(row)
            for budget_class, row in frontier["budget_classes"].items()
        }
        task_relation = budget_relations["task"]
        review_relation = budget_relations["review"]
        global_union = frontier["global_task_review_union"]
        reconstructed_global = _reconstruct_global_dominance_relation(
            task_relation,
            review_relation,
            global_union,
        )
        self.assertEqual(
            {
                member_kind: len(reconstructed_global["frontier"][member_kind])
                for member_kind in _DOMINANCE_MEMBER_KINDS
            },
            global_union["frontier_counts"],
        )
        self.assertEqual(
            {
                member_kind: len(
                    reconstructed_global["safe_complement"][member_kind]
                )
                for member_kind in _DOMINANCE_MEMBER_KINDS
            },
            global_union["safe_complement_counts"],
        )
        actual_membership_sha256 = {
            f"{placement}_{member_kind}": _dominance_membership_sha256(
                global_union[placement][member_kind]
            )
            for placement in ("frontier", "safe_complement")
            for member_kind in _DOMINANCE_MEMBER_KINDS
        }
        self.assertEqual(
            reconstructed_global["membership_sha256"],
            actual_membership_sha256,
        )
        runtime_manifest_path = (
            "dist/universal/skills/recommended/.changeforge-build-manifest.json"
        )
        control_projection_authority = EVAL._selector_authority()
        expected_control_projections = EVAL.layer3_selector_control_projections(
            control_projection_authority
        )
        expected_source_fingerprints = {
            "runtime_manifest": {
                "runtime": EVAL.RUNTIME_NAME,
                "path": runtime_manifest_path,
                "sha256": hashlib.sha256(
                    (ROOT / runtime_manifest_path).read_bytes()
                ).hexdigest(),
            },
            "capsule_source": {
                "path": EVAL.FIXTURES.relative_to(ROOT).as_posix(),
                "sha256": hashlib.sha256(EVAL.FIXTURES.read_bytes()).hexdigest(),
            },
            "control_projection_sha256": EVAL._sha256_text(
                EVAL._canonical_json_text(expected_control_projections)
            ),
            "registries": {
                path.relative_to(ROOT).as_posix(): hashlib.sha256(
                    path.read_bytes()
                ).hexdigest()
                for path in (
                    EVAL.DOMAIN_REGISTRY,
                    EVAL.FOUNDATION_REGISTRY,
                    EVAL.PROFESSIONAL_REGISTRY,
                )
            },
        }
        actual_source_fingerprints = dict(frontier["source_fingerprints"])
        selector_authority_sha256 = actual_source_fingerprints.pop(
            "selector_authority_sha256"
        )
        render_component_inventory = actual_source_fingerprints.pop(
            "render_component_inventory"
        )
        self.assertEqual(expected_source_fingerprints, actual_source_fingerprints)
        self.assertRegex(selector_authority_sha256, r"\A[0-9a-f]{64}\Z")
        self.assertGreater(render_component_inventory["count"], 0)
        self.assertRegex(
            render_component_inventory["mapping_sha256"],
            r"\A[0-9a-f]{64}\Z",
        )
        self.assertEqual(
            composition["inventory"]["canonical_representative_count"],
            frontier["mapping_row_count"],
        )
        self.assertRegex(frontier["mapping_digest"], r"\A[0-9a-f]{64}\Z")
        self.assertEqual(
            {
                "canonical_representatives_exhausted": True,
                "index_or_catalog_preload": False,
                "numeric_cap": None,
                "task_matcher": False,
                "truncation": False,
            },
            frontier["completeness"],
        )
        consumer_boundary = frontier["consumer_boundary"]
        self.assertTrue(consumer_boundary["projection_only"])
        self.assertEqual([], consumer_boundary["runtime_consumers"])
        self.assertEqual([], consumer_boundary["build_consumers"])
        checked_paths = (
            "scripts/build.py",
            "scripts/validation_utils.py",
            "src/control-prompts/main-control-agent.md",
            "src/control-skills/engineering-control-plane/references/"
            "professional-skill-router.md",
        )
        self.assertEqual(
            {
                path: hashlib.sha256((ROOT / path).read_bytes()).hexdigest()
                for path in checked_paths
            },
            consumer_boundary["checked_path_fingerprints"],
        )
        for budget_class, row in frontier["budget_classes"].items():
            relation = budget_relations[budget_class]
            self.assertEqual(
                {
                    member_kind: len(relation["frontier"][member_kind])
                    for member_kind in _DOMINANCE_MEMBER_KINDS
                },
                row["frontier_counts"],
            )
            self.assertEqual(
                {
                    member_kind: len(relation["safe_complement"][member_kind])
                    for member_kind in _DOMINANCE_MEMBER_KINDS
                },
                row["outside_counts"],
            )
            maximum_tokens = max(
                [
                    item["maximum_tokens"]
                    for item in row["outside"]["active_reference"]
                ]
                + [
                    item["maximum_tokens"]
                    for item in row["frontier_witnesses"]["active_reference"]
                ]
            )
            self.assertEqual(row["token_distribution"]["max"], maximum_tokens)
            self.assertLessEqual(
                maximum_tokens,
                EVAL.CONTEXT_BUDGET_LIMITS[budget_class]["hard_ceiling"],
            )
        for row in frontier["budget_classes"].values():
            for member_kind, witnesses in row["frontier_witnesses"].items():
                self.assertEqual(row["frontier_counts"][member_kind], len(witnesses))
                self.assertTrue(
                    all(witness["maximum_tokens"] > row["soft_target"] for witness in witnesses)
                )
                self.assertTrue(
                    all(
                        re.fullmatch(r"[0-9a-f]{64}", witness["canonical_reduction_key_sha256"])
                        for witness in witnesses
                    )
                )

    def test_current_frontier_preserves_obligations_and_hard_limits(self) -> None:
        composition = self._admissible_report()
        targets = {
            budget_class: EVAL.CONTEXT_BUDGET_LIMITS[budget_class]["soft_target"]
            for budget_class in EVAL.ADMISSIBLE_BUDGET_CLASSES
        }
        maxima = composition["max_by_budget_class"]
        self.assertEqual(set(targets), set(maxima))
        self.assertEqual(
            [],
            composition["errors"],
        )
        self.assertEqual(0, composition["inventory"]["dropped_reference_obligation_count"])
        self.assertEqual(0, composition["inventory"]["required_output_receipt_failure_count"])
        for budget_class, target in targets.items():
            with self.subTest(budget_class=budget_class):
                maximum = maxima[budget_class]
                distribution = composition["dominance_frontier"]["budget_classes"][
                    budget_class
                ]["token_distribution"]
                self.assertEqual(distribution["max"], maximum["tokens"])
                self.assertEqual(
                    maximum["tokens"] <= target,
                    maximum["within_soft_target"],
                )
                self.assertEqual(
                    maximum["tokens"]
                    <= EVAL.CONTEXT_BUDGET_LIMITS[budget_class]["hard_ceiling"],
                    maximum["within_hard_ceiling"],
                )
                self.assertTrue(maximum["within_hard_ceiling"])
                self.assertTrue(maximum["route_obligations_preserved"])

    def test_c1d_data_middleware_benchmark_witness_under_direct_target(self) -> None:
        authority = EVAL._selector_authority()
        projection = EVAL.layer3_selector_runtime_projection(
            authority,
            professional_skill="data-middleware-change-builder",
            profile="task-agent",
            selection_owner="main-control-agent",
            exact_layer3=None,
        )
        selection_classes, _inventory, errors = (
            EVAL._admissible_selector_equivalence_classes(authority, projection)
        )
        self.assertEqual([], errors)
        expected_layer3 = [
            "data-migration-design",
            "release-rollback",
            "permission-boundary-modeling",
        ]
        selected_class = next(
            item
            for item in selection_classes
            if item["selected_layer3"] == expected_layer3
        )
        receipt = selected_class["receipt"]
        self.assertEqual(
            [],
            EVAL.layer3_selector_runtime_selection_receipt_errors(
                receipt,
                expected_owner="main-control-agent",
                expected_profile="task-agent",
                expected_professional="data-middleware-change-builder",
                expected_selection_kind="implementation-risk",
                expected_selected_layer3=expected_layer3,
                expected_build_identity=receipt["build"],
            ),
        )
        self._assert_canonical_runtime_receipt(receipt)

        selected_owners = {"data-middleware-change-builder", *expected_layer3}
        selected_references = [
            (record["owner_skill"], record["path"])
            for record in projection["reference_records"]
            if record["owner_skill"] in selected_owners
        ]
        self.assertEqual(12, len(selected_references))
        context_authority = EVAL.reference_context_admissibility_authority(
            EVAL.load_yaml_file(EVAL.PROFESSIONAL_REGISTRY),
            EVAL.load_yaml_file(EVAL.FOUNDATION_REGISTRY),
            EVAL.load_yaml_file(EVAL.DOMAIN_REGISTRY),
            context="C1D named witness",
        )
        staged = EVAL.reference_context_staged_plan(
            context_authority,
            references=selected_references,
            path="direct",
            profile="task-agent",
            selection_owner="main-control-agent",
            available_carrier_fields=[],
            receipt_replayed=True,
            brief_current=False,
            review_fresh=True,
        )
        self.assertTrue(staged["reachable"])
        self.assertEqual(staged["selected_union"], staged["loaded_union"])
        self.assertEqual(12, len(staged["selected_union"]))
        benchmark = [
            "data-migration-design",
            "references/benchmarks-and-patterns.md",
        ]
        benchmark_stage = next(
            stage
            for stage in staged["stages"]
            if stage["loaded_references"] == [benchmark]
        )
        self.assertEqual(1, len(benchmark_stage["loaded_references"]))

        def source_professional_component() -> dict[str, object]:
            path = ROOT / "src/professional-skills/data-middleware-change-builder/SKILL.md"
            _metadata, raw_frontmatter, body = EVAL.parse_frontmatter(path)
            h1_titles, sections = BUILD._markdown_heading_sections(body)
            output = ["---", raw_frontmatter, "---", "", f"# {h1_titles[0]}"]
            for heading in BUILD.PROFESSIONAL_BUILT_KERNEL_HEADINGS:
                values = sections.get(heading, [])
                self.assertEqual(1, len(values))
                output.extend(["", f"## {heading}", "", values[0]])
            output.extend(BUILD._compact_jit_reference_delivery_lines("data-middleware-change-builder"))
            output.extend([
                "",
                "## Layer 3 Delivery",
                "",
                "Expanded Layer 3 roots exist only in this temporary stress projection.",
                "",
            ])
            return EVAL._component(
                "primary_skill",
                path.relative_to(ROOT).as_posix(),
                "\n".join(output),
            )

        document = json.loads(EVAL.FIXTURES.read_text(encoding="utf-8"))
        capsule = EVAL._capsule_envelopes(EVAL._fixture_cases(document))["task"]
        with tempfile.TemporaryDirectory() as raw:
            temporary_root = Path(raw)
            projection_errors: list[str] = []
            proof = BUILT_LINK_VALIDATOR._validate_complete_layer3_projection_at(
                temporary_root, projection_errors
            )
            self.assertEqual([], projection_errors)
            self.assertEqual(177, proof["projected_count"])
            projection_root = temporary_root / "expanded-layer3-validation"
            components = [
                EVAL._file_component(
                    "worker_prompt",
                    ROOT / "dist/copilot/project/.github/skills/recommended/data-middleware-change-builder/references/task-agent.md",
                ),
                source_professional_component(),
                *[
                    EVAL._file_component(
                        "layer3", projection_root / layer3 / "SKILL.md"
                    )
                    for layer3 in expected_layer3
                ],
                EVAL._file_component(
                    "layer3_reference",
                    projection_root
                    / "data-migration-design/references/benchmarks-and-patterns.md",
                ),
                capsule,
            ]
            measurement = EVAL._measure_context(
                components,
                budget_class="task",
            )
            self.assertEqual(
                sum(item["tokens"] for item in components),
                measurement["sum_component_tokens"],
            )
            self.assertTrue(measurement["within_hard_ceiling"])

    def test_frontend_named_direct_evidence_stays_singleton_and_under_target(self) -> None:
        authority = EVAL._selector_authority()
        projection = EVAL.layer3_selector_runtime_projection(
            authority,
            professional_skill="frontend-change-builder",
            profile="task-agent",
            selection_owner="main-control-agent",
            exact_layer3=None,
        )
        classes, _inventory, errors = EVAL._admissible_selector_equivalence_classes(
            authority, projection
        )
        self.assertEqual([], errors)
        expected_layer3 = [
            "interaction-state-modeling",
            "accessibility-inclusive-design",
            "web-platform-professional-usage",
        ]
        selected = next(
            item for item in classes if item["selected_layer3"] == expected_layer3
        )
        self._assert_canonical_runtime_receipt(selected["receipt"])

        evidence_references = [
            (record["owner_skill"], record["path"])
            for record in projection["reference_records"]
            if record.get("type") == "evidence-pattern"
            and record["owner_skill"]
            in {"frontend-change-builder", *expected_layer3}
        ]
        self.assertEqual(7, len(evidence_references))
        context_authority = EVAL.reference_context_admissibility_authority(
            EVAL.load_yaml_file(EVAL.PROFESSIONAL_REGISTRY),
            EVAL.load_yaml_file(EVAL.FOUNDATION_REGISTRY),
            EVAL.load_yaml_file(EVAL.DOMAIN_REGISTRY),
            context="frontend named Direct evidence",
        )
        owner_roots = {
            "frontend-change-builder": ROOT
            / "src/professional-skills/frontend-change-builder",
            **{
                owner: ROOT / "src/foundation/capabilities" / owner
                for owner in expected_layer3
            },
        }
        for reference in evidence_references:
            with self.subTest(reference=reference):
                staged = EVAL.reference_context_staged_plan(
                    context_authority,
                    references=[reference],
                    path="direct",
                    profile="task-agent",
                    selection_owner="main-control-agent",
                    available_carrier_fields=[],
                    receipt_replayed=True,
                    brief_current=False,
                    review_fresh=True,
                )
                self.assertTrue(staged["reachable"])
                self.assertEqual([list(reference)], staged["selected_union"])
                self.assertEqual([list(reference)], staged["loaded_union"])
                self.assertEqual(1, len(staged["stages"]))
                self.assertEqual(
                    [list(reference)], staged["stages"][0]["loaded_references"]
                )
                self.assertEqual(
                    [list(reference)], staged["stages"][0]["loaded_references"]
                )
                self.assertTrue(
                    staged["stages"][0]["required_output_receipts"], reference
                )

    def test_review_architecture_named_evidence_stays_singleton_and_under_target(self) -> None:
        authority = EVAL._selector_authority()
        projection = EVAL.layer3_selector_runtime_projection(
            authority,
            professional_skill="architecture-impact-reviewer",
            profile="review-agent",
            selection_owner="engineering-brief",
            exact_layer3=None,
        )
        classes, _inventory, errors = EVAL._admissible_selector_equivalence_classes(
            authority, projection
        )
        self.assertEqual([], errors)
        expected_layer3 = [
            "module-boundary-design",
            "implementation-structure-design",
            "technology-stack-selection",
        ]
        selected = next(
            item for item in classes if item["selected_layer3"] == expected_layer3
        )
        self._assert_canonical_runtime_receipt(selected["receipt"])

        selected_owners = {"architecture-impact-reviewer", *expected_layer3}
        selected_references = [
            (record["owner_skill"], record["path"])
            for record in projection["reference_records"]
            if record["owner_skill"] in selected_owners
        ]
        self.assertEqual(13, len(selected_references))
        context_authority = EVAL.reference_context_admissibility_authority(
            EVAL.load_yaml_file(EVAL.PROFESSIONAL_REGISTRY),
            EVAL.load_yaml_file(EVAL.FOUNDATION_REGISTRY),
            EVAL.load_yaml_file(EVAL.DOMAIN_REGISTRY),
            context="Review architecture named evidence",
        )
        staged = EVAL.reference_context_staged_plan(
            context_authority,
            references=selected_references,
            path="analyzed",
            profile="review-agent",
            selection_owner="engineering-brief",
            available_carrier_fields=[],
            receipt_replayed=True,
            brief_current=True,
            review_fresh=True,
        )
        self.assertTrue(staged["reachable"])
        self.assertEqual(
            sorted(staged["selected_union"]), sorted(staged["loaded_union"])
        )
        self.assertEqual(13, len(staged["selected_union"]))
        self.assertTrue(
            all(len(stage["loaded_references"]) == 1 for stage in staged["stages"])
        )

        owner_roots = {
            "architecture-impact-reviewer": ROOT
            / "src/professional-skills/architecture-impact-reviewer",
            **{
                owner: ROOT / "src/foundation/capabilities" / owner
                for owner in expected_layer3
            },
        }
        active_tokens = {
            (owner, path): EVAL.count_o200k_base_tokens(
                (owner_roots[owner] / path).read_text(encoding="utf-8")
            )
            for owner, path in selected_references
        }
        self.assertEqual(
            ("implementation-structure-design", "references/reuse-and-placement.md"),
            max(active_tokens, key=active_tokens.get),
        )
        maximum = self._admissible_report()["max_by_budget_class"]["review"]
        self.assertIsNotNone(maximum)
        self.assertTrue(maximum["within_hard_ceiling"])
        self.assertTrue(maximum["route_obligations_preserved"])


    def test_c1f_repository_tooling_named_direct_witness_is_bounded(self) -> None:
        authority = EVAL._selector_authority()
        projection = EVAL.layer3_selector_runtime_projection(
            authority,
            professional_skill="repository-tooling-change-builder",
            profile="task-agent",
            selection_owner="main-control-agent",
            exact_layer3=None,
        )
        classes, _inventory, errors = EVAL._admissible_selector_equivalence_classes(
            authority, projection
        )
        self.assertEqual([], errors)
        expected_layer3 = [
            "design-pattern-selection",
            "build-tool-professional-usage",
            "targeted-validation-selection",
        ]
        selected = next(
            item for item in classes if item["selected_layer3"] == expected_layer3
        )
        self._assert_canonical_runtime_receipt(selected["receipt"])

        selected_owners = {"repository-tooling-change-builder", *expected_layer3}
        selected_references = [
            (record["owner_skill"], record["path"])
            for record in projection["reference_records"]
            if record["owner_skill"] in selected_owners
        ]
        self.assertEqual(
            [
                ("repository-tooling-change-builder", "references/generator-and-plugin-contracts.md"),
                ("repository-tooling-change-builder", "references/harness-validity-contracts.md"),
                ("repository-tooling-change-builder", "references/repository-automation-contracts.md"),
                ("repository-tooling-change-builder", "references/workspace-build-and-git-modes.md"),
                ("build-tool-professional-usage", "references/benchmarks-and-patterns.md"),
                ("build-tool-professional-usage", "references/checklist.md"),
                ("build-tool-professional-usage", "references/evidence-patterns.md"),
                ("design-pattern-selection", "references/pattern-evidence-record.md"),
                ("targeted-validation-selection", "references/repository-command-entry-evidence.md"),
            ],
            selected_references,
        )
        context_authority = EVAL.reference_context_admissibility_authority(
            EVAL.load_yaml_file(EVAL.PROFESSIONAL_REGISTRY),
            EVAL.load_yaml_file(EVAL.FOUNDATION_REGISTRY),
            EVAL.load_yaml_file(EVAL.DOMAIN_REGISTRY),
            context="C1F repository-tooling named Direct witness",
        )
        staged = EVAL.reference_context_staged_plan(
            context_authority,
            references=selected_references,
            path="direct",
            profile="task-agent",
            selection_owner="main-control-agent",
            available_carrier_fields=[],
            receipt_replayed=True,
            brief_current=False,
            review_fresh=True,
        )
        self.assertTrue(staged["reachable"])
        expected_selected_union = [list(reference) for reference in selected_references]
        expected_loaded_union = [list(reference) for reference in sorted(selected_references)]
        self.assertEqual(expected_selected_union, staged["selected_union"])
        self.assertEqual(expected_loaded_union, staged["loaded_union"])
        self.assertEqual(
            {tuple(reference) for reference in expected_selected_union},
            {tuple(reference) for reference in expected_loaded_union},
        )
        self.assertEqual(9, len(staged["selected_union"]))
        self.assertEqual(9, len(staged["loaded_union"]))
        self.assertEqual(9, len(staged["stages"]))
        self.assertEqual(9, len(staged["required_output_receipts"]))
        self.assertEqual(
            expected_loaded_union,
            [stage["loaded_references"][0] for stage in staged["stages"]],
        )
        self.assertTrue(
            all(
                len(stage["loaded_references"]) == 1
                and stage["carried_predecessors"] == []
                for stage in staged["stages"]
            )
        )
        self.assertNotEqual(expected_selected_union, expected_selected_union[:-1])
        self.assertNotEqual(expected_loaded_union, expected_loaded_union[:-1])
        active_reference = [
            "repository-tooling-change-builder",
            "references/generator-and-plugin-contracts.md",
        ]
        active_stage = next(
            stage for stage in staged["stages"]
            if stage["loaded_references"] == [active_reference]
        )
        self.assertEqual(4, active_stage["stage"])
        self.assertEqual([], active_stage["carried_predecessors"])
        self.assertEqual(
            [{
                "reference": active_reference,
                "required_outputs": ["boundary-decision", "selected-approach", "proof-limit"],
            }],
            active_stage["required_output_receipts"],
        )

        def compact_source_component(
            kind: str,
            path: Path,
            headings: tuple[str, ...],
            selector: str | None,
        ) -> dict[str, object]:
            _metadata, raw_frontmatter, body = EVAL.parse_frontmatter(path)
            h1_titles, sections = BUILD._markdown_heading_sections(body)
            output = ["---", raw_frontmatter, "---", "", f"# {h1_titles[0]}"]
            for heading in headings:
                values = sections.get(heading, [])
                if not values and heading == "Inputs":
                    continue
                self.assertEqual(1, len(values))
                output.extend(["", f"## {heading}", "", values[0]])
            output.extend(BUILD._compact_jit_reference_delivery_lines(selector))
            output.append("")
            return EVAL._component(kind, path.relative_to(ROOT).as_posix(), "\n".join(output))

        document = json.loads(EVAL.FIXTURES.read_text(encoding="utf-8"))
        capsule = EVAL._capsule_envelopes(EVAL._fixture_cases(document))["task"]
        components = [
            EVAL._file_component(
                "worker_prompt",
                ROOT / "dist/copilot/project/.github/skills/recommended/repository-tooling-change-builder/references/task-agent.md",
            ),
            compact_source_component(
                "primary_skill",
                ROOT / "src/professional-skills/repository-tooling-change-builder/SKILL.md",
                BUILD.PROFESSIONAL_BUILT_KERNEL_HEADINGS,
                "repository-tooling-change-builder",
            ),
            *[
                compact_source_component(
                    "layer3",
                    ROOT / "src/foundation/capabilities" / owner / "SKILL.md",
                    BUILD.FOUNDATION_BUILT_KERNEL_HEADINGS,
                    None,
                )
                for owner in expected_layer3
            ],
            EVAL._file_component(
                "layer3_reference",
                ROOT / "src/professional-skills/repository-tooling-change-builder/references/generator-and-plugin-contracts.md",
            ),
            capsule,
        ]
        self._assert_semantic_budget_witness(
            components,
            budget_class="task",
            expected_components=[
                (
                    "worker_prompt",
                    "dist/copilot/project/.github/skills/recommended/repository-tooling-change-builder/references/task-agent.md",
                ),
                (
                    "primary_skill",
                    "src/professional-skills/repository-tooling-change-builder/"
                    "SKILL.md",
                ),
                *[
                    (
                        "layer3",
                        f"src/foundation/capabilities/{owner}/SKILL.md",
                    )
                    for owner in expected_layer3
                ],
                (
                    "layer3_reference",
                    "src/professional-skills/repository-tooling-change-builder/"
                    "references/generator-and-plugin-contracts.md",
                ),
                ("dispatch_assignment", capsule["path"]),
            ],
        )

    def test_c1f_reliability_named_review_witness_is_bounded(self) -> None:
        authority = EVAL._selector_authority()
        projection = EVAL.layer3_selector_runtime_projection(
            authority,
            professional_skill="reliability-observability-gate",
            profile="review-agent",
            selection_owner="engineering-brief",
            exact_layer3=None,
        )
        classes, _inventory, errors = EVAL._admissible_selector_equivalence_classes(
            authority, projection
        )
        self.assertEqual([], errors)
        expected_layer3 = [
            "degradation-circuit-breaking",
            "observability",
            "backup-recovery",
        ]
        selected = next(
            item for item in classes if item["selected_layer3"] == expected_layer3
        )
        self._assert_canonical_runtime_receipt(selected["receipt"])

        selected_owners = {"reliability-observability-gate", *expected_layer3}
        selected_references = [
            (record["owner_skill"], record["path"])
            for record in projection["reference_records"]
            if record["owner_skill"] in selected_owners
        ]
        expected_selected_references = [
            ("reliability-observability-gate", "references/checklist.md"),
            ("reliability-observability-gate", "references/evidence-patterns.md"),
            ("reliability-observability-gate", "references/reliability-output-and-gates.md"),
            ("reliability-observability-gate", "references/solution-optimality.md"),
            ("degradation-circuit-breaking", "references/benchmarks-and-patterns.md"),
            ("degradation-circuit-breaking", "references/checklist.md"),
            ("degradation-circuit-breaking", "references/evidence-patterns.md"),
            ("observability", "references/benchmarks-and-patterns.md"),
            ("observability", "references/checklist.md"),
            ("observability", "references/evidence-patterns.md"),
            ("backup-recovery", "references/benchmarks-and-patterns.md"),
            ("backup-recovery", "references/checklist.md"),
            ("backup-recovery", "references/evidence-patterns.md"),
        ]
        self.assertEqual(expected_selected_references, selected_references)
        self.assertEqual(13, len(selected_references))
        context_authority = EVAL.reference_context_admissibility_authority(
            EVAL.load_yaml_file(EVAL.PROFESSIONAL_REGISTRY),
            EVAL.load_yaml_file(EVAL.FOUNDATION_REGISTRY),
            EVAL.load_yaml_file(EVAL.DOMAIN_REGISTRY),
            context="C1F reliability named Review witness",
        )
        staged = EVAL.reference_context_staged_plan(
            context_authority,
            references=selected_references,
            path="analyzed",
            profile="review-agent",
            selection_owner="engineering-brief",
            available_carrier_fields=[],
            receipt_replayed=True,
            brief_current=True,
            review_fresh=True,
        )
        self.assertTrue(staged["reachable"])
        expected_selected_union = [list(reference) for reference in selected_references]
        expected_loaded_union = [list(reference) for reference in sorted(selected_references)]
        self.assertEqual(expected_selected_union, staged["selected_union"])
        self.assertEqual(expected_loaded_union, staged["loaded_union"])
        self.assertEqual(
            {tuple(reference) for reference in expected_selected_union},
            {tuple(reference) for reference in expected_loaded_union},
        )
        self.assertEqual(13, len(staged["selected_union"]))
        self.assertEqual(13, len(staged["loaded_union"]))
        self.assertEqual(13, len(staged["stages"]))
        self.assertEqual(13, len(staged["required_output_receipts"]))
        self.assertEqual(
            expected_loaded_union,
            [stage["loaded_references"][0] for stage in staged["stages"]],
        )
        self.assertTrue(
            all(
                len(stage["loaded_references"]) == 1
                and stage["carried_predecessors"] == []
                for stage in staged["stages"]
            )
        )
        self.assertNotEqual(expected_selected_union, expected_selected_union[:-1])
        self.assertNotEqual(expected_loaded_union, expected_loaded_union[:-1])
        active_reference = [
            "reliability-observability-gate",
            "references/reliability-output-and-gates.md",
        ]
        active_stage = next(
            stage for stage in staged["stages"]
            if stage["loaded_references"] == [active_reference]
        )
        self.assertEqual(11, active_stage["stage"])
        self.assertEqual([], active_stage["carried_predecessors"])
        self.assertEqual(
            [{
                "reference": active_reference,
                "required_outputs": ["gate-decision", "residual-risk"],
            }],
            active_stage["required_output_receipts"],
        )

        def compact_source_component(
            kind: str,
            path: Path,
            headings: tuple[str, ...],
            selector: str | None,
        ) -> dict[str, object]:
            _metadata, raw_frontmatter, body = EVAL.parse_frontmatter(path)
            h1_titles, sections = BUILD._markdown_heading_sections(body)
            output = ["---", raw_frontmatter, "---", "", f"# {h1_titles[0]}"]
            for heading in headings:
                values = sections.get(heading, [])
                if not values and heading == "Inputs":
                    continue
                self.assertEqual(1, len(values))
                output.extend(["", f"## {heading}", "", values[0]])
            output.extend(BUILD._compact_jit_reference_delivery_lines(selector))
            output.append("")
            return EVAL._component(kind, path.relative_to(ROOT).as_posix(), "\n".join(output))

        document = json.loads(EVAL.FIXTURES.read_text(encoding="utf-8"))
        capsule = EVAL._capsule_envelopes(EVAL._fixture_cases(document))["review"]
        components = [
            EVAL._file_component(
                "review_profile",
                ROOT / "dist/copilot/project/.github/skills/recommended/reliability-observability-gate/references/review-agent.md",
            ),
            compact_source_component(
                "primary_skill",
                ROOT / "src/professional-skills/reliability-observability-gate/SKILL.md",
                BUILD.PROFESSIONAL_BUILT_KERNEL_HEADINGS,
                "reliability-observability-gate",
            ),
            *[
                compact_source_component(
                    "layer3",
                    ROOT / "src/foundation/capabilities" / owner / "SKILL.md",
                    BUILD.FOUNDATION_BUILT_KERNEL_HEADINGS,
                    None,
                )
                for owner in expected_layer3
            ],
            EVAL._file_component(
                "layer3_reference",
                ROOT / "src/professional-skills/reliability-observability-gate/references/reliability-output-and-gates.md",
            ),
            capsule,
        ]
        measurement = EVAL._measure_context(
            components,
            budget_class="review",
        )
        self.assertEqual(
            sum(item["tokens"] for item in components),
            measurement["sum_component_tokens"],
        )
        self.assertTrue(measurement["within_hard_ceiling"])

    def test_c1g_delivery_release_named_task_and_review_witnesses_are_bounded(self) -> None:
        authority = EVAL._selector_authority()
        expected_layer3 = [
            "release-rollback",
            "version-compatibility",
            "configuration-runtime-policy",
        ]
        expected_selected_references = [
            ("delivery-release-gate", "references/checklist.md"),
            ("delivery-release-gate", "references/delivery-output-and-gates.md"),
            ("delivery-release-gate", "references/release-evidence-patterns.md"),
            ("release-rollback", "references/benchmarks-and-patterns.md"),
            ("release-rollback", "references/checklist.md"),
            ("release-rollback", "references/evidence-patterns.md"),
            ("version-compatibility", "references/checklist.md"),
            ("version-compatibility", "references/compatibility-benchmarks.md"),
            ("version-compatibility", "references/evidence-patterns.md"),
            ("configuration-runtime-policy", "references/benchmarks-and-patterns.md"),
            ("configuration-runtime-policy", "references/checklist.md"),
            ("configuration-runtime-policy", "references/evidence-patterns.md"),
        ]
        expected_loaded_union = [
            list(reference) for reference in sorted(expected_selected_references)
        ]
        context_authority = EVAL.reference_context_admissibility_authority(
            EVAL.load_yaml_file(EVAL.PROFESSIONAL_REGISTRY),
            EVAL.load_yaml_file(EVAL.FOUNDATION_REGISTRY),
            EVAL.load_yaml_file(EVAL.DOMAIN_REGISTRY),
            context="C1G delivery-release named Task and Review witnesses",
        )

        def compact_source_component(
            kind: str,
            path: Path,
            headings: tuple[str, ...],
            selector: str | None,
        ) -> dict[str, object]:
            _metadata, raw_frontmatter, body = EVAL.parse_frontmatter(path)
            h1_titles, sections = BUILD._markdown_heading_sections(body)
            output = ["---", raw_frontmatter, "---", "", f"# {h1_titles[0]}"]
            for heading in headings:
                values = sections.get(heading, [])
                if not values and heading == "Inputs":
                    continue
                self.assertEqual(1, len(values))
                output.extend(["", f"## {heading}", "", values[0]])
            output.extend(BUILD._compact_jit_reference_delivery_lines(selector))
            output.append("")
            return EVAL._component(
                kind,
                path.relative_to(ROOT).as_posix(),
                "\n".join(output),
            )

        document = json.loads(EVAL.FIXTURES.read_text(encoding="utf-8"))
        capsules = EVAL._capsule_envelopes(EVAL._fixture_cases(document))
        cases = (
            {
                "budget_class": "task",
                "profile": "task-agent",
                "selection_owner": "main-control-agent",
                "path": "direct",
                "brief_current": False,
                "receipt": "ff2e40b9dac8df918ee255de792fe38e76b797daa2053634bfbb982f98a3448a",
                "profile_path": ROOT / "dist/copilot/project/.github/skills/recommended/delivery-release-gate/references/task-agent.md",
                "profile_kind": "worker_prompt",
                "capsule": capsules["task"],
            },
            {
                "budget_class": "review",
                "profile": "review-agent",
                "selection_owner": "engineering-brief",
                "path": "analyzed",
                "brief_current": True,
                "receipt": "a315f22c298373562a6f6d6120b954f95dbef726a57b7bc9b13572b0d9ff3a58",
                "profile_path": ROOT / "dist/copilot/project/.github/skills/recommended/delivery-release-gate/references/review-agent.md",
                "profile_kind": "review_profile",
                "capsule": capsules["review"],
            },
        )
        for case in cases:
            with self.subTest(profile=case["profile"]):
                projection = EVAL.layer3_selector_runtime_projection(
                    authority,
                    professional_skill="delivery-release-gate",
                    profile=case["profile"],
                    selection_owner=case["selection_owner"],
                    exact_layer3=None,
                )
                classes, _inventory, errors = (
                    EVAL._admissible_selector_equivalence_classes(
                        authority, projection
                    )
                )
                self.assertEqual([], errors)
                selected = next(
                    item
                    for item in classes
                    if item["selected_layer3"] == expected_layer3
                )
                self._assert_canonical_runtime_receipt(selected["receipt"])
                self.assertTrue(
                    set(expected_layer3).isdisjoint(projection["domain_authorization"])
                )
                selected_owners = {"delivery-release-gate", *expected_layer3}
                selected_references = [
                    (record["owner_skill"], record["path"])
                    for record in projection["reference_records"]
                    if record["owner_skill"] in selected_owners
                ]
                self.assertEqual(expected_selected_references, selected_references)
                staged = EVAL.reference_context_staged_plan(
                    context_authority,
                    references=selected_references,
                    path=case["path"],
                    profile=case["profile"],
                    selection_owner=case["selection_owner"],
                    available_carrier_fields=[],
                    receipt_replayed=True,
                    brief_current=case["brief_current"],
                    review_fresh=True,
                )
                expected_selected_union = [
                    list(reference) for reference in selected_references
                ]
                self.assertTrue(staged["reachable"])
                self.assertEqual(expected_selected_union, staged["selected_union"])
                self.assertEqual(expected_loaded_union, staged["loaded_union"])
                self.assertEqual(
                    {tuple(reference) for reference in expected_selected_union},
                    {tuple(reference) for reference in expected_loaded_union},
                )
                self.assertEqual(12, len(staged["selected_union"]))
                self.assertEqual(12, len(staged["loaded_union"]))
                self.assertEqual(12, len(staged["stages"]))
                self.assertEqual(12, len(staged["required_output_receipts"]))
                self.assertEqual(
                    expected_loaded_union,
                    [stage["loaded_references"][0] for stage in staged["stages"]],
                )
                self.assertTrue(
                    all(
                        len(stage["loaded_references"]) == 1
                        and stage["carried_predecessors"] == []
                        for stage in staged["stages"]
                    )
                )
                self.assertNotEqual(expected_selected_union, expected_selected_union[:-1])
                self.assertNotEqual(expected_loaded_union, expected_loaded_union[:-1])
                active_reference = [
                    "version-compatibility",
                    "references/compatibility-benchmarks.md",
                ]
                active_stage = next(
                    stage
                    for stage in staged["stages"]
                    if stage["loaded_references"] == [active_reference]
                )
                self.assertEqual(10, active_stage["stage"])
                self.assertEqual([], active_stage["carried_predecessors"])
                self.assertEqual(
                    [{
                        "reference": active_reference,
                        "required_outputs": ["option-comparison", "selected-approach"],
                    }],
                    active_stage["required_output_receipts"],
                )
                components = [
                    EVAL._file_component(
                        case["profile_kind"], case["profile_path"]
                    ),
                    compact_source_component(
                        "primary_skill",
                        ROOT / "src/professional-skills/delivery-release-gate/SKILL.md",
                        BUILD.PROFESSIONAL_BUILT_KERNEL_HEADINGS,
                        "delivery-release-gate",
                    ),
                    *[
                        compact_source_component(
                            "layer3",
                            ROOT / "src/foundation/capabilities" / owner / "SKILL.md",
                            BUILD.FOUNDATION_BUILT_KERNEL_HEADINGS,
                            None,
                        )
                        for owner in expected_layer3
                    ],
                    EVAL._file_component(
                        "layer3_reference",
                        ROOT / "src/foundation/capabilities/version-compatibility/references/compatibility-benchmarks.md",
                    ),
                    case["capsule"],
                ]
                self._assert_semantic_budget_witness(
                    components,
                    budget_class=case["budget_class"],
                    expected_components=[
                        (
                            case["profile_kind"],
                            case["profile_path"].relative_to(ROOT).as_posix(),
                        ),
                        (
                            "primary_skill",
                            "src/professional-skills/delivery-release-gate/SKILL.md",
                        ),
                        *[
                            (
                                "layer3",
                                f"src/foundation/capabilities/{owner}/SKILL.md",
                            )
                            for owner in expected_layer3
                        ],
                        (
                            "layer3_reference",
                            "src/foundation/capabilities/version-compatibility/"
                            "references/compatibility-benchmarks.md",
                        ),
                        ("dispatch_assignment", case["capsule"]["path"]),
                    ],
                )

    def test_c1h_logging_named_task_and_review_witnesses_are_bounded(self) -> None:
        authority = EVAL._selector_authority()
        expected_layer3 = [
            "audit-evidence-integrity",
            "secret-configuration-security",
            "logging-error-handling",
        ]
        expected_selected_references = [
            ("logging-design-gate", "references/checklist.md"),
            ("logging-design-gate", "references/logging-output-and-gates.md"),
            ("logging-design-gate", "references/logging-selection-criteria.md"),
            ("logging-error-handling", "references/benchmarks-and-patterns.md"),
            ("logging-error-handling", "references/checklist.md"),
            ("logging-error-handling", "references/evidence-patterns.md"),
            ("secret-configuration-security", "references/benchmarks-and-patterns.md"),
            ("secret-configuration-security", "references/checklist.md"),
            ("secret-configuration-security", "references/evidence-patterns.md"),
            ("audit-evidence-integrity", "references/completeness-identity-and-time.md"),
            ("audit-evidence-integrity", "references/tamper-evidence-storage-and-access.md"),
            ("audit-evidence-integrity", "references/retention-export-and-chain-of-custody.md"),
        ]
        expected_loaded_union = [
            list(reference) for reference in sorted(expected_selected_references)
        ]
        context_authority = EVAL.reference_context_admissibility_authority(
            EVAL.load_yaml_file(EVAL.PROFESSIONAL_REGISTRY),
            EVAL.load_yaml_file(EVAL.FOUNDATION_REGISTRY),
            EVAL.load_yaml_file(EVAL.DOMAIN_REGISTRY),
            context="C1H logging named Task and Review witnesses",
        )

        def compact_source_component(
            kind: str,
            path: Path,
            headings: tuple[str, ...],
            selector: str | None,
        ) -> dict[str, object]:
            _metadata, raw_frontmatter, body = EVAL.parse_frontmatter(path)
            h1_titles, sections = BUILD._markdown_heading_sections(body)
            output = ["---", raw_frontmatter, "---", "", f"# {h1_titles[0]}"]
            for heading in headings:
                values = sections.get(heading, [])
                if not values and heading == "Inputs":
                    continue
                self.assertEqual(1, len(values))
                output.extend(["", f"## {heading}", "", values[0]])
            output.extend(BUILD._compact_jit_reference_delivery_lines(selector))
            output.append("")
            return EVAL._component(
                kind,
                path.relative_to(ROOT).as_posix(),
                "\n".join(output),
            )

        document = json.loads(EVAL.FIXTURES.read_text(encoding="utf-8"))
        capsules = EVAL._capsule_envelopes(EVAL._fixture_cases(document))
        cases = (
            {
                "budget_class": "task",
                "profile": "task-agent",
                "selection_owner": "main-control-agent",
                "path": "direct",
                "brief_current": False,
                "receipt": "847e3e393a0b788fde7fff1b6e1197b77f9c93645557ab028a12c251a05e2ed3",
                "profile_path": ROOT / "dist/copilot/project/.github/skills/recommended/logging-design-gate/references/task-agent.md",
                "profile_kind": "worker_prompt",
                "capsule": capsules["task"],
            },
            {
                "budget_class": "review",
                "profile": "review-agent",
                "selection_owner": "engineering-brief",
                "path": "analyzed",
                "brief_current": True,
                "receipt": "68c159e1558c75166882b4559ece25fb3c5b0828f27b4df1dbc8b17f93eba78a",
                "profile_path": ROOT / "dist/copilot/project/.github/skills/recommended/logging-design-gate/references/review-agent.md",
                "profile_kind": "review_profile",
                "capsule": capsules["review"],
            },
        )
        for case in cases:
            with self.subTest(profile=case["profile"]):
                projection = EVAL.layer3_selector_runtime_projection(
                    authority,
                    professional_skill="logging-design-gate",
                    profile=case["profile"],
                    selection_owner=case["selection_owner"],
                    exact_layer3=None,
                )
                classes, _inventory, errors = (
                    EVAL._admissible_selector_equivalence_classes(
                        authority, projection
                    )
                )
                self.assertEqual([], errors)
                selected = next(
                    item
                    for item in classes
                    if item["selected_layer3"] == expected_layer3
                )
                self._assert_canonical_runtime_receipt(selected["receipt"])
                self.assertTrue(
                    set(expected_layer3).isdisjoint(projection["domain_authorization"])
                )
                self.assertEqual([], projection["domain_authorization"])
                selected_owners = {"logging-design-gate", *expected_layer3}
                selected_references = [
                    (record["owner_skill"], record["path"])
                    for record in projection["reference_records"]
                    if record["owner_skill"] in selected_owners
                ]
                self.assertEqual(expected_selected_references, selected_references)
                reference_components = [
                    EVAL._file_component(
                        "layer3_reference",
                        (
                            ROOT
                            / (
                                "src/professional-skills"
                                if owner == "logging-design-gate"
                                else "src/foundation/capabilities"
                            )
                            / owner
                            / path
                        ),
                    )
                    for owner, path in selected_references
                ]
                self.assertEqual(12, len(reference_components))
                self.assertTrue(all(item["_text"].strip() for item in reference_components))
                staged = EVAL.reference_context_staged_plan(
                    context_authority,
                    references=selected_references,
                    path=case["path"],
                    profile=case["profile"],
                    selection_owner=case["selection_owner"],
                    available_carrier_fields=[],
                    receipt_replayed=True,
                    brief_current=case["brief_current"],
                    review_fresh=True,
                )
                expected_selected_union = [
                    list(reference) for reference in selected_references
                ]
                self.assertTrue(staged["reachable"])
                self.assertEqual(expected_selected_union, staged["selected_union"])
                self.assertEqual(expected_loaded_union, staged["loaded_union"])
                self.assertEqual(
                    {tuple(reference) for reference in expected_selected_union},
                    {tuple(reference) for reference in expected_loaded_union},
                )
                self.assertEqual(12, len(staged["selected_union"]))
                self.assertEqual(12, len(staged["loaded_union"]))
                self.assertEqual(12, len(staged["stages"]))
                self.assertEqual(12, len(staged["required_output_receipts"]))
                self.assertEqual(
                    expected_loaded_union,
                    [stage["loaded_references"][0] for stage in staged["stages"]],
                )
                self.assertTrue(
                    all(
                        len(stage["loaded_references"]) == 1
                        and stage["carried_predecessors"] == []
                        for stage in staged["stages"]
                    )
                )
                self.assertNotEqual(expected_selected_union, expected_selected_union[:-1])
                self.assertNotEqual(expected_loaded_union, expected_loaded_union[:-1])
                active_reference = [
                    "logging-error-handling",
                    "references/benchmarks-and-patterns.md",
                ]
                active_stage = next(
                    stage
                    for stage in staged["stages"]
                    if stage["loaded_references"] == [active_reference]
                )
                self.assertEqual(6, active_stage["stage"])
                self.assertEqual([], active_stage["carried_predecessors"])
                self.assertEqual(
                    [{
                        "reference": active_reference,
                        "required_outputs": ["option-comparison", "selected-approach"],
                    }],
                    active_stage["required_output_receipts"],
                )
                components = [
                    EVAL._file_component(
                        case["profile_kind"], case["profile_path"]
                    ),
                    compact_source_component(
                        "primary_skill",
                        ROOT / "src/professional-skills/logging-design-gate/SKILL.md",
                        BUILD.PROFESSIONAL_BUILT_KERNEL_HEADINGS,
                        "logging-design-gate",
                    ),
                    *[
                        compact_source_component(
                            "layer3",
                            ROOT / "src/foundation/capabilities" / owner / "SKILL.md",
                            BUILD.FOUNDATION_BUILT_KERNEL_HEADINGS,
                            None,
                        )
                        for owner in expected_layer3
                    ],
                    EVAL._file_component(
                        "layer3_reference",
                        ROOT / "src/foundation/capabilities/logging-error-handling/references/benchmarks-and-patterns.md",
                    ),
                    case["capsule"],
                ]
                self._assert_semantic_budget_witness(
                    components,
                    budget_class=case["budget_class"],
                    expected_components=[
                        (
                            case["profile_kind"],
                            case["profile_path"].relative_to(ROOT).as_posix(),
                        ),
                        (
                            "primary_skill",
                            "src/professional-skills/logging-design-gate/SKILL.md",
                        ),
                        *[
                            (
                                "layer3",
                                f"src/foundation/capabilities/{owner}/SKILL.md",
                            )
                            for owner in expected_layer3
                        ],
                        (
                            "layer3_reference",
                            "src/foundation/capabilities/logging-error-handling/"
                            "references/benchmarks-and-patterns.md",
                        ),
                        ("dispatch_assignment", case["capsule"]["path"]),
                    ],
                )

    def test_c1i_quality_task_and_review_projection_witnesses_are_bounded(self) -> None:
        authority = EVAL._selector_authority()
        professional = EVAL.load_yaml_file(EVAL.PROFESSIONAL_REGISTRY)
        foundation = EVAL.load_yaml_file(EVAL.FOUNDATION_REGISTRY)
        domain = EVAL.load_yaml_file(EVAL.DOMAIN_REGISTRY)
        domain_names = {row["name"] for row in domain["domain_skills"]}
        context_authority = EVAL.reference_context_admissibility_authority(
            professional,
            foundation,
            domain,
            context="C1I named Task and Review projections",
        )

        def compact_source_component(
            kind: str,
            path: Path,
            headings: tuple[str, ...],
            selector: str | None,
        ) -> dict[str, object]:
            _metadata, raw_frontmatter, body = EVAL.parse_frontmatter(path)
            h1_titles, sections = BUILD._markdown_heading_sections(body)
            output = ["---", raw_frontmatter, "---", "", f"# {h1_titles[0]}"]
            for heading in headings:
                values = sections.get(heading, [])
                if not values and heading == "Inputs":
                    continue
                self.assertEqual(1, len(values))
                output.extend(["", f"## {heading}", "", values[0]])
            output.extend(BUILD._compact_jit_reference_delivery_lines(selector))
            output.append("")
            return EVAL._component(
                kind,
                path.relative_to(ROOT).as_posix(),
                "\n".join(output),
            )

        document = json.loads(EVAL.FIXTURES.read_text(encoding="utf-8"))
        capsules = EVAL._capsule_envelopes(EVAL._fixture_cases(document))

        task_layer3 = [
            "test-data-management",
            "targeted-validation-selection",
            "test-strategy",
        ]
        task_projection = EVAL.layer3_selector_runtime_projection(
            authority,
            professional_skill="quality-test-gate",
            profile="task-agent",
            selection_owner="main-control-agent",
            exact_layer3=None,
        )
        task_classes, _task_inventory, task_errors = (
            EVAL._admissible_selector_equivalence_classes(
                authority, task_projection
            )
        )
        self.assertEqual([], task_errors)
        task_selected = next(
            item
            for item in task_classes
            if item["selected_layer3"] == task_layer3
        )
        self._assert_canonical_runtime_receipt(task_selected["receipt"])
        self.assertTrue(
            set(task_layer3).isdisjoint(task_projection["domain_authorization"])
        )
        task_owners = {"quality-test-gate", *task_layer3}
        expected_task_selected_references = [
            ("quality-test-gate", "references/checklist.md"),
            ("quality-test-gate", "references/test-output-and-gates.md"),
            ("quality-test-gate", "references/test-structure-boundaries.md"),
            ("test-strategy", "references/benchmarks-and-patterns.md"),
            ("test-strategy", "references/checklist.md"),
            ("test-strategy", "references/evidence-patterns.md"),
            ("test-strategy", "references/load-model-and-capacity-evidence.md"),
            ("test-data-management", "references/benchmarks-and-patterns.md"),
            ("test-data-management", "references/checklist.md"),
            ("test-data-management", "references/evidence-patterns.md"),
            (
                "targeted-validation-selection",
                "references/repository-command-entry-evidence.md",
            ),
        ]
        task_selected_references = [
            (record["owner_skill"], record["path"])
            for record in task_projection["reference_records"]
            if record["owner_skill"] in task_owners
        ]
        self.assertEqual(
            expected_task_selected_references,
            task_selected_references,
        )
        self.assertEqual(
            set(),
            {owner for owner, _path in task_selected_references} & domain_names,
        )
        task_staged = EVAL.reference_context_staged_plan(
            context_authority,
            references=task_selected_references,
            path="direct",
            profile="task-agent",
            selection_owner="main-control-agent",
            available_carrier_fields=[],
            receipt_replayed=True,
            brief_current=False,
            review_fresh=True,
        )
        expected_task_selected_union = [
            list(reference) for reference in expected_task_selected_references
        ]
        expected_task_loaded_union = [
            list(reference) for reference in sorted(task_selected_references)
        ]
        expected_task_stage_outputs = [
            (["quality-test-gate", "references/checklist.md"], ["checklist-result", "validation-plan"]),
            (["quality-test-gate", "references/test-output-and-gates.md"], ["gate-decision", "residual-risk"]),
            (["quality-test-gate", "references/test-structure-boundaries.md"], ["validation-plan", "proof-limit"]),
            (["targeted-validation-selection", "references/repository-command-entry-evidence.md"], ["evidence-record", "proof-limit", "residual-risk"]),
            (["test-data-management", "references/benchmarks-and-patterns.md"], ["option-comparison", "selected-approach"]),
            (["test-data-management", "references/checklist.md"], ["checklist-result", "residual-risk"]),
            (["test-data-management", "references/evidence-patterns.md"], ["evidence-record", "proof-limit", "residual-risk"]),
            (["test-strategy", "references/benchmarks-and-patterns.md"], ["option-comparison", "selected-approach"]),
            (["test-strategy", "references/checklist.md"], ["checklist-result", "residual-risk"]),
            (["test-strategy", "references/evidence-patterns.md"], ["evidence-record", "proof-limit", "residual-risk"]),
            (["test-strategy", "references/load-model-and-capacity-evidence.md"], ["evidence-record", "validation-plan", "proof-limit"]),
        ]
        self.assertTrue(task_staged["reachable"])
        self.assertEqual(
            expected_task_selected_union, task_staged["selected_union"]
        )
        self.assertEqual(
            expected_task_loaded_union, task_staged["loaded_union"]
        )
        self.assertEqual(11, len(task_staged["stages"]))
        self.assertEqual(11, len(task_staged["required_output_receipts"]))
        self.assertEqual([], task_staged["carried_predecessors"])
        for stage, (reference, required_outputs) in zip(
            task_staged["stages"],
            expected_task_stage_outputs,
            strict=True,
        ):
            self.assertEqual([reference], stage["loaded_references"])
            self.assertEqual([], stage["carried_predecessors"])
            self.assertEqual(
                [{"reference": reference, "required_outputs": required_outputs}],
                stage["required_output_receipts"],
            )
        task_reference_components = [
            EVAL._file_component(
                "layer3_reference",
                ROOT
                / (
                    "src/professional-skills"
                    if owner == "quality-test-gate"
                    else "src/foundation/capabilities"
                )
                / owner
                / path,
            )
            for owner, path in task_selected_references
        ]
        self.assertEqual(11, len(task_reference_components))
        self.assertTrue(all(item["_text"].strip() for item in task_reference_components))
        task_active_reference = [
            "quality-test-gate",
            "references/test-output-and-gates.md",
        ]
        task_active_stage = next(
            stage
            for stage in task_staged["stages"]
            if stage["loaded_references"] == [task_active_reference]
        )
        self.assertEqual(1, task_active_stage["stage"])
        self.assertEqual([], task_active_stage["carried_predecessors"])
        self.assertEqual(
            [{
                "reference": task_active_reference,
                "required_outputs": ["gate-decision", "residual-risk"],
            }],
            task_active_stage["required_output_receipts"],
        )
        task_components = [
            EVAL._file_component(
                "worker_prompt",
                ROOT / "dist/copilot/project/.github/skills/recommended/quality-test-gate/references/task-agent.md",
            ),
            compact_source_component(
                "primary_skill",
                ROOT / "src/professional-skills/quality-test-gate/SKILL.md",
                BUILD.PROFESSIONAL_BUILT_KERNEL_HEADINGS,
                "quality-test-gate",
            ),
            *[
                compact_source_component(
                    "layer3",
                    ROOT / "src/foundation/capabilities" / owner / "SKILL.md",
                    BUILD.FOUNDATION_BUILT_KERNEL_HEADINGS,
                    None,
                )
                for owner in task_layer3
            ],
            EVAL._file_component(
                "layer3_reference",
                ROOT
                / "src/professional-skills/quality-test-gate/references/test-output-and-gates.md",
            ),
            capsules["task"],
        ]
        self._assert_semantic_budget_witness(
            task_components,
            budget_class="task",
            expected_components=[
                (
                    "worker_prompt",
                    "dist/copilot/project/.github/skills/recommended/quality-test-gate/references/task-agent.md",
                ),
                (
                    "primary_skill",
                    "src/professional-skills/quality-test-gate/SKILL.md",
                ),
                *[
                    (
                        "layer3",
                        f"src/foundation/capabilities/{owner}/SKILL.md",
                    )
                    for owner in task_layer3
                ],
                (
                    "layer3_reference",
                    "src/professional-skills/quality-test-gate/"
                    "references/test-output-and-gates.md",
                ),
                ("dispatch_assignment", capsules["task"]["path"]),
            ],
        )
        review_layer3 = [
            "domain-object-identification",
            "implementation-structure-design",
            "refactoring",
        ]
        review_projection = EVAL.layer3_selector_runtime_projection(
            authority,
            professional_skill="ai-code-review-refactor",
            profile="review-agent",
            selection_owner="engineering-brief",
            exact_layer3=None,
        )
        review_classes, _review_inventory, review_errors = (
            EVAL._admissible_selector_equivalence_classes(
                authority, review_projection
            )
        )
        self.assertEqual([], review_errors)
        review_selected = next(
            item
            for item in review_classes
            if item["selected_layer3"] == review_layer3
        )
        self._assert_canonical_runtime_receipt(review_selected["receipt"])
        self.assertTrue(
            set(review_layer3).isdisjoint(
                review_projection["domain_authorization"]
            )
        )
        review_owners = {"ai-code-review-refactor", *review_layer3}
        expected_review_selected_references = [
            ("ai-code-review-refactor", "references/ai-review-pattern-catalog.md"),
            ("ai-code-review-refactor", "references/review-output-and-gates.md"),
            ("ai-code-review-refactor", "references/solution-optimality.md"),
            ("ai-code-review-refactor", "references/snapshot-audit.md"),
            ("domain-object-identification", "references/benchmarks-and-patterns.md"),
            ("domain-object-identification", "references/checklist.md"),
            ("domain-object-identification", "references/evidence-patterns.md"),
            ("implementation-structure-design", "references/object-module-decomposition.md"),
            ("implementation-structure-design", "references/reuse-and-placement.md"),
            ("implementation-structure-design", "references/evidence-patterns.md"),
            ("refactoring", "references/behavior-preservation-evidence.md"),
            ("refactoring", "references/checklist.md"),
            ("refactoring", "references/split-merge-cleanup-patterns.md"),
        ]
        review_selected_references = [
            (record["owner_skill"], record["path"])
            for record in review_projection["reference_records"]
            if record["owner_skill"] in review_owners
            and not (
                record["owner_skill"] == "ai-code-review-refactor"
                and record["path"] == "references/checklist.md"
            )
        ]
        self.assertEqual(
            expected_review_selected_references,
            review_selected_references,
        )
        self.assertEqual(
            set(),
            {owner for owner, _path in review_selected_references} & domain_names,
        )
        review_declarations = context_authority["owners"][
            "ai-code-review-refactor"
        ]["declarations"]
        self.assertEqual(
            [
                "references/ai-review-pattern-catalog.md",
                "references/review-output-and-gates.md",
            ],
            review_declarations["references/checklist.md"]["conflicts_with"],
        )
        self.assertNotIn(
            ("ai-code-review-refactor", "references/checklist.md"),
            review_selected_references,
        )
        expected_review_loaded_union = [
            list(reference) for reference in sorted(review_selected_references)
        ]
        review_records = {
            (record["owner_skill"], record["path"]): record
            for record in review_projection["reference_records"]
            if (record["owner_skill"], record["path"])
            in set(review_selected_references)
        }
        expected_review_stage_outputs = [
            (["ai-code-review-refactor", "references/ai-review-pattern-catalog.md"], ["option-comparison", "selected-approach"]),
            (["ai-code-review-refactor", "references/review-output-and-gates.md"], ["gate-decision", "residual-risk"]),
            (["ai-code-review-refactor", "references/snapshot-audit.md"], ["decision-record", "proof-limit", "residual-risk"]),
            (["ai-code-review-refactor", "references/solution-optimality.md"], ["selected-approach", "residual-risk"]),
            (["domain-object-identification", "references/benchmarks-and-patterns.md"], ["option-comparison", "selected-approach"]),
            (["domain-object-identification", "references/checklist.md"], ["checklist-result", "residual-risk"]),
            (["domain-object-identification", "references/evidence-patterns.md"], ["evidence-record", "proof-limit", "residual-risk"]),
            (["implementation-structure-design", "references/evidence-patterns.md"], ["evidence-record", "validation-plan", "proof-limit", "residual-risk"]),
            (["implementation-structure-design", "references/object-module-decomposition.md"], ["decision-record", "validation-plan", "proof-limit", "residual-risk"]),
            (["implementation-structure-design", "references/reuse-and-placement.md"], ["selected-approach", "validation-plan", "proof-limit", "residual-risk"]),
            (["refactoring", "references/behavior-preservation-evidence.md"], ["evidence-record", "proof-limit", "residual-risk"]),
            (["refactoring", "references/checklist.md"], ["checklist-result", "residual-risk"]),
            (["refactoring", "references/split-merge-cleanup-patterns.md"], ["option-comparison", "selected-approach"]),
        ]
        actual_review_stages = []
        for stage, reference in enumerate(expected_review_loaded_union):
            record = review_records[tuple(reference)]
            self.assertEqual("singleton", record["residency"])
            actual_review_stages.append(
                (
                    stage,
                    reference,
                    record["required_output"],
                    [],
                )
            )
        self.assertEqual(
            [
                (stage, reference, outputs, [])
                for stage, (reference, outputs) in enumerate(
                    expected_review_stage_outputs
                )
            ],
            actual_review_stages,
        )
        self.assertEqual(13, len(review_selected_references))
        self.assertEqual(13, len(expected_review_loaded_union))
        self.assertEqual(
            {tuple(reference) for reference in review_selected_references},
            {tuple(reference) for reference in expected_review_loaded_union},
        )
        self.assertNotEqual(
            review_selected_references, review_selected_references[:-1]
        )
        self.assertNotEqual(
            expected_review_loaded_union, expected_review_loaded_union[:-1]
        )
        review_active_reference = [
            "refactoring",
            "references/split-merge-cleanup-patterns.md",
        ]
        review_active_stage = next(
            item
            for item in actual_review_stages
            if item[1] == review_active_reference
        )
        self.assertEqual(
            (12, review_active_reference, ["option-comparison", "selected-approach"], []),
            review_active_stage,
        )
        review_components = [
            EVAL._file_component(
                "review_profile",
                ROOT / "dist/copilot/project/.github/skills/recommended/ai-code-review-refactor/references/review-agent.md",
            ),
            EVAL._file_component(
                "primary_skill",
                ROOT
                / "dist/copilot/project/.github/skills/recommended/ai-code-review-refactor/SKILL.md",
            ),
            *[
                compact_source_component(
                    "layer3",
                    ROOT / "src/foundation/capabilities" / owner / "SKILL.md",
                    BUILD.FOUNDATION_BUILT_KERNEL_HEADINGS,
                    None,
                )
                for owner in review_layer3
            ],
            EVAL._file_component(
                "layer3_reference",
                ROOT
                / "src/foundation/capabilities/refactoring/references/split-merge-cleanup-patterns.md",
            ),
            capsules["review"],
        ]
        # This nonempty Review assignment is independent of the Task witness.
        # The Profile must consume it even when all its content is supplied here.
        self.assertTrue(set(review_layer3).isdisjoint(task_layer3))
        self.assertIn("Use an independent Review assignment or derive review scope from the request", review_components[0]["_text"])
        self.assertIn("Never copy/union Task Layer 3", review_components[0]["_text"])
        self.assertIn("Reuse supplied content; path, summary, receipt, or another Agent's read does not prove local body availability. Load missing assets when relevant without catalog preload.", review_components[0]["_text"])
        self._assert_semantic_budget_witness(
            review_components,
            budget_class="review",
            expected_components=[
                (
                    "review_profile",
                    "dist/copilot/project/.github/skills/recommended/ai-code-review-refactor/references/review-agent.md",
                ),
                (
                    "primary_skill",
                    "dist/copilot/project/.github/skills/recommended/"
                    "ai-code-review-refactor/SKILL.md",
                ),
                *[
                    (
                        "layer3",
                        f"src/foundation/capabilities/{owner}/SKILL.md",
                    )
                    for owner in review_layer3
                ],
                (
                    "layer3_reference",
                    "src/foundation/capabilities/refactoring/"
                    "references/split-merge-cleanup-patterns.md",
                ),
                ("dispatch_assignment", capsules["review"]["path"]),
            ],
        )

    def test_c1j_data_middleware_named_task_witness_is_bounded(self) -> None:
        authority = EVAL._selector_authority()
        professional = EVAL.load_yaml_file(EVAL.PROFESSIONAL_REGISTRY)
        foundation = EVAL.load_yaml_file(EVAL.FOUNDATION_REGISTRY)
        domain = EVAL.load_yaml_file(EVAL.DOMAIN_REGISTRY)
        domain_names = {row["name"] for row in domain["domain_skills"]}
        expected_layer3 = [
            "concurrency-control",
            "transaction-consistency",
            "distributed-workflow-consistency",
        ]
        projection = EVAL.layer3_selector_runtime_projection(
            authority,
            professional_skill="data-middleware-change-builder",
            profile="task-agent",
            selection_owner="main-control-agent",
            exact_layer3=None,
        )
        classes, _inventory, errors = (
            EVAL._admissible_selector_equivalence_classes(authority, projection)
        )
        self.assertEqual([], errors)
        selected = next(
            item for item in classes
            if item["selected_layer3"] == expected_layer3
        )
        self._assert_canonical_runtime_receipt(selected["receipt"])
        self.assertTrue(
            set(expected_layer3).isdisjoint(projection["domain_authorization"])
        )

        selected_owners = {"data-middleware-change-builder", *expected_layer3}
        expected_selected_references = [
            ("data-middleware-change-builder", "references/checklist.md"),
            ("data-middleware-change-builder", "references/evidence-patterns.md"),
            ("data-middleware-change-builder", "references/recovery-patterns.md"),
            ("transaction-consistency", "references/benchmarks-and-patterns.md"),
            ("transaction-consistency", "references/checklist.md"),
            ("transaction-consistency", "references/evidence-patterns.md"),
            ("concurrency-control", "references/benchmarks-and-patterns.md"),
            ("concurrency-control", "references/checklist.md"),
            ("concurrency-control", "references/evidence-patterns.md"),
            ("distributed-workflow-consistency", "references/identity-state-and-unknown-outcomes.md"),
            ("distributed-workflow-consistency", "references/compensation-convergence-and-reconciliation.md"),
            ("distributed-workflow-consistency", "references/stuck-manual-repair-and-versioning.md"),
        ]
        selected_references = [
            (record["owner_skill"], record["path"])
            for record in projection["reference_records"]
            if record["owner_skill"] in selected_owners
        ]
        self.assertEqual(expected_selected_references, selected_references)
        self.assertEqual(
            set(),
            {owner for owner, _path in selected_references} & domain_names,
        )

        context_authority = EVAL.reference_context_admissibility_authority(
            professional,
            foundation,
            domain,
            context="C1J data-middleware named Task witness",
        )
        staged = EVAL.reference_context_staged_plan(
            context_authority,
            references=selected_references,
            path="direct",
            profile="task-agent",
            selection_owner="main-control-agent",
            available_carrier_fields=[],
            receipt_replayed=True,
            brief_current=False,
            review_fresh=True,
        )
        expected_selected_union = [
            list(reference) for reference in expected_selected_references
        ]
        expected_loaded_union = [
            list(reference) for reference in sorted(expected_selected_references)
        ]
        expected_stage_outputs = [
            (["concurrency-control", "references/benchmarks-and-patterns.md"], ["option-comparison", "selected-approach"]),
            (["concurrency-control", "references/checklist.md"], ["checklist-result", "residual-risk"]),
            (["concurrency-control", "references/evidence-patterns.md"], ["evidence-record", "proof-limit", "residual-risk"]),
            (["data-middleware-change-builder", "references/checklist.md"], ["checklist-result", "residual-risk"]),
            (["data-middleware-change-builder", "references/evidence-patterns.md"], ["evidence-record", "proof-limit", "residual-risk"]),
            (["data-middleware-change-builder", "references/recovery-patterns.md"], ["option-comparison", "selected-approach"]),
            (["distributed-workflow-consistency", "references/compensation-convergence-and-reconciliation.md"], ["failure-decision", "selected-approach", "residual-risk"]),
            (["distributed-workflow-consistency", "references/identity-state-and-unknown-outcomes.md"], ["boundary-decision", "failure-decision", "proof-limit"]),
            (["distributed-workflow-consistency", "references/stuck-manual-repair-and-versioning.md"], ["failure-decision", "validation-plan", "proof-limit"]),
            (["transaction-consistency", "references/benchmarks-and-patterns.md"], ["option-comparison", "selected-approach"]),
            (["transaction-consistency", "references/checklist.md"], ["checklist-result", "residual-risk"]),
            (["transaction-consistency", "references/evidence-patterns.md"], ["evidence-record", "proof-limit", "residual-risk"]),
        ]
        self.assertTrue(staged["reachable"])
        self.assertEqual(expected_selected_union, staged["selected_union"])
        self.assertEqual(expected_loaded_union, staged["loaded_union"])
        self.assertEqual(12, len(staged["selected_union"]))
        self.assertEqual(12, len(staged["loaded_union"]))
        self.assertEqual(12, len(staged["stages"]))
        self.assertEqual(12, len(staged["required_output_receipts"]))
        self.assertEqual([], staged["carried_predecessors"])
        for stage, (reference, required_outputs) in zip(
            staged["stages"], expected_stage_outputs, strict=True
        ):
            self.assertEqual([reference], stage["loaded_references"])
            self.assertEqual([], stage["carried_predecessors"])
            self.assertEqual(
                [{"reference": reference, "required_outputs": required_outputs}],
                stage["required_output_receipts"],
            )
        self.assertEqual(
            {tuple(reference) for reference in expected_selected_union},
            {tuple(reference) for reference in expected_loaded_union},
        )
        self.assertNotEqual(expected_selected_union, expected_selected_union[:-1])
        self.assertNotEqual(expected_loaded_union, expected_loaded_union[:-1])

        owner_roots = {
            "data-middleware-change-builder": ROOT / "src/professional-skills/data-middleware-change-builder",
            **{
                owner: ROOT / "src/foundation/capabilities" / owner
                for owner in expected_layer3
            },
        }
        reference_components = [
            EVAL._file_component(
                "layer3_reference", owner_roots[owner] / path
            )
            for owner, path in selected_references
        ]
        self.assertEqual(12, len(reference_components))
        self.assertTrue(all(item["_text"].strip() for item in reference_components))

        active_reference = [
            "transaction-consistency",
            "references/evidence-patterns.md",
        ]
        active_stage = next(
            stage for stage in staged["stages"]
            if stage["loaded_references"] == [active_reference]
        )
        self.assertEqual(11, active_stage["stage"])
        self.assertEqual([], active_stage["carried_predecessors"])
        self.assertEqual(
            [{
                "reference": active_reference,
                "required_outputs": ["evidence-record", "proof-limit", "residual-risk"],
            }],
            active_stage["required_output_receipts"],
        )

        def compact_source_component(
            kind: str,
            path: Path,
            headings: tuple[str, ...],
            selector: str | None,
        ) -> dict[str, object]:
            _metadata, raw_frontmatter, body = EVAL.parse_frontmatter(path)
            h1_titles, sections = BUILD._markdown_heading_sections(body)
            output = ["---", raw_frontmatter, "---", "", f"# {h1_titles[0]}"]
            for heading in headings:
                values = sections.get(heading, [])
                if not values and heading == "Inputs":
                    continue
                self.assertEqual(1, len(values))
                output.extend(["", f"## {heading}", "", values[0]])
            output.extend(BUILD._compact_jit_reference_delivery_lines(selector))
            output.append("")
            return EVAL._component(
                kind,
                path.relative_to(ROOT).as_posix(),
                "\n".join(output),
            )

        document = json.loads(EVAL.FIXTURES.read_text(encoding="utf-8"))
        capsule = EVAL._capsule_envelopes(EVAL._fixture_cases(document))["task"]
        worst_reference = (
            ROOT
            / "src/foundation/capabilities/transaction-consistency/references/benchmarks-and-patterns.md"
        )
        components = [
            EVAL._file_component(
                "worker_prompt",
                ROOT / "dist/copilot/project/.github/skills/recommended/data-middleware-change-builder/references/task-agent.md",
            ),
            compact_source_component(
                "primary_skill",
                ROOT / "src/professional-skills/data-middleware-change-builder/SKILL.md",
                BUILD.PROFESSIONAL_BUILT_KERNEL_HEADINGS,
                "data-middleware-change-builder",
            ),
            *[
                compact_source_component(
                    "layer3",
                    ROOT / "src/foundation/capabilities" / owner / "SKILL.md",
                    BUILD.FOUNDATION_BUILT_KERNEL_HEADINGS,
                    None,
                )
                for owner in expected_layer3
            ],
            EVAL._file_component("layer3_reference", worst_reference),
            capsule,
        ]
        self._assert_semantic_budget_witness(
            components,
            budget_class="task",
            expected_components=[
                (
                    "worker_prompt",
                    "dist/copilot/project/.github/skills/recommended/data-middleware-change-builder/references/task-agent.md",
                ),
                (
                    "primary_skill",
                    "src/professional-skills/data-middleware-change-builder/SKILL.md",
                ),
                *[
                    (
                        "layer3",
                        f"src/foundation/capabilities/{owner}/SKILL.md",
                    )
                    for owner in expected_layer3
                ],
                (
                    "layer3_reference",
                    "src/foundation/capabilities/transaction-consistency/"
                    "references/benchmarks-and-patterns.md",
                ),
                ("dispatch_assignment", capsule["path"]),
            ],
        )

    def test_c1l_data_api_named_task_witness_is_bounded(self) -> None:
        authority = EVAL._selector_authority()
        projection = EVAL.layer3_selector_runtime_projection(
            authority,
            professional_skill="data-api-contract-changer",
            profile="task-agent",
            selection_owner="main-control-agent",
            exact_layer3=None,
        )
        classes, _inventory, errors = EVAL._admissible_selector_equivalence_classes(
            authority, projection
        )
        self.assertEqual([], errors)
        expected_layer3 = [
            "model-boundary-mapping",
            "sdk-library-contract-design",
            "api-contract-design",
        ]
        selected = next(
            item for item in classes if item["selected_layer3"] == expected_layer3
        )
        self._assert_canonical_runtime_receipt(selected["receipt"])
        self.assertEqual(
            (
                [
                    "dto-mapping",
                    "sdk-contract",
                    "input-shape-change",
                ],
                "implementation-risk",
                "professional-risk",
            ),
            (
                selected["receipt"]["evidence_signals"],
                selected["receipt"]["selection_kind"],
                selected["receipt"]["selection_basis"],
            ),
        )
        selected_owners = {"data-api-contract-changer", *expected_layer3}
        selected_references = [
            (record["owner_skill"], record["path"])
            for record in projection["reference_records"]
            if record["owner_skill"] in selected_owners
        ]
        expected_selected_union = [
            ["data-api-contract-changer", "references/checklist.md"],
            ["data-api-contract-changer", "references/evidence-patterns.md"],
            ["data-api-contract-changer", "references/solution-optimality.md"],
            ["api-contract-design", "references/api-style-and-semantics.md"],
            ["api-contract-design", "references/checklist.md"],
            ["api-contract-design", "references/evidence-patterns.md"],
            ["model-boundary-mapping", "references/benchmarks-and-patterns.md"],
            ["model-boundary-mapping", "references/checklist.md"],
            ["model-boundary-mapping", "references/evidence-patterns.md"],
            ["sdk-library-contract-design", "references/benchmarks-and-patterns.md"],
            ["sdk-library-contract-design", "references/checklist.md"],
            ["sdk-library-contract-design", "references/evidence-patterns.md"],
        ]
        self.assertEqual(
            [tuple(reference) for reference in expected_selected_union],
            selected_references,
        )
        context_authority = EVAL.reference_context_admissibility_authority(
            EVAL.load_yaml_file(EVAL.PROFESSIONAL_REGISTRY),
            EVAL.load_yaml_file(EVAL.FOUNDATION_REGISTRY),
            EVAL.load_yaml_file(EVAL.DOMAIN_REGISTRY),
            context="C1L data-api named Task witness",
        )
        staged = EVAL.reference_context_staged_plan(
            context_authority,
            references=selected_references,
            path="direct",
            profile="task-agent",
            selection_owner="main-control-agent",
            available_carrier_fields=[],
            receipt_replayed=True,
            brief_current=False,
            review_fresh=True,
        )
        expected_loaded_union = [list(reference) for reference in sorted(selected_references)]
        self.assertTrue(staged["reachable"])
        self.assertEqual(expected_selected_union, staged["selected_union"])
        self.assertEqual(expected_loaded_union, staged["loaded_union"])
        self.assertEqual(
            {tuple(reference) for reference in expected_selected_union},
            {tuple(reference) for reference in expected_loaded_union},
        )
        self.assertEqual(
            [12, 12, 12, 12],
            [
                len(staged["selected_union"]),
                len(staged["loaded_union"]),
                len(staged["stages"]),
                len(staged["required_output_receipts"]),
            ],
        )
        self.assertEqual(
            expected_loaded_union,
            [stage["loaded_references"][0] for stage in staged["stages"]],
        )
        self.assertTrue(
            all(
                len(stage["loaded_references"]) == 1
                and stage["carried_predecessors"] == []
                for stage in staged["stages"]
            )
        )
        self.assertEqual(
            staged["required_output_receipts"],
            [stage["required_output_receipts"][0] for stage in staged["stages"]],
        )
        active_reference = [
            "sdk-library-contract-design",
            "references/benchmarks-and-patterns.md",
        ]
        active_stage = staged["stages"][9]
        self.assertEqual([active_reference], active_stage["loaded_references"])
        self.assertEqual([], active_stage["carried_predecessors"])
        self.assertEqual(
            [{
                "reference": active_reference,
                "required_outputs": ["option-comparison", "selected-approach"],
            }],
            active_stage["required_output_receipts"],
        )
        self.assertNotEqual(expected_selected_union, expected_selected_union[:-1])
        self.assertNotEqual(expected_loaded_union, expected_loaded_union[:-1])

        def compact_source_component(
            kind: str,
            path: Path,
            headings: tuple[str, ...],
            selector: str | None,
        ) -> dict[str, object]:
            _metadata, raw_frontmatter, body = EVAL.parse_frontmatter(path)
            h1_titles, sections = BUILD._markdown_heading_sections(body)
            output = ["---", raw_frontmatter, "---", "", f"# {h1_titles[0]}"]
            for heading in headings:
                values = sections.get(heading, [])
                if not values and heading == "Inputs":
                    continue
                self.assertEqual(1, len(values))
                output.extend(["", f"## {heading}", "", values[0]])
            output.extend(BUILD._compact_jit_reference_delivery_lines(selector))
            output.append("")
            return EVAL._component(
                kind,
                path.relative_to(ROOT).as_posix(),
                "\n".join(output),
            )

        document = json.loads(EVAL.FIXTURES.read_text(encoding="utf-8"))
        capsule = EVAL._capsule_envelopes(EVAL._fixture_cases(document))["task"]
        components = [
            EVAL._file_component(
                "worker_prompt",
                ROOT / "dist/copilot/project/.github/skills/recommended/data-api-contract-changer/references/task-agent.md",
            ),
            compact_source_component(
                "primary_skill",
                ROOT / "src/professional-skills/data-api-contract-changer/SKILL.md",
                BUILD.PROFESSIONAL_BUILT_KERNEL_HEADINGS,
                "data-api-contract-changer",
            ),
            *[
                compact_source_component(
                    "layer3",
                    ROOT / "src/foundation/capabilities" / owner / "SKILL.md",
                    BUILD.FOUNDATION_BUILT_KERNEL_HEADINGS,
                    None,
                )
                for owner in expected_layer3
            ],
            EVAL._file_component(
                "layer3_reference",
                ROOT / "src/foundation/capabilities/sdk-library-contract-design/references/benchmarks-and-patterns.md",
            ),
            capsule,
        ]
        self._assert_semantic_budget_witness(
            components,
            budget_class="task",
            expected_components=[
                (
                    "worker_prompt",
                    "dist/copilot/project/.github/skills/recommended/data-api-contract-changer/references/task-agent.md",
                ),
                (
                    "primary_skill",
                    "src/professional-skills/data-api-contract-changer/SKILL.md",
                ),
                *[
                    (
                        "layer3",
                        f"src/foundation/capabilities/{owner}/SKILL.md",
                    )
                    for owner in expected_layer3
                ],
                (
                    "layer3_reference",
                    "src/foundation/capabilities/sdk-library-contract-design/"
                    "references/benchmarks-and-patterns.md",
                ),
                ("dispatch_assignment", capsule["path"]),
            ],
        )
        self.assertNotEqual(components, components[:-1])


    def test_c1m_security_cloud_tenant_named_task_witness_is_bounded(self) -> None:
        authority = EVAL._selector_authority()
        projection = EVAL.layer3_selector_runtime_projection(
            authority,
            professional_skill="security-privacy-gate",
            profile="task-agent",
            selection_owner="main-control-agent",
            exact_layer3=None,
        )
        classes, _inventory, errors = EVAL._admissible_selector_equivalence_classes(
            authority, projection
        )
        self.assertEqual([], errors)
        expected_layer3 = [
            "cloud-platform-extension",
            "permission-boundary-modeling",
            "tenant-isolation",
        ]
        selected = next(
            item for item in classes if item["selected_layer3"] == expected_layer3
        )
        self._assert_canonical_runtime_receipt(selected["receipt"])
        self.assertEqual(
            (
                [
                    "cloud control plane",
                    "account authority",
                    "changed-surface",
                    "model subject resource action conditions object tenant scope privilege transitions and enforcement",
                    "tenant isolation across storage caches queues execution context search telemetry operations migrations deletion export backup or restore changes",
                ],
                "implementation-risk",
                "professional-risk",
            ),
            (
                selected["receipt"]["evidence_signals"],
                selected["receipt"]["selection_kind"],
                selected["receipt"]["selection_basis"],
            ),
        )
        domain_registry = EVAL.load_yaml_file(EVAL.DOMAIN_REGISTRY)
        domain_names = {row["name"] for row in domain_registry["domain_skills"]}
        self.assertEqual(
            ["cloud-platform-extension"],
            [owner for owner in expected_layer3 if owner in domain_names],
        )
        negative_receipt = EVAL.layer3_selector_runtime_selection_receipt(
            projection,
            evidence_signals=[
                "cloud control plane",
                "account authority",
                "changed-surface",
            ],
            build_identity=selected["receipt"]["build"],
        )
        self.assertEqual(
            ["cloud-platform-extension"],
            negative_receipt["selected_layer3"],
        )
        self.assertNotEqual(
            selected["receipt"]["selected_layer3"],
            negative_receipt["selected_layer3"],
        )

        selected_owners = {"security-privacy-gate", *expected_layer3}
        selected_references = [
            (record["owner_skill"], record["path"])
            for record in projection["reference_records"]
            if record["owner_skill"] in selected_owners
        ]
        expected_selected_input = [
            ["security-privacy-gate", "references/checklist.md"],
            ["security-privacy-gate", "references/evidence-patterns.md"],
            ["security-privacy-gate", "references/security-output-and-gates.md"],
            ["permission-boundary-modeling", "references/benchmarks-and-patterns.md"],
            ["permission-boundary-modeling", "references/checklist.md"],
            ["permission-boundary-modeling", "references/evidence-patterns.md"],
            ["cloud-platform-extension", "references/resource-control-and-data-plane-boundaries.md"],
            ["cloud-platform-extension", "references/iam-workload-identity-and-network-contracts.md"],
            ["cloud-platform-extension", "references/region-failure-domain-consistency-and-quota-contracts.md"],
            ["cloud-platform-extension", "references/encryption-kms-and-cost-contracts.md"],
            ["cloud-platform-extension", "references/provider-api-and-managed-service-authority.md"],
            ["tenant-isolation", "references/data-storage-cache-and-search-isolation.md"],
            ["tenant-isolation", "references/async-queue-and-execution-context-isolation.md"],
            ["tenant-isolation", "references/operations-telemetry-and-lifecycle-isolation.md"],
        ]
        self.assertEqual(
            [tuple(reference) for reference in expected_selected_input],
            selected_references,
        )
        context_authority = EVAL.reference_context_admissibility_authority(
            EVAL.load_yaml_file(EVAL.PROFESSIONAL_REGISTRY),
            EVAL.load_yaml_file(EVAL.FOUNDATION_REGISTRY),
            domain_registry,
            context="C1M security cloud tenant named Task witness",
        )
        staged = EVAL.reference_context_staged_plan(
            context_authority,
            references=selected_references,
            path="direct",
            profile="task-agent",
            selection_owner="main-control-agent",
            available_carrier_fields=[],
            receipt_replayed=True,
            brief_current=False,
            review_fresh=True,
        )
        expected_loaded_union = [list(reference) for reference in sorted(selected_references)]
        self.assertTrue(staged["reachable"])
        self.assertEqual(expected_selected_input, staged["selected_union"])
        self.assertEqual(expected_loaded_union, staged["loaded_union"])
        self.assertEqual(
            {tuple(reference) for reference in expected_selected_input},
            {tuple(reference) for reference in expected_loaded_union},
        )
        self.assertEqual(
            [14, 14, 14, 14],
            [
                len(staged["selected_union"]),
                len(staged["loaded_union"]),
                len(staged["stages"]),
                len(staged["required_output_receipts"]),
            ],
        )
        self.assertEqual(
            expected_loaded_union,
            [stage["loaded_references"][0] for stage in staged["stages"]],
        )
        self.assertTrue(
            all(
                len(stage["loaded_references"]) == 1
                and stage["carried_predecessors"] == []
                for stage in staged["stages"]
            )
        )
        self.assertEqual([], staged["carried_predecessors"])
        expected_outputs = {
            ("cloud-platform-extension", "references/encryption-kms-and-cost-contracts.md"): ["boundary-decision", "failure-decision", "residual-risk"],
            ("cloud-platform-extension", "references/iam-workload-identity-and-network-contracts.md"): ["boundary-decision", "failure-decision", "validation-plan"],
            ("cloud-platform-extension", "references/provider-api-and-managed-service-authority.md"): ["decision-record", "proof-limit", "validation-plan"],
            ("cloud-platform-extension", "references/region-failure-domain-consistency-and-quota-contracts.md"): ["decision-record", "proof-limit", "validation-plan"],
            ("cloud-platform-extension", "references/resource-control-and-data-plane-boundaries.md"): ["boundary-decision", "decision-record", "proof-limit"],
            ("permission-boundary-modeling", "references/benchmarks-and-patterns.md"): ["option-comparison", "selected-approach"],
            ("permission-boundary-modeling", "references/checklist.md"): ["checklist-result", "residual-risk"],
            ("permission-boundary-modeling", "references/evidence-patterns.md"): ["evidence-record", "proof-limit", "residual-risk"],
            ("security-privacy-gate", "references/checklist.md"): ["checklist-result", "residual-risk"],
            ("security-privacy-gate", "references/evidence-patterns.md"): ["evidence-record", "proof-limit", "residual-risk"],
            ("security-privacy-gate", "references/security-output-and-gates.md"): ["gate-decision", "residual-risk"],
            ("tenant-isolation", "references/async-queue-and-execution-context-isolation.md"): ["boundary-decision", "validation-plan", "proof-limit"],
            ("tenant-isolation", "references/data-storage-cache-and-search-isolation.md"): ["boundary-decision", "validation-plan", "residual-risk"],
            ("tenant-isolation", "references/operations-telemetry-and-lifecycle-isolation.md"): ["boundary-decision", "validation-plan", "residual-risk"],
        }
        expected_output_receipts = [
            {
                "reference": reference,
                "required_outputs": expected_outputs[tuple(reference)],
            }
            for reference in expected_loaded_union
        ]
        self.assertEqual(expected_output_receipts, staged["required_output_receipts"])
        self.assertEqual(
            expected_output_receipts,
            [stage["required_output_receipts"][0] for stage in staged["stages"]],
        )
        active_reference = [
            "permission-boundary-modeling",
            "references/evidence-patterns.md",
        ]
        active_stage = staged["stages"][7]
        self.assertEqual([active_reference], active_stage["loaded_references"])
        self.assertEqual([], active_stage["carried_predecessors"])
        self.assertEqual(
            [{
                "reference": active_reference,
                "required_outputs": ["evidence-record", "proof-limit", "residual-risk"],
            }],
            active_stage["required_output_receipts"],
        )
        self.assertNotEqual(expected_selected_input, expected_selected_input[:-1])
        self.assertNotEqual(expected_loaded_union, expected_loaded_union[:-1])

        def compact_source_component(
            kind: str,
            path: Path,
            headings: tuple[str, ...],
            selector: str | None,
        ) -> dict[str, object]:
            _metadata, raw_frontmatter, body = EVAL.parse_frontmatter(path)
            h1_titles, sections = BUILD._markdown_heading_sections(body)
            output = ["---", raw_frontmatter, "---", "", f"# {h1_titles[0]}"]
            for heading in headings:
                values = sections.get(heading, [])
                if not values and heading == "Inputs":
                    continue
                self.assertEqual(1, len(values))
                output.extend(["", f"## {heading}", "", values[0]])
            output.extend(BUILD._compact_jit_reference_delivery_lines(selector))
            if selector is not None:
                output.extend([
                    "",
                    "## Layer 3 Delivery",
                    "",
                    "Expanded Layer 3 roots exist only in this temporary stress projection.",
                ])
            output.append("")
            return EVAL._component(
                kind,
                path.relative_to(ROOT).as_posix(),
                "\n".join(output),
            )

        document = json.loads(EVAL.FIXTURES.read_text(encoding="utf-8"))
        capsule = EVAL._capsule_envelopes(EVAL._fixture_cases(document))["task"]
        components = [
            EVAL._file_component(
                "worker_prompt",
                ROOT / "dist/copilot/project/.github/skills/recommended/security-privacy-gate/references/task-agent.md",
            ),
            compact_source_component(
                "primary_skill",
                ROOT / "src/professional-skills/security-privacy-gate/SKILL.md",
                BUILD.PROFESSIONAL_BUILT_KERNEL_HEADINGS,
                "security-privacy-gate",
            ),
            compact_source_component(
                "layer3",
                ROOT / "src/domain-extensions/cloud-platform-extension/SKILL.md",
                BUILD.PROFESSIONAL_BUILT_KERNEL_HEADINGS,
                None,
            ),
            *[
                compact_source_component(
                    "layer3",
                    ROOT / "src/foundation/capabilities" / owner / "SKILL.md",
                    BUILD.FOUNDATION_BUILT_KERNEL_HEADINGS,
                    None,
                )
                for owner in expected_layer3[1:]
            ],
            EVAL._file_component(
                "layer3_reference",
                ROOT / "src/foundation/capabilities/permission-boundary-modeling/references/evidence-patterns.md",
            ),
            capsule,
        ]
        self._assert_semantic_budget_witness(
            components,
            budget_class="task",
            expected_components=[
                (
                    "worker_prompt",
                    "dist/copilot/project/.github/skills/recommended/security-privacy-gate/references/task-agent.md",
                ),
                (
                    "primary_skill",
                    "src/professional-skills/security-privacy-gate/SKILL.md",
                ),
                (
                    "layer3",
                    "src/domain-extensions/cloud-platform-extension/SKILL.md",
                ),
                *[
                    (
                        "layer3",
                        f"src/foundation/capabilities/{owner}/SKILL.md",
                    )
                    for owner in expected_layer3[1:]
                ],
                (
                    "layer3_reference",
                    "src/foundation/capabilities/permission-boundary-modeling/"
                    "references/evidence-patterns.md",
                ),
                ("dispatch_assignment", capsule["path"]),
            ],
        )
        self.assertNotEqual(components, components[:-1])

    def test_c1n_quality_client_named_task_witness_is_bounded(self) -> None:
        authority = EVAL._selector_authority()
        projection = EVAL.layer3_selector_runtime_projection(
            authority,
            professional_skill="quality-test-gate",
            profile="task-agent",
            selection_owner="main-control-agent",
            exact_layer3=None,
        )
        classes, _inventory, errors = EVAL._admissible_selector_equivalence_classes(
            authority, projection
        )
        self.assertEqual([], errors)
        expected_layer3 = [
            "test-data-management",
            "client-application-testing",
            "test-strategy",
        ]
        selected = next(
            item for item in classes if item["selected_layer3"] == expected_layer3
        )
        self._assert_canonical_runtime_receipt(selected["receipt"])
        self.assertEqual(
            (
                [
                    "explicit-test-data-decision",
                    "changed installed-client behavior needs lifecycle os integration installation device configuration or accessibility proof",
                    "analysis-action",
                    "proof-portfolio-open",
                    "failure-oracle-mapping",
                ],
                "implementation-risk",
                "professional-risk",
            ),
            (
                selected["receipt"]["evidence_signals"],
                selected["receipt"]["selection_kind"],
                selected["receipt"]["selection_basis"],
            ),
        )
        domain_registry = EVAL.load_yaml_file(EVAL.DOMAIN_REGISTRY)
        domain_names = {row["name"] for row in domain_registry["domain_skills"]}
        self.assertEqual([], [owner for owner in expected_layer3 if owner in domain_names])
        negative_receipt = EVAL.layer3_selector_runtime_selection_receipt(
            projection,
            evidence_signals=["explicit-test-data-decision", "analysis-action"],
            build_identity=selected["receipt"]["build"],
        )
        self.assertNotIn("client-application-testing", negative_receipt["selected_layer3"])
        self.assertNotEqual(
            selected["receipt"]["selected_layer3"],
            negative_receipt["selected_layer3"],
        )

        expected_union = [
            ["client-application-testing", "references/client-test-matrix.md"],
            ["quality-test-gate", "references/checklist.md"],
            ["quality-test-gate", "references/test-output-and-gates.md"],
            ["quality-test-gate", "references/test-structure-boundaries.md"],
            ["test-data-management", "references/benchmarks-and-patterns.md"],
            ["test-data-management", "references/checklist.md"],
            ["test-data-management", "references/evidence-patterns.md"],
            ["test-strategy", "references/benchmarks-and-patterns.md"],
            ["test-strategy", "references/checklist.md"],
            ["test-strategy", "references/evidence-patterns.md"],
            ["test-strategy", "references/load-model-and-capacity-evidence.md"],
        ]
        projection_references = [
            [record["owner_skill"], record["path"]]
            for record in projection["reference_records"]
            if record["owner_skill"] in {"quality-test-gate", *expected_layer3}
        ]
        self.assertEqual(
            {tuple(reference) for reference in expected_union},
            {tuple(reference) for reference in projection_references},
        )
        self.assertEqual(11, len(projection_references))
        context_authority = EVAL.reference_context_admissibility_authority(
            EVAL.load_yaml_file(EVAL.PROFESSIONAL_REGISTRY),
            EVAL.load_yaml_file(EVAL.FOUNDATION_REGISTRY),
            domain_registry,
            context="C1N quality client named Task witness",
        )
        staged = EVAL.reference_context_staged_plan(
            context_authority,
            references=[tuple(reference) for reference in expected_union],
            path="direct",
            profile="task-agent",
            selection_owner="main-control-agent",
            available_carrier_fields=[],
            receipt_replayed=True,
            brief_current=False,
            review_fresh=True,
        )
        self.assertTrue(staged["reachable"])
        self.assertEqual(expected_union, staged["selected_union"])
        self.assertEqual(expected_union, staged["loaded_union"])
        self.assertEqual(
            [11, 11, 11, 11],
            [
                len(staged["selected_union"]),
                len(staged["loaded_union"]),
                len(staged["stages"]),
                len(staged["required_output_receipts"]),
            ],
        )
        self.assertEqual(
            expected_union,
            [stage["loaded_references"][0] for stage in staged["stages"]],
        )
        self.assertTrue(
            all(
                len(stage["loaded_references"]) == 1
                and stage["carried_predecessors"] == []
                for stage in staged["stages"]
            )
        )
        self.assertEqual([], staged["carried_predecessors"])
        expected_outputs = {
            ("client-application-testing", "references/client-test-matrix.md"): ["validation-plan", "residual-risk"],
            ("quality-test-gate", "references/checklist.md"): ["checklist-result", "validation-plan"],
            ("quality-test-gate", "references/test-output-and-gates.md"): ["gate-decision", "residual-risk"],
            ("quality-test-gate", "references/test-structure-boundaries.md"): ["validation-plan", "proof-limit"],
            ("test-data-management", "references/benchmarks-and-patterns.md"): ["option-comparison", "selected-approach"],
            ("test-data-management", "references/checklist.md"): ["checklist-result", "residual-risk"],
            ("test-data-management", "references/evidence-patterns.md"): ["evidence-record", "proof-limit", "residual-risk"],
            ("test-strategy", "references/benchmarks-and-patterns.md"): ["option-comparison", "selected-approach"],
            ("test-strategy", "references/checklist.md"): ["checklist-result", "residual-risk"],
            ("test-strategy", "references/evidence-patterns.md"): ["evidence-record", "proof-limit", "residual-risk"],
            ("test-strategy", "references/load-model-and-capacity-evidence.md"): ["evidence-record", "validation-plan", "proof-limit"],
        }
        expected_receipts = [
            {"reference": reference, "required_outputs": expected_outputs[tuple(reference)]}
            for reference in expected_union
        ]
        self.assertEqual(expected_receipts, staged["required_output_receipts"])
        self.assertEqual(
            expected_receipts,
            [stage["required_output_receipts"][0] for stage in staged["stages"]],
        )
        self.assertEqual(expected_union[0:1], staged["stages"][0]["loaded_references"])
        self.assertEqual(expected_receipts[0:1], staged["stages"][0]["required_output_receipts"])
        self.assertNotEqual(expected_union, expected_union[:-1])

        def source_component(
            kind: str,
            path: Path,
            headings: tuple[str, ...],
            selector: str | None,
            *,
            layer3_delivery: bool = False,
        ) -> dict[str, object]:
            _metadata, raw_frontmatter, body = EVAL.parse_frontmatter(path)
            h1_titles, sections = BUILD._markdown_heading_sections(body)
            output = ["---", raw_frontmatter, "---", "", f"# {h1_titles[0]}"]
            for heading in headings:
                values = sections.get(heading, [])
                if not values and heading == "Inputs":
                    continue
                self.assertEqual(1, len(values))
                output.extend(["", f"## {heading}", "", values[0]])
            output.extend(BUILD._compact_jit_reference_delivery_lines(selector))
            if layer3_delivery:
                output.extend([
                    "",
                    "## Layer 3 Delivery",
                    "",
                    "Expanded Layer 3 roots exist only in this temporary stress projection.",
                ])
            output.append("")
            return EVAL._component(kind, path.relative_to(ROOT).as_posix(), "\n".join(output))

        document = json.loads(EVAL.FIXTURES.read_text(encoding="utf-8"))
        capsule = EVAL._capsule_envelopes(EVAL._fixture_cases(document))["task"]
        components = [
            EVAL._file_component(
                "worker_prompt",
                ROOT / "dist/copilot/project/.github/skills/recommended/quality-test-gate/references/task-agent.md",
            ),
            source_component(
                "primary_skill",
                ROOT / "src/professional-skills/quality-test-gate/SKILL.md",
                BUILD.PROFESSIONAL_BUILT_KERNEL_HEADINGS,
                "quality-test-gate",
                layer3_delivery=True,
            ),
            source_component(
                "layer3",
                ROOT / "src/foundation/capabilities/test-data-management/SKILL.md",
                BUILD.FOUNDATION_BUILT_KERNEL_HEADINGS,
                None,
            ),
            source_component(
                "layer3",
                ROOT / "src/foundation/capabilities/client-application-testing/SKILL.md",
                BUILD.FOUNDATION_BUILT_KERNEL_HEADINGS,
                None,
            ),
            source_component(
                "layer3",
                ROOT / "src/foundation/capabilities/test-strategy/SKILL.md",
                BUILD.FOUNDATION_BUILT_KERNEL_HEADINGS,
                None,
            ),
            EVAL._file_component(
                "layer3_reference",
                ROOT / "src/foundation/capabilities/client-application-testing/references/client-test-matrix.md",
            ),
            capsule,
        ]
        self._assert_semantic_budget_witness(
            components,
            budget_class="task",
            expected_components=[
                (
                    "worker_prompt",
                    "dist/copilot/project/.github/skills/recommended/quality-test-gate/references/task-agent.md",
                ),
                (
                    "primary_skill",
                    "src/professional-skills/quality-test-gate/SKILL.md",
                ),
                *[
                    (
                        "layer3",
                        f"src/foundation/capabilities/{owner}/SKILL.md",
                    )
                    for owner in expected_layer3
                ],
                (
                    "layer3_reference",
                    "src/foundation/capabilities/client-application-testing/"
                    "references/client-test-matrix.md",
                ),
                ("dispatch_assignment", capsule["path"]),
            ],
        )
        self.assertNotEqual(components, components[:-1])


    def test_c1o_platform_infrastructure_named_task_witness_is_bounded(self) -> None:
        authority = EVAL._selector_authority()
        projection = EVAL.layer3_selector_runtime_projection(
            authority,
            professional_skill="platform-infrastructure-change-builder",
            profile="task-agent",
            selection_owner="main-control-agent",
            exact_layer3=None,
        )
        classes, _inventory, errors = EVAL._admissible_selector_equivalence_classes(
            authority, projection
        )
        self.assertEqual([], errors)
        expected_layer3 = [
            "cloud-platform-extension",
            "configuration-runtime-policy",
            "powershell-professional-usage",
        ]
        selected = next(
            item for item in classes if item["selected_layer3"] == expected_layer3
        )
        self._assert_canonical_runtime_receipt(selected["receipt"])
        self.assertEqual(
            (
                [
                    "cloud control plane",
                    "account authority",
                    "changed-surface",
                    "configuration runtime policy typed config default validation fail fast hot reload feature flag owner expiry cleanup kill switch stale flag mode kind switch tenant user experiment rollout rollback config observability",
                    "powershell pipeline binding errors native exit arguments encoding remoting credentials providers modules or administrative idempotency",
                ],
                "implementation-risk",
                "professional-risk",
            ),
            (
                selected["receipt"]["evidence_signals"],
                selected["receipt"]["selection_kind"],
                selected["receipt"]["selection_basis"],
            ),
        )
        domain_registry = EVAL.load_yaml_file(EVAL.DOMAIN_REGISTRY)
        domain_names = {row["name"] for row in domain_registry["domain_skills"]}
        self.assertEqual(
            ["cloud-platform-extension"],
            [owner for owner in expected_layer3 if owner in domain_names],
        )
        negative_receipt = EVAL.layer3_selector_runtime_selection_receipt(
            projection,
            evidence_signals=[
                "cloud control plane",
                "account authority",
                "changed-surface",
                "configuration runtime policy typed config default validation fail fast hot reload feature flag owner expiry cleanup kill switch stale flag mode kind switch tenant user experiment rollout rollback config observability",
            ],
            build_identity=selected["receipt"]["build"],
        )
        self.assertNotIn(
            "powershell-professional-usage",
            negative_receipt["selected_layer3"],
        )
        self.assertNotEqual(
            selected["receipt"]["selected_layer3"],
            negative_receipt["selected_layer3"],
        )

        expected_selected_input = [
            ["platform-infrastructure-change-builder", "references/iac-source-contracts.md"],
            ["platform-infrastructure-change-builder", "references/kubernetes-source-contracts.md"],
            ["powershell-professional-usage", "references/pipeline-error-and-native-contracts.md"],
            ["powershell-professional-usage", "references/remoting-provider-and-administration-contracts.md"],
            ["cloud-platform-extension", "references/resource-control-and-data-plane-boundaries.md"],
            ["cloud-platform-extension", "references/iam-workload-identity-and-network-contracts.md"],
            ["cloud-platform-extension", "references/region-failure-domain-consistency-and-quota-contracts.md"],
            ["cloud-platform-extension", "references/encryption-kms-and-cost-contracts.md"],
            ["cloud-platform-extension", "references/provider-api-and-managed-service-authority.md"],
            ["configuration-runtime-policy", "references/benchmarks-and-patterns.md"],
            ["configuration-runtime-policy", "references/checklist.md"],
            ["configuration-runtime-policy", "references/evidence-patterns.md"],
        ]
        selected_references = [
            [record["owner_skill"], record["path"]]
            for record in projection["reference_records"]
            if record["owner_skill"]
            in {"platform-infrastructure-change-builder", *expected_layer3}
        ]
        self.assertEqual(expected_selected_input, selected_references)
        context_authority = EVAL.reference_context_admissibility_authority(
            EVAL.load_yaml_file(EVAL.PROFESSIONAL_REGISTRY),
            EVAL.load_yaml_file(EVAL.FOUNDATION_REGISTRY),
            domain_registry,
            context="C1O platform infrastructure named Task witness",
        )
        staged = EVAL.reference_context_staged_plan(
            context_authority,
            references=[tuple(reference) for reference in selected_references],
            path="direct",
            profile="task-agent",
            selection_owner="main-control-agent",
            available_carrier_fields=[],
            receipt_replayed=True,
            brief_current=False,
            review_fresh=True,
        )
        expected_loaded_union = [
            ["cloud-platform-extension", "references/encryption-kms-and-cost-contracts.md"],
            ["cloud-platform-extension", "references/iam-workload-identity-and-network-contracts.md"],
            ["cloud-platform-extension", "references/provider-api-and-managed-service-authority.md"],
            ["cloud-platform-extension", "references/region-failure-domain-consistency-and-quota-contracts.md"],
            ["cloud-platform-extension", "references/resource-control-and-data-plane-boundaries.md"],
            ["configuration-runtime-policy", "references/benchmarks-and-patterns.md"],
            ["configuration-runtime-policy", "references/checklist.md"],
            ["configuration-runtime-policy", "references/evidence-patterns.md"],
            ["platform-infrastructure-change-builder", "references/iac-source-contracts.md"],
            ["platform-infrastructure-change-builder", "references/kubernetes-source-contracts.md"],
            ["powershell-professional-usage", "references/pipeline-error-and-native-contracts.md"],
            ["powershell-professional-usage", "references/remoting-provider-and-administration-contracts.md"],
        ]
        self.assertTrue(staged["reachable"])
        self.assertEqual(expected_selected_input, staged["selected_union"])
        self.assertEqual(expected_loaded_union, staged["loaded_union"])
        self.assertEqual(
            {tuple(reference) for reference in expected_selected_input},
            {tuple(reference) for reference in expected_loaded_union},
        )
        self.assertEqual(
            [12, 12, 12, 12],
            [
                len(staged["selected_union"]),
                len(staged["loaded_union"]),
                len(staged["stages"]),
                len(staged["required_output_receipts"]),
            ],
        )
        self.assertEqual(
            expected_loaded_union,
            [stage["loaded_references"][0] for stage in staged["stages"]],
        )
        self.assertTrue(
            all(
                len(stage["loaded_references"]) == 1
                and stage["carried_predecessors"] == []
                for stage in staged["stages"]
            )
        )
        self.assertEqual([], staged["carried_predecessors"])
        expected_outputs = {
            ("cloud-platform-extension", "references/encryption-kms-and-cost-contracts.md"): ["boundary-decision", "failure-decision", "residual-risk"],
            ("cloud-platform-extension", "references/iam-workload-identity-and-network-contracts.md"): ["boundary-decision", "failure-decision", "validation-plan"],
            ("cloud-platform-extension", "references/provider-api-and-managed-service-authority.md"): ["decision-record", "proof-limit", "validation-plan"],
            ("cloud-platform-extension", "references/region-failure-domain-consistency-and-quota-contracts.md"): ["decision-record", "proof-limit", "validation-plan"],
            ("cloud-platform-extension", "references/resource-control-and-data-plane-boundaries.md"): ["boundary-decision", "decision-record", "proof-limit"],
            ("configuration-runtime-policy", "references/benchmarks-and-patterns.md"): ["option-comparison", "selected-approach"],
            ("configuration-runtime-policy", "references/checklist.md"): ["checklist-result", "residual-risk"],
            ("configuration-runtime-policy", "references/evidence-patterns.md"): ["evidence-record", "proof-limit", "residual-risk"],
            ("platform-infrastructure-change-builder", "references/iac-source-contracts.md"): ["proof-limit", "selected-approach", "validation-plan"],
            ("platform-infrastructure-change-builder", "references/kubernetes-source-contracts.md"): ["proof-limit", "selected-approach", "validation-plan"],
            ("powershell-professional-usage", "references/pipeline-error-and-native-contracts.md"): ["decision-record", "residual-risk"],
            ("powershell-professional-usage", "references/remoting-provider-and-administration-contracts.md"): ["selected-approach", "proof-limit", "residual-risk"],
        }
        expected_receipts = [
            {
                "reference": reference,
                "required_outputs": expected_outputs[tuple(reference)],
            }
            for reference in expected_loaded_union
        ]
        self.assertEqual(expected_receipts, staged["required_output_receipts"])
        self.assertEqual(
            expected_receipts,
            [stage["required_output_receipts"][0] for stage in staged["stages"]],
        )
        active_reference = [
            "powershell-professional-usage",
            "references/remoting-provider-and-administration-contracts.md",
        ]
        active_stage = staged["stages"][11]
        self.assertEqual([active_reference], active_stage["loaded_references"])
        self.assertEqual([], active_stage["carried_predecessors"])
        self.assertEqual(
            [{
                "reference": active_reference,
                "required_outputs": ["selected-approach", "proof-limit", "residual-risk"],
            }],
            active_stage["required_output_receipts"],
        )
        self.assertNotEqual(expected_selected_input, expected_selected_input[:-1])
        self.assertNotEqual(expected_loaded_union, expected_loaded_union[:-1])

        def source_component(
            kind: str,
            path: Path,
            headings: tuple[str, ...],
            selector: str | None,
            *,
            layer3_delivery: bool = False,
        ) -> dict[str, object]:
            _metadata, raw_frontmatter, body = EVAL.parse_frontmatter(path)
            h1_titles, sections = BUILD._markdown_heading_sections(body)
            output = ["---", raw_frontmatter, "---", "", f"# {h1_titles[0]}"]
            for heading in headings:
                values = sections.get(heading, [])
                if not values and heading == "Inputs":
                    continue
                self.assertEqual(1, len(values))
                output.extend(["", f"## {heading}", "", values[0]])
            output.extend(BUILD._compact_jit_reference_delivery_lines(selector))
            if layer3_delivery:
                output.extend([
                    "",
                    "## Layer 3 Delivery",
                    "",
                    "Expanded Layer 3 roots exist only in this temporary stress projection.",
                ])
            output.append("")
            return EVAL._component(
                kind,
                path.relative_to(ROOT).as_posix(),
                "\n".join(output),
            )

        document = json.loads(EVAL.FIXTURES.read_text(encoding="utf-8"))
        capsule = EVAL._capsule_envelopes(EVAL._fixture_cases(document))["task"]
        components = [
            EVAL._file_component(
                "worker_prompt",
                ROOT / "dist/copilot/project/.github/skills/recommended/platform-infrastructure-change-builder/references/task-agent.md",
            ),
            source_component(
                "primary_skill",
                ROOT / "src/professional-skills/platform-infrastructure-change-builder/SKILL.md",
                BUILD.PROFESSIONAL_BUILT_KERNEL_HEADINGS,
                "platform-infrastructure-change-builder",
                layer3_delivery=True,
            ),
            source_component(
                "layer3",
                ROOT / "src/domain-extensions/cloud-platform-extension/SKILL.md",
                BUILD.PROFESSIONAL_BUILT_KERNEL_HEADINGS,
                None,
            ),
            source_component(
                "layer3",
                ROOT / "src/foundation/capabilities/configuration-runtime-policy/SKILL.md",
                BUILD.FOUNDATION_BUILT_KERNEL_HEADINGS,
                None,
            ),
            source_component(
                "layer3",
                ROOT / "src/foundation/capabilities/powershell-professional-usage/SKILL.md",
                BUILD.FOUNDATION_BUILT_KERNEL_HEADINGS,
                None,
            ),
            EVAL._file_component(
                "layer3_reference",
                ROOT / "src/foundation/capabilities/powershell-professional-usage/references/remoting-provider-and-administration-contracts.md",
            ),
            capsule,
        ]
        self._assert_semantic_budget_witness(
            components,
            budget_class="task",
            expected_components=[
                (
                    "worker_prompt",
                    "dist/copilot/project/.github/skills/recommended/platform-infrastructure-change-builder/references/task-agent.md",
                ),
                (
                    "primary_skill",
                    "src/professional-skills/platform-infrastructure-change-builder/"
                    "SKILL.md",
                ),
                (
                    "layer3",
                    "src/domain-extensions/cloud-platform-extension/SKILL.md",
                ),
                (
                    "layer3",
                    "src/foundation/capabilities/configuration-runtime-policy/"
                    "SKILL.md",
                ),
                (
                    "layer3",
                    "src/foundation/capabilities/powershell-professional-usage/"
                    "SKILL.md",
                ),
                (
                    "layer3_reference",
                    "src/foundation/capabilities/powershell-professional-usage/"
                    "references/remoting-provider-and-administration-contracts.md",
                ),
                ("dispatch_assignment", capsule["path"]),
            ],
        )
        self.assertNotEqual(components, components[:-1])

    def test_fg_c1p_platform_iac_safety_named_task_witness_is_bounded(self) -> None:
        authority = EVAL._selector_authority()
        projection = EVAL.layer3_selector_runtime_projection(
            authority,
            professional_skill="platform-infrastructure-change-builder",
            profile="task-agent",
            selection_owner="main-control-agent",
            exact_layer3=None,
        )
        classes, _inventory, errors = EVAL._admissible_selector_equivalence_classes(
            authority, projection
        )
        self.assertEqual([], errors)
        expected_layer3 = [
            "cloud-platform-extension",
            "configuration-runtime-policy",
            "infrastructure-as-code-safety",
        ]
        selected = next(
            item for item in classes if item["selected_layer3"] == expected_layer3
        )
        expected_signals = [
            "cloud control plane",
            "account authority",
            "changed-surface",
            "configuration runtime policy typed config default validation fail fast hot reload feature flag owner expiry cleanup kill switch stale flag mode kind switch tenant user experiment rollout rollback config observability",
            "desired-state infrastructure source with state identity drift destruction or recovery",
        ]
        self._assert_canonical_runtime_receipt(selected["receipt"])
        self.assertEqual(
            (
                expected_signals,
                "implementation-risk",
                "professional-risk",
            ),
            (
                selected["receipt"]["evidence_signals"],
                selected["receipt"]["selection_kind"],
                selected["receipt"]["selection_basis"],
            ),
        )
        domain_registry = EVAL.load_yaml_file(EVAL.DOMAIN_REGISTRY)
        domain_names = {row["name"] for row in domain_registry["domain_skills"]}
        self.assertEqual(
            ["cloud-platform-extension"],
            [owner for owner in expected_layer3 if owner in domain_names],
        )
        negative_receipt = EVAL.layer3_selector_runtime_selection_receipt(
            projection,
            evidence_signals=expected_signals[:-1],
            build_identity=selected["receipt"]["build"],
        )
        self.assertNotIn(
            "infrastructure-as-code-safety",
            negative_receipt["selected_layer3"],
        )
        self.assertNotEqual(
            selected["receipt"]["selected_layer3"],
            negative_receipt["selected_layer3"],
        )

        expected_selected_input = [
            ["platform-infrastructure-change-builder", "references/iac-source-contracts.md"],
            ["platform-infrastructure-change-builder", "references/kubernetes-source-contracts.md"],
            ["infrastructure-as-code-safety", "references/state-plan-and-drift-contracts.md"],
            ["infrastructure-as-code-safety", "references/identity-destruction-and-recovery-contracts.md"],
            ["cloud-platform-extension", "references/resource-control-and-data-plane-boundaries.md"],
            ["cloud-platform-extension", "references/iam-workload-identity-and-network-contracts.md"],
            ["cloud-platform-extension", "references/region-failure-domain-consistency-and-quota-contracts.md"],
            ["cloud-platform-extension", "references/encryption-kms-and-cost-contracts.md"],
            ["cloud-platform-extension", "references/provider-api-and-managed-service-authority.md"],
            ["configuration-runtime-policy", "references/benchmarks-and-patterns.md"],
            ["configuration-runtime-policy", "references/checklist.md"],
            ["configuration-runtime-policy", "references/evidence-patterns.md"],
        ]
        selected_references = [
            [record["owner_skill"], record["path"]]
            for record in projection["reference_records"]
            if record["owner_skill"]
            in {"platform-infrastructure-change-builder", *expected_layer3}
        ]
        self.assertEqual(expected_selected_input, selected_references)
        context_authority = EVAL.reference_context_admissibility_authority(
            EVAL.load_yaml_file(EVAL.PROFESSIONAL_REGISTRY),
            EVAL.load_yaml_file(EVAL.FOUNDATION_REGISTRY),
            domain_registry,
            context="C1P platform IaC safety named Task witness",
        )
        staged = EVAL.reference_context_staged_plan(
            context_authority,
            references=[tuple(reference) for reference in selected_references],
            path="direct",
            profile="task-agent",
            selection_owner="main-control-agent",
            available_carrier_fields=[],
            receipt_replayed=True,
            brief_current=False,
            review_fresh=True,
        )
        expected_loaded_union = [
            ["cloud-platform-extension", "references/encryption-kms-and-cost-contracts.md"],
            ["cloud-platform-extension", "references/iam-workload-identity-and-network-contracts.md"],
            ["cloud-platform-extension", "references/provider-api-and-managed-service-authority.md"],
            ["cloud-platform-extension", "references/region-failure-domain-consistency-and-quota-contracts.md"],
            ["cloud-platform-extension", "references/resource-control-and-data-plane-boundaries.md"],
            ["configuration-runtime-policy", "references/benchmarks-and-patterns.md"],
            ["configuration-runtime-policy", "references/checklist.md"],
            ["configuration-runtime-policy", "references/evidence-patterns.md"],
            ["infrastructure-as-code-safety", "references/identity-destruction-and-recovery-contracts.md"],
            ["infrastructure-as-code-safety", "references/state-plan-and-drift-contracts.md"],
            ["platform-infrastructure-change-builder", "references/iac-source-contracts.md"],
            ["platform-infrastructure-change-builder", "references/kubernetes-source-contracts.md"],
        ]
        self.assertTrue(staged["reachable"])
        self.assertEqual(expected_selected_input, staged["selected_union"])
        self.assertEqual(expected_loaded_union, staged["loaded_union"])
        self.assertEqual(
            {tuple(reference) for reference in expected_selected_input},
            {tuple(reference) for reference in expected_loaded_union},
        )
        self.assertEqual(
            [12, 12, 12, 12],
            [
                len(staged["selected_union"]),
                len(staged["loaded_union"]),
                len(staged["stages"]),
                len(staged["required_output_receipts"]),
            ],
        )
        self.assertEqual(
            expected_loaded_union,
            [stage["loaded_references"][0] for stage in staged["stages"]],
        )
        self.assertTrue(
            all(
                len(stage["loaded_references"]) == 1
                and stage["carried_predecessors"] == []
                for stage in staged["stages"]
            )
        )
        self.assertEqual([], staged["carried_predecessors"])
        expected_outputs = {
            ("cloud-platform-extension", "references/encryption-kms-and-cost-contracts.md"): ["boundary-decision", "failure-decision", "residual-risk"],
            ("cloud-platform-extension", "references/iam-workload-identity-and-network-contracts.md"): ["boundary-decision", "failure-decision", "validation-plan"],
            ("cloud-platform-extension", "references/provider-api-and-managed-service-authority.md"): ["decision-record", "proof-limit", "validation-plan"],
            ("cloud-platform-extension", "references/region-failure-domain-consistency-and-quota-contracts.md"): ["decision-record", "proof-limit", "validation-plan"],
            ("cloud-platform-extension", "references/resource-control-and-data-plane-boundaries.md"): ["boundary-decision", "decision-record", "proof-limit"],
            ("configuration-runtime-policy", "references/benchmarks-and-patterns.md"): ["option-comparison", "selected-approach"],
            ("configuration-runtime-policy", "references/checklist.md"): ["checklist-result", "residual-risk"],
            ("configuration-runtime-policy", "references/evidence-patterns.md"): ["evidence-record", "proof-limit", "residual-risk"],
            ("infrastructure-as-code-safety", "references/identity-destruction-and-recovery-contracts.md"): ["decision-record", "proof-limit", "residual-risk"],
            ("infrastructure-as-code-safety", "references/state-plan-and-drift-contracts.md"): ["decision-record", "proof-limit", "residual-risk"],
            ("platform-infrastructure-change-builder", "references/iac-source-contracts.md"): ["proof-limit", "selected-approach", "validation-plan"],
            ("platform-infrastructure-change-builder", "references/kubernetes-source-contracts.md"): ["proof-limit", "selected-approach", "validation-plan"],
        }
        expected_receipts = [
            {
                "reference": reference,
                "required_outputs": expected_outputs[tuple(reference)],
            }
            for reference in expected_loaded_union
        ]
        self.assertEqual(expected_receipts, staged["required_output_receipts"])
        self.assertEqual(
            expected_receipts,
            [stage["required_output_receipts"][0] for stage in staged["stages"]],
        )
        active_reference = [
            "infrastructure-as-code-safety",
            "references/identity-destruction-and-recovery-contracts.md",
        ]
        active_stage = staged["stages"][8]
        self.assertEqual([active_reference], active_stage["loaded_references"])
        self.assertEqual([], active_stage["carried_predecessors"])
        self.assertEqual(
            [{
                "reference": active_reference,
                "required_outputs": ["decision-record", "proof-limit", "residual-risk"],
            }],
            active_stage["required_output_receipts"],
        )
        self.assertNotEqual(expected_selected_input, expected_selected_input[:-1])
        self.assertNotEqual(expected_loaded_union, expected_loaded_union[:-1])

        def source_component(
            kind: str,
            path: Path,
            headings: tuple[str, ...],
            selector: str | None,
            *,
            layer3_delivery: bool = False,
        ) -> dict[str, object]:
            _metadata, raw_frontmatter, body = EVAL.parse_frontmatter(path)
            h1_titles, sections = BUILD._markdown_heading_sections(body)
            output = ["---", raw_frontmatter, "---", "", f"# {h1_titles[0]}"]
            for heading in headings:
                values = sections.get(heading, [])
                if not values and heading == "Inputs":
                    continue
                self.assertEqual(1, len(values))
                output.extend(["", f"## {heading}", "", values[0]])
            output.extend(BUILD._compact_jit_reference_delivery_lines(selector))
            if layer3_delivery:
                output.extend([
                    "",
                    "## Layer 3 Delivery",
                    "",
                    "Expanded Layer 3 roots exist only in this temporary stress projection.",
                ])
            output.append("")
            return EVAL._component(
                kind,
                path.relative_to(ROOT).as_posix(),
                "\n".join(output),
            )

        document = json.loads(EVAL.FIXTURES.read_text(encoding="utf-8"))
        capsule = EVAL._capsule_envelopes(EVAL._fixture_cases(document))["task"]
        components = [
            EVAL._file_component(
                "worker_prompt",
                ROOT / "dist/copilot/project/.github/skills/recommended/platform-infrastructure-change-builder/references/task-agent.md",
            ),
            source_component(
                "primary_skill",
                ROOT / "src/professional-skills/platform-infrastructure-change-builder/SKILL.md",
                BUILD.PROFESSIONAL_BUILT_KERNEL_HEADINGS,
                "platform-infrastructure-change-builder",
                layer3_delivery=True,
            ),
            source_component(
                "layer3",
                ROOT / "src/domain-extensions/cloud-platform-extension/SKILL.md",
                BUILD.PROFESSIONAL_BUILT_KERNEL_HEADINGS,
                None,
            ),
            source_component(
                "layer3",
                ROOT / "src/foundation/capabilities/configuration-runtime-policy/SKILL.md",
                BUILD.FOUNDATION_BUILT_KERNEL_HEADINGS,
                None,
            ),
            source_component(
                "layer3",
                ROOT / "src/foundation/capabilities/infrastructure-as-code-safety/SKILL.md",
                BUILD.FOUNDATION_BUILT_KERNEL_HEADINGS,
                None,
            ),
            EVAL._file_component(
                "layer3_reference",
                ROOT / "src/foundation/capabilities/infrastructure-as-code-safety/references/identity-destruction-and-recovery-contracts.md",
            ),
            capsule,
        ]
        self._assert_semantic_budget_witness(
            components,
            budget_class="task",
            expected_components=[
                (
                    "worker_prompt",
                    "dist/copilot/project/.github/skills/recommended/platform-infrastructure-change-builder/references/task-agent.md",
                ),
                (
                    "primary_skill",
                    "src/professional-skills/platform-infrastructure-change-builder/"
                    "SKILL.md",
                ),
                (
                    "layer3",
                    "src/domain-extensions/cloud-platform-extension/SKILL.md",
                ),
                (
                    "layer3",
                    "src/foundation/capabilities/configuration-runtime-policy/"
                    "SKILL.md",
                ),
                (
                    "layer3",
                    "src/foundation/capabilities/infrastructure-as-code-safety/"
                    "SKILL.md",
                ),
                (
                    "layer3_reference",
                    "src/foundation/capabilities/infrastructure-as-code-safety/"
                    "references/identity-destruction-and-recovery-contracts.md",
                ),
                ("dispatch_assignment", capsule["path"]),
            ],
        )
        negative = copy.deepcopy(components)
        negative[5]["tokens"] += (
            EVAL.CONTEXT_BUDGET_LIMITS["task"]["soft_target"]
            + 1
            - EVAL._component_upper_bound(negative)
        )
        self.assertEqual(
            EVAL.CONTEXT_BUDGET_LIMITS["task"]["soft_target"] + 1,
            EVAL._component_upper_bound(negative),
        )
        self.assertNotEqual(components, components[:-1])

    def test_fg_c1q_data_middleware_named_task_witness_is_bounded(self) -> None:
        authority = EVAL._selector_authority()
        projection = EVAL.layer3_selector_runtime_projection(
            authority,
            professional_skill="data-middleware-change-builder",
            profile="task-agent",
            selection_owner="main-control-agent",
            exact_layer3=None,
        )
        classes, _inventory, errors = EVAL._admissible_selector_equivalence_classes(
            authority, projection
        )
        self.assertEqual([], errors)
        expected_layer3 = [
            "data-migration-design",
            "transaction-consistency",
            "distributed-workflow-consistency",
        ]
        selected = next(
            item for item in classes if item["selected_layer3"] == expected_layer3
        )
        expected_signals = ["database-migration", "distributed-effect-change"]
        self._assert_canonical_runtime_receipt(selected["receipt"])
        self.assertEqual(
            (
                expected_signals,
                "implementation-risk",
                "professional-risk",
            ),
            (
                selected["receipt"]["evidence_signals"],
                selected["receipt"]["selection_kind"],
                selected["receipt"]["selection_basis"],
            ),
        )
        domain_names = {
            row["name"]
            for row in EVAL.load_yaml_file(EVAL.DOMAIN_REGISTRY)["domain_skills"]
        }
        self.assertEqual([], [name for name in expected_layer3 if name in domain_names])
        negative_receipt = EVAL.layer3_selector_runtime_selection_receipt(
            projection,
            evidence_signals=expected_signals[:-1],
            build_identity=selected["receipt"]["build"],
        )
        self.assertNotIn("distributed-workflow-consistency", negative_receipt["selected_layer3"])
        self.assertNotEqual(selected["receipt"]["selected_layer3"], negative_receipt["selected_layer3"])

        expected_selected = [
            ["data-middleware-change-builder", "references/checklist.md"],
            ["data-middleware-change-builder", "references/evidence-patterns.md"],
            ["data-middleware-change-builder", "references/recovery-patterns.md"],
            ["data-migration-design", "references/benchmarks-and-patterns.md"],
            ["data-migration-design", "references/checklist.md"],
            ["data-migration-design", "references/evidence-patterns.md"],
            ["transaction-consistency", "references/benchmarks-and-patterns.md"],
            ["transaction-consistency", "references/checklist.md"],
            ["transaction-consistency", "references/evidence-patterns.md"],
            ["distributed-workflow-consistency", "references/identity-state-and-unknown-outcomes.md"],
            ["distributed-workflow-consistency", "references/compensation-convergence-and-reconciliation.md"],
            ["distributed-workflow-consistency", "references/stuck-manual-repair-and-versioning.md"],
        ]
        selected_references = [
            [record["owner_skill"], record["path"]]
            for record in projection["reference_records"]
            if record["owner_skill"] in {"data-middleware-change-builder", *expected_layer3}
        ]
        self.assertEqual(expected_selected, selected_references)
        context_authority = EVAL.reference_context_admissibility_authority(
            EVAL.load_yaml_file(EVAL.PROFESSIONAL_REGISTRY),
            EVAL.load_yaml_file(EVAL.FOUNDATION_REGISTRY),
            EVAL.load_yaml_file(EVAL.DOMAIN_REGISTRY),
            context="C1Q data middleware named Task witness",
        )
        staged = EVAL.reference_context_staged_plan(
            context_authority,
            references=[tuple(reference) for reference in selected_references],
            path="direct",
            profile="task-agent",
            selection_owner="main-control-agent",
            available_carrier_fields=[],
            receipt_replayed=True,
            brief_current=False,
            review_fresh=True,
        )
        expected_loaded = [
            ["data-middleware-change-builder", "references/checklist.md"],
            ["data-middleware-change-builder", "references/evidence-patterns.md"],
            ["data-middleware-change-builder", "references/recovery-patterns.md"],
            ["data-migration-design", "references/benchmarks-and-patterns.md"],
            ["data-migration-design", "references/checklist.md"],
            ["data-migration-design", "references/evidence-patterns.md"],
            ["distributed-workflow-consistency", "references/compensation-convergence-and-reconciliation.md"],
            ["distributed-workflow-consistency", "references/identity-state-and-unknown-outcomes.md"],
            ["distributed-workflow-consistency", "references/stuck-manual-repair-and-versioning.md"],
            ["transaction-consistency", "references/benchmarks-and-patterns.md"],
            ["transaction-consistency", "references/checklist.md"],
            ["transaction-consistency", "references/evidence-patterns.md"],
        ]
        self.assertTrue(staged["reachable"])
        self.assertEqual(expected_selected, staged["selected_union"])
        self.assertEqual(expected_loaded, staged["loaded_union"])
        self.assertEqual({tuple(x) for x in expected_selected}, {tuple(x) for x in expected_loaded})
        self.assertEqual([12, 12, 12, 12], [len(staged[key]) for key in ("selected_union", "loaded_union", "stages", "required_output_receipts")])
        self.assertEqual(expected_loaded, [stage["loaded_references"][0] for stage in staged["stages"]])
        self.assertTrue(all(len(stage["loaded_references"]) == 1 and stage["carried_predecessors"] == [] for stage in staged["stages"]))
        self.assertEqual([], staged["carried_predecessors"])
        outputs = {
            ("data-middleware-change-builder", "references/checklist.md"): ["checklist-result", "residual-risk"],
            ("data-middleware-change-builder", "references/evidence-patterns.md"): ["evidence-record", "proof-limit", "residual-risk"],
            ("data-middleware-change-builder", "references/recovery-patterns.md"): ["option-comparison", "selected-approach"],
            ("data-migration-design", "references/benchmarks-and-patterns.md"): ["option-comparison", "selected-approach"],
            ("data-migration-design", "references/checklist.md"): ["checklist-result", "residual-risk"],
            ("data-migration-design", "references/evidence-patterns.md"): ["evidence-record", "proof-limit", "residual-risk"],
            ("distributed-workflow-consistency", "references/compensation-convergence-and-reconciliation.md"): ["failure-decision", "selected-approach", "residual-risk"],
            ("distributed-workflow-consistency", "references/identity-state-and-unknown-outcomes.md"): ["boundary-decision", "failure-decision", "proof-limit"],
            ("distributed-workflow-consistency", "references/stuck-manual-repair-and-versioning.md"): ["failure-decision", "validation-plan", "proof-limit"],
            ("transaction-consistency", "references/benchmarks-and-patterns.md"): ["option-comparison", "selected-approach"],
            ("transaction-consistency", "references/checklist.md"): ["checklist-result", "residual-risk"],
            ("transaction-consistency", "references/evidence-patterns.md"): ["evidence-record", "proof-limit", "residual-risk"],
        }
        receipts = [{"reference": reference, "required_outputs": outputs[tuple(reference)]} for reference in expected_loaded]
        self.assertEqual(receipts, staged["required_output_receipts"])
        self.assertEqual(receipts, [stage["required_output_receipts"][0] for stage in staged["stages"]])
        active = ["data-migration-design", "references/evidence-patterns.md"]
        self.assertEqual(
            ([active], [], [{"reference": active, "required_outputs": ["evidence-record", "proof-limit", "residual-risk"]}]),
            (staged["stages"][5]["loaded_references"], staged["stages"][5]["carried_predecessors"], staged["stages"][5]["required_output_receipts"]),
        )
        self.assertNotEqual(expected_selected, expected_selected[:-1])
        self.assertNotEqual(expected_loaded, expected_loaded[:-1])

        def source_component(kind: str, path: Path, headings: tuple[str, ...], selector: str | None, *, layer3_delivery: bool = False) -> dict[str, object]:
            _metadata, raw_frontmatter, body = EVAL.parse_frontmatter(path)
            h1_titles, sections = BUILD._markdown_heading_sections(body)
            output = ["---", raw_frontmatter, "---", "", f"# {h1_titles[0]}"]
            for heading in headings:
                values = sections.get(heading, [])
                if not values and heading == "Inputs":
                    continue
                self.assertEqual(1, len(values))
                output.extend(["", f"## {heading}", "", values[0]])
            output.extend(BUILD._compact_jit_reference_delivery_lines(selector))
            if layer3_delivery:
                output.extend(["", "## Layer 3 Delivery", "", "Expanded Layer 3 roots exist only in this temporary stress projection."])
            output.append("")
            return EVAL._component(kind, path.relative_to(ROOT).as_posix(), "\n".join(output))

        document = json.loads(EVAL.FIXTURES.read_text(encoding="utf-8"))
        capsule = EVAL._capsule_envelopes(EVAL._fixture_cases(document))["task"]
        components = [
            EVAL._file_component("worker_prompt", ROOT / "dist/copilot/project/.github/skills/recommended/data-middleware-change-builder/references/task-agent.md"),
            source_component("primary_skill", ROOT / "src/professional-skills/data-middleware-change-builder/SKILL.md", BUILD.PROFESSIONAL_BUILT_KERNEL_HEADINGS, "data-middleware-change-builder", layer3_delivery=True),
            source_component("layer3", ROOT / "src/foundation/capabilities/data-migration-design/SKILL.md", BUILD.FOUNDATION_BUILT_KERNEL_HEADINGS, None),
            source_component("layer3", ROOT / "src/foundation/capabilities/transaction-consistency/SKILL.md", BUILD.FOUNDATION_BUILT_KERNEL_HEADINGS, None),
            source_component("layer3", ROOT / "src/foundation/capabilities/distributed-workflow-consistency/SKILL.md", BUILD.FOUNDATION_BUILT_KERNEL_HEADINGS, None),
            EVAL._file_component("layer3_reference", ROOT / "src/foundation/capabilities/data-migration-design/references/evidence-patterns.md"),
            capsule,
        ]
        self._assert_semantic_budget_witness(
            components,
            budget_class="task",
            expected_components=[
                (
                    "worker_prompt",
                    "dist/copilot/project/.github/skills/recommended/data-middleware-change-builder/references/task-agent.md",
                ),
                (
                    "primary_skill",
                    "src/professional-skills/data-middleware-change-builder/SKILL.md",
                ),
                *[
                    (
                        "layer3",
                        f"src/foundation/capabilities/{owner}/SKILL.md",
                    )
                    for owner in expected_layer3
                ],
                (
                    "layer3_reference",
                    "src/foundation/capabilities/data-migration-design/"
                    "references/evidence-patterns.md",
                ),
                ("dispatch_assignment", capsule["path"]),
            ],
        )
        negative = copy.deepcopy(components)
        negative[5]["tokens"] += (
            EVAL.CONTEXT_BUDGET_LIMITS["task"]["soft_target"]
            + 1
            - EVAL._component_upper_bound(negative)
        )
        self.assertEqual(
            EVAL.CONTEXT_BUDGET_LIMITS["task"]["soft_target"] + 1,
            EVAL._component_upper_bound(negative),
        )
        self.assertNotEqual(components, components[:-1])

    def test_fg_c1r_delivery_release_iot_named_task_witness_is_bounded(self) -> None:
        authority = EVAL._selector_authority()
        projection = EVAL.layer3_selector_runtime_projection(
            authority,
            professional_skill="delivery-release-gate",
            profile="task-agent",
            selection_owner="main-control-agent",
            exact_layer3=None,
        )
        classes, _inventory, errors = EVAL._admissible_selector_equivalence_classes(
            authority, projection
        )
        self.assertEqual([], errors)
        expected_layer3 = [
            "iot-embedded-extension",
            "release-rollback",
            "version-compatibility",
        ]
        selected = next(
            item for item in classes if item["selected_layer3"] == expected_layer3
        )
        expected_signals = [
            "device",
            "recovery",
            "changed-surface",
            "design release identity ordering compatibility exposure observation stop rollback and forward recovery across changed surfaces",
            "assess backward compatibility deprecation version negotiation and client migration",
        ]
        self._assert_canonical_runtime_receipt(selected["receipt"])
        self.assertEqual(
            (
                expected_signals,
                "implementation-risk",
                "professional-risk",
            ),
            (
                selected["receipt"]["evidence_signals"],
                selected["receipt"]["selection_kind"],
                selected["receipt"]["selection_basis"],
            ),
        )
        domain_names = {
            row["name"]
            for row in EVAL.load_yaml_file(EVAL.DOMAIN_REGISTRY)["domain_skills"]
        }
        self.assertEqual(
            ["iot-embedded-extension"],
            [name for name in expected_layer3 if name in domain_names],
        )
        negative_receipt = EVAL.layer3_selector_runtime_selection_receipt(
            projection,
            evidence_signals=expected_signals[1:],
            build_identity=selected["receipt"]["build"],
        )
        self.assertNotIn(
            "iot-embedded-extension", negative_receipt["selected_layer3"]
        )
        self.assertNotEqual(
            selected["receipt"]["selected_layer3"],
            negative_receipt["selected_layer3"],
        )

        expected_selected = [
            ["delivery-release-gate", "references/checklist.md"],
            ["delivery-release-gate", "references/delivery-output-and-gates.md"],
            ["delivery-release-gate", "references/release-evidence-patterns.md"],
            ["release-rollback", "references/benchmarks-and-patterns.md"],
            ["release-rollback", "references/checklist.md"],
            ["release-rollback", "references/evidence-patterns.md"],
            ["version-compatibility", "references/checklist.md"],
            ["version-compatibility", "references/compatibility-benchmarks.md"],
            ["version-compatibility", "references/evidence-patterns.md"],
            ["iot-embedded-extension", "references/checklist.md"],
        ]
        selected_references = [
            [record["owner_skill"], record["path"]]
            for record in projection["reference_records"]
            if record["owner_skill"]
            in {"delivery-release-gate", *expected_layer3}
        ]
        self.assertEqual(expected_selected, selected_references)
        context_authority = EVAL.reference_context_admissibility_authority(
            EVAL.load_yaml_file(EVAL.PROFESSIONAL_REGISTRY),
            EVAL.load_yaml_file(EVAL.FOUNDATION_REGISTRY),
            EVAL.load_yaml_file(EVAL.DOMAIN_REGISTRY),
            context="C1R delivery release IoT named Task witness",
        )
        staged = EVAL.reference_context_staged_plan(
            context_authority,
            references=[tuple(reference) for reference in selected_references],
            path="direct",
            profile="task-agent",
            selection_owner="main-control-agent",
            available_carrier_fields=[],
            receipt_replayed=True,
            brief_current=False,
            review_fresh=True,
        )
        expected_loaded = [
            ["delivery-release-gate", "references/checklist.md"],
            ["delivery-release-gate", "references/delivery-output-and-gates.md"],
            ["delivery-release-gate", "references/release-evidence-patterns.md"],
            ["iot-embedded-extension", "references/checklist.md"],
            ["release-rollback", "references/benchmarks-and-patterns.md"],
            ["release-rollback", "references/checklist.md"],
            ["release-rollback", "references/evidence-patterns.md"],
            ["version-compatibility", "references/checklist.md"],
            ["version-compatibility", "references/compatibility-benchmarks.md"],
            ["version-compatibility", "references/evidence-patterns.md"],
        ]
        self.assertTrue(staged["reachable"])
        self.assertEqual(expected_selected, staged["selected_union"])
        self.assertEqual(expected_loaded, staged["loaded_union"])
        self.assertEqual(
            {tuple(reference) for reference in expected_selected},
            {tuple(reference) for reference in expected_loaded},
        )
        self.assertEqual(
            [10, 10, 10, 10],
            [
                len(staged["selected_union"]),
                len(staged["loaded_union"]),
                len(staged["stages"]),
                len(staged["required_output_receipts"]),
            ],
        )
        self.assertEqual(
            expected_loaded,
            [stage["loaded_references"][0] for stage in staged["stages"]],
        )
        self.assertTrue(
            all(
                len(stage["loaded_references"]) == 1
                and stage["carried_predecessors"] == []
                for stage in staged["stages"]
            )
        )
        self.assertEqual([], staged["carried_predecessors"])
        outputs = {
            ("delivery-release-gate", "references/checklist.md"): ["checklist-result", "residual-risk"],
            ("delivery-release-gate", "references/delivery-output-and-gates.md"): ["gate-decision", "residual-risk"],
            ("delivery-release-gate", "references/release-evidence-patterns.md"): ["evidence-record", "proof-limit", "residual-risk"],
            ("iot-embedded-extension", "references/checklist.md"): ["checklist-result", "residual-risk"],
            ("release-rollback", "references/benchmarks-and-patterns.md"): ["option-comparison", "selected-approach"],
            ("release-rollback", "references/checklist.md"): ["checklist-result", "residual-risk"],
            ("release-rollback", "references/evidence-patterns.md"): ["evidence-record", "proof-limit", "residual-risk"],
            ("version-compatibility", "references/checklist.md"): ["checklist-result", "residual-risk"],
            ("version-compatibility", "references/compatibility-benchmarks.md"): ["option-comparison", "selected-approach"],
            ("version-compatibility", "references/evidence-patterns.md"): ["evidence-record", "proof-limit", "residual-risk"],
        }
        receipts = [
            {"reference": reference, "required_outputs": outputs[tuple(reference)]}
            for reference in expected_loaded
        ]
        self.assertEqual(receipts, staged["required_output_receipts"])
        self.assertEqual(
            receipts,
            [stage["required_output_receipts"][0] for stage in staged["stages"]],
        )
        active = ["iot-embedded-extension", "references/checklist.md"]
        self.assertEqual(
            (
                [active],
                [],
                [{
                    "reference": active,
                    "required_outputs": ["checklist-result", "residual-risk"],
                }],
            ),
            (
                staged["stages"][3]["loaded_references"],
                staged["stages"][3]["carried_predecessors"],
                staged["stages"][3]["required_output_receipts"],
            ),
        )
        self.assertNotEqual(expected_selected, expected_selected[:-1])
        self.assertNotEqual(expected_loaded, expected_loaded[:-1])

        owner_roots = {
            "delivery-release-gate": ROOT / "src/professional-skills/delivery-release-gate",
            "iot-embedded-extension": ROOT / "src/domain-extensions/iot-embedded-extension",
            "release-rollback": ROOT / "src/foundation/capabilities/release-rollback",
            "version-compatibility": ROOT / "src/foundation/capabilities/version-compatibility",
        }
        reference_components = [
            EVAL._file_component(
                "layer3_reference", owner_roots[owner] / relative_path
            )
            for owner, relative_path in [tuple(reference) for reference in expected_selected]
        ]
        self.assertEqual(10, len(reference_components))
        self.assertTrue(all(item["_text"].strip() for item in reference_components))

        def source_component(
            kind: str,
            path: Path,
            headings: tuple[str, ...],
            selector: str | None,
            *,
            layer3_delivery: bool = False,
        ) -> dict[str, object]:
            _metadata, raw_frontmatter, body = EVAL.parse_frontmatter(path)
            h1_titles, sections = BUILD._markdown_heading_sections(body)
            output = ["---", raw_frontmatter, "---", "", f"# {h1_titles[0]}"]
            for heading in headings:
                values = sections.get(heading, [])
                if not values and heading == "Inputs":
                    continue
                self.assertEqual(1, len(values))
                output.extend(["", f"## {heading}", "", values[0]])
            output.extend(BUILD._compact_jit_reference_delivery_lines(selector))
            if layer3_delivery:
                output.extend([
                    "",
                    "## Layer 3 Delivery",
                    "",
                    "Expanded Layer 3 roots exist only in this temporary stress projection.",
                ])
            output.append("")
            return EVAL._component(
                kind, path.relative_to(ROOT).as_posix(), "\n".join(output)
            )

        document = json.loads(EVAL.FIXTURES.read_text(encoding="utf-8"))
        capsule = EVAL._capsule_envelopes(EVAL._fixture_cases(document))["task"]
        components = [
            EVAL._file_component(
                "worker_prompt",
                ROOT / "dist/copilot/project/.github/skills/recommended/delivery-release-gate/references/task-agent.md",
            ),
            source_component(
                "primary_skill",
                ROOT / "src/professional-skills/delivery-release-gate/SKILL.md",
                BUILD.PROFESSIONAL_BUILT_KERNEL_HEADINGS,
                "delivery-release-gate",
                layer3_delivery=True,
            ),
            source_component(
                "layer3",
                ROOT / "src/domain-extensions/iot-embedded-extension/SKILL.md",
                BUILD.PROFESSIONAL_BUILT_KERNEL_HEADINGS,
                None,
            ),
            source_component(
                "layer3",
                ROOT / "src/foundation/capabilities/release-rollback/SKILL.md",
                BUILD.FOUNDATION_BUILT_KERNEL_HEADINGS,
                None,
            ),
            source_component(
                "layer3",
                ROOT / "src/foundation/capabilities/version-compatibility/SKILL.md",
                BUILD.FOUNDATION_BUILT_KERNEL_HEADINGS,
                None,
            ),
            EVAL._file_component(
                "layer3_reference",
                ROOT / "src/domain-extensions/iot-embedded-extension/references/checklist.md",
            ),
            capsule,
        ]
        self._assert_semantic_budget_witness(
            components,
            budget_class="task",
            expected_components=[
                (
                    "worker_prompt",
                    "dist/copilot/project/.github/skills/recommended/delivery-release-gate/references/task-agent.md",
                ),
                (
                    "primary_skill",
                    "src/professional-skills/delivery-release-gate/SKILL.md",
                ),
                (
                    "layer3",
                    "src/domain-extensions/iot-embedded-extension/SKILL.md",
                ),
                (
                    "layer3",
                    "src/foundation/capabilities/release-rollback/SKILL.md",
                ),
                (
                    "layer3",
                    "src/foundation/capabilities/version-compatibility/SKILL.md",
                ),
                (
                    "layer3_reference",
                    "src/domain-extensions/iot-embedded-extension/"
                    "references/checklist.md",
                ),
                ("dispatch_assignment", capsule["path"]),
            ],
        )
        negative = copy.deepcopy(components)
        negative[5]["tokens"] += (
            EVAL.CONTEXT_BUDGET_LIMITS["task"]["soft_target"]
            + 1
            - EVAL._component_upper_bound(negative)
        )
        self.assertEqual(
            EVAL.CONTEXT_BUDGET_LIMITS["task"]["soft_target"] + 1,
            EVAL._component_upper_bound(negative),
        )
        self.assertNotEqual(components, components[:-1])

    def test_fg_c1s_security_web_named_task_witness_is_bounded(self) -> None:
        authority = EVAL._selector_authority()
        projection = EVAL.layer3_selector_runtime_projection(
            authority,
            professional_skill="security-privacy-gate",
            profile="task-agent",
            selection_owner="main-control-agent",
            exact_layer3=None,
        )
        classes, _inventory, errors = EVAL._admissible_selector_equivalence_classes(
            authority, projection
        )
        self.assertEqual([], errors)
        expected_layer3 = [
            "cloud-platform-extension",
            "threat-modeling",
            "web-security",
        ]
        selected = next(
            item for item in classes if item["selected_layer3"] == expected_layer3
        )
        expected_signals = [
            "cloud control plane",
            "account authority",
            "changed-surface",
            "model changed protected assets trust boundaries reachable abuse paths impacts controls and residual risk",
            "review changed web routes from browser or server trust boundary to rendering state-changing fetch upload redirect cross-origin embedding or protected-action sinks",
        ]
        self._assert_canonical_runtime_receipt(selected["receipt"])
        self.assertEqual(
            (
                expected_signals,
                "implementation-risk",
                "professional-risk",
            ),
            (
                selected["receipt"]["evidence_signals"],
                selected["receipt"]["selection_kind"],
                selected["receipt"]["selection_basis"],
            ),
        )
        domain_names = {
            row["name"]
            for row in EVAL.load_yaml_file(EVAL.DOMAIN_REGISTRY)["domain_skills"]
        }
        self.assertEqual(
            ["cloud-platform-extension"],
            [name for name in expected_layer3 if name in domain_names],
        )
        negative_receipt = EVAL.layer3_selector_runtime_selection_receipt(
            projection,
            evidence_signals=expected_signals[:-2],
            build_identity=selected["receipt"]["build"],
        )
        self.assertEqual(
            ["cloud-platform-extension"], negative_receipt["selected_layer3"]
        )
        partial_receipt = EVAL.layer3_selector_runtime_selection_receipt(
            projection,
            evidence_signals=expected_signals[:-1],
            build_identity=selected["receipt"]["build"],
        )
        self.assertEqual(
            ["cloud-platform-extension", "threat-modeling"],
            partial_receipt["selected_layer3"],
        )
        self.assertNotEqual(
            selected["receipt"]["selected_layer3"],
            negative_receipt["selected_layer3"],
        )

        expected_selected = [
            ["security-privacy-gate", "references/checklist.md"],
            ["security-privacy-gate", "references/evidence-patterns.md"],
            ["security-privacy-gate", "references/security-output-and-gates.md"],
            ["threat-modeling", "references/benchmarks-and-patterns.md"],
            ["threat-modeling", "references/checklist.md"],
            ["threat-modeling", "references/evidence-patterns.md"],
            ["web-security", "references/benchmarks-and-patterns.md"],
            ["web-security", "references/checklist.md"],
            ["web-security", "references/evidence-patterns.md"],
            ["cloud-platform-extension", "references/resource-control-and-data-plane-boundaries.md"],
            ["cloud-platform-extension", "references/iam-workload-identity-and-network-contracts.md"],
            ["cloud-platform-extension", "references/region-failure-domain-consistency-and-quota-contracts.md"],
            ["cloud-platform-extension", "references/encryption-kms-and-cost-contracts.md"],
            ["cloud-platform-extension", "references/provider-api-and-managed-service-authority.md"],
        ]
        selected_references = [
            [record["owner_skill"], record["path"]]
            for record in projection["reference_records"]
            if record["owner_skill"]
            in {"security-privacy-gate", *expected_layer3}
        ]
        self.assertEqual(expected_selected, selected_references)
        context_authority = EVAL.reference_context_admissibility_authority(
            EVAL.load_yaml_file(EVAL.PROFESSIONAL_REGISTRY),
            EVAL.load_yaml_file(EVAL.FOUNDATION_REGISTRY),
            EVAL.load_yaml_file(EVAL.DOMAIN_REGISTRY),
            context="C1S security web named Task witness",
        )
        staged = EVAL.reference_context_staged_plan(
            context_authority,
            references=[tuple(reference) for reference in selected_references],
            path="direct",
            profile="task-agent",
            selection_owner="main-control-agent",
            available_carrier_fields=[],
            receipt_replayed=True,
            brief_current=False,
            review_fresh=True,
        )
        expected_loaded = [
            ["cloud-platform-extension", "references/encryption-kms-and-cost-contracts.md"],
            ["cloud-platform-extension", "references/iam-workload-identity-and-network-contracts.md"],
            ["cloud-platform-extension", "references/provider-api-and-managed-service-authority.md"],
            ["cloud-platform-extension", "references/region-failure-domain-consistency-and-quota-contracts.md"],
            ["cloud-platform-extension", "references/resource-control-and-data-plane-boundaries.md"],
            ["security-privacy-gate", "references/checklist.md"],
            ["security-privacy-gate", "references/evidence-patterns.md"],
            ["security-privacy-gate", "references/security-output-and-gates.md"],
            ["threat-modeling", "references/benchmarks-and-patterns.md"],
            ["threat-modeling", "references/checklist.md"],
            ["threat-modeling", "references/evidence-patterns.md"],
            ["web-security", "references/benchmarks-and-patterns.md"],
            ["web-security", "references/checklist.md"],
            ["web-security", "references/evidence-patterns.md"],
        ]
        self.assertTrue(staged["reachable"])
        self.assertEqual(expected_selected, staged["selected_union"])
        self.assertEqual(expected_loaded, staged["loaded_union"])
        self.assertEqual(
            {tuple(item) for item in expected_selected},
            {tuple(item) for item in expected_loaded},
        )
        self.assertEqual(
            [14, 14, 14, 14],
            [
                len(staged["selected_union"]),
                len(staged["loaded_union"]),
                len(staged["stages"]),
                len(staged["required_output_receipts"]),
            ],
        )
        self.assertEqual(
            expected_loaded,
            [stage["loaded_references"][0] for stage in staged["stages"]],
        )
        self.assertTrue(
            all(
                len(stage["loaded_references"]) == 1
                and stage["carried_predecessors"] == []
                for stage in staged["stages"]
            )
        )
        self.assertEqual([], staged["carried_predecessors"])
        outputs = {
            ("cloud-platform-extension", "references/encryption-kms-and-cost-contracts.md"): ["boundary-decision", "failure-decision", "residual-risk"],
            ("cloud-platform-extension", "references/iam-workload-identity-and-network-contracts.md"): ["boundary-decision", "failure-decision", "validation-plan"],
            ("cloud-platform-extension", "references/provider-api-and-managed-service-authority.md"): ["decision-record", "proof-limit", "validation-plan"],
            ("cloud-platform-extension", "references/region-failure-domain-consistency-and-quota-contracts.md"): ["decision-record", "proof-limit", "validation-plan"],
            ("cloud-platform-extension", "references/resource-control-and-data-plane-boundaries.md"): ["boundary-decision", "decision-record", "proof-limit"],
            ("security-privacy-gate", "references/checklist.md"): ["checklist-result", "residual-risk"],
            ("security-privacy-gate", "references/evidence-patterns.md"): ["evidence-record", "proof-limit", "residual-risk"],
            ("security-privacy-gate", "references/security-output-and-gates.md"): ["gate-decision", "residual-risk"],
            ("threat-modeling", "references/benchmarks-and-patterns.md"): ["option-comparison", "selected-approach"],
            ("threat-modeling", "references/checklist.md"): ["checklist-result", "validation-plan"],
            ("threat-modeling", "references/evidence-patterns.md"): ["evidence-record", "proof-limit", "residual-risk"],
            ("web-security", "references/benchmarks-and-patterns.md"): ["option-comparison", "selected-approach"],
            ("web-security", "references/checklist.md"): ["checklist-result", "residual-risk"],
            ("web-security", "references/evidence-patterns.md"): ["evidence-record", "proof-limit", "residual-risk"],
        }
        receipts = [
            {"reference": reference, "required_outputs": outputs[tuple(reference)]}
            for reference in expected_loaded
        ]
        self.assertEqual(receipts, staged["required_output_receipts"])
        self.assertEqual(
            receipts,
            [stage["required_output_receipts"][0] for stage in staged["stages"]],
        )
        active = ["web-security", "references/benchmarks-and-patterns.md"]
        self.assertEqual(
            (
                [active],
                [],
                [{
                    "reference": active,
                    "required_outputs": ["option-comparison", "selected-approach"],
                }],
            ),
            (
                staged["stages"][11]["loaded_references"],
                staged["stages"][11]["carried_predecessors"],
                staged["stages"][11]["required_output_receipts"],
            ),
        )
        self.assertNotEqual(expected_selected, expected_selected[:-1])
        self.assertNotEqual(expected_loaded, expected_loaded[:-1])

        def source_component(
            kind: str,
            path: Path,
            headings: tuple[str, ...],
            selector: str | None,
            *,
            layer3_delivery: bool = False,
        ) -> dict[str, object]:
            _metadata, raw_frontmatter, body = EVAL.parse_frontmatter(path)
            h1_titles, sections = BUILD._markdown_heading_sections(body)
            output = ["---", raw_frontmatter, "---", "", f"# {h1_titles[0]}"]
            for heading in headings:
                values = sections.get(heading, [])
                if not values and heading == "Inputs":
                    continue
                self.assertEqual(1, len(values))
                output.extend(["", f"## {heading}", "", values[0]])
            output.extend(BUILD._compact_jit_reference_delivery_lines(selector))
            if layer3_delivery:
                output.extend([
                    "",
                    "## Layer 3 Delivery",
                    "",
                    "Expanded Layer 3 roots exist only in this temporary stress projection.",
                ])
            output.append("")
            return EVAL._component(
                kind, path.relative_to(ROOT).as_posix(), "\n".join(output)
            )

        document = json.loads(EVAL.FIXTURES.read_text(encoding="utf-8"))
        capsule = EVAL._capsule_envelopes(EVAL._fixture_cases(document))["task"]
        components = [
            EVAL._file_component(
                "worker_prompt",
                ROOT / "dist/copilot/project/.github/skills/recommended/security-privacy-gate/references/task-agent.md",
            ),
            source_component(
                "primary_skill",
                ROOT / "src/professional-skills/security-privacy-gate/SKILL.md",
                BUILD.PROFESSIONAL_BUILT_KERNEL_HEADINGS,
                "security-privacy-gate",
                layer3_delivery=True,
            ),
            source_component(
                "layer3",
                ROOT / "src/domain-extensions/cloud-platform-extension/SKILL.md",
                BUILD.PROFESSIONAL_BUILT_KERNEL_HEADINGS,
                None,
            ),
            source_component(
                "layer3",
                ROOT / "src/foundation/capabilities/threat-modeling/SKILL.md",
                BUILD.FOUNDATION_BUILT_KERNEL_HEADINGS,
                None,
            ),
            source_component(
                "layer3",
                ROOT / "src/foundation/capabilities/web-security/SKILL.md",
                BUILD.FOUNDATION_BUILT_KERNEL_HEADINGS,
                None,
            ),
            EVAL._file_component(
                "layer3_reference",
                ROOT / "src/foundation/capabilities/web-security/references/benchmarks-and-patterns.md",
            ),
            capsule,
        ]
        self._assert_semantic_budget_witness(
            components,
            budget_class="task",
            expected_components=[
                (
                    "worker_prompt",
                    "dist/copilot/project/.github/skills/recommended/security-privacy-gate/references/task-agent.md",
                ),
                (
                    "primary_skill",
                    "src/professional-skills/security-privacy-gate/SKILL.md",
                ),
                (
                    "layer3",
                    "src/domain-extensions/cloud-platform-extension/SKILL.md",
                ),
                (
                    "layer3",
                    "src/foundation/capabilities/threat-modeling/SKILL.md",
                ),
                (
                    "layer3",
                    "src/foundation/capabilities/web-security/SKILL.md",
                ),
                (
                    "layer3_reference",
                    "src/foundation/capabilities/web-security/"
                    "references/benchmarks-and-patterns.md",
                ),
                ("dispatch_assignment", capsule["path"]),
            ],
        )
        negative = copy.deepcopy(components)
        negative[5]["tokens"] += (
            EVAL.CONTEXT_BUDGET_LIMITS["task"]["soft_target"]
            + 1
            - EVAL._component_upper_bound(negative)
        )
        self.assertEqual(
            EVAL.CONTEXT_BUDGET_LIMITS["task"]["soft_target"] + 1,
            EVAL._component_upper_bound(negative),
        )
        self.assertNotEqual(components, components[:-1])

    def test_mode_references_derive_all_eca_mode_contracts_including_technical_investigation(self) -> None:
        self.assertEqual(
            {
                "diagnosis-only": "references/diagnosis-only.md",
                "implementation-preparation": "references/implementation-preparation.md",
                "source-backed-answer": "references/source-backed-answer.md",
                "technical-investigation": "references/technical-investigation.md",
            },
            EVAL.MODE_REFERENCES,
        )

    def _run_budget_on_single_case(self, case_id: str, steps: list[dict[str, object]]) -> tuple[dict[str, object], list[dict[str, object]], dict[str, dict[str, object]]]:
        document = json.loads(EVAL.FIXTURES.read_text(encoding="utf-8"))
        case = next(row for row in document["cases"] if row["id"] == case_id)
        case["steps"] = steps
        with tempfile.TemporaryDirectory() as temporary:
            fixture = Path(temporary) / "replay.json"
            fixture.write_text(json.dumps(document), encoding="utf-8")
            with mock.patch.object(EVAL, "FIXTURES", fixture), mock.patch.object(
                EVAL, "_evaluate_admissible_context_compositions", return_value={"errors": []}
            ), mock.patch.object(
                EVAL, "_budget_governance_report", return_value={"conformance_failures": []}
            ):
                report = EVAL.evaluate()
        measured = next(row for row in report["cases"] if row["id"] == case_id)["measurements"]
        catalog = {item["id"]: item for item in report["component_catalog"]}
        return report, measured, catalog

    def test_p2_3_four_config_replay_data_migration_and_release_rollback(self) -> None:
        document = json.loads(EVAL.FIXTURES.read_text(encoding="utf-8"))
        configs = (
            (
                "data-migration",
                ["data-migration-design", "release-rollback"],
                ["references/layer3/transaction-consistency/references/evidence-patterns.md"],
                {
                    "data-migration-design": [],
                    "transaction-consistency": [
                        "references/layer3/transaction-consistency/references/evidence-patterns.md"
                    ],
                    "release-rollback": [],
                },
                {
                    "data-migration-design": [
                        "references/layer3/data-migration-design/references/benchmarks-and-patterns.md"
                    ],
                    "transaction-consistency": [
                        "references/layer3/transaction-consistency/references/evidence-patterns.md"
                    ],
                    "release-rollback": [
                        "references/layer3/release-rollback/references/evidence-patterns.md"
                    ],
                },
            ),
            (
                "release-rollback",
                ["ci-cd", "version-compatibility"],
                [
                    "references/layer3/release-rollback/references/benchmarks-and-patterns.md",
                    "references/layer3/release-rollback/references/evidence-patterns.md",
                ],
                {
                    "release-rollback": [
                        "references/layer3/release-rollback/references/benchmarks-and-patterns.md",
                        "references/layer3/release-rollback/references/evidence-patterns.md",
                    ],
                    "ci-cd": [],
                    "version-compatibility": [],
                },
                {
                    "release-rollback": [
                        "references/layer3/release-rollback/references/benchmarks-and-patterns.md",
                        "references/layer3/release-rollback/references/evidence-patterns.md",
                    ],
                    "ci-cd": [
                        "references/layer3/ci-cd/references/evidence-patterns.md"
                    ],
                    "version-compatibility": [
                        "references/layer3/version-compatibility/references/evidence-patterns.md"
                    ],
                },
            ),
        )
        for case_id, uncovered_pair, partial_refs, legal_empty_map, all_settled_map in configs:
            base_case = next(row for row in document["cases"] if row["id"] == case_id)
            original = copy.deepcopy(base_case["steps"][0])
            original.pop("layer3_references_by_owner", None)

            # 1. Missing layer (layer3_skills unresolved) -> estimated with selector.json, NEVER complete.
            missing_layer = copy.deepcopy(original)
            missing_layer.pop("layer3_skills")
            missing_layer.pop("layer3_references")
            report_ml, measured_ml, catalog_ml = self._run_budget_on_single_case(case_id, [missing_layer])
            self.assertEqual("fail", report_ml["status"])
            self.assertEqual(len(EVAL.HOST_PROMPT_ROOTS), len(measured_ml))
            for m in measured_ml:
                comps = [catalog_ml[cid] for cid in m["component_ids"]]
                self.assertTrue(m["layer3_unresolved"])
                self.assertFalse(m["reference_selection_complete"])
                self.assertTrue(any(c["kind"] == "layer3_selector" for c in comps))
                self.assertEqual(sum(c["tokens"] for c in comps), m["sum_component_tokens"])
                self.assertGreater(m["total_tokens"], 0)
            handoff_ml = EVAL.validate_and_render_fixture_capsule(missing_layer)
            self.assertIn("Layer 3 unresolved: read", handoff_ml)

            # 2. Partial settled (baseline shape leaving uncovered_pair unresolved) ->
            #    uncovered owners MUST appear in unresolved_reference_owners, load owner indexes,
            #    preserve known bodies, NEVER sign as complete.
            partial = copy.deepcopy(original)
            partial["layer3_references"] = list(partial_refs)
            report_p, measured_p, catalog_p = self._run_budget_on_single_case(case_id, [partial])
            self.assertEqual("fail", report_p["status"])
            self.assertTrue(
                any(
                    case_id in err and all(owner in err for owner in uncovered_pair)
                    for err in report_p["errors"]
                ),
                report_p["errors"],
            )
            for m in measured_p:
                comps = [catalog_p[cid] for cid in m["component_ids"]]
                indexes = [Path(c["path"]).stem for c in comps if c["kind"] == "reference_index"]
                bodies = [c for c in comps if c["kind"] == "layer3_reference"]
                self.assertEqual(uncovered_pair, m["unresolved_reference_owners"])
                self.assertEqual(uncovered_pair, indexes)
                self.assertEqual(len(partial_refs), len(bodies))
                self.assertFalse(m["reference_selection_complete"])
                self.assertEqual(sum(c["tokens"] for c in comps), m["sum_component_tokens"])
                self.assertGreater(m["total_tokens"], 0)
            handoff_p = EVAL.validate_and_render_fixture_capsule(partial)
            for owner in uncovered_pair:
                self.assertIn(f"still unresolved: read {owner} reference index", handoff_p)
                self.assertIn(f"reference-records/{owner}.json", handoff_p)

            # 3. Legal empty (explicit [] for uncovered_pair via layer3_references_by_owner, plus all-empty []) ->
            #    0 unresolved owners, 0 index components, known bodies preserved, complete.
            legal_empty = copy.deepcopy(original)
            legal_empty["layer3_references"] = list(partial_refs)
            legal_empty["layer3_references_by_owner"] = copy.deepcopy(legal_empty_map)
            all_empty = copy.deepcopy(original)
            all_empty["layer3_references"] = []
            report_le, measured_le, catalog_le = self._run_budget_on_single_case(case_id, [legal_empty, all_empty])
            self.assertFalse(
                any(err.startswith(f"{case_id}:") for err in report_le["errors"]),
                report_le["errors"],
            )
            for m in measured_le:
                comps = [catalog_le[cid] for cid in m["component_ids"]]
                self.assertEqual([], m["unresolved_reference_owners"])
                self.assertEqual([], [c for c in comps if c["kind"] == "reference_index"])
                expected_body_count = len(partial_refs) if m["step"] == 0 else 0
                self.assertEqual(expected_body_count, len([c for c in comps if c["kind"] == "layer3_reference"]))
                self.assertTrue(m["reference_selection_complete"])
                self.assertEqual(sum(c["tokens"] for c in comps), m["sum_component_tokens"])
            handoff_le = EVAL.validate_and_render_fixture_capsule(legal_empty)
            self.assertNotIn("References unresolved", handoff_le)
            self.assertNotIn("still unresolved:", handoff_le)
            handoff_ae = EVAL.validate_and_render_fixture_capsule(all_empty)
            self.assertIn("References exact: []", handoff_ae)

            # 4. All settled (all 3 owners have required bodies) ->
            #    0 unresolved owners, 0 indexes, all 3 owners' bodies loaded, complete.
            all_settled = copy.deepcopy(original)
            all_paths = [p for paths in all_settled_map.values() for p in paths]
            all_settled["layer3_references"] = list(all_paths)
            all_settled["layer3_references_by_owner"] = copy.deepcopy(all_settled_map)
            report_as, measured_as, catalog_as = self._run_budget_on_single_case(case_id, [all_settled])
            self.assertFalse(
                any(err.startswith(f"{case_id}:") for err in report_as["errors"]),
                report_as["errors"],
            )
            for m in measured_as:
                comps = [catalog_as[cid] for cid in m["component_ids"]]
                self.assertEqual([], m["unresolved_reference_owners"])
                self.assertEqual([], [c for c in comps if c["kind"] == "reference_index"])
                self.assertEqual(len(all_paths), len([c for c in comps if c["kind"] == "layer3_reference"]))
                self.assertTrue(m["reference_selection_complete"])
                self.assertEqual(sum(c["tokens"] for c in comps), m["sum_component_tokens"])
                # Partial settled + index tokens vs legal empty (no index) total sanity check.
                le_match = next(row for row in measured_le if row["step"] == 0 and row["host"] == m["host"])
                p_match = next(row for row in measured_p if row["host"] == m["host"])
                self.assertGreater(p_match["total_tokens"], le_match["total_tokens"])
                self.assertGreater(m["total_tokens"], le_match["total_tokens"])
            handoff_as = EVAL.validate_and_render_fixture_capsule(all_settled)
            self.assertNotIn("References unresolved", handoff_as)
            for path in all_paths:
                self.assertIn(path, handoff_as)

    def test_p2_1_eca_modes_autofill_unresolved_routing_asset_read_snapshot_and_readonly(self) -> None:
        # 1. All 4 ECA modes: omitted mode with unique mode-contract auto-fills in capsule & evaluator.
        for mode_name in (
            "source-backed-answer",
            "diagnosis-only",
            "implementation-preparation",
            "technical-investigation",
        ):
            step = {
                "action": "dispatch",
                "agent_id": "analyst",
                "profile": "analysis-agent",
                "primary_skill": "engineering-change-analysis",
                "goal": f"Perform {mode_name} analysis.",
                "layer3_skills": [],
                "professional_references": [f"references/{mode_name}.md"],
                "layer3_references": [],
            }
            rendered = EVAL.validate_and_render_fixture_capsule(step)
            self.assertIn(f"Mode: {mode_name}", rendered)
            self.assertNotIn("References unresolved", rendered)
            report, measured, catalog = self._run_budget_on_single_case(
                "source-backed-payment-retry-proof", [step]
            )
            self.assertFalse(
                any(err.startswith("source-backed-payment-retry-proof:") for err in report["errors"]),
                report["errors"],
            )
            for m in measured:
                self.assertEqual(mode_name, m["mode"])
                self.assertFalse(m["mode_unresolved"])
                self.assertTrue(m["reference_selection_complete"])
                comps = [catalog[cid] for cid in m["component_ids"]]
                self.assertTrue(any(c["kind"] == "mode_reference" for c in comps))

        # 2. Omitted mode without mode-contract (None, [], or non-mode ref) -> treated as unresolved, NEVER complete.
        for prof_refs in (None, [], ["references/checklist.md"]):
            step = {
                "action": "dispatch",
                "agent_id": "analyst",
                "profile": "analysis-agent",
                "primary_skill": "engineering-change-analysis",
                "goal": "Analyze ownership question.",
                "layer3_skills": [],
                "professional_references": prof_refs,
                "layer3_references": [],
            }
            rendered = EVAL.validate_and_render_fixture_capsule(step)
            self.assertIn("Mode: unresolved", rendered)
            self.assertIn("References unresolved for: engineering-change-analysis", rendered)
            report, measured, _catalog = self._run_budget_on_single_case(
                "source-backed-payment-retry-proof", [step]
            )
            self.assertTrue(
                any(err.startswith("source-backed-payment-retry-proof:") for err in report["errors"]),
                report["errors"],
            )
            for m in measured:
                self.assertIsNone(m["mode"])
                self.assertTrue(m["mode_unresolved"])
                self.assertIn("engineering-change-analysis", m["unresolved_reference_owners"])
                self.assertFalse(m["reference_selection_complete"])

        # 3. Genuine routing-asset-read preserved; forged routing-asset-read rejected.
        genuine_rar = {
            "action": "dispatch",
            "agent_id": "asset-reader",
            "profile": "analysis-agent",
            "primary_skill": "engineering-change-analysis",
            "purpose": "routing-asset-read",
            "asset_paths": ["references/professional-skill-router.md"],
            "goal": "Return routing asset.",
            "layer3_skills": [],
            "professional_references": [],
            "layer3_references": [],
        }
        rendered_rar = EVAL.validate_and_render_fixture_capsule(genuine_rar)
        self.assertNotIn("Mode: unresolved", rendered_rar)
        self.assertIn("References exact: []", rendered_rar)
        for forged in (
            {**genuine_rar, "layer3_skills": ["failure-diagnosis"]},
            {**genuine_rar, "asset_paths": []},
            {**genuine_rar, "mode": "source-backed-answer"},
            {**genuine_rar, "professional_references": ["references/source-backed-answer.md"]},
            {**genuine_rar, "primary_skill": "domain-impact-modeler"},
        ):
            with self.subTest(forged=forged), self.assertRaises(EVAL.FixtureCapsuleError):
                EVAL.validate_and_render_fixture_capsule(forged)

        # 4. Snapshot MUST NEVER pull diff-only pages, INCLUDING when mode is omitted!
        for bad_snap in (
            {
                "profile": "review-agent",
                "primary_skill": "ai-code-review-refactor",
                "goal": "Audit current module.",
                "layer3_skills": [],
                "professional_references": ["references/snapshot-audit.md", "references/checklist.md"],
                "layer3_references": [],
            },
            {
                "profile": "review-agent",
                "primary_skill": "ai-code-review-refactor",
                "goal": "Audit current module.",
                "layer3_skills": [],
                "professional_references": ["references/snapshot-audit.md", "references/review-output-and-gates.md"],
                "layer3_references": [],
            },
            {
                "profile": "review-agent",
                "primary_skill": "ai-code-review-refactor",
                "goal": "Snapshot audit of fixed commit src/parser.py without requiring a diff.",
                "layer3_skills": [],
                "professional_references": ["references/checklist.md"],
                "layer3_references": [],
            },
            {
                "profile": "review-agent",
                "primary_skill": "ai-code-review-refactor",
                "goal": "Snapshot audit of fixed commit src/parser.py without requiring a diff.",
                "layer3_skills": [],
                "professional_references": ["references/review-output-and-gates.md"],
                "layer3_references": [],
            },
        ):
            with self.subTest(bad_snap=bad_snap["professional_references"]), self.assertRaises(EVAL.FixtureCapsuleError):
                EVAL.validate_and_render_fixture_capsule(bad_snap)

        # 5. Analysis and Review strictly read-only (reject write_scope even [], write_targets, validation, implementation mode).
        for bad_ro in (
            {
                "profile": "analysis-agent",
                "primary_skill": "engineering-change-analysis",
                "mode": "source-backed-answer",
                "goal": "Answer question.",
                "write_scope": [],
                "layer3_skills": [],
                "professional_references": ["references/source-backed-answer.md"],
                "layer3_references": [],
            },
            {
                "profile": "review-agent",
                "primary_skill": "ai-code-review-refactor",
                "mode": "diff-review",
                "goal": "Review diff.",
                "write_targets": ["src/a.py"],
                "layer3_skills": [],
                "professional_references": [],
                "layer3_references": [],
            },
            {
                "profile": "review-agent",
                "primary_skill": "delivery-release-gate",
                "mode": "implementation",
                "goal": "Review release readiness.",
                "layer3_skills": [],
                "professional_references": [],
                "layer3_references": [],
            },
            {
                "profile": "analysis-agent",
                "primary_skill": "domain-impact-modeler",
                "goal": "Model domain invariants.",
                "validation": "",
                "layer3_skills": [],
                "professional_references": [],
                "layer3_references": [],
            },
        ):
            with self.subTest(bad_ro=bad_ro["profile"]), self.assertRaises(EVAL.FixtureCapsuleError):
                EVAL.validate_and_render_fixture_capsule(bad_ro)

    def test_p1_3_unified_handoff_capsule_and_evaluator_contract(self) -> None:
        # 1. Exact parity across validation_utils projection, fixture_capsule_contract, and eval-rendered-context-budget.
        authority = VALIDATION.layer3_selector_authority(
            VALIDATION.load_yaml_file(ROOT / "src/registry/foundation-skills.yaml"),
            VALIDATION.load_yaml_file(ROOT / "src/registry/professional-skills.yaml"),
            VALIDATION.load_yaml_file(ROOT / "src/registry/domain-skills.yaml"),
            context="p1-3 3-engine parity",
        )
        base_step = {
            "action": "dispatch",
            "agent_id": "worker",
            "profile": "task-agent",
            "primary_skill": "data-middleware-change-builder",
            "layer3_skills": ["data-migration-design", "transaction-consistency", "release-rollback"],
            "mode": "implementation",
            "goal": "Preserve migration coexistence and rollback compatibility.",
            "write_scope": ["src/owner.py"],
            "validation": "Run focused test.",
        }
        parity_cases = (
            ("all-unresolved", None, None, None, ["data-middleware-change-builder", "data-migration-design", "transaction-consistency", "release-rollback"], False),
            ("primary-empty-l3-partial", [], ["references/layer3/transaction-consistency/references/evidence-patterns.md"], None, ["data-migration-design", "release-rollback"], False),
            ("primary-specified-l3-mixed-by-owner", ["references/checklist.md"], ["references/layer3/transaction-consistency/references/evidence-patterns.md"], {"data-migration-design": [], "transaction-consistency": ["references/layer3/transaction-consistency/references/evidence-patterns.md"], "release-rollback": None}, ["release-rollback"], False),
            ("all-empty", [], [], None, [], True),
            ("per-owner-settled-empty", [], ["references/layer3/transaction-consistency/references/evidence-patterns.md"], {"data-migration-design": [], "transaction-consistency": ["references/layer3/transaction-consistency/references/evidence-patterns.md"], "release-rollback": []}, [], True),
        )
        for label, prof_refs, l3_refs, l3_map, expected_unresolved, expected_complete in parity_cases:
            with self.subTest(parity=label):
                step = copy.deepcopy(base_step)
                if prof_refs is not None:
                    step["professional_references"] = prof_refs
                if l3_refs is not None:
                    step["layer3_references"] = l3_refs
                if l3_map is not None:
                    step["layer3_references_by_owner"] = l3_map
                resolved, rendered = EVAL.resolve_fixture_capsule_contract(step)
                proj = VALIDATION.layer3_selector_runtime_projection(
                    authority,
                    professional_skill=step["primary_skill"],
                    profile=step["profile"],
                    selection_owner="main-control-agent",
                    exact_layer3=step["layer3_skills"],
                    exact_professional_references=prof_refs,
                    exact_layer3_references=l3_map if l3_map is not None else l3_refs,
                )
                self.assertEqual(expected_unresolved, resolved["unresolved_reference_owners"])
                self.assertEqual(expected_unresolved, proj["unresolved_reference_owners"])
                self.assertEqual(expected_complete, resolved["reference_selection_complete"])
                self.assertEqual(bool(expected_unresolved), proj["reference_selector_loaded"])
                if expected_unresolved:
                    self.assertIn("References unresolved for: " + ", ".join(expected_unresolved), rendered)
                else:
                    self.assertNotIn("References unresolved", rendered)

        # 2. Reject invalid layer3_references_by_owner contradictions, wrong-owner paths, alias/non-canonical paths, and unselected owners.
        for bad_step in (
            {
                **base_step,
                "professional_references": [],
                "layer3_references": [],
                "layer3_references_by_owner": {"data-migration-design": None},
            },
            {
                **base_step,
                "professional_references": [],
                "layer3_references": ["references/layer3/transaction-consistency/references/evidence-patterns.md"],
                "layer3_references_by_owner": {"transaction-consistency": []},
            },
            {
                **base_step,
                "professional_references": [],
                "layer3_references_by_owner": {
                    "data-migration-design": ["references/layer3/release-rollback/references/checklist.md"],
                },
            },
            {
                **base_step,
                "professional_references": [],
                "layer3_references_by_owner": {"ci-cd": []},
            },
            {
                **{k: v for k, v in base_step.items() if k != "layer3_skills"},
                "professional_references": [],
                "layer3_references_by_owner": {"data-migration-design": []},
            },
            {
                **base_step,
                "professional_references": ["references/./checklist.md"],
                "layer3_references": [],
            },
            {
                **base_step,
                "professional_references": ["references/layer3/transaction-consistency/references/evidence-patterns.md"],
                "layer3_references": [],
            },
        ):
            with self.subTest(bad_step=bad_step.get("layer3_references_by_owner") or bad_step.get("professional_references")), self.assertRaises(EVAL.FixtureCapsuleError):
                EVAL.validate_and_render_fixture_capsule(bad_step)

    def test_section3_by_owner_aggregate_parity_and_trajectory_o200k_accounting(
        self,
    ) -> None:
        # 1. By-owner-only dispatch (#7 L720/L3260) keeps aggregate loaded count and IDs in exact parity
        #    with measured Layer 3 reference components across all hosts.
        document = json.loads(EVAL.FIXTURES.read_text(encoding="utf-8"))
        dm_case = next(row for row in document["cases"] if row["id"] == "data-migration")
        by_owner_step = copy.deepcopy(dm_case["steps"][0])
        expected_ref = "references/layer3/transaction-consistency/references/evidence-patterns.md"
        by_owner_step.pop("layer3_references", None)
        by_owner_step["layer3_references_by_owner"] = {
            "data-migration-design": [],
            "transaction-consistency": [expected_ref],
            "release-rollback": [],
        }
        self.assertEqual([], EVAL._layer3_reference_registry_errors("data-migration", 0, by_owner_step))
        bad_by_owner = copy.deepcopy(by_owner_step)
        bad_by_owner["layer3_references_by_owner"]["unselected-owner"] = []
        self.assertTrue(
            EVAL._layer3_reference_registry_errors("data-migration", 0, bad_by_owner)
        )

        report_bo, measured_bo, _catalog_bo = self._run_budget_on_single_case(
            "data-migration", [by_owner_step]
        )
        self.assertEqual("pass", report_bo["status"], report_bo["errors"])
        self.assertEqual([1] * len(EVAL.HOST_PROMPT_ROOTS), [m["loaded_layer3_reference_count"] for m in measured_bo])
        self.assertEqual(
            len(EVAL.HOST_PROMPT_ROOTS) * report_bo["aggregate"]["loaded_layer3_reference_count"],
            report_bo["aggregate"]["measured_layer3_reference_component_count"],
        )
        self.assertIn(expected_ref, report_bo["aggregate"]["loaded_layer3_reference_logical_ids"])

        # 2. Trajectory-level o200k_base received-context accounting:
        #    (a) Two same-worker supplemental-read trajectories (with non-refund revocation),
        #    (b) Unchanged reuse (+0 body, no re-dispatch),
        #    (c) Newly added independent task (isolated full entry+body+handoff).
        traj_section = report_bo["trajectory_received_context"]
        self.assertEqual(EVAL.TRAJECTORY_RECEIVED_CONTEXT_CONTRACT, traj_section["contract"])
        self.assertEqual("o200k_base", traj_section["tokenizer"])
        self.assertEqual("deterministic-rendered-estimate", traj_section["measurement_kind"])
        self.assertFalse(traj_section["is_live_host_usage"])
        self.assertFalse(traj_section["re_dispatched_for_counting"])
        self.assertFalse(traj_section["required_materials_truncated"])
        self.assertFalse(traj_section["revocation_refunds_historical_cost"])
        self.assertFalse(traj_section["preselected_zero_overhead_extrapolatable"])
        self.assertEqual(
            ["exact", "fresh_context", "no_change", "open"],
            traj_section["covered_regimes"],
        )
        self.assertEqual(list(EVAL.HOST_PROMPT_ROOTS), traj_section["hosts_covered"])
        self.assertTrue(
            any("not live host" in lim.casefold() for lim in traj_section["limitations"])
        )
        self.assertTrue(
            any("extrapolated" in lim.casefold() for lim in traj_section["limitations"])
        )

        # (a1) Same-worker supplemental reads + revocation does NOT refund historical cost.
        t1 = traj_section["scenarios"]["same_worker_supplemental_revoke"]
        self.assertTrue(t1["complete"])
        self.assertEqual(1, t1["dispatch_count"])
        self.assertEqual(3, t1["same_worker_notify_count"])
        self.assertEqual(2, t1["supplemental_body_read_count"])
        self.assertGreater(t1["total_tokens"], t1["dispatch_only_tokens"])
        self.assertEqual(
            t1["sum_component_tokens"],
            sum(t1["buckets"][k] for k in EVAL.TRAJECTORY_BUCKET_KEYS),
        )
        self.assertEqual(0, t1["buckets"]["selector"])
        self.assertEqual(0, t1["buckets"]["index"])
        self.assertGreater(t1["buckets"]["supplemental"], 0)
        self.assertEqual(0, t1["buckets"]["duplicates"])
        # Revoked degradation-circuit-breaking.md (loaded at dispatch) MUST remain unrefunded!
        self.assertEqual(1, len(t1["revoked_historical_unrefunded"]))
        self.assertTrue(
            t1["revoked_historical_unrefunded"][0]["path"].endswith(
                "references/layer3/degradation-circuit-breaking.md"
            )
        )
        self.assertGreater(t1["revoked_historical_unrefunded"][0]["tokens"], 0)
        # Unread revoked reference adds 0 body tokens and is recorded as unread.
        self.assertTrue(
            any(
                p.endswith("degradation-circuit-breaking/references/evidence-patterns.md")
                for p in t1["workers"][0]["revoked_unread_paths"]
            )
        )
        # Verify removing revocation step does NOT lower historical body tokens (no refund).
        raw_t1 = copy.deepcopy(
            next(
                row
                for row in document["cases"]
                if row["id"] == "same-worker-midtask-references-and-revoke-preserve"
            )
        )
        raw_t1_no_revoke = copy.deepcopy(raw_t1)
        raw_t1_no_revoke["steps"] = [
            s for s in raw_t1_no_revoke["steps"] if not s.get("revoke_layer3_skills")
        ]
        m_with_rev = EVAL.measure_trajectory_received_context(raw_t1)
        m_no_rev = EVAL.measure_trajectory_received_context(raw_t1_no_revoke)
        self.assertEqual(m_no_rev["buckets"]["body"], m_with_rev["buckets"]["body"])
        self.assertEqual(
            m_no_rev["supplemental_buckets"]["body"],
            m_with_rev["supplemental_buckets"]["body"],
        )
        self.assertGreater(
            m_with_rev["supplemental_buckets"]["handoff"],
            m_no_rev["supplemental_buckets"]["handoff"],
        )
        self.assertGreater(
            m_with_rev["buckets"]["supplemental"],
            m_no_rev["buckets"]["supplemental"],
        )
        # Without the revocation step, the unread added reference remains missing (not savings).
        self.assertTrue(m_with_rev["complete"])
        self.assertFalse(m_no_rev["complete"])
        self.assertTrue(
            any(
                item["path"].endswith(
                    "degradation-circuit-breaking/references/evidence-patterns.md"
                )
                for item in m_no_rev["missing_required_materials"]
            )
        )

        # (a2) Second same-worker supplemental-read trajectory (prerequisite + fresh independent reviewer).
        t2 = traj_section["scenarios"]["same_worker_supplemental_prereq_review"]
        self.assertEqual(2, t2["dispatch_count"])
        self.assertEqual(2, t2["same_worker_notify_count"])
        self.assertGreaterEqual(t2["supplemental_body_read_count"], 2)
        self.assertGreater(t2["total_tokens"], t2["dispatch_only_tokens"])
        self.assertEqual(
            t2["sum_component_tokens"],
            sum(t2["buckets"][k] for k in EVAL.TRAJECTORY_BUCKET_KEYS),
        )
        tw = next(w for w in t2["workers"] if w["agent_id"] == "test-worker")
        rv = next(w for w in t2["workers"] if w["agent_id"] == "reviewer")
        self.assertGreater(tw["supplemental_body_tokens"], 0)
        self.assertEqual(0, rv["supplemental_body_tokens"])

        # (b) Unchanged reuse: resume / notify without skill or ref changes incurs +0 body and no re-dispatch.
        reuse = traj_section["scenarios"]["unchanged_reuse_resume"]
        self.assertEqual(1, reuse["dispatch_count"])
        self.assertEqual(0, reuse["supplemental_body_read_count"])
        self.assertEqual(reuse["dispatch_only_tokens"], reuse["total_tokens"])
        self.assertEqual(0, reuse["buckets"]["body"])
        self.assertEqual("no_change", reuse["selection_regime"])

        # (b2) + (c) Unchanged reuse on original worker + newly added independent task on test-worker.
        append_new = traj_section["scenarios"]["unchanged_reuse_and_new_independent_task"]
        self.assertEqual(2, append_new["dispatch_count"])
        self.assertEqual("fresh_context", append_new["selection_regime"])
        orig_w = next(w for w in append_new["workers"] if w["agent_id"] == "worker")
        new_w = next(w for w in append_new["workers"] if w["agent_id"] == "test-worker")
        self.assertEqual(0, orig_w["supplemental_body_tokens"])
        self.assertGreater(orig_w["supplemental_handoff_tokens"], 0)
        self.assertGreater(new_w["buckets"]["entry"], 0)
        self.assertGreater(new_w["buckets"]["body"], 0)

        # Duplicate asset read is explicitly tracked ONLY in buckets["duplicates"] (no double-count).
        dup_case = copy.deepcopy(raw_t1)
        dup_case["steps"].insert(
            4,
            {
                "action": "read",
                "agent_id": "worker",
                "path": "references/reliability-output-and-gates.md",
                "current": True,
                "from_package": True,
            },
        )
        m_dup = EVAL.measure_trajectory_received_context(dup_case)
        self.assertGreater(m_dup["duplicate_asset_tokens"], 0)
        self.assertEqual(m_dup["duplicate_asset_tokens"], m_dup["buckets"]["duplicates"])
        self.assertEqual(0, m_dup["duplicate_rule_tokens"])
        self.assertEqual(
            m_dup["sum_component_tokens"],
            sum(m_dup["buckets"][k] for k in EVAL.TRAJECTORY_BUCKET_KEYS),
        )
        self.assertEqual(
            m_with_rev["buckets"]["supplemental"], m_dup["buckets"]["supplemental"]
        )
        self.assertEqual(m_with_rev["buckets"]["body"], m_dup["buckets"]["body"])

    def test_p4_verifier_trajectory_accounting_single_count_classification_and_full_replace(
        self,
    ) -> None:
        """Regression tests for verifier P1 #6 (Repros 3-2a, 3-2b, 3-2c, 3-2d, full-replace notify)."""
        # Repro 3-2a: ECA unresolved primary -> reading owner index once must NOT double-count index or bill duplicate.
        m_32a = EVAL.measure_trajectory_received_context(
            {
                "id": "repro-3-2a",
                "kind": "analysis",
                "steps": [
                    {
                        "action": "dispatch",
                        "agent_id": "a",
                        "profile": "analysis-agent",
                        "primary_skill": "engineering-change-analysis",
                        "mode": "source-backed-answer",
                        "goal": "Explain retry owner.",
                        "layer3_skills": [],
                        "professional_references": None,
                        "layer3_references": [],
                    },
                    {
                        "action": "read",
                        "agent_id": "a",
                        "path": "references/runtime/reference-records/engineering-change-analysis.json",
                        "from_package": True,
                        "current": True,
                    },
                    {
                        "action": "read",
                        "agent_id": "a",
                        "path": "references/source-backed-answer.md",
                        "from_package": True,
                        "current": True,
                    },
                ],
            }
        )
        self.assertEqual(0, m_32a["duplicate_asset_tokens"])
        self.assertEqual(0, m_32a["duplicate_rule_tokens"])
        self.assertEqual(0, m_32a["buckets"]["duplicates"])
        self.assertGreater(m_32a["buckets"]["index"], 0)
        self.assertGreater(m_32a["buckets"]["body"], 0)
        # Index read once equals the single physical owner index token count.
        idx_tok = EVAL.count_o200k_base_tokens(
            (
                ROOT
                / "dist/universal/skills/recommended/engineering-change-analysis"
                / "references/runtime/reference-records/engineering-change-analysis.json"
            ).read_text(encoding="utf-8")
        )
        self.assertEqual(idx_tok, m_32a["buckets"]["index"])

        # Repro 3-2b: L3 unresolved -> reading selector.json once must NOT double-count, and reading
        # references/layer3/observability.md MUST count in buckets["body"].
        m_32b = EVAL.measure_trajectory_received_context(
            {
                "id": "repro-3-2b",
                "kind": "implementation",
                "steps": [
                    {
                        "action": "dispatch",
                        "agent_id": "w",
                        "profile": "task-agent",
                        "primary_skill": "reliability-observability-gate",
                        "mode": "implementation",
                        "goal": "Add alerts.",
                        "write_scope": ["src/a.py"],
                        "validation": "pytest",
                        "layer3_skills": None,
                        "professional_references": [],
                    },
                    {
                        "action": "read",
                        "agent_id": "w",
                        "path": "references/runtime/selector.json",
                        "from_package": True,
                        "current": True,
                    },
                    {
                        "action": "read",
                        "agent_id": "w",
                        "path": "references/layer3/observability.md",
                        "from_package": True,
                        "current": True,
                    },
                ],
            }
        )
        sel_tok = EVAL.count_o200k_base_tokens(
            (
                ROOT
                / "dist/universal/skills/recommended/reliability-observability-gate"
                / "references/runtime/selector.json"
            ).read_text(encoding="utf-8")
        )
        obs_body_tok = EVAL.count_o200k_base_tokens(
            (
                ROOT
                / "dist/universal/skills/recommended/reliability-observability-gate"
                / "references/layer3/observability.md"
            ).read_text(encoding="utf-8")
        )
        self.assertEqual(sel_tok, m_32b["buckets"]["selector"])
        self.assertEqual(obs_body_tok, m_32b["buckets"]["body"])
        self.assertEqual(0, m_32b["buckets"]["duplicates"])

        # Repro 3-2c: genuine second read of evidence-patterns.md counts exact 1x asset tokens in
        # duplicate_asset_tokens and MUST NOT double-count its blocks in duplicate_rule_tokens.
        ev_tok = EVAL.count_o200k_base_tokens(
            (
                ROOT
                / "dist/universal/skills/recommended/reliability-observability-gate"
                / "references/layer3/observability/references/evidence-patterns.md"
            ).read_text(encoding="utf-8")
        )
        m_32c = EVAL.measure_trajectory_received_context(
            {
                "id": "repro-3-2c",
                "kind": "implementation",
                "steps": [
                    {
                        "action": "dispatch",
                        "agent_id": "w",
                        "profile": "task-agent",
                        "primary_skill": "reliability-observability-gate",
                        "mode": "implementation",
                        "goal": "Add alerts.",
                        "write_scope": ["src/a.py"],
                        "validation": "pytest",
                        "layer3_skills": ["observability"],
                        "professional_references": [],
                        "layer3_references": [],
                    },
                    {
                        "action": "read",
                        "agent_id": "w",
                        "path": "references/layer3/observability/references/evidence-patterns.md",
                        "from_package": True,
                        "current": True,
                    },
                    {
                        "action": "read",
                        "agent_id": "w",
                        "path": "references/layer3/observability/references/evidence-patterns.md",
                        "from_package": True,
                        "current": True,
                    },
                ],
            }
        )
        self.assertEqual(ev_tok, m_32c["duplicate_asset_tokens"])
        self.assertEqual(0, m_32c["duplicate_rule_tokens"])
        self.assertEqual(ev_tok, m_32c["buckets"]["duplicates"])
        self.assertEqual(ev_tok, m_32c["buckets"]["supplemental"])
        self.assertEqual(1, m_32c["supplemental_body_read_count"])
        self.assertEqual(
            m_32c["sum_component_tokens"],
            sum(m_32c["buckets"][k] for k in EVAL.TRAJECTORY_BUCKET_KEYS),
        )

        # Repro 3-2d: project reads (source_kind="project" or matching write_scope glob) excluded (0 Skill tok),
        # while absolute Host path reads under recipient root are counted cleanly.
        m_32d = EVAL.measure_trajectory_received_context(
            {
                "id": "repro-3-2d",
                "kind": "implementation",
                "steps": [
                    {
                        "action": "dispatch",
                        "agent_id": "w",
                        "profile": "task-agent",
                        "primary_skill": "reliability-observability-gate",
                        "mode": "implementation",
                        "goal": "Add alerts.",
                        "write_scope": ["references/**"],
                        "validation": "pytest",
                        "layer3_skills": ["observability"],
                        "professional_references": [],
                        "layer3_references": [],
                    },
                    {"action": "read", "agent_id": "w", "path": "references/checklist.md", "source_kind": "project", "current": True},
                    {"action": "read", "agent_id": "w", "path": "references/checklist.md", "current": True},
                    {
                        "action": "read",
                        "agent_id": "w",
                        "path": "/rd-skills-fixture/skills/reliability-observability-gate/references/layer3/observability/references/evidence-patterns.md",
                        "current": True,
                    },
                ],
            }
        )
        self.assertEqual(1, m_32d["supplemental_body_read_count"])
        self.assertEqual(ev_tok, m_32d["workers"][0]["supplemental_body_tokens"])
        self.assertEqual(0, m_32d["buckets"]["duplicates"])

        # Full-replace notify keys (mode, layer3_skills, professional_references, layer3_references_by_owner)
        # render in notify handoff, record replaced mode page in revoked_historical_unrefunded without refund,
        # flag unread newly added bodies as missing, and become complete once delivered via read/supplied_bodies.
        m_full_partial = EVAL.measure_trajectory_received_context(
            {
                "id": "repro-full-replace-notify-partial",
                "kind": "analysis",
                "steps": [
                    {
                        "action": "dispatch",
                        "agent_id": "a",
                        "profile": "analysis-agent",
                        "primary_skill": "engineering-change-analysis",
                        "mode": "source-backed-answer",
                        "goal": "Explain.",
                        "layer3_skills": [],
                        "professional_references": ["references/source-backed-answer.md"],
                        "layer3_references": [],
                    },
                    {
                        "action": "notify",
                        "agent_id": "a",
                        "mode": "diagnosis-only",
                        "layer3_skills": ["failure-diagnosis"],
                        "professional_references": ["references/diagnosis-only.md"],
                        "layer3_references_by_owner": {
                            "failure-diagnosis": [
                                "references/layer3/failure-diagnosis/references/evidence-freshness.md"
                            ]
                        },
                    },
                    {
                        "action": "read",
                        "agent_id": "a",
                        "path": "references/diagnosis-only.md",
                        "from_package": True,
                        "current": True,
                    },
                ],
            }
        )
        self.assertGreater(m_full_partial["workers"][0]["supplemental_handoff_tokens"], 0)
        self.assertGreater(m_full_partial["workers"][0]["supplemental_body_tokens"], 0)
        self.assertEqual(0, m_full_partial["buckets"]["duplicates"])
        self.assertFalse(m_full_partial["complete"])
        self.assertEqual(
            {
                "references/layer3/failure-diagnosis.md",
                "references/layer3/failure-diagnosis/references/evidence-freshness.md",
            },
            {item["path"] for item in m_full_partial["missing_required_materials"]},
        )
        self.assertTrue(
            any(
                item["path"].endswith("references/source-backed-answer.md")
                for item in m_full_partial["revoked_historical_unrefunded"]
            )
        )

        m_full_complete = EVAL.measure_trajectory_received_context(
            {
                "id": "repro-full-replace-notify-complete",
                "kind": "analysis",
                "steps": [
                    {
                        "action": "dispatch",
                        "agent_id": "a",
                        "profile": "analysis-agent",
                        "primary_skill": "engineering-change-analysis",
                        "mode": "source-backed-answer",
                        "goal": "Explain.",
                        "layer3_skills": [],
                        "professional_references": ["references/source-backed-answer.md"],
                        "layer3_references": [],
                    },
                    {
                        "action": "notify",
                        "agent_id": "a",
                        "mode": "diagnosis-only",
                        "layer3_skills": ["failure-diagnosis"],
                        "professional_references": ["references/diagnosis-only.md"],
                        "layer3_references_by_owner": {
                            "failure-diagnosis": [
                                "references/layer3/failure-diagnosis/references/evidence-freshness.md"
                            ]
                        },
                        "supplied_bodies": {
                            "references/layer3/failure-diagnosis.md": {"from_package": True},
                            "references/layer3/failure-diagnosis/references/evidence-freshness.md": {"from_package": True},
                        },
                    },
                    {
                        "action": "read",
                        "agent_id": "a",
                        "path": "references/diagnosis-only.md",
                        "from_package": True,
                        "current": True,
                    },
                ],
            }
        )
        self.assertTrue(m_full_complete["complete"])
        self.assertEqual(0, m_full_complete["buckets"]["duplicates"])
        self.assertEqual(3, m_full_complete["supplemental_body_read_count"])
        self.assertGreater(m_full_complete["total_tokens"], m_full_partial["total_tokens"])
        # Partial run with missing materials MUST NOT count as savings vs complete run.
        cmp_partial = EVAL.compare_trajectory_received_context(
            m_full_complete, m_full_partial, task_id="mode-switch-diagnosis"
        )
        self.assertFalse(cmp_partial["comparable"])
        self.assertFalse(cmp_partial["savings_claim_allowed"])
        self.assertIsNone(cmp_partial["validated_savings_tokens"])
        self.assertIn("after-missing-required-materials", cmp_partial["rejection_reasons"])

    def test_wave2c_section4_budget_accounting_contracts(self) -> None:
        """Positive and negative regression suite for all Section 4 (Wave 2C) budget contracts."""
        # 1. P0-1: Same-agent_id re-dispatch preserves BOTH historical workers without overwrite or negative delta.
        re_dispatch = EVAL.measure_trajectory_received_context(
            {
                "id": "wave2c-same-agent-redispatch",
                "kind": "implementation",
                "steps": [
                    {
                        "action": "dispatch",
                        "agent_id": "worker",
                        "profile": "task-agent",
                        "primary_skill": "reliability-observability-gate",
                        "layer3_skills": ["observability"],
                        "professional_references": [],
                        "layer3_references": [
                            "references/layer3/observability/references/evidence-patterns.md"
                        ],
                        "layer3_references_by_owner": {
                            "observability": [
                                "references/layer3/observability/references/evidence-patterns.md"
                            ]
                        },
                        "goal": "First task on worker.",
                        "write_scope": ["src/a.py"],
                        "validation": "pytest",
                    },
                    {
                        "action": "dispatch",
                        "agent_id": "worker",
                        "profile": "task-agent",
                        "primary_skill": "backend-change-builder",
                        "layer3_skills": [],
                        "professional_references": [],
                        "layer3_references": [],
                        "goal": "Fresh re-dispatch reusing agent_id.",
                        "write_scope": ["src/b.py"],
                        "validation": "pytest",
                    },
                ],
            }
        )
        self.assertTrue(re_dispatch["complete"])
        self.assertEqual(2, re_dispatch["dispatch_count"])
        self.assertEqual("fresh_context", re_dispatch["selection_regime"])
        self.assertEqual(re_dispatch["dispatch_only_tokens"], re_dispatch["total_tokens"])
        self.assertEqual(0, re_dispatch["supplemental_delta_tokens"])
        self.assertEqual(
            ["reliability-observability-gate", "backend-change-builder"],
            [w["primary_skill"] for w in re_dispatch["workers"]],
        )
        self.assertEqual(
            ["worker", "worker@step-1"],
            [w["worker_key"] for w in re_dispatch["workers"]],
        )
        self.assertEqual(
            re_dispatch["sum_component_tokens"],
            sum(re_dispatch["buckets"][k] for k in EVAL.TRAJECTORY_BUCKET_KEYS),
        )

        # 2. P0-2: Fictional paths, mode mismatches, conflicting flat/grouped notify, and truncated supplied_bodies fail loudly.
        base_obs_dispatch = {
            "action": "dispatch",
            "agent_id": "w",
            "profile": "task-agent",
            "primary_skill": "reliability-observability-gate",
            "layer3_skills": ["observability"],
            "professional_references": [],
            "layer3_references_by_owner": {"observability": []},
            "goal": "Add alerts.",
            "write_scope": ["src/a.py"],
            "validation": "pytest",
        }
        for bad_notify in (
            {"action": "notify", "agent_id": "w", "professional_references": ["references/fictional-ref.md"]},
            {"action": "notify", "agent_id": "w", "layer3_references": ["references/layer3/observability/references/nonexistent.md"]},
            {
                "action": "notify",
                "agent_id": "w",
                "layer3_references": [],
                "layer3_references_by_owner": {
                    "observability": ["references/layer3/observability/references/evidence-patterns.md"]
                },
            },
            {
                "action": "notify",
                "agent_id": "w",
                "add_professional_references": ["references/reliability-output-and-gates.md"],
                "supplied_bodies": {
                    "references/reliability-output-and-gates.md": "Summary: truncated body"
                },
            },
        ):
            with self.subTest(bad_notify=bad_notify), self.assertRaises(EVAL.FixtureCapsuleError):
                EVAL.measure_trajectory_received_context(
                    {"id": "bad-notify", "kind": "implementation", "steps": [base_obs_dispatch, bad_notify]}
                )
        # Mode mismatch on ECA notify (diagnosis-only keeping source-backed-answer.md) MUST fail loudly.
        with self.assertRaises(EVAL.FixtureCapsuleError):
            EVAL.measure_trajectory_received_context(
                {
                    "id": "bad-eca-mode-switch",
                    "kind": "analysis",
                    "steps": [
                        {
                            "action": "dispatch",
                            "agent_id": "a",
                            "profile": "analysis-agent",
                            "primary_skill": "engineering-change-analysis",
                            "mode": "source-backed-answer",
                            "goal": "Explain.",
                            "layer3_skills": [],
                            "professional_references": ["references/source-backed-answer.md"],
                            "layer3_references": [],
                        },
                        {"action": "notify", "agent_id": "a", "mode": "diagnosis-only"},
                    ],
                }
            )
        # Truncated supplied_bodies on dispatch MUST fail loudly.
        with self.assertRaises(EVAL.FixtureCapsuleError):
            EVAL.measure_trajectory_received_context(
                {
                    "id": "bad-dispatch-supplied",
                    "kind": "implementation",
                    "steps": [
                        {
                            **base_obs_dispatch,
                            "professional_references": ["references/reliability-output-and-gates.md"],
                            "supplied_bodies": {
                                "references/reliability-output-and-gates.md": "TL;DR only"
                            },
                        }
                    ],
                }
            )
        # Truncated read content & invalid read paths mark required_materials_truncated/invalid_reads and complete=False.
        trunc_read = EVAL.measure_trajectory_received_context(
            {
                "id": "wave2c-truncated-read",
                "kind": "implementation",
                "steps": [
                    base_obs_dispatch,
                    {
                        "action": "notify",
                        "agent_id": "w",
                        "add_professional_references": ["references/reliability-output-and-gates.md"],
                    },
                    {
                        "action": "read",
                        "agent_id": "w",
                        "path": "references/reliability-output-and-gates.md",
                        "from_package": True,
                        "current": True,
                        "content": "Summary: partial snippet",
                    },
                    {
                        "action": "read",
                        "agent_id": "w",
                        "path": "references/nonexistent.md",
                        "from_package": True,
                        "current": True,
                    },
                ],
            }
        )
        self.assertTrue(trunc_read["required_materials_truncated"])
        self.assertFalse(trunc_read["complete"])
        self.assertFalse(trunc_read["comparable"])
        self.assertEqual(1, len(trunc_read["truncated_materials"]))
        self.assertEqual(1, len(trunc_read["invalid_reads"]))
        self.assertEqual(
            [{"worker": "w", "path": "references/reliability-output-and-gates.md"}],
            trunc_read["missing_required_materials"],
        )

        # 3. P0-3: supplied_bodies on dispatch & notify bill body tokens, detect redundant reads as duplicates,
        #    record revoked supplied items in revoked_historical_unrefunded, and stop phantom billing of unread add_layer3_skills.
        ev_tok = EVAL.count_o200k_base_tokens(
            (
                ROOT
                / "dist/universal/skills/recommended/reliability-observability-gate"
                / "references/layer3/observability/references/evidence-patterns.md"
            ).read_text(encoding="utf-8")
        )
        rog_tok = EVAL.count_o200k_base_tokens(
            (
                ROOT
                / "dist/universal/skills/recommended/reliability-observability-gate"
                / "references/reliability-output-and-gates.md"
            ).read_text(encoding="utf-8")
        )
        notify_supplied = EVAL.measure_trajectory_received_context(
            {
                "id": "wave2c-notify-supplied",
                "kind": "implementation",
                "steps": [
                    base_obs_dispatch,
                    {
                        "action": "notify",
                        "agent_id": "w",
                        "add_professional_references": ["references/reliability-output-and-gates.md"],
                        "add_layer3_references": ["references/layer3/observability/references/evidence-patterns.md"],
                        "supplied_bodies": {
                            "references/reliability-output-and-gates.md": {"from_package": True},
                            "references/layer3/observability/references/evidence-patterns.md": {"from_package": True},
                        },
                    },
                    # Redundant read of an already-supplied body MUST bill to duplicates (NOT body/supplemental).
                    {
                        "action": "read",
                        "agent_id": "w",
                        "path": "references/reliability-output-and-gates.md",
                        "from_package": True,
                        "current": True,
                    },
                    # Revoking the supplied L3 ref MUST land in revoked_historical_unrefunded (NOT revoked_unread_paths).
                    {
                        "action": "notify",
                        "agent_id": "w",
                        "revoke_layer3_references": ["references/layer3/observability/references/evidence-patterns.md"],
                    },
                ],
            }
        )
        self.assertTrue(notify_supplied["complete"])
        self.assertEqual(2, notify_supplied["supplemental_body_read_count"])
        self.assertEqual(rog_tok + ev_tok, notify_supplied["supplemental_buckets"]["body"])
        self.assertEqual(rog_tok, notify_supplied["buckets"]["duplicates"])
        self.assertEqual(rog_tok, notify_supplied["duplicate_asset_tokens"])
        self.assertEqual(1, len(notify_supplied["revoked_historical_unrefunded"]))
        self.assertEqual(ev_tok, notify_supplied["revoked_historical_unrefunded"][0]["tokens"])
        self.assertEqual([], notify_supplied["workers"][0]["revoked_unread_paths"])
        self.assertEqual(
            notify_supplied["sum_component_tokens"],
            sum(notify_supplied["buckets"][k] for k in EVAL.TRAJECTORY_BUCKET_KEYS),
        )

        # Dispatch supplied_bodies + redundant read MUST bill duplicate (NOT swallowed).
        dispatch_sup_dup = EVAL.measure_trajectory_received_context(
            {
                "id": "wave2c-dispatch-supplied-dup",
                "kind": "implementation",
                "steps": [
                    {
                        **base_obs_dispatch,
                        "professional_references": ["references/reliability-output-and-gates.md"],
                        "supplied_bodies": {
                            "references/reliability-output-and-gates.md": {"from_package": True}
                        },
                    },
                    {
                        "action": "read",
                        "agent_id": "w",
                        "path": "references/reliability-output-and-gates.md",
                        "from_package": True,
                        "current": True,
                    },
                ],
            }
        )
        self.assertEqual(rog_tok, dispatch_sup_dup["buckets"]["duplicates"])
        self.assertEqual(0, dispatch_sup_dup["buckets"]["supplemental"])

        # Asymmetry fixed: add_layer3_skills without supplied_bodies and without read bills 0 phantom body and marks incomplete.
        unread_add_l3 = EVAL.measure_trajectory_received_context(
            {
                "id": "wave2c-unread-add-l3",
                "kind": "implementation",
                "steps": [
                    base_obs_dispatch,
                    {
                        "action": "notify",
                        "agent_id": "w",
                        "add_layer3_skills": ["degradation-circuit-breaking"],
                        "layer3_references_by_owner": {"degradation-circuit-breaking": []},
                    },
                ],
            }
        )
        self.assertFalse(unread_add_l3["complete"])
        self.assertEqual(0, unread_add_l3["supplemental_buckets"]["body"])
        self.assertEqual(0, unread_add_l3["supplemental_body_read_count"])
        self.assertEqual(
            [{"worker": "w", "path": "references/layer3/degradation-circuit-breaking.md"}],
            unread_add_l3["missing_required_materials"],
        )

        # 4. P1-3: Revoke -> illegal read flagged (not swallowed), child refs recorded on L3 revoke,
        #    and re-authorization of still-visible original reuses without duplicating.
        rev_illegal = EVAL.measure_trajectory_received_context(
            {
                "id": "wave2c-revoke-illegal-read",
                "kind": "implementation",
                "steps": [
                    {
                        **base_obs_dispatch,
                        "layer3_skills": ["observability", "degradation-circuit-breaking"],
                        "layer3_references_by_owner": {
                            "observability": [],
                            "degradation-circuit-breaking": [
                                "references/layer3/degradation-circuit-breaking/references/evidence-patterns.md"
                            ],
                        },
                    },
                    {"action": "notify", "agent_id": "w", "revoke_layer3_skills": ["degradation-circuit-breaking"]},
                    {
                        "action": "read",
                        "agent_id": "w",
                        "path": "references/layer3/degradation-circuit-breaking.md",
                        "from_package": True,
                        "current": True,
                    },
                ],
            }
        )
        self.assertFalse(rev_illegal["complete"])
        self.assertEqual(1, len(rev_illegal["illegal_revoked_reads"]))
        self.assertGreater(rev_illegal["buckets"]["duplicates"], 0)
        # Both the revoked L3 body AND its loaded child reference are recorded unrefunded.
        self.assertEqual(2, len(rev_illegal["revoked_historical_unrefunded"]))

        rev_reauth = EVAL.measure_trajectory_received_context(
            {
                "id": "wave2c-revoke-reauthorize-reuse",
                "kind": "implementation",
                "steps": [
                    {
                        **base_obs_dispatch,
                        "layer3_skills": ["observability", "degradation-circuit-breaking"],
                        "layer3_references_by_owner": {
                            "observability": [],
                            "degradation-circuit-breaking": [],
                        },
                    },
                    {
                        "action": "read",
                        "agent_id": "w",
                        "path": "references/layer3/degradation-circuit-breaking.md",
                        "from_package": True,
                        "current": True,
                    },
                    {"action": "notify", "agent_id": "w", "revoke_layer3_skills": ["degradation-circuit-breaking"]},
                    {
                        "action": "notify",
                        "agent_id": "w",
                        "add_layer3_skills": ["degradation-circuit-breaking"],
                        "layer3_references_by_owner": {"degradation-circuit-breaking": []},
                    },
                ],
            }
        )
        self.assertTrue(rev_reauth["complete"])
        self.assertEqual(0, rev_reauth["buckets"]["duplicates"])
        self.assertEqual(0, rev_reauth["supplemental_buckets"]["body"])
        self.assertEqual(0, rev_reauth["supplemental_body_read_count"])

        # 5. Notify reopening ONLY release-rollback on data-migration accounts for owner index and completeness.
        document = json.loads(EVAL.FIXTURES.read_text(encoding="utf-8"))
        dm_dispatch = copy.deepcopy(
            next(row for row in document["cases"] if row["id"] == "data-migration")["steps"][0]
        )
        dm_reopen_unread = EVAL.measure_trajectory_received_context(
            {
                "id": "wave2c-dm-reopen-unread",
                "kind": "implementation",
                "steps": [
                    dm_dispatch,
                    {
                        "action": "notify",
                        "agent_id": "worker",
                        "request": "Reopen release-rollback references.",
                        "layer3_references_by_owner": {"release-rollback": None},
                    },
                ],
            }
        )
        self.assertFalse(dm_reopen_unread["complete"])
        # Default unread index estimate must NOT be billed as an actual read!
        self.assertEqual(0, dm_reopen_unread["supplemental_buckets"]["index"])
        self.assertGreater(
            dm_reopen_unread["rendered_estimate"]["estimated_unread_index_tokens"], 0
        )
        self.assertEqual(
            [{"worker": "worker", "kind": "reference_owner", "owner": "release-rollback"}],
            dm_reopen_unread["unresolved_selections"],
        )
        dm_reopen_read = EVAL.measure_trajectory_received_context(
            {
                "id": "wave2c-dm-reopen-read",
                "kind": "implementation",
                "steps": [
                    dm_dispatch,
                    {
                        "action": "notify",
                        "agent_id": "worker",
                        "request": "Reopen release-rollback references.",
                        "layer3_references_by_owner": {"release-rollback": None},
                    },
                    {
                        "action": "read",
                        "agent_id": "worker",
                        "path": "references/runtime/reference-records/release-rollback.json",
                        "from_package": True,
                        "current": True,
                    },
                    {
                        "action": "read",
                        "agent_id": "worker",
                        "path": "references/layer3/release-rollback/references/evidence-patterns.md",
                        "from_package": True,
                        "current": True,
                    },
                ],
            }
        )
        self.assertTrue(dm_reopen_read["complete"])
        self.assertEqual(0, dm_reopen_read["buckets"]["duplicates"])
        self.assertEqual(
            dm_reopen_unread["rendered_estimate"]["estimated_unread_index_tokens"],
            dm_reopen_read["supplemental_buckets"]["index"],
        )
        self.assertGreater(dm_reopen_read["supplemental_buckets"]["body"], 0)
        self.assertEqual(
            dm_reopen_read["sum_component_tokens"],
            sum(dm_reopen_read["buckets"][k] for k in EVAL.TRAJECTORY_BUCKET_KEYS),
        )

        # 6. P2-1: Permission-narrowing / cancel notify text renders cleanly (>0 handoff tokens).
        narrow_notify = EVAL.measure_trajectory_received_context(
            {
                "id": "wave2c-narrow-notify",
                "kind": "implementation",
                "steps": [
                    base_obs_dispatch,
                    {"action": "notify", "agent_id": "w", "write_scope": [], "cancel": True},
                ],
            }
        )
        self.assertTrue(narrow_notify["complete"])
        self.assertGreater(narrow_notify["supplemental_buckets"]["handoff"], 0)
        rendered_narrow = EVAL._render_notify_handoff_text(
            {"write_scope": [], "cancel": True, "validation": "pytest"}
        )
        self.assertIn("Write scope: [] (writes forbidden)", rendered_narrow)
        self.assertIn("Cancel: true", rendered_narrow)
        self.assertIn("Validation: pytest", rendered_narrow)

        # 7. P1-1 & P1-2: Open vs exact vs no_change vs fresh_context across ALL 4 hosts + non-extrapolation gate.
        dm_open_case = {
            "id": "wave2c-dm-open",
            "kind": "implementation",
            "steps": [
                {
                    "action": "dispatch",
                    "agent_id": "worker",
                    "profile": "task-agent",
                    "primary_skill": "data-middleware-change-builder",
                    "mode": "implementation",
                    "goal": "Preserve migration coexistence and rollback compatibility with current consumers.",
                    "write_scope": ["src/owner.py"],
                    "validation": "Run the focused behavior check after the final edit.",
                    "professional_references": [],
                },
                {"action": "read", "agent_id": "worker", "path": "references/runtime/selector.json", "from_package": True, "current": True},
                {"action": "read", "agent_id": "worker", "path": "references/layer3/data-migration-design.md", "from_package": True, "current": True},
                {"action": "read", "agent_id": "worker", "path": "references/layer3/transaction-consistency.md", "from_package": True, "current": True},
                {"action": "read", "agent_id": "worker", "path": "references/layer3/release-rollback.md", "from_package": True, "current": True},
                {"action": "read", "agent_id": "worker", "path": "references/runtime/reference-records/data-migration-design.json", "from_package": True, "current": True},
                {"action": "read", "agent_id": "worker", "path": "references/runtime/reference-records/transaction-consistency.json", "from_package": True, "current": True},
                {"action": "read", "agent_id": "worker", "path": "references/runtime/reference-records/release-rollback.json", "from_package": True, "current": True},
                {"action": "read", "agent_id": "worker", "path": "references/layer3/transaction-consistency/references/evidence-patterns.md", "from_package": True, "current": True},
            ],
        }
        dm_exact_case = next(row for row in document["cases"] if row["id"] == "data-migration")
        for host in EVAL.HOST_PROMPT_ROOTS:
            with self.subTest(host=host):
                m_open = EVAL.measure_trajectory_received_context(dm_open_case, host=host)
                m_exact = EVAL.measure_trajectory_received_context(dm_exact_case, host=host)
                self.assertTrue(m_open["complete"])
                self.assertEqual("open", m_open["selection_regime"])
                self.assertFalse(m_open["preselected_zero_overhead"])
                self.assertFalse(m_open["preselected_zero_overhead_extrapolatable"])
                self.assertGreater(m_open["buckets"]["selector"], 0)
                self.assertGreater(m_open["buckets"]["index"], 0)
                self.assertEqual(0, m_open["buckets"]["supplemental"])
                self.assertEqual(0, m_open["supplemental_body_read_count"])
                self.assertEqual(0, m_open["buckets"]["duplicates"])
                self.assertEqual(
                    m_open["sum_component_tokens"],
                    sum(m_open["buckets"][k] for k in EVAL.TRAJECTORY_BUCKET_KEYS),
                )
                self.assertTrue(m_exact["complete"])
                self.assertEqual("exact", m_exact["selection_regime"])
                self.assertTrue(m_exact["preselected_zero_overhead"])
                self.assertFalse(m_exact["preselected_zero_overhead_extrapolatable"])
                # Open vs preselected exact MUST NOT extrapolate zero overhead as comparable savings.
                cmp_cross = EVAL.compare_trajectory_received_context(
                    m_open, m_exact, task_id="data-migration"
                )
                self.assertFalse(cmp_cross["comparable"])
                self.assertFalse(cmp_cross["savings_claim_allowed"])
                self.assertTrue(cmp_cross["cross_regime_comparison"])
                self.assertFalse(cmp_cross["extrapolation_to_open_allowed"])
                self.assertIsNone(cmp_cross["validated_savings_tokens"])
                self.assertIn(
                    "preselected-zero-overhead-cannot-extrapolate-to-open",
                    cmp_cross["rejection_reasons"],
                )
                # Same-regime open vs open IS comparable.
                cmp_open_same = EVAL.compare_trajectory_received_context(
                    m_open, m_open, task_id="data-migration"
                )
                self.assertTrue(cmp_open_same["comparable"])
                self.assertTrue(cmp_open_same["savings_claim_allowed"])
                self.assertEqual(0, cmp_open_same["validated_token_delta"])

        # Same-task complete comparison on diagnosis-concurrency-tx (entry-known vs midtask-notify) IS comparable.
        diag_ek = EVAL.measure_trajectory_received_context(
            next(row for row in document["cases"] if row["id"] == "diagnosis-concurrency-tx-entry-known")
        )
        diag_mn = EVAL.measure_trajectory_received_context(
            next(row for row in document["cases"] if row["id"] == "diagnosis-concurrency-tx-midtask-notify")
        )
        cmp_diag = EVAL.compare_trajectory_received_context(
            diag_ek, diag_mn, task_id="diagnosis-concurrency-tx"
        )
        self.assertTrue(cmp_diag["comparable"])
        self.assertTrue(cmp_diag["savings_claim_allowed"])
        self.assertEqual(
            diag_mn["total_tokens"] - diag_ek["total_tokens"],
            cmp_diag["validated_token_delta"],
        )
        # Missing-layer unresolved dispatch MUST NOT count as savings vs settled dispatch.
        rr_incomplete = EVAL.measure_trajectory_received_context(
            {
                "id": "wave2c-rr-missing-layer",
                "kind": "implementation",
                "steps": [
                    {
                        "action": "dispatch",
                        "agent_id": "worker",
                        "profile": "task-agent",
                        "primary_skill": "delivery-release-gate",
                        "mode": "implementation",
                        "goal": "Release.",
                        "write_scope": ["src/owner.py"],
                        "validation": "pytest",
                        "professional_references": [],
                    }
                ],
            }
        )
        rr_complete = EVAL.measure_trajectory_received_context(
            next(row for row in document["cases"] if row["id"] == "release-rollback")
        )
        cmp_missing = EVAL.compare_trajectory_received_context(
            rr_complete, rr_incomplete, task_id="release-rollback"
        )
        self.assertFalse(rr_incomplete["complete"])
        self.assertFalse(cmp_missing["comparable"])
        self.assertFalse(cmp_missing["savings_claim_allowed"])
        self.assertIsNone(cmp_missing["validated_savings_tokens"])
        self.assertIn("after-unresolved-selections", cmp_missing["rejection_reasons"])

        # 8. Notify adding new L3 owner on prior [] & reopening Primary / L3 accounts for indexes/selector.
        add_on_empty = EVAL.measure_trajectory_received_context(
            {
                "id": "wave2c-add-l3-on-empty",
                "kind": "implementation",
                "steps": [
                    {
                        "action": "dispatch",
                        "agent_id": "w",
                        "profile": "task-agent",
                        "primary_skill": "data-middleware-change-builder",
                        "mode": "implementation",
                        "layer3_skills": [],
                        "professional_references": [],
                        "layer3_references": [],
                        "goal": "Prepare migration.",
                        "write_scope": ["src/owner.py"],
                        "validation": "pytest",
                    },
                    {
                        "action": "notify",
                        "agent_id": "w",
                        "add_layer3_skills": ["release-rollback"],
                    },
                ],
            }
        )
        self.assertFalse(add_on_empty["complete"])
        # Unread reopened index estimate stays in rendered_estimate, not billed as an actual read!
        self.assertEqual(0, add_on_empty["supplemental_buckets"]["index"])
        self.assertGreater(
            add_on_empty["rendered_estimate"]["estimated_unread_index_tokens"], 0
        )
        self.assertEqual(
            [{"worker": "w", "kind": "reference_owner", "owner": "release-rollback"}],
            add_on_empty["unresolved_selections"],
        )
        self.assertEqual(
            [{"worker": "w", "path": "references/layer3/release-rollback.md"}],
            add_on_empty["missing_required_materials"],
        )

        # Reopening Primary References via notify(professional_references=None) loads Primary index and resolves cleanly.
        reopen_primary_resolved = EVAL.measure_trajectory_received_context(
            {
                "id": "wave2c-reopen-primary-resolved",
                "kind": "implementation",
                "steps": [
                    base_obs_dispatch,
                    {"action": "notify", "agent_id": "w", "professional_references": None},
                    {
                        "action": "read",
                        "agent_id": "w",
                        "path": "references/runtime/reference-records/reliability-observability-gate.json",
                        "from_package": True,
                        "current": True,
                    },
                ],
            }
        )
        self.assertTrue(reopen_primary_resolved["complete"])
        self.assertGreater(reopen_primary_resolved["supplemental_buckets"]["index"], 0)
        self.assertEqual(0, reopen_primary_resolved["buckets"]["duplicates"])

        # Reopening Layer 3 via notify(layer3_skills=None) loads selector.json without wrongly forbidding re-selection.
        reopen_l3_resolved = EVAL.measure_trajectory_received_context(
            {
                "id": "wave2c-reopen-l3-resolved",
                "kind": "implementation",
                "steps": [
                    base_obs_dispatch,
                    {"action": "notify", "agent_id": "w", "layer3_skills": None},
                    {"action": "read", "agent_id": "w", "path": "references/runtime/selector.json", "from_package": True, "current": True},
                    {"action": "read", "agent_id": "w", "path": "references/layer3/degradation-circuit-breaking.md", "from_package": True, "current": True},
                    {"action": "read", "agent_id": "w", "path": "references/runtime/reference-records/degradation-circuit-breaking.json", "from_package": True, "current": True},
                ],
            }
        )
        self.assertTrue(reopen_l3_resolved["complete"])
        self.assertEqual([], reopen_l3_resolved["illegal_revoked_reads"])
        self.assertGreater(reopen_l3_resolved["supplemental_buckets"]["selector"], 0)
        self.assertGreater(reopen_l3_resolved["supplemental_buckets"]["index"], 0)
        self.assertGreater(reopen_l3_resolved["supplemental_buckets"]["body"], 0)
        self.assertEqual(0, reopen_l3_resolved["buckets"]["duplicates"])

        # 9. Verify no_change and fresh_context regimes across all 4 hosts + stage truncation guard positive/negative.
        no_change_case = next(
            row for row in document["cases"] if row["id"] == "branch-fix-post-resume-evidence-change"
        )
        fresh_case = next(
            row for row in document["cases"] if row["id"] == "e2e-fix-new-test-final-review-reverify"
        )
        for host in EVAL.HOST_PROMPT_ROOTS:
            with self.subTest(regime_host=host):
                m_nc = EVAL.measure_trajectory_received_context(no_change_case, host=host)
                m_fc = EVAL.measure_trajectory_received_context(fresh_case, host=host)
                self.assertTrue(m_nc["complete"])
                self.assertEqual("no_change", m_nc["selection_regime"])
                self.assertEqual(
                    m_nc["sum_component_tokens"],
                    sum(m_nc["buckets"][k] for k in EVAL.TRAJECTORY_BUCKET_KEYS),
                )
                self.assertTrue(m_fc["complete"])
                self.assertEqual("fresh_context", m_fc["selection_regime"])
                self.assertEqual(4, m_fc["dispatch_count"])
                self.assertEqual(
                    m_fc["sum_component_tokens"],
                    sum(m_fc["buckets"][k] for k in EVAL.TRAJECTORY_BUCKET_KEYS),
                )

        # Stage component truncation detector: non-empty full count passes; dropped or blank component fails.
        self.assertFalse(
            EVAL._stage_components_truncated(
                [{"_text": "prompt"}, {"_text": "skill"}, {"_text": "capsule"}],
                expected_count=3,
            )
        )
        self.assertTrue(
            EVAL._stage_components_truncated(
                [{"_text": "prompt"}, {"_text": "capsule"}],
                expected_count=3,
            )
        )
        self.assertTrue(
            EVAL._stage_components_truncated(
                [{"_text": "prompt"}, {"_text": "   "}, {"_text": "capsule"}],
                expected_count=3,
            )
        )

    def test_round2_verifier_2c_fixes(self) -> None:
        """Regression tests for all 7 Wave 2C independent verifier findings (#25)."""
        document = json.loads(EVAL.FIXTURES.read_text(encoding="utf-8"))

        # 2C-P0-1: Open-selection reads sync handoff_state so mid-task notify neither crashes nor clobbers mode.
        open_eca_base = [
            {
                "action": "dispatch",
                "agent_id": "a",
                "profile": "analysis-agent",
                "primary_skill": "engineering-change-analysis",
                "goal": "Diagnose.",
            },
            {
                "action": "read",
                "agent_id": "a",
                "path": "references/runtime/reference-records/engineering-change-analysis.json",
                "current": True,
                "from_package": True,
            },
            {
                "action": "read",
                "agent_id": "a",
                "path": "references/diagnosis-only.md",
                "current": True,
                "from_package": True,
            },
            {
                "action": "read",
                "agent_id": "a",
                "path": "references/runtime/selector.json",
                "current": True,
                "from_package": True,
            },
            {
                "action": "read",
                "agent_id": "a",
                "path": "references/runtime/selectors/failure-diagnosis-analysis.json",
                "current": True,
                "from_package": True,
            },
            {
                "action": "read",
                "agent_id": "a",
                "path": "references/layer3/failure-diagnosis.md",
                "current": True,
                "from_package": True,
            },
            {
                "action": "read",
                "agent_id": "a",
                "path": "references/runtime/reference-records/failure-diagnosis.json",
                "current": True,
                "from_package": True,
            },
        ]
        m_c1 = EVAL.measure_trajectory_received_context(
            {
                "id": "r2-2c-p0-1-c1",
                "steps": open_eca_base
                + [
                    {
                        "action": "notify",
                        "agent_id": "a",
                        "add_layer3_skills": ["failure-diagnosis"],
                        "add_layer3_references": [
                            "references/layer3/failure-diagnosis/references/evidence-freshness.md"
                        ],
                    },
                    {
                        "action": "read",
                        "agent_id": "a",
                        "path": "references/layer3/failure-diagnosis/references/evidence-freshness.md",
                        "current": True,
                        "from_package": True,
                    },
                ],
            }
        )
        self.assertTrue(m_c1["complete"])
        self.assertEqual([], m_c1["unresolved_selections"])
        self.assertEqual([], m_c1["missing_required_materials"])
        self.assertGreater(m_c1["supplemental_buckets"]["body"], 0)
        self.assertEqual(0, m_c1["buckets"]["duplicates"])

        m_c2 = EVAL.measure_trajectory_received_context(
            {
                "id": "r2-2c-p0-1-c2",
                "steps": open_eca_base
                + [
                    {
                        "action": "notify",
                        "agent_id": "a",
                        "add_layer3_references": [
                            "references/layer3/failure-diagnosis/references/evidence-freshness.md"
                        ],
                    },
                    {
                        "action": "read",
                        "agent_id": "a",
                        "path": "references/layer3/failure-diagnosis/references/evidence-freshness.md",
                        "current": True,
                        "from_package": True,
                    },
                ],
            }
        )
        self.assertTrue(m_c2["complete"])
        self.assertEqual([], m_c2["unresolved_selections"])
        self.assertGreater(m_c2["supplemental_buckets"]["body"], 0)

        # 2C-P0-2: path_only=True and current=False reads MUST fail completeness & comparability.
        base_obs = [
            {
                "action": "dispatch",
                "agent_id": "w",
                "profile": "task-agent",
                "primary_skill": "reliability-observability-gate",
                "layer3_skills": ["observability"],
                "professional_references": [],
                "layer3_references_by_owner": {"observability": []},
                "goal": "Update alerts.",
                "write_scope": ["src/a.py"],
                "validation": "pytest",
            },
            {
                "action": "read",
                "agent_id": "w",
                "path": "references/layer3/observability.md",
                "current": True,
                "from_package": True,
            },
            {
                "action": "notify",
                "agent_id": "w",
                "add_professional_references": ["references/reliability-output-and-gates.md"],
            },
        ]
        m_po = EVAL.measure_trajectory_received_context(
            {
                "id": "r2-2c-p0-2-path-only",
                "steps": base_obs
                + [
                    {
                        "action": "read",
                        "agent_id": "w",
                        "path": "references/reliability-output-and-gates.md",
                        "current": True,
                        "path_only": True,
                    }
                ],
            }
        )
        self.assertFalse(m_po["complete"])
        self.assertFalse(m_po["comparable"])
        self.assertTrue(m_po["required_materials_truncated"])
        self.assertEqual("path-only-read", m_po["truncated_materials"][0]["reason"])
        self.assertEqual(
            [{"worker": "w", "path": "references/reliability-output-and-gates.md"}],
            m_po["missing_required_materials"],
        )

        m_stale = EVAL.measure_trajectory_received_context(
            {
                "id": "r2-2c-p0-2-stale",
                "steps": base_obs
                + [
                    {
                        "action": "read",
                        "agent_id": "w",
                        "path": "references/reliability-output-and-gates.md",
                        "current": False,
                        "from_package": True,
                    }
                ],
            }
        )
        self.assertFalse(m_stale["complete"])
        self.assertFalse(m_stale["comparable"])
        self.assertEqual("stale-read", m_stale["invalid_reads"][0]["reason"])

        # 2C-P1-1: Mid-task notify-added reference under an initially-open owner bills to supplemental.
        rog_tok = EVAL.count_o200k_base_tokens(
            (
                ROOT
                / "dist/universal/skills/recommended/reliability-observability-gate"
                / "references/reliability-output-and-gates.md"
            ).read_text(encoding="utf-8")
        )
        obs_tok = EVAL.count_o200k_base_tokens(
            (
                ROOT
                / "dist/universal/skills/recommended/reliability-observability-gate"
                / "references/layer3/observability.md"
            ).read_text(encoding="utf-8")
        )
        m_b9 = EVAL.measure_trajectory_received_context(
            {
                "id": "r2-2c-p1-1",
                "steps": [
                    {
                        "action": "dispatch",
                        "agent_id": "w",
                        "profile": "task-agent",
                        "primary_skill": "reliability-observability-gate",
                        "layer3_skills": ["observability"],
                        "professional_references": None,
                        "layer3_references_by_owner": {"observability": []},
                        "goal": "Update alerts.",
                        "write_scope": ["src/a.py"],
                        "validation": "pytest",
                    },
                    {
                        "action": "read",
                        "agent_id": "w",
                        "path": "references/layer3/observability.md",
                        "current": True,
                        "from_package": True,
                    },
                    {
                        "action": "read",
                        "agent_id": "w",
                        "path": "references/runtime/reference-records/reliability-observability-gate.json",
                        "current": True,
                        "from_package": True,
                    },
                    {
                        "action": "notify",
                        "agent_id": "w",
                        "add_professional_references": ["references/reliability-output-and-gates.md"],
                    },
                    {
                        "action": "read",
                        "agent_id": "w",
                        "path": "references/reliability-output-and-gates.md",
                        "current": True,
                        "from_package": True,
                    },
                ],
            }
        )
        self.assertTrue(m_b9["complete"])
        self.assertEqual(rog_tok, m_b9["supplemental_buckets"]["body"])
        self.assertEqual(1, m_b9["supplemental_body_read_count"])
        self.assertEqual(obs_tok, m_b9["buckets"]["body"])
        self.assertEqual(
            m_b9["sum_component_tokens"],
            sum(m_b9["buckets"][k] for k in EVAL.TRAJECTORY_BUCKET_KEYS),
        )

        # 2C-P1-2: Unapproved recursive read on an exact worker marks invalid_reads and complete=False.
        m_unapp = EVAL.measure_trajectory_received_context(
            {
                "id": "r2-2c-p1-2",
                "steps": [
                    {
                        "action": "dispatch",
                        "agent_id": "w",
                        "profile": "task-agent",
                        "primary_skill": "quality-test-gate",
                        "layer3_skills": ["integration-testing"],
                        "professional_references": [],
                        "layer3_references_by_owner": {
                            "integration-testing": [
                                "references/layer3/integration-testing/references/evidence-patterns.md"
                            ]
                        },
                        "goal": "Add integration test.",
                        "write_scope": ["tests/test_a.py"],
                        "validation": "pytest",
                    },
                    {
                        "action": "read",
                        "agent_id": "w",
                        "path": "references/layer3/integration-testing/references/benchmarks-and-patterns.md",
                        "current": True,
                        "from_package": True,
                    },
                ],
            }
        )
        self.assertFalse(m_unapp["complete"])
        self.assertFalse(m_unapp["comparable"])
        self.assertEqual("unapproved-reference-read", m_unapp["invalid_reads"][0]["reason"])

        # 2C-P1-3: Direct mid-task selectors/complete.json discovery cannot extrapolate zero overhead.
        m_ek = EVAL.measure_trajectory_received_context(
            next(row for row in document["cases"] if row["id"] == "diagnosis-concurrency-tx-entry-known")
        )
        m_direct = EVAL.measure_trajectory_received_context(
            {
                "id": "r2-2c-p1-3-direct",
                "execution_mode": "direct-use",
                "steps": [
                    {
                        "action": "dispatch",
                        "agent_id": "a",
                        "profile": "analysis-agent",
                        "primary_skill": "engineering-change-analysis",
                        "execution_mode": "direct-use",
                        "mode": "diagnosis-only",
                        "layer3_skills": ["failure-diagnosis"],
                        "professional_references": ["references/diagnosis-only.md"],
                        "layer3_references_by_owner": {"failure-diagnosis": []},
                        "goal": "Diagnose.",
                    },
                    {"action": "read", "agent_id": "a", "path": "references/diagnosis-only.md", "current": True, "from_package": True},
                    {"action": "read", "agent_id": "a", "path": "references/layer3/failure-diagnosis.md", "current": True, "from_package": True},
                    {"action": "read", "agent_id": "a", "path": "references/runtime/selectors/complete.json", "current": True, "from_package": True},
                    {"action": "read", "agent_id": "a", "path": "references/layer3/concurrency-control.md", "current": True, "from_package": True},
                    {"action": "read", "agent_id": "a", "path": "references/runtime/reference-records/concurrency-control.json", "current": True, "from_package": True},
                ],
            }
        )
        self.assertTrue(m_direct["complete"])
        self.assertEqual("open", m_direct["selection_regime"])
        self.assertFalse(m_direct["preselected_zero_overhead"])
        cmp_direct = EVAL.compare_trajectory_received_context(
            m_direct, m_ek, task_id="diagnosis-concurrency-tx"
        )
        self.assertFalse(cmp_direct["comparable"])
        self.assertFalse(cmp_direct["savings_claim_allowed"])
        self.assertIn(
            "preselected-zero-overhead-cannot-extrapolate-to-open",
            cmp_direct["rejection_reasons"],
        )

        # 2C-P1-4: Unread dispatch -> revoke -> re-authorize -> first read bills supplemental (0 dup), second read bills dup.
        dcb_tok = EVAL.count_o200k_base_tokens(
            (
                ROOT
                / "dist/universal/skills/recommended/reliability-observability-gate"
                / "references/layer3/degradation-circuit-breaking.md"
            ).read_text(encoding="utf-8")
        )
        reauth_unread_steps = [
            {
                "action": "dispatch",
                "agent_id": "w",
                "profile": "task-agent",
                "primary_skill": "reliability-observability-gate",
                "layer3_skills": ["observability", "degradation-circuit-breaking"],
                "professional_references": [],
                "layer3_references_by_owner": {
                    "observability": [],
                    "degradation-circuit-breaking": [],
                },
                "goal": "Alerts.",
                "write_scope": ["src/a.py"],
                "validation": "pytest",
            },
            {"action": "read", "agent_id": "w", "path": "references/layer3/observability.md", "current": True, "from_package": True},
            {"action": "notify", "agent_id": "w", "revoke_layer3_skills": ["degradation-circuit-breaking"]},
            {
                "action": "notify",
                "agent_id": "w",
                "add_layer3_skills": ["degradation-circuit-breaking"],
                "layer3_references_by_owner": {"degradation-circuit-breaking": []},
            },
            {"action": "read", "agent_id": "w", "path": "references/layer3/degradation-circuit-breaking.md", "current": True, "from_package": True},
        ]
        m_reauth_first = EVAL.measure_trajectory_received_context(
            {"id": "r2-2c-p1-4-first", "steps": reauth_unread_steps}
        )
        self.assertTrue(m_reauth_first["complete"])
        self.assertEqual(0, m_reauth_first["buckets"]["duplicates"])
        self.assertEqual(dcb_tok, m_reauth_first["supplemental_buckets"]["body"])
        self.assertEqual(1, m_reauth_first["supplemental_body_read_count"])
        m_reauth_second = EVAL.measure_trajectory_received_context(
            {
                "id": "r2-2c-p1-4-second",
                "steps": reauth_unread_steps
                + [
                    {
                        "action": "read",
                        "agent_id": "w",
                        "path": "references/layer3/degradation-circuit-breaking.md",
                        "current": True,
                        "from_package": True,
                    }
                ],
            }
        )
        self.assertEqual(dcb_tok, m_reauth_second["buckets"]["duplicates"])
        self.assertEqual(dcb_tok, m_reauth_second["supplemental_buckets"]["body"])

        # 2C-P2-1: Open dispatch with supplied_bodies for L3 body syncs unresolved_l3 & bills owner index to initial index.
        m_open_sup = EVAL.measure_trajectory_received_context(
            {
                "id": "r2-2c-p2-1",
                "steps": [
                    {
                        "action": "dispatch",
                        "agent_id": "w",
                        "profile": "task-agent",
                        "primary_skill": "reliability-observability-gate",
                        "mode": "implementation",
                        "professional_references": [],
                        "supplied_bodies": {
                            "references/layer3/observability.md": {"from_package": True}
                        },
                        "goal": "Alerts.",
                        "write_scope": ["src/a.py"],
                        "validation": "pytest",
                    },
                    {
                        "action": "read",
                        "agent_id": "w",
                        "path": "references/runtime/reference-records/observability.json",
                        "current": True,
                        "from_package": True,
                    },
                ],
            }
        )
        self.assertTrue(m_open_sup["complete"])
        self.assertEqual([], m_open_sup["unresolved_selections"])
        self.assertGreater(m_open_sup["buckets"]["index"], 0)
        self.assertEqual(0, m_open_sup["buckets"]["supplemental"])
        self.assertEqual(
            m_open_sup["sum_component_tokens"],
            sum(m_open_sup["buckets"][k] for k in EVAL.TRAJECTORY_BUCKET_KEYS),
        )

        # R2-2C-P1-1: Exact settled worker MUST NOT bypass unapproved-reference-read by reading a settled owner index.
        m_idx_bypass_empty = EVAL.measure_trajectory_received_context(
            {
                "id": "r3-2c-p1-1-settled-empty",
                "steps": [
                    {
                        "action": "dispatch",
                        "agent_id": "w",
                        "profile": "task-agent",
                        "primary_skill": "reliability-observability-gate",
                        "layer3_skills": ["observability"],
                        "professional_references": [],
                        "layer3_references_by_owner": {"observability": []},
                        "goal": "Update alerts.",
                        "write_scope": ["src/a.py"],
                        "validation": "pytest",
                    },
                    {"action": "read", "agent_id": "w", "path": "references/layer3/observability.md", "current": True, "from_package": True},
                    {"action": "read", "agent_id": "w", "path": "references/runtime/reference-records/observability.json", "current": True, "from_package": True},
                    {"action": "read", "agent_id": "w", "path": "references/layer3/observability/references/evidence-patterns.md", "current": True, "from_package": True},
                ],
            }
        )
        self.assertFalse(m_idx_bypass_empty["complete"])
        self.assertFalse(m_idx_bypass_empty["comparable"])
        self.assertEqual(
            ["unapproved-reference-index-read", "unapproved-reference-read"],
            [item["reason"] for item in m_idx_bypass_empty["invalid_reads"]],
        )

        # Same guard for settled exact specified-list owner AND unrelated settled owner during partial reopen.
        dm_dispatch = copy.deepcopy(
            next(row for row in document["cases"] if row["id"] == "data-migration")["steps"][0]
        )
        m_idx_bypass_reopen_other = EVAL.measure_trajectory_received_context(
            {
                "id": "r3-2c-p1-1-settled-peer-during-reopen",
                "steps": [
                    dm_dispatch,
                    {
                        "action": "notify",
                        "agent_id": "worker",
                        "request": "Reopen only release-rollback.",
                        "layer3_references_by_owner": {"release-rollback": None},
                    },
                    # Allowed: reading reopened release-rollback index.
                    {"action": "read", "agent_id": "worker", "path": "references/runtime/reference-records/release-rollback.json", "current": True, "from_package": True},
                    # Disallowed: reading settled data-migration-design index to bypass its settled [] list.
                    {"action": "read", "agent_id": "worker", "path": "references/runtime/reference-records/data-migration-design.json", "current": True, "from_package": True},
                ],
            }
        )
        self.assertFalse(m_idx_bypass_reopen_other["complete"])
        self.assertEqual(
            [{"worker": "worker", "step": 3, "path": "references/runtime/reference-records/data-migration-design.json", "reason": "unapproved-reference-index-read"}],
            m_idx_bypass_reopen_other["invalid_reads"],
        )

        # Positive control: reading ONLY the reopened release-rollback index + ref stays complete=True, invalid_reads=[].
        m_reopen_positive = EVAL.measure_trajectory_received_context(
            {
                "id": "r3-2c-p1-1-reopen-positive",
                "steps": [
                    dm_dispatch,
                    {
                        "action": "notify",
                        "agent_id": "worker",
                        "request": "Reopen only release-rollback.",
                        "layer3_references_by_owner": {"release-rollback": None},
                    },
                    {"action": "read", "agent_id": "worker", "path": "references/runtime/reference-records/release-rollback.json", "current": True, "from_package": True},
                    {"action": "read", "agent_id": "worker", "path": "references/layer3/release-rollback/references/evidence-patterns.md", "current": True, "from_package": True},
                ],
            }
        )
        self.assertTrue(m_reopen_positive["complete"])
        self.assertEqual([], m_reopen_positive["invalid_reads"])

    def test_section5_three_plane_equivalence_and_four_host_budget_gates(self) -> None:
        """Section 5: 3-plane separation, delivery acceptance reuse, equivalence/partial-preselect/nav-only/truncation/dedup gates, and 4-host + separate Main overhead."""
        document = json.loads(EVAL.FIXTURES.read_text(encoding="utf-8"))
        cases_by_id = {row["id"]: row for row in document["cases"]}

        # 1. Pure routing/metric sample stays measurable with delivery_acceptance.status == 'not-applicable' (does not flag implicit SKILL.md/role prompts).
        pure_routing = {
            "id": "sec5-pure-routing",
            "steps": [
                {
                    "action": "dispatch", "agent_id": "w", "profile": "task-agent",
                    "primary_skill": "reliability-observability-gate", "layer3_skills": ["observability"],
                    "professional_references": [], "layer3_references_by_owner": {"observability": []},
                    "goal": "Measure routing context.", "write_scope": ["src/a.py"], "validation": "pytest",
                }
            ],
        }
        m_pure = EVAL.measure_trajectory_received_context(pure_routing)
        self.assertEqual("not-applicable", m_pure["delivery_acceptance"]["status"])
        self.assertFalse(m_pure["delivery_acceptance"]["applicable"])
        self.assertTrue(m_pure["received_evidence"]["complete"])
        self.assertTrue(m_pure["complete"])
        self.assertGreater(m_pure["rendered_estimate"]["total_tokens"], 0)
        self.assertTrue(m_pure["main_overhead"]["counted_separately_from_worker_savings"])
        self.assertGreater(m_pure["main_overhead"]["full_coordination_tokens"], 0)

        # 2. Trajectory with delivery flow evaluates delivery_acceptance and blocks savings when appended work or freshness page is missed!
        ek = copy.deepcopy(cases_by_id["diagnosis-concurrency-tx-entry-known"])
        m_ek = EVAL.measure_trajectory_received_context(ek)
        self.assertEqual("accepted", m_ek["delivery_acceptance"]["status"])
        self.assertTrue(m_ek["complete"])

        # Missing failure-diagnosis/references/evidence-freshness.md rejected -> CANNOT claim savings vs m_ek!
        ek_no_fresh = copy.deepcopy(ek)
        ek_no_fresh["id"] = "sec5-ek-no-freshness"
        ek_no_fresh["steps"][0]["layer3_references_by_owner"]["failure-diagnosis"].remove(
            "references/layer3/failure-diagnosis/references/evidence-freshness.md")
        ek_no_fresh["steps"] = [s for s in ek_no_fresh["steps"] if s.get("path") != "references/layer3/failure-diagnosis/references/evidence-freshness.md"]
        for s in ek_no_fresh["steps"]:
            if s.get("action") == "answer":
                s["relies_on"] = [r for r in s.get("relies_on", []) if "evidence-freshness" not in r]
        m_no_fresh = EVAL.measure_trajectory_received_context(ek_no_fresh)
        self.assertEqual("rejected", m_no_fresh["delivery_acceptance"]["status"])
        self.assertFalse(m_no_fresh["complete"])
        cmp_fresh = EVAL.compare_trajectory_received_context(m_ek, m_no_fresh, task_id="diagnosis-concurrency-tx")
        self.assertFalse(cmp_fresh["comparable"])
        self.assertFalse(cmp_fresh["savings_claim_allowed"])
        self.assertIsNone(cmp_fresh["validated_savings_tokens"])
        self.assertIn("after-delivery-acceptance-rejected", cmp_fresh["rejection_reasons"])

        # 3. Unrelated tasks given the SAME task_id (and even same case_id!) MUST fail task-scope-or-deliverable-mismatch.
        m_dm = EVAL.measure_trajectory_received_context(cases_by_id["data-migration"])
        m_rr = EVAL.measure_trajectory_received_context(cases_by_id["release-rollback"])
        cmp_unrel = EVAL.compare_trajectory_received_context(m_dm, m_rr, task_id="same-fake-id")
        self.assertFalse(cmp_unrel["comparable"])
        self.assertFalse(cmp_unrel["savings_claim_allowed"])
        self.assertIn("task-scope-or-deliverable-mismatch", cmp_unrel["rejection_reasons"])

        # 4. Partial preselected zero-overhead extrapolation (exact L3 selector=0 + 1 open index>0 vs open L3 + open indexes) MUST fail!
        dm_open_both = {
            "id": "sec5-dm-open-both",
            "steps": [
                {"action": "dispatch", "agent_id": "w", "profile": "task-agent", "primary_skill": "data-middleware-change-builder",
                 "mode": "implementation", "goal": "Migrate.", "write_scope": ["src/owner.py"], "validation": "pytest", "professional_references": []},
                {"action": "read", "agent_id": "w", "path": "references/runtime/selector.json", "from_package": True, "current": True},
                {"action": "read", "agent_id": "w", "path": "references/layer3/transaction-consistency.md", "from_package": True, "current": True},
                {"action": "read", "agent_id": "w", "path": "references/runtime/reference-records/transaction-consistency.json", "from_package": True, "current": True},
                {"action": "read", "agent_id": "w", "path": "references/layer3/transaction-consistency/references/evidence-patterns.md", "from_package": True, "current": True},
            ],
        }
        dm_partial_preselect = {
            "id": "sec5-dm-partial-preselect",
            "steps": [
                {"action": "dispatch", "agent_id": "w", "profile": "task-agent", "primary_skill": "data-middleware-change-builder",
                 "mode": "implementation", "goal": "Migrate.", "write_scope": ["src/owner.py"], "validation": "pytest",
                 "layer3_skills": ["transaction-consistency"], "professional_references": [],
                 "layer3_references_by_owner": {"transaction-consistency": None}},
                {"action": "read", "agent_id": "w", "path": "references/layer3/transaction-consistency.md", "from_package": True, "current": True},
                {"action": "read", "agent_id": "w", "path": "references/runtime/reference-records/transaction-consistency.json", "from_package": True, "current": True},
                {"action": "read", "agent_id": "w", "path": "references/layer3/transaction-consistency/references/evidence-patterns.md", "from_package": True, "current": True},
            ],
        }
        m_open_both = EVAL.measure_trajectory_received_context(dm_open_both)
        m_partial_pre = EVAL.measure_trajectory_received_context(dm_partial_preselect)
        self.assertTrue(m_open_both["complete"])
        self.assertTrue(m_partial_pre["complete"])
        self.assertTrue(m_partial_pre["selector_zero_overhead"])
        self.assertFalse(m_partial_pre["index_zero_overhead"])
        cmp_partial_pre = EVAL.compare_trajectory_received_context(m_open_both, m_partial_pre, task_id="dm-partial")
        self.assertFalse(cmp_partial_pre["comparable"])
        self.assertIn("preselected-zero-overhead-cannot-extrapolate-to-open", cmp_partial_pre["rejection_reasons"])

        # 5. Nav-only selector.json without concrete shard, wrong shard, explicit truncated=True, from_package_path mismatch,
        #    and resume(context_lost=True) invalidation are caught directly by received_evidence!
        eca_nav_only = {
            "id": "sec5-nav-only",
            "steps": [
                {"action": "dispatch", "agent_id": "a", "profile": "analysis-agent", "primary_skill": "engineering-change-analysis", "goal": "Diagnose."},
                {"action": "read", "agent_id": "a", "path": "references/runtime/reference-records/engineering-change-analysis.json", "current": True, "from_package": True},
                {"action": "read", "agent_id": "a", "path": "references/diagnosis-only.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "a", "path": "references/runtime/selector.json", "current": True, "from_package": True},
                {"action": "read", "agent_id": "a", "path": "references/layer3/failure-diagnosis.md", "current": True, "from_package": True},
            ],
        }
        m_nav = EVAL.measure_trajectory_received_context(eca_nav_only)
        self.assertFalse(m_nav["complete"])
        self.assertTrue(any(r["reason"] == "nav-only-selector-insufficient" for r in m_nav["invalid_reads"]))

        eca_wrong_shard = copy.deepcopy(eca_nav_only)
        eca_wrong_shard["steps"].insert(4, {"action": "read", "agent_id": "a", "path": "references/runtime/selectors/failure-diagnosis-analysis.json", "current": True, "from_package": True})
        eca_wrong_shard["steps"].append({"action": "read", "agent_id": "a", "path": "references/layer3/concurrency-control.md", "current": True, "from_package": True})
        m_wshard = EVAL.measure_trajectory_received_context(eca_wrong_shard)
        self.assertFalse(m_wshard["complete"])
        self.assertTrue(any(r["reason"] == "wrong-selector-shard-or-unlisted-layer3" for r in m_wshard["invalid_reads"]))

        trunc_flag = {
            "id": "sec5-truncated-flag",
            "steps": [
                {"action": "dispatch", "agent_id": "w", "profile": "task-agent", "primary_skill": "reliability-observability-gate",
                 "layer3_skills": ["observability"], "professional_references": ["references/reliability-output-and-gates.md"],
                 "layer3_references_by_owner": {"observability": []}, "goal": "Alerts.", "write_scope": ["src/a.py"], "validation": "pytest"},
                {"action": "read", "agent_id": "w", "path": "references/reliability-output-and-gates.md", "current": True, "from_package": True, "truncated": True},
            ],
        }
        m_tflag = EVAL.measure_trajectory_received_context(trunc_flag)
        self.assertFalse(m_tflag["complete"])
        self.assertTrue(m_tflag["required_materials_truncated"])

        # 6. Legitimate positive saving across DISTINCT case_ids: eliminating a duplicate read yields validated_savings_tokens > 0!
        t1 = copy.deepcopy(cases_by_id["same-worker-midtask-references-and-revoke-preserve"])
        t1_dup = copy.deepcopy(t1)
        t1_dup["id"] = "same-worker-with-duplicate-read"
        t1_dup["steps"].insert(4, {"action": "read", "agent_id": "worker", "path": "references/reliability-output-and-gates.md", "current": True, "from_package": True})
        for host in EVAL.HOST_PROMPT_ROOTS:
            with self.subTest(dedup_host=host):
                m_before = EVAL.measure_trajectory_received_context(t1_dup, host=host)
                m_after = EVAL.measure_trajectory_received_context(t1, host=host)
                cmp_dedup = EVAL.compare_trajectory_received_context(m_before, m_after, task_id="same-worker-dedup")
                self.assertTrue(cmp_dedup["comparable"])
                self.assertTrue(cmp_dedup["savings_claim_allowed"])
                self.assertGreater(cmp_dedup["validated_savings_tokens"], 0)
                self.assertEqual(m_before["buckets"]["duplicates"], cmp_dedup["validated_savings_tokens"])
                self.assertEqual(0, cmp_dedup["main_overhead_delta_tokens"])

    def test_section4_equivalence_direct_complete_rollback_reuse_and_call_counts(self) -> None:
        """Section 4 regressions: retry vs invoice (no needed_sources), full vs -k smoke, direct complete.json vs nav-first, rollback index reuse, 20-read dev call counts, and 4-host reuse parity."""
        import deterministic_route_oracle as dro
        lw = EVAL._lightweight_evaluator()
        document = json.loads(EVAL.FIXTURES.read_text(encoding="utf-8"))
        cases_by_id = {c["id"]: c for c in document["cases"]}

        # 1. Retry diagnosis vs Invoice error (both omitting needed_sources): actual-target-mismatch & insufficient target evidence!
        diag_retry = {
            "id": "sec4-diag-retry",
            "user_request": "Diagnose retry timeout error in src/retry.py without editing.",
            "steps": [
                {"action": "dispatch", "agent_id": "a", "profile": "analysis-agent", "primary_skill": "engineering-change-analysis",
                 "layer3_skills": ["failure-diagnosis"], "professional_references": ["references/diagnosis-only.md"],
                 "layer3_references_by_owner": {"failure-diagnosis": ["references/layer3/failure-diagnosis/references/evidence-freshness.md"]},
                 "mode": "diagnosis-only", "goal": "Diagnose retry timeout.", "reason": "User asked."},
                {"action": "read", "agent_id": "a", "path": "references/diagnosis-only.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "a", "path": "references/layer3/failure-diagnosis.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "a", "path": "references/layer3/failure-diagnosis/references/evidence-freshness.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "a", "path": "src/retry.py", "current": True},
                {"action": "answer", "agent_id": "a", "evidence": "Retry backoff overflow in src/retry.py."},
                {"action": "complete", "agent_id": "a", "status": "complete"},
                {"action": "complete", "status": "complete"},
            ],
        }
        diag_invoice = copy.deepcopy(diag_retry)
        diag_invoice["id"] = "sec4-diag-invoice"
        diag_invoice["user_request"] = "Diagnose invoice tax error in src/invoice.py without editing."
        diag_invoice["steps"][0]["goal"] = "Diagnose invoice tax error."
        diag_invoice["steps"][4]["path"] = "src/invoice.py"
        diag_invoice["steps"][5]["evidence"] = "Invoice tax bug in src/invoice.py."
        cmp_ri = EVAL.compare_trajectory_received_context(
            EVAL.measure_trajectory_received_context(diag_retry),
            EVAL.measure_trajectory_received_context(diag_invoice),
            task_id="fake-same-diag",
        )
        self.assertFalse(cmp_ri["comparable"])
        self.assertIsNone(cmp_ri["validated_savings_tokens"])
        self.assertEqual(["actual-target-mismatch"], cmp_ri["rejection_reasons"])

        no_target_a = copy.deepcopy(diag_retry)
        no_target_a["user_request"] = "Diagnose retry error."
        no_target_a["steps"] = [s for s in no_target_a["steps"] if s.get("path") != "src/retry.py"]
        no_target_b = copy.deepcopy(no_target_a)
        no_target_b["id"] = "sec4-no-target-b"
        m_nta = EVAL.measure_trajectory_received_context(no_target_a)
        m_ntb = EVAL.measure_trajectory_received_context(no_target_b)
        self.assertGreater(m_nta["total_tokens"], 0)
        cmp_nt = EVAL.compare_trajectory_received_context(m_nta, m_ntb, task_id="no-target-evidence")
        self.assertFalse(cmp_nt["comparable"])
        self.assertIsNone(cmp_nt["validated_savings_tokens"])
        self.assertIn("insufficient-task-target-evidence", cmp_nt["rejection_reasons"])

        # 2. Full suite vs -k smoke MUST fail validation-scope-or-filter-mismatch.
        full_suite = {
            "id": "sec4-run-full",
            "user_request": "Run the retry tests only.",
            "deliverables": [{"id": "r", "kind": "run", "target": "tests/test_retry.py", "owner_skill": "quality-test-gate", "assertion": "all pass"}],
            "steps": [
                {"action": "dispatch", "agent_id": "t", "profile": "task-agent", "primary_skill": "quality-test-gate",
                 "layer3_skills": [], "professional_references": [], "layer3_references": [], "mode": "implementation",
                 "goal": "Run full retry suite.", "write_scope": [], "validation": "pytest tests/test_retry.py"},
                {"action": "execute", "agent_id": "t", "target": "tests/test_retry.py", "invocation": "pytest tests/test_retry.py",
                 "read_only": True, "result": "pass", "assertion": "all pass", "output": "12 passed"},
                {"action": "complete", "status": "complete"},
            ],
        }
        smoke_suite = copy.deepcopy(full_suite)
        smoke_suite["id"] = "sec4-run-smoke"
        smoke_suite["steps"][1]["invocation"] = "pytest tests/test_retry.py -k smoke"
        smoke_suite["steps"][1]["output"] = "2 passed"
        cmp_fs = EVAL.compare_trajectory_received_context(
            EVAL.measure_trajectory_received_context(full_suite),
            EVAL.measure_trajectory_received_context(smoke_suite),
            task_id="retry-suite",
        )
        self.assertFalse(cmp_fs["comparable"])
        self.assertIsNone(cmp_fs["validated_savings_tokens"])
        self.assertEqual(["validation-scope-or-filter-mismatch"], cmp_fs["rejection_reasons"])

        # 3. Direct selectors/complete.json vs nav-first (selector.json -> complete.json) metered separately; unread default never billed as actual read.
        open_steps = [
            {"action": "dispatch", "agent_id": "a", "profile": "analysis-agent", "primary_skill": "engineering-change-analysis",
             "mode": "diagnosis-only", "professional_references": ["references/diagnosis-only.md"],
             "goal": "Diagnose concurrent writes in src/tx_store.py."},
            {"action": "read", "agent_id": "a", "path": "references/diagnosis-only.md", "current": True, "from_package": True},
            {"action": "read", "agent_id": "a", "path": "references/runtime/selectors/complete.json", "current": True, "from_package": True},
            {"action": "read", "agent_id": "a", "path": "references/layer3/failure-diagnosis.md", "current": True, "from_package": True},
            {"action": "read", "agent_id": "a", "path": "references/runtime/reference-records/failure-diagnosis.json", "current": True, "from_package": True},
            {"action": "read", "agent_id": "a", "path": "references/layer3/failure-diagnosis/references/evidence-freshness.md", "current": True, "from_package": True},
        ]
        m_direct = EVAL.measure_trajectory_received_context({"id": "sec4-direct-complete", "needed_sources": ["src/tx_store.py"], "steps": copy.deepcopy(open_steps)})
        nav_steps = copy.deepcopy(open_steps)
        nav_steps.insert(2, {"action": "read", "agent_id": "a", "path": "references/runtime/selector.json", "current": True, "from_package": True})
        m_nav = EVAL.measure_trajectory_received_context({"id": "sec4-nav-complete", "needed_sources": ["src/tx_store.py"], "steps": nav_steps})
        self.assertTrue(m_direct["complete"] and m_nav["complete"])
        self.assertLess(m_direct["buckets"]["selector"], m_nav["buckets"]["selector"])
        self.assertFalse(m_direct["received_evidence"]["selector_navigation_used"])
        self.assertTrue(m_nav["received_evidence"]["selector_navigation_used"])
        self.assertEqual(["direct-complete"], m_direct["received_evidence"]["selector_access_modes"])
        self.assertEqual(["nav-then-shard"], m_nav["received_evidence"]["selector_access_modes"])

        # 4. Positive rollback index reuse comparison across distinct case_ids yields validated savings > 0!
        dm_base = copy.deepcopy(cases_by_id["data-migration"])
        dm_base["steps"][0]["layer3_references_by_owner"]["release-rollback"] = None
        ed_i = next(i for i, s in enumerate(dm_base["steps"]) if s.get("action") == "edit")
        dm_reuse = copy.deepcopy(dm_base)
        dm_reuse["id"] = "sec4-dm-rollback-index-reuse"
        dm_reuse["steps"][ed_i:ed_i] = [
            {"action": "read", "agent_id": "worker", "path": "references/runtime/reference-records/release-rollback.json", "current": True, "from_package": True},
            {"action": "read", "agent_id": "worker", "path": "references/layer3/release-rollback/references/benchmarks-and-patterns.md", "current": True, "from_package": True},
            {"action": "notify", "agent_id": "worker", "request": "Reopen release-rollback for proof.", "layer3_references_by_owner": {"release-rollback": None}},
            {"action": "read", "agent_id": "worker", "path": "references/layer3/release-rollback/references/evidence-patterns.md", "current": True, "from_package": True},
        ]
        dm_reread = copy.deepcopy(dm_reuse)
        dm_reread["id"] = "sec4-dm-rollback-index-reread"
        dm_reread["steps"].insert(ed_i + 3, {"action": "read", "agent_id": "worker", "path": "references/runtime/reference-records/release-rollback.json", "current": True, "from_package": True})
        cmp_rb = EVAL.compare_trajectory_received_context(
            EVAL.measure_trajectory_received_context(dm_reread),
            EVAL.measure_trajectory_received_context(dm_reuse),
            task_id="data-migration-rollback-reopen",
        )
        self.assertTrue(cmp_rb["comparable"])
        self.assertTrue(cmp_rb["savings_claim_allowed"])
        self.assertGreater(cmp_rb["validated_savings_tokens"], 0)

        # 5. 1 user-update + 20 non-intent reads: dev call counts stay O(updates), not O(reads), and 4-host reuse is exact!
        steps_20 = [
            {"action": "dispatch", "agent_id": "w", "profile": "task-agent", "primary_skill": "backend-change-builder",
             "layer3_skills": [], "professional_references": [], "layer3_references": [], "mode": "implementation",
             "goal": "Fix src/retry.py.", "write_scope": ["src/retry.py"], "validation": "pytest"},
            {"action": "read", "agent_id": "w", "path": "src/retry.py", "current": True},
            {"action": "user-update", "update_kind": "append", "request": "Also update docs/retry.md."},
            *[{"action": "read", "agent_id": "w", "path": f"src/h_{i}.py", "current": True} for i in range(20)],
            {"action": "edit", "agent_id": "w", "path": "src/retry.py"},
            {"action": "validate", "agent_id": "w", "target": "src/retry.py", "result": "pass", "output": "1 passed"},
            {"action": "dispatch", "agent_id": "dw", "profile": "task-agent", "primary_skill": "change-documentation-gate",
             "layer3_skills": [], "professional_references": [], "layer3_references": [], "mode": "implementation",
             "goal": "Update docs/retry.md.", "write_scope": ["docs/retry.md"], "validation": "doc check"},
            {"action": "read", "agent_id": "dw", "path": "src/retry.py", "current": True},
            {"action": "read", "agent_id": "dw", "path": "docs/retry.md", "current": True},
            {"action": "edit", "agent_id": "dw", "path": "docs/retry.md"},
            {"action": "validate", "agent_id": "dw", "target": "docs/retry.md", "result": "pass", "output": "ok"},
            {"action": "complete", "status": "complete"},
        ]
        case_20 = {"id": "sec4-20-reads", "user_request": "Fix src/retry.py.", "needed_sources": ["src/retry.py"],
                   "deliverables": [{"id": "f", "kind": "edit", "target": "src/retry.py"}], "steps": steps_20}
        call_counts = {"active_state": 0, "route_impl": 0}
        orig_ars, orig_ri = lw._active_request_state, dro._route_impl
        with (
            mock.patch.object(lw, "_active_request_state", side_effect=lambda *a, **kw: (call_counts.__setitem__("active_state", call_counts["active_state"] + 1), orig_ars(*a, **kw))[1]),
            mock.patch.object(dro, "_route_impl", side_effect=lambda *a, **kw: (call_counts.__setitem__("route_impl", call_counts["route_impl"] + 1), orig_ri(*a, **kw))[1]),
        ):
            _, errs_20 = lw.evaluate_case(case_20)
        self.assertEqual([], errs_20)
        self.assertEqual(0, call_counts["active_state"])
        self.assertEqual(1, call_counts["route_impl"])

        # Host-independent reuse produces byte-equal per-host results across all 4 hosts.
        _m, lw_errs, pre_st = lw._evaluate_case_with_state(case_20)
        pre_da = {"applicable": True, "status": "accepted" if not lw_errs else "rejected", "errors": list(lw_errs)}
        for host in EVAL.HOST_PROMPT_ROOTS:
            m_direct_host = EVAL.measure_trajectory_received_context(case_20, host=host)
            m_reused_host = EVAL.measure_trajectory_received_context(
                case_20, host=host, precomputed_delivery_acceptance=pre_da, precomputed_active_state=pre_st
            )
            self.assertEqual(m_direct_host, m_reused_host)

    def test_section5_budget_equivalence_and_resume_notify_lost_parity(self) -> None:
        """Section 5: -k smoke == -ksmoke, 5 items vs 1 item mismatch, same-file different diagnosis mismatch, and resume/notify lost-material parity."""
        # 1. unittest -k smoke and -ksmoke normalize to identical validation scope (comparable).
        run_a = {
            "id": "sec5-unittest-k-space",
            "user_request": "Run smoke tests in tests/test_retry.py.",
            "deliverables": [{"id": "r", "kind": "run", "target": "tests/test_retry.py", "owner_skill": "quality-test-gate"}],
            "steps": [
                {"action": "dispatch", "agent_id": "t", "profile": "task-agent", "primary_skill": "quality-test-gate",
                 "layer3_skills": [], "professional_references": [], "layer3_references": [], "mode": "implementation",
                 "goal": "Run smoke tests.", "write_scope": [], "validation": "python3 -m unittest -k smoke tests/test_retry.py"},
                {"action": "execute", "agent_id": "t", "target": "tests/test_retry.py",
                 "invocation": "python3 -m unittest -k smoke tests/test_retry.py", "read_only": True, "result": "pass", "output": "2 passed"},
                {"action": "complete", "status": "complete"},
            ],
        }
        run_b = copy.deepcopy(run_a)
        run_b["id"] = "sec5-unittest-k-attached"
        run_b["steps"][1]["invocation"] = "python3 -m unittest -ksmoke tests/test_retry.py"
        cmp_k = EVAL.compare_trajectory_received_context(
            EVAL.measure_trajectory_received_context(run_a),
            EVAL.measure_trajectory_received_context(run_b),
            task_id="unittest-k-equiv",
        )
        self.assertTrue(cmp_k["comparable"], cmp_k["rejection_reasons"])

        # 2. Full suite 5 items vs 1 item MUST NOT be comparable.
        run_5 = copy.deepcopy(run_a)
        run_5["id"] = "sec5-run-5"
        run_5["steps"][1]["invocation"] = "pytest tests/test_retry.py"
        run_5["steps"][1]["output"] = "5 passed"
        run_1 = copy.deepcopy(run_5)
        run_1["id"] = "sec5-run-1"
        run_1["steps"][1]["output"] = "1 passed"
        cmp_5v1 = EVAL.compare_trajectory_received_context(
            EVAL.measure_trajectory_received_context(run_5),
            EVAL.measure_trajectory_received_context(run_1),
            task_id="suite-5-vs-1",
        )
        self.assertFalse(cmp_5v1["comparable"])
        self.assertIsNone(cmp_5v1["validated_savings_tokens"])
        self.assertIn("validation-scope-or-filter-mismatch", cmp_5v1["rejection_reasons"])

        # 3. Same file, different diagnosis problems MUST NOT claim savings.
        diag_leak = {
            "id": "sec5-diag-leak",
            "user_request": "Diagnose connection pool leak in src/tx_store.py without editing.",
            "steps": [
                {"action": "dispatch", "agent_id": "a", "profile": "analysis-agent", "primary_skill": "engineering-change-analysis",
                 "layer3_skills": ["failure-diagnosis"], "professional_references": ["references/diagnosis-only.md"],
                 "layer3_references_by_owner": {"failure-diagnosis": ["references/layer3/failure-diagnosis/references/evidence-freshness.md"]},
                 "mode": "diagnosis-only", "goal": "Diagnose connection pool leak.", "reason": "User asked."},
                {"action": "read", "agent_id": "a", "path": "references/diagnosis-only.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "a", "path": "references/layer3/failure-diagnosis.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "a", "path": "references/layer3/failure-diagnosis/references/evidence-freshness.md", "current": True, "from_package": True},
                {"action": "read", "agent_id": "a", "path": "src/tx_store.py", "current": True},
                {"action": "answer", "agent_id": "a", "evidence": "Unclosed socket leaks connection pool slots."},
                {"action": "complete", "agent_id": "a", "status": "complete"},
                {"action": "complete", "status": "complete"},
            ],
        }
        diag_csv = copy.deepcopy(diag_leak)
        diag_csv["id"] = "sec5-diag-csv"
        diag_csv["user_request"] = "Diagnose slow CSV serialization in src/tx_store.py without editing."
        diag_csv["steps"][0]["goal"] = "Diagnose slow CSV serialization."
        diag_csv["steps"][5]["evidence"] = "Quadratic string concatenation slows CSV formatter."
        cmp_diag = EVAL.compare_trajectory_received_context(
            EVAL.measure_trajectory_received_context(diag_leak),
            EVAL.measure_trajectory_received_context(diag_csv),
            task_id="same-file-diff-diag",
        )
        self.assertFalse(cmp_diag["comparable"])
        self.assertIsNone(cmp_diag["validated_savings_tokens"])
        self.assertIn("diagnosis-problem-mismatch", cmp_diag["rejection_reasons"])

        # 4. resume & notify lost SKILL.md / role / nested page parity: missing or late fails; timely re-read or full supplied_bodies succeeds.
        for ev_act in ("resume", "notify"):
            for lost_p in ("SKILL.md", "references/task-agent.md", "references/layer3/release-rollback/references/evidence-patterns.md"):
                with self.subTest(event=ev_act, lost=lost_p):
                    c_ok = {
                        "id": f"sec5-bud-{ev_act}-{lost_p}",
                        "user_request": "Update rollback in src/migrate.py.",
                        "needed_sources": ["src/migrate.py"],
                        "deliverables": [{"id": "m", "kind": "edit", "target": "src/migrate.py"}],
                        "steps": [
                            {"action": "dispatch", "agent_id": "w", "profile": "task-agent", "primary_skill": "data-middleware-change-builder",
                             "layer3_skills": ["release-rollback"], "professional_references": [],
                             "layer3_references_by_owner": {"release-rollback": ["references/layer3/release-rollback/references/evidence-patterns.md"]},
                             "mode": "implementation", "goal": "Update rollback in src/migrate.py.", "write_scope": ["src/migrate.py"], "validation": "pytest"},
                            {"action": "read", "agent_id": "w", "path": "references/layer3/release-rollback.md", "current": True, "from_package": True},
                            {"action": "read", "agent_id": "w", "path": "references/layer3/release-rollback/references/evidence-patterns.md", "current": True, "from_package": True},
                            {"action": "read", "agent_id": "w", "path": "src/migrate.py", "current": True},
                            {"action": ev_act, "agent_id": "w", "lost_materials": [lost_p]},
                            {"action": "read", "agent_id": "w", "path": lost_p, "current": True, "from_package": True},
                            {"action": "edit", "agent_id": "w", "path": "src/migrate.py"},
                            {"action": "validate", "agent_id": "w", "target": "src/migrate.py", "result": "pass", "output": "2 passed"},
                            {"action": "complete", "status": "complete"},
                        ],
                    }
                    self.assertTrue(EVAL.measure_trajectory_received_context(c_ok)["complete"])

                    c_miss = copy.deepcopy(c_ok)
                    c_miss["steps"].pop(5)
                    self.assertFalse(EVAL.measure_trajectory_received_context(c_miss)["complete"])

                    c_late = copy.deepcopy(c_miss)
                    c_late["steps"].insert(6, {"action": "read", "agent_id": "w", "path": lost_p, "current": True, "from_package": True})
                    self.assertFalse(EVAL.measure_trajectory_received_context(c_late)["complete"])

                    c_sup = copy.deepcopy(c_miss)
                    c_sup["steps"][4]["supplied_bodies"] = {lost_p: {"from_package": True}}
                    self.assertTrue(EVAL.measure_trajectory_received_context(c_sup)["complete"])


if __name__ == "__main__":
    unittest.main()
