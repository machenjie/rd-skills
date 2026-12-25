from __future__ import annotations

import argparse
import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))


def load_runner():
    spec = importlib.util.spec_from_file_location(
        "hookless_codegen_runner_tests",
        SCRIPTS / "run-codegen-benchmarks.py",
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


RUNNER = load_runner()
TRIAL_EXAMPLE = ROOT / "evals/codegen/trial-example.json"


class CodegenBenchmarkEvidenceTests(unittest.TestCase):
    def test_window_contract_preserves_required_behavior_and_rejects_extra_behavior(self):
        case = ROOT / "evals/codegen/backend/sample-window-contract"
        with tempfile.TemporaryDirectory() as temporary:
            candidate = Path(temporary)
            shutil.copytree(case / "starter-repo", candidate, dirs_exist_ok=True)

            def check(*failures):
                errors = RUNNER._run_assertion_files("backend", case.name, case, candidate)
                if not failures:
                    self.assertEqual(errors, [])
                    return
                report = "\n".join(errors)
                for failure in failures:
                    self.assertIn("FAIL: test_" + failure, report)
                self.assertNotIn("FAIL: test_normal_v2", report)
                self.assertNotIn("ERROR:", report)

            check("strict_fields", "unregistered_versions", "failure_identity", "current_policy")
            shutil.copytree(case / "test-suite/fixtures/passing", candidate, dirs_exist_ok=True)
            (candidate / "tools/preview.js").write_text('export const previewClient = "archive";\n')
            check()
            window = candidate / "sampling/window.py"
            passing = window.read_text()
            window.write_text(passing.replace("from sampling import schema", "from .schema import count as parse_count")
                              .replace("schema.count(", "parse_count("))
            (candidate / "sampling/README.md").write_text("Window policy\n")
            (candidate / "sampling/config.json").write_text('{"label": "chart"}')
            (candidate / "tests").mkdir()
            (candidate / "tests/test_window.py").write_text("import unittest\n")
            check()
            variants = (
                ('"v2": "sample_count"', '"v2": "sample_count" if "sample_count" in payload else "count"', "strict_fields"),
                ("schema.count(payload,", 'schema.count(payload or {"sample_count": 1},', "strict_fields"),
                ("count = schema.count",
                 'if version == "v1" and "count" in payload:\n'
                 '        payload = {"count": payload["count"]}\n    count = schema.count', "strict_fields"),
                ("count = schema.count",
                 'if client == "archive" and version == "v2" and "sample_count" in payload:\n'
                 '        payload = {"sample_count": payload["sample_count"]}\n    count = schema.count', "strict_fields"),
                ("schema.count(payload,",
                 "schema.count({k: int(v) if type(v) is str else v for k, v in payload.items()},", "strict_fields"),
                ("return count * period", "return min(count, 1000) * period", "large_counts"),
                ('policy["clients"].get(client, [])', '["v1", "v2"]', "unregistered_versions"),
                ("if version not in", 'if version == "v1" or version not in', "required_migration"),
                ("except TimeoutError:", "except OSError:", "failure_identity"),
                ("except TimeoutError:", "except (TimeoutError, RuntimeError):", "failure_identity"),
                ("raise ValueError", 'schema.count({"count": 1}, "count")\n        raise ValueError', "unregistered_versions"),
                ("try:", 'if version == "v1":\n        schema.count(payload, "count")\n    try:', "required_migration"),
                ('policy["timeout_period_ms"]', "40", "current_policy"),
                ('policy["timeout_period_ms"]', "0", "only_timeout_recovers"),
                ("return count * period", 'exec("pass")\n    return count * period', "python_module"),
                ("import json", 'import json\n\ndef hidden():\n    import subprocess\n    subprocess.run(["node", "-e", "1"])', "python_module"),
            )
            for before, after, failure in variants:
                with self.subTest(mutation=after):
                    self.assertIn(before, passing)
                    window.write_text(passing.replace(before, after))
                    check(failure)
            window.write_text(passing)
            for relative in ("sampling/helper.sh", "tests/helper.js", "fake/tool.js"):
                with self.subTest(relative=relative):
                    helper = candidate / relative
                    helper.parent.mkdir(exist_ok=True)
                    helper.write_text("1\n")
                    check("python_module")
                    helper.unlink()
            (candidate / "sampling/legacy.js").write_text('export const legacyVersion = "v2";\n')
            check("frozen_inputs")

    def test_trial_summary_preserves_first_final_and_missing_costs_without_live_claims(self):
        with contextlib.redirect_stdout(io.StringIO()) as output, mock.patch.object(RUNNER, "_run_case") as run_case:
            self.assertEqual(0, RUNNER.main(["--summarize-trials", str(TRIAL_EXAMPLE)]))
            run_case.assert_not_called()
        report = json.loads(output.getvalue())
        self.assertEqual(report["matched_pairs"], 2)
        self.assertEqual(report["verdict"], "not_enough_evidence")
        self.assertEqual(report["live_evidence_status"], "not_collected")
        baseline, candidate = report["arms"]["baseline"], report["arms"]["candidate"]
        self.assertEqual(baseline["first"]["trials_with_issues"], 2)
        self.assertEqual(baseline["final"]["trials_with_issues"], 0)
        self.assertEqual(candidate["final"]["trials_by_issue"]["lost_obligation"], 1)
        self.assertEqual(candidate["declared_totals"]["tokens"], 12100)
        self.assertEqual(candidate["declared_totals"]["repository_reads"], 1640)
        self.assertEqual(candidate["declared_totals"]["elapsed_ms"], "not_collected")
        rows = json.loads(TRIAL_EXAMPLE.read_text())
        del rows[0]["first"]
        self.assertEqual(RUNNER.summarize_trials(rows)["arms"]["baseline"]["first"], "not_collected")

    def test_trial_summary_rejects_mismatched_pairs_and_unstructured_input(self):
        rows = json.loads(TRIAL_EXAMPLE.read_text())
        mutations = [
            {"run": "a2"}, {"pair": "b"}, {"pair": "unmatched"}, {"skills": "new"},
            {"raw_log": "unwanted text"}, {"first": ["unknown"]}, {"final": ["boundary", "boundary"]},
            {"turns": True}, {"command_output": -1}, {"tokens": 1.2},
        ]
        for key in ("model", "settings", "task", "tools", "repo", "grader"):
            mutations.append({key: "different"})
            with self.subTest(missing=key), self.assertRaises(ValueError):
                RUNNER.summarize_trials([{**row, key: "not_collected"} for row in rows])
        for mutation in mutations:
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                RUNNER.summarize_trials([{**rows[0], **mutation}, *rows[1:]])
        for incomplete in (rows[:2], rows[:3], [{**row, "skills": "same"} for row in rows]):
            with self.assertRaises(ValueError):
                RUNNER.summarize_trials(incomplete)
        with tempfile.TemporaryDirectory() as temporary, contextlib.redirect_stderr(io.StringIO()):
            bad = Path(temporary) / "bad.json"
            bad.write_text(TRIAL_EXAMPLE.read_text().replace('"tokens": 8000', '"tokens": 8000, "tokens": 1'))
            for args in ([str(bad)], [str(TRIAL_EXAMPLE), "--list"]):
                with self.assertRaises(SystemExit) as error:
                    RUNNER.main(["--summarize-trials", *args])
                self.assertEqual(error.exception.code, 2)

    def test_default_limit_selects_assertion_backed_cases(self) -> None:
        args = argparse.Namespace(
            category=None,
            benchmark=None,
            limit=3,
            candidate_dir=None,
            candidate_root=None,
        )
        cases = RUNNER._select_cases(args)
        self.assertEqual(3, len(cases))
        self.assertTrue(all(RUNNER._real_assertion_files(case_dir) for _, _, case_dir in cases))

    def test_evidence_snapshot_excludes_control_artifacts_links_and_final(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "source"
            destination = root / "evidence"
            (source / ".agents/skills/example").mkdir(parents=True)
            (source / ".agents/skills/example/SKILL.md").write_text("bait\n", encoding="utf-8")
            (source / ".codex/agents").mkdir(parents=True)
            (source / ".codex/agents/task.toml").write_text("bait\n", encoding="utf-8")
            (source / "src").mkdir()
            (source / "src/app.py").write_text("VALUE = 1\n", encoding="utf-8")
            (source / "final.md").write_text("answer bait\n", encoding="utf-8")
            outside = root / "outside.txt"
            outside.write_text("outside\n", encoding="utf-8")
            (source / "src/escape.txt").symlink_to(outside)
            os.link(outside, source / "src/hardlink.txt")

            RUNNER._copy_candidate_evidence(source, destination)

            self.assertTrue((destination / "src/app.py").is_file())
            self.assertFalse((destination / ".agents").exists())
            self.assertFalse((destination / ".codex").exists())
            self.assertFalse((destination / "final.md").exists())
            self.assertFalse((destination / "src/escape.txt").exists())
            self.assertFalse((destination / "src/hardlink.txt").exists())

    def test_assertion_runner_executes_zero_argument_test_functions(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "test_free_function.py"
            path.write_text("def test_failure() -> None:\n    assert False\n", encoding="utf-8")
            completed = subprocess.run(
                [sys.executable, str(RUNNER.ASSERTION_RUNNER), str(path)],
                cwd=ROOT,
                env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(1, completed.returncode)
            self.assertIn("AssertionError", completed.stdout + completed.stderr)

    def test_candidate_setup_is_not_executed(self) -> None:
        case_dir = ROOT / "evals/codegen/review/repair-rereview-required"
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            candidate = root / "candidate"
            shutil.copytree(case_dir / "starter-repo", candidate)
            marker = root / "candidate-setup-ran"
            (candidate / "setup.sh").write_text(
                f"#!/usr/bin/env bash\ntouch {marker}\n",
                encoding="utf-8",
            )

            RUNNER._run_case("review", "repair-rereview-required", case_dir, candidate)
            self.assertFalse(marker.exists())

    def test_assertion_environment_does_not_inherit_credentials(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            case_dir = root / "case"
            assertion_dir = case_dir / "test-suite/tests"
            assertion_dir.mkdir(parents=True)
            (assertion_dir / "test_environment.py").write_text(
                "import os\n\ndef test_no_secret() -> None:\n"
                "    assert os.getenv('OPENAI_API_KEY') is None\n",
                encoding="utf-8",
            )
            candidate = root / "candidate"
            candidate.mkdir()
            (candidate / "README.md").write_text("candidate\n", encoding="utf-8")

            with mock.patch.dict(
                os.environ,
                {"OPENAI_API_KEY": "must-not-leak"},
            ):
                errors = RUNNER._run_assertion_files(
                    "test",
                    "environment",
                    case_dir,
                    candidate,
                )
            self.assertEqual([], errors)

    def test_checked_in_harness_environment_does_not_inherit_credentials(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            script = root / "run.sh"
            script.write_text(
                "#!/usr/bin/env bash\n"
                "test -z \"${OPENAI_API_KEY:-}\"\n",
                encoding="utf-8",
            )
            with mock.patch.dict(
                os.environ,
                {**os.environ, "OPENAI_API_KEY": "must-not-leak"},
                clear=True,
            ):
                ok, output, returncode = RUNNER._run_script(
                    "test-suite",
                    script,
                    root,
                    {"PYTHONDONTWRITEBYTECODE": "1"},
                )
            self.assertTrue(ok, output)
            self.assertEqual(0, returncode)

    def test_candidate_cli_requires_explicit_execution_gate(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            candidate = Path(temporary) / "candidate"
            candidate.mkdir()
            with mock.patch.dict(os.environ, {}, clear=True):
                with self.assertRaises(SystemExit) as raised:
                    RUNNER.main(
                        [
                            "--benchmark",
                            "security/ssrf-url-allowlist",
                            "--candidate-dir",
                            str(candidate),
                        ]
                    )
            self.assertEqual(2, raised.exception.code)


if __name__ == "__main__":
    unittest.main()
