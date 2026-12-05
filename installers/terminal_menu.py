"""Arrow-key menus on terminals with reversible cursor controls."""

from __future__ import annotations

import os
import shutil
import sys
import time
import unicodedata
from collections.abc import Callable, Iterator
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass


KEYS = {"\r": "enter", "\n": "enter", " ": "space", "\x1b": "escape"}
ARROWS = {"A": "up", "B": "down"}


@dataclass(frozen=True)
class _Console:
    get_key: Callable[[], str]
    enter: str
    leave: str
    clear: str
    erase_rows: Callable[[int], str] | None = None


def _posix_key(descriptor: int) -> str:
    import select

    def read() -> str:
        byte = os.read(descriptor, 1)
        if not byte:
            raise EOFError
        return byte.decode("latin-1")

    character = read()
    if character != "\x1b":
        return KEYS.get(character, "")
    # Escape is also the first byte of a cursor-key sequence.
    if not select.select([descriptor], [], [], 0.06)[0] or read() not in {"[", "O"}:
        return "escape"
    if not select.select([descriptor], [], [], 0.06)[0]:
        return "escape"
    return ARROWS.get(read(), "")


def _windows_key(read: Callable[[], str]) -> str:
    character = read()
    if character in ("\x00", "\xe0"):
        return {"H": "up", "P": "down"}.get(read(), "")
    return KEYS.get(character, "")


def _posix_menu(stack: ExitStack) -> _Console | None:
    try:
        import curses
        import termios
        import tty
    except ImportError:
        return None

    input_fd = sys.stdin.fileno()
    try:
        curses.setupterm(fd=sys.stdout.fileno())
        enter, leave, clear, hide, show = (
            curses.tigetstr(name) for name in ("smcup", "rmcup", "clear", "civis", "cnorm")
        )
        # Only hide the cursor when the terminal advertises how to show it again.
        if not (hide and show):
            hide = show = b""
        if not clear:
            return None
        get_key = lambda: _posix_key(input_fd)
        if enter and leave:
            console = _Console(get_key, (enter + hide).decode("ascii"),
                               (show + leave).decode("ascii"), clear.decode("ascii"))
        else:
            cursor_up = curses.tigetstr("cuu")
            erase_below = curses.tigetstr("ed")
            if not (cursor_up and erase_below):
                return None

            def erase_rows(rows: int) -> str:
                move = curses.tparm(cursor_up, rows) if rows else b""
                return "\r" + (move + erase_below).decode("ascii")

            console = _Console(get_key, hide.decode("ascii"), show.decode("ascii"),
                               clear.decode("ascii"), erase_rows)
        mode = termios.tcgetattr(input_fd)
        stack.callback(termios.tcsetattr, input_fd, termios.TCSAFLUSH, mode)
        tty.setcbreak(input_fd, termios.TCSANOW)
    except (curses.error, termios.error, UnicodeError, OSError):
        return None
    return console


def _windows_menu(stack: ExitStack) -> _Console | None:
    import ctypes
    import msvcrt
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetStdHandle.argtypes = (wintypes.DWORD,)
    kernel.GetStdHandle.restype = wintypes.HANDLE
    kernel.GetConsoleMode.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
    kernel.GetConsoleMode.restype = wintypes.BOOL
    kernel.SetConsoleMode.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    kernel.SetConsoleMode.restype = wintypes.BOOL
    console = kernel.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
    mode = wintypes.DWORD()
    if not kernel.GetConsoleMode(console, ctypes.byref(mode)):
        return None
    stack.callback(kernel.SetConsoleMode, console, mode.value)
    if not kernel.SetConsoleMode(console, mode.value | 0x0005):  # processed output and VT processing
        return None

    def read_key() -> str:
        # Keep Python responsive to Ctrl-C while the console has no pending key.
        while not msvcrt.kbhit():
            time.sleep(0.02)
        return _windows_key(msvcrt.getwch)

    return _Console(read_key, "\x1b[?1049h\x1b[?25l", "\x1b[?25h\x1b[?1049l", "\x1b[2J\x1b[H")


def _clip(line: str, limit: int) -> str:
    result = []
    length = 0
    for character in line:
        if not character.isprintable():
            character = "?"
        width = 1
        if unicodedata.combining(character):
            width = 0
        elif unicodedata.east_asian_width(character) in {"F", "W"}:
            width = 2
        if length + width > limit:
            break
        result.append(character)
        length += width
    return "".join(result)


class TerminalMenu:
    def __init__(self, console: _Console) -> None:
        self.console = console
        self.previous_size: os.terminal_size | None = None
        self.previous_rows = 0

    def _erase(self, size: os.terminal_size) -> str:
        if self.console.erase_rows is None:
            return self.console.clear
        if self.previous_size is None:
            return ""
        if size != self.previous_size:
            # Resizing may reflow the previous inline rows. Reset the viewport.
            return self.console.clear
        return self.console.erase_rows(self.previous_rows - 1)

    def choose(
        self,
        heading: str,
        options: list[str],
        *,
        context: str,
        selected: set[int] | None = None,
    ) -> int | None:
        """Return the focused index on Enter, updating checkboxes when supplied."""
        focus = 0
        while True:
            size = shutil.get_terminal_size((80, 24))
            columns, rows = size
            help_line = "Up/Down Move | Enter OK | Esc Cancel"
            if selected is not None:
                help_line = "Up/Down | Space Toggle | Enter OK | Esc"
            visible = max(1, rows - 4)
            start = max(0, min(focus - visible // 2, len(options) - visible))
            lines = [heading, context]
            for index in range(start, min(start + visible, len(options))):
                mark = ">" if index == focus else " "
                check = ""
                if selected is not None:
                    check = "[x] " if index in selected else "[ ] "
                lines.append(f"{mark} {check}{options[index]}")
            lines.append(help_line)
            sys.stdout.write(self._erase(size) + "\n".join(_clip(line, max(1, columns - 1)) for line in lines))
            sys.stdout.flush()
            self.previous_size = size
            self.previous_rows = len(lines)

            key = self.console.get_key()
            if key == "escape":
                return None
            if key == "enter":
                return focus
            if key == "up":
                focus = (focus - 1) % len(options)
            elif key == "down":
                focus = (focus + 1) % len(options)
            elif key == "space" and selected is not None:
                selected.symmetric_difference_update({focus})

    def close(self) -> None:
        erase = "" if self.console.erase_rows is None else self._erase(shutil.get_terminal_size((80, 24)))
        sys.stdout.write(erase + self.console.leave)
        sys.stdout.flush()


@contextmanager
def open_terminal_menu() -> Iterator[TerminalMenu | None]:
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        yield None
        return
    with ExitStack() as stack:
        setup = _windows_menu(stack) if os.name == "nt" else _posix_menu(stack)
        if setup is None:
            yield None
            return
        menu = TerminalMenu(setup)
        try:
            sys.stdout.write(setup.enter)
            sys.stdout.flush()
            yield menu
        finally:
            menu.close()
