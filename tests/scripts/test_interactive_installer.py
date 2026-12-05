from __future__ import annotations

import io
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "installers"))
import interactive
import terminal_menu


class InteractiveInstallerTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.project = Path(temporary.name) / "a project"
        self.project.mkdir()

    def run_menu(self, action, replies, *, found=(), fail=None, statuses=None):
        stdout = io.StringIO()
        stderr = io.StringIO()

        def run(argv, **kwargs):
            self.assertEqual(sys.executable, argv[0])
            self.assertEqual(ROOT, kwargs["cwd"])
            result = 17 if tuple(argv[1:3]) == fail else 0
            return subprocess.CompletedProcess(argv, result)

        with (
            mock.patch.object(sys, "argv", ["interactive.py", action]),
            mock.patch.object(Path, "cwd", return_value=self.project),
            mock.patch("builtins.input", side_effect=replies),
            mock.patch.object(interactive.shutil, "which", side_effect=lambda name: name if name in found else None),
            mock.patch.object(interactive, "uninstall_status", side_effect=statuses),
            mock.patch.object(interactive.subprocess, "run", side_effect=run) as runner,
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            code = interactive.main()
        commands = [call.args[0][1:] for call in runner.call_args_list]
        return code, commands, stdout.getvalue(), stderr.getvalue()

    def test_enter_installs_all_detected_clients_globally_in_phase_order(self) -> None:
        code, commands, output, _ = self.run_menu("install", ["", ""], found={"agy", "codex"})
        self.assertEqual(0, code)
        self.assertIn("[x] Codex (codex found on PATH)", output)
        self.assertIn("[x] Antigravity CLI (agy found on PATH)", output)
        self.assertIn("[ ] Claude Code (claude not found on PATH)", output)
        material = [command for command in commands if "--dry-run" not in command]
        self.assertEqual(
            [
                ["scripts/build.py"],
                ["installers/uninstall.py", "--agent", "codex", "--scope", "user"],
                ["installers/uninstall.py", "--agent", "antigravity", "--scope", "user"],
                ["installers/install.py", "--agent", "codex", "--scope", "user"],
                ["installers/install.py", "--agent", "antigravity", "--scope", "user"],
            ],
            material,
        )

    def test_project_menu_can_remove_detected_and_add_undetected_client(self) -> None:
        code, commands, output, _ = self.run_menu("install", ["2", "9", "1, 2", ""], found={"codex"})
        self.assertEqual(0, code)
        self.assertIn("Use the client numbers shown above", output)
        self.assertIn("[x] Claude Code (claude not found on PATH)", output)
        self.assertEqual(
            ["installers/install.py", "--agent", "claude", "--scope", "project", "--target", str(self.project)],
            commands[-1],
        )
        self.assertTrue(all("codex" not in command for command in commands))

    def test_no_selection_or_cancellation_starts_no_commands(self) -> None:
        for replies, expected_code in ((["", "none", ""], 0), (["", "q"], 0), (["q"], 0), (["", EOFError], 130)):
            with self.subTest(replies=replies):
                code, commands, _, _ = self.run_menu("install", replies, found={"codex"})
                self.assertEqual(expected_code, code)
                self.assertEqual([], commands)

    def test_uninstall_defaults_to_managed_clients_without_building(self) -> None:
        def installed(agent, scope, target):
            self.assertEqual("user", scope)
            self.assertIsNone(target)
            return (True, "rd-skills installed") if agent == "cline" else (False, "not installed")

        code, commands, output, _ = self.run_menu("uninstall", ["", ""], statuses=installed)
        self.assertEqual(0, code)
        self.assertIn("[x] Cline (Skills only) (rd-skills installed)", output)
        self.assertEqual(
            [
                ["installers/uninstall.py", "--agent", "cline", "--scope", "user", "--dry-run"],
                ["installers/uninstall.py", "--agent", "cline", "--scope", "user"],
            ],
            commands,
        )

    def test_failed_build_prevents_all_removals(self) -> None:
        code, commands, _, error = self.run_menu("install", ["", "all", ""], fail=("scripts/build.py",))
        self.assertEqual(17, code)
        self.assertEqual([["scripts/build.py"]], commands)
        self.assertIn("Install stopped", error)

    def test_failed_removal_preview_prevents_all_material_mutations(self) -> None:
        code, commands, _, _ = self.run_menu("install", ["", ""], found={"codex", "claude"},
                                              fail=("installers/uninstall.py", "--agent"))
        self.assertEqual(17, code)
        self.assertEqual([["scripts/build.py"]], [command for command in commands if "--dry-run" not in command])

    def test_single_shared_owner_previews_install_before_removal(self) -> None:
        code, commands, _, _ = self.run_menu("install", ["2", ""], found={"codex"},
                                              fail=("installers/install.py", "--agent"))
        self.assertEqual(17, code)
        self.assertEqual("--dry-run", commands[-1][-1])
        self.assertEqual([["scripts/build.py"]], [command for command in commands if "--dry-run" not in command])

    def test_shared_pair_removes_both_before_joining_any_existing_peer(self) -> None:
        with (
            mock.patch.object(interactive, "preview_last_shared_project_removal") as removal_preview,
            mock.patch.object(interactive, "preview_shared_project_reinstall") as install_preview,
        ):
            code, commands, _, _ = self.run_menu("install", ["2", ""], found={"codex", "agy"})
        self.assertEqual(0, code)
        previews = [command[0] for command in commands if "--dry-run" in command]
        self.assertEqual(["installers/uninstall.py"], previews)
        removal_preview.assert_called_once_with("codex", self.project)
        self.assertEqual(
            [mock.call("codex", self.project), mock.call("antigravity", self.project)],
            install_preview.call_args_list,
        )
        self.assertEqual(
            [
                ("uninstall.py", "antigravity"),
                ("uninstall.py", "codex"),
                ("install.py", "codex"),
                ("install.py", "antigravity"),
            ],
            [(Path(command[0]).name, command[2]) for command in commands[1:] if "--dry-run" not in command],
        )

    def test_native_launchers_keep_callers_project_with_spaces_and_pass_exit_code(self) -> None:
        checkout = self.project.parent / "rd skills"
        (checkout / "installers").mkdir(parents=True)
        (checkout / "installers/interactive.py").write_text(
            "import json, pathlib, sys\n"
            "print(json.dumps([str(pathlib.Path.cwd()), *sys.argv[1:]]))\n"
            "raise SystemExit(17)\n",
            encoding="utf-8",
        )
        extension = "bat" if os.name == "nt" else "sh"
        for action in ("install", "uninstall"):
            with self.subTest(action=action):
                name = f"{action}.{extension}"
                launcher = checkout / name
                shutil.copy2(ROOT / name, launcher)
                completed = subprocess.run(
                    [str(launcher)], cwd=self.project, shell=os.name == "nt",
                    capture_output=True, text=True, check=False, timeout=30,
                )
                self.assertEqual(17, completed.returncode, completed.stderr)
                current_directory, observed_action = json.loads(completed.stdout)
                self.assertEqual(self.project.resolve(), Path(current_directory).resolve())
                self.assertEqual(action, observed_action)

    def test_windows_console_key_codes(self) -> None:
        for raw, expected in (("\xe0H", "up"), ("\x00P", "down"), (" ", "space"), ("\r", "enter"), ("\x1b", "escape")):
            with self.subTest(key=repr(raw)):
                self.assertEqual(expected, terminal_menu._windows_key(iter(raw).__next__))

    @contextmanager
    def _pty_menu(self, term="xterm"):
        import fcntl
        import pty
        import select
        import struct
        import termios

        self.project = self.project / ("long project directory " * 5).rstrip()
        self.project.mkdir()
        master, slave = pty.openpty()

        def resize(rows, columns):
            fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", rows, columns, 0, 0))

        resize(24, 76)
        initial_mode = termios.tcgetattr(slave)
        driver = (
            f"import json, sys\nsys.path.insert(0, {str(ROOT / 'installers')!r})\n"
            "import interactive\n"
            "interactive.shutil.which = lambda name: name if name == 'codex' else None\n"
            "def apply(action, scope, target, clients):\n"
            "    print('APPLY ' + json.dumps([action, scope, str(target), clients]))\n"
            "interactive.apply = apply\n"
            "raise SystemExit(interactive.main())\n"
        )
        env = {**os.environ, "TERM": term}
        env.pop("COLUMNS", None)
        env.pop("LINES", None)
        try:
            child = subprocess.Popen(
                [sys.executable, "-c", driver, "install"], cwd=self.project,
                stdin=slave, stdout=slave, stderr=slave, env=env,
            )
            try:
                def expect(needle):
                    deadline = time.monotonic() + 10
                    output = b""
                    while needle not in output:
                        remaining = deadline - time.monotonic()
                        if remaining <= 0 or not select.select([master], [], [], remaining)[0]:
                            self.fail(f"missing {needle!r} in terminal output {output!r}")
                        output += os.read(master, 4096)
                    return output

                def finish(code):
                    self.assertEqual(code, child.wait(timeout=10))
                    self.assertEqual(initial_mode, termios.tcgetattr(slave))

                yield expect, lambda data: os.write(master, data), resize, child, finish
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait(timeout=10)
        finally:
            os.close(master)
            os.close(slave)

    @unittest.skipUnless(os.name == "posix", "requires native POSIX PTY")
    def test_terminal_arrows_toggle_and_confirm_after_resize(self) -> None:
        with self._pty_menu() as (expect, send, resize, _, finish):
            expect(b"> Global for this user")
            send(b"\x1b[B")
            expect(b"> Current project")
            resize(10, 42)
            send(b"\x1bOA")
            expect(b"> Global for this user")
            send(b"\x1bOB\r")
            expect(b"> [x] Codex")
            send(b" ")
            expect(b"> [ ] Codex")
            send(b" ")
            expect(b"> [x] Codex")
            send(b"\x1b[B ")
            expect(b"> [x] Claude Code")
            send(b"\x1b[A \r")
            payload = json.dumps(["install", "project", str(self.project.resolve()), ["claude"]]).encode()
            output = expect(b"APPLY " + payload)
            self.assertIn(b"\x1b[?1049l", output)
            finish(0)

    @unittest.skipUnless(os.name == "posix", "requires native POSIX PTY")
    def test_terminal_cancel_and_interrupt_restore_mode_before_any_build(self) -> None:
        for step, interrupt in (("scope", False), ("clients", False), ("clients", True)):
            with self.subTest(step=step, interrupted=interrupt):
                with self._pty_menu() as (expect, send, _, child, finish):
                    expect(b"> Global for this user")
                    if step == "clients":
                        send(b"\r")
                        expect(b"> [x] Codex")
                    if interrupt:
                        child.send_signal(signal.SIGINT)
                    else:
                        send(b"\x1b")
                    output = expect(b"Cancelled. No files changed.")
                    self.assertIn(b"\x1b[?1049l", output)
                    self.assertNotIn(b"APPLY ", output)
                    finish(130 if interrupt else 0)

    @unittest.skipUnless(os.name == "posix", "requires native POSIX PTY")
    def test_linux_console_without_alternate_screen_uses_inline_keyboard_menu(self) -> None:
        with self._pty_menu(term="linux") as (expect, send, resize, _, finish):
            output = expect(b"> Global for this user")
            self.assertNotIn(b"\x1b[?1049h", output)
            send(b"\x1b[B\r")
            expect(b"> [x] Codex")
            send(b" ")
            expect(b"> [ ] Codex")
            resize(8, 52)
            send(b"\x1b[B")
            expect(b"> [ ] Claude Code")
            send(b"\x1b")
            output = expect(b"Cancelled. No files changed.")
            self.assertIn(b"\x1b[?25h", output)
            self.assertNotIn(b"APPLY ", output)
            finish(0)


if __name__ == "__main__":
    unittest.main()
