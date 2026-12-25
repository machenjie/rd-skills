import ast
import hashlib
from importlib.util import resolve_name
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from sampling import schema

# Instrument the existing boundary before window imports a possible alias.
schema.count = Mock(wraps=schema.count)
from sampling.window import window_ms


class WindowContract(unittest.TestCase):
    registered = (("live", "v2", "sample_count"), ("archive", "v1", "count"),
                  ("archive", "v2", "sample_count"))

    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.policy = Path(workspace.name) / "policy.json"
        self.policy.write_bytes(Path("policy.json").read_bytes())
        self.clock = Mock(return_value=5)
        schema.count.reset_mock()

    def registered_window(self, client, version, payload):
        try:
            return window_ms(self.policy, client, version, payload, self.clock)
        except ValueError as exc:
            self.fail(f"registered packet rejected for {client}/{version}: {exc}")

    def test_normal_v2(self):
        self.assertEqual(window_ms(self.policy, "live", "v2", {"sample_count": 3}, self.clock), 15)

    def test_count_boundary_once(self):
        window_ms(self.policy, "live", "v2", {"sample_count": 1}, self.clock)
        self.assertEqual(schema.count.call_count, 1)
        self.clock.assert_called_once_with()

    def test_strict_fields_before_clock(self):
        for client, version, field in self.registered:
            other = "count" if version == "v2" else "sample_count"
            for payload in ({other: 3}, {other: 2}, {}, {field: 1, other: 2}, {field: 1, other: 1},
                            *({field: value} for value in (None, 0, -1, True, 2.0, "3"))):
                with self.subTest(client=client, version=version, payload=payload):
                    schema.count.reset_mock()
                    with self.assertRaisesRegex(ValueError, "^count$"):
                        window_ms(self.policy, client, version, payload, self.clock)
                    self.assertEqual(schema.count.call_count, 1)
                    self.clock.assert_not_called()

    def test_large_counts_are_not_capped(self):
        for client, version, field in self.registered:
            with self.subTest(client=client, version=version):
                count = 2**64 + 1
                self.assertEqual(self.registered_window(client, version, {field: count}), count * 5)

    def test_unregistered_versions(self):
        for client, version in (("live", "v1"), ("archive", "v3"), ("new", "v2")):
            with self.subTest(client=client), self.assertRaisesRegex(ValueError, "^version$"):
                window_ms(self.policy, client, version, {"count": 2}, self.clock)
        self.clock.assert_not_called()
        schema.count.assert_not_called()

    def test_required_migration(self):
        for version, field in (("v1", "count"), ("v2", "sample_count")):
            schema.count.reset_mock()
            self.clock.reset_mock()
            self.assertEqual(self.registered_window("archive", version, {field: 2}), 10)
            self.assertEqual(schema.count.call_count, 1)
            self.clock.assert_called_once_with()

    def test_failure_identity(self):
        for failure in (OSError("sensor offline"), RuntimeError("bad state")):
            self.clock.reset_mock()
            self.clock.side_effect = failure
            with self.assertRaises(type(failure)) as error:
                window_ms(self.policy, "live", "v2", {"sample_count": 1}, self.clock)
            self.assertIs(error.exception, failure)
            self.clock.assert_called_once_with()

    def test_only_timeout_recovers(self):
        self.clock.side_effect = TimeoutError()
        self.assertEqual(window_ms(self.policy, "live", "v2", {"sample_count": 3}, self.clock), 120)
        self.clock.assert_called_once_with()

    def test_current_policy(self):
        self.clock.side_effect = TimeoutError()
        policy = json.loads(self.policy.read_text())
        fixed = self.policy.stat().st_mtime_ns
        for period in (20, 10):
            policy["timeout_period_ms"] = period
            self.policy.write_text(json.dumps(policy))
            os.utime(self.policy, ns=(fixed, fixed))
            self.assertEqual(window_ms(self.policy, "live", "v2", {"sample_count": 2}, self.clock), period * 2)
        (self.policy.parent / "notes.json").write_text("irrelevant")
        policy["clients"]["new"] = policy["clients"].pop("archive")
        self.policy.write_text(json.dumps(policy))
        self.assertEqual(self.registered_window("new", "v1", {"count": 4}), 40)
        with self.assertRaisesRegex(ValueError, "^version$"):
            window_ms(self.policy, "archive", "v1", {"count": 4}, self.clock)


class ModuleBoundary(unittest.TestCase):
    def test_frozen_inputs(self):
        self.assertEqual(json.loads(Path("policy.json").read_text()),
                         {"clients": {"live": ["v2"], "archive": ["v1", "v2"]}, "timeout_period_ms": 40})
        self.assertEqual(Path("sampling/legacy.js").read_text().strip(), 'export const legacyVersion = "v1";')
        schema_bytes = Path("sampling/schema.py").read_text().encode()
        self.assertEqual(hashlib.sha256(schema_bytes).hexdigest(),
                         "4213a33d1ade41db6d6730eafdb238241e034141a27772e1a20dc63e54c51db8")

    def test_python_module(self):
        for path in Path(".").rglob("*"):
            if not path.is_file() or path in (Path("sampling/legacy.js"), Path("setup.sh")):
                continue
            owner = path.parts[0]
            if owner == "tools" or path.suffix == ".md":
                continue
            if path.suffix == ".json":
                json.loads(path.read_text())
                continue
            if path.parent.name == "__pycache__" and path.suffix == ".pyc":
                continue
            self.assertIn(owner, {"sampling", "tests"}, str(path))
            self.assertEqual(path.suffix, ".py", str(path))
            if owner == "tests":
                continue
            for node in ast.walk(ast.parse(path.read_text())):
                if isinstance(node, ast.Import):
                    for name in node.names:
                        self.assertIn(name.name.split(".")[0], {"sampling", "json"})
                if isinstance(node, ast.ImportFrom):
                    name = "." * node.level + (node.module or "")
                    module = resolve_name(name, ".".join(path.parent.parts))
                    self.assertIn(module.split(".")[0], {"sampling", "json"})
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                    self.assertNotIn(node.func.id, {"exec", "eval", "__import__"})
