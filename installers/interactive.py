#!/usr/bin/env python3
"""Choose local client targets and invoke the existing build and installers."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from changeforge_install import (
    ROOT,
    SHARED_PROJECT_AGENTS,
    InstallError,
    classify_installed_manifest,
    cleanup_legacy_residue,
    project_owners,
    read_manifest,
    resolve_targets,
)
from install import preview_shared_project_reinstall
from terminal_menu import TerminalMenu, open_terminal_menu
from uninstall import preview_last_shared_project_removal


CLIENTS = {
    "codex": ("Codex", "codex"),
    "claude": ("Claude Code", "claude"),
    "copilot": ("GitHub Copilot CLI", "copilot"),
    "antigravity": ("Antigravity CLI", "agy"),
    "cline": ("Cline (Skills only)", "cline"),
}


def choose_scope(project: Path, menu: TerminalMenu | None) -> str | None:
    if menu is not None:
        choice = menu.choose(
            "rd-skills  |  1/2  Choose a scope",
            ["Global for this user (default)", "Current project"],
            context=f"Current directory: {project}",
        )
        return ("user", "project")[choice] if choice is not None else None
    print("\n[1/2] Choose a scope")
    print(f"  1. Global for this user ({Path.home()}) [default]")
    print(f"  2. Current project ({project})")
    while True:
        choice = input("Scope [1/2, Enter for global, q to cancel]: ").strip().lower()
        if choice in {"", "1"}:
            return "user"
        if choice == "2":
            return "project"
        if choice == "q":
            return None
        print("Choose 1 or 2, or press Enter for global.")


def uninstall_status(agent: str, scope: str, target: Path | None) -> tuple[bool, str]:
    try:
        targets = resolve_targets(agent, scope, target)
        manifest = read_manifest(targets.skills)
        if manifest is not None:
            if scope == "project" and agent in SHARED_PROJECT_AGENTS:
                installed = agent in project_owners(manifest, agent, scope, target)
            else:
                classify_installed_manifest(manifest, agent=agent, scope=scope, targets=targets)
                installed = True
            return installed, "rd-skills installed" if installed else "used by another client"
        if cleanup_legacy_residue(agent, scope, target, targets.skills, dry_run=True):
            return True, "legacy rd-skills files found"
        return False, "no managed installation found"
    except (InstallError, OSError):
        return False, "installation needs inspection"


def choose_clients(action: str, scope: str, target: Path | None, menu: TerminalMenu | None) -> list[str] | None:
    if action == "install":
        detected = {agent for agent, (_, command) in CLIENTS.items() if shutil.which(command)}
        status = {
            agent: (agent in detected, f"{command} found on PATH" if agent in detected
                    else f"{command} not found on PATH")
            for agent, (_, command) in CLIENTS.items()
        }
    else:
        status = {agent: uninstall_status(agent, scope, target) for agent in CLIENTS}
    selected = {agent for agent, (checked, _) in status.items() if checked}
    options = [f"{CLIENTS[agent][0]} ({description})" for agent, (_, description) in status.items()]
    if action == "install":
        operation = "Build, remove managed files, then install rd-skills."
    else:
        operation = "Remove managed rd-skills files."
    if menu is not None:
        indices = {index for index, agent in enumerate(CLIENTS) if agent in selected}
        scope_label = "Global" if scope == "user" else "Project"
        if menu.choose(
            f"rd-skills  |  2/2  Choose clients to {action} ({scope_label})",
            options,
            context=operation,
            selected=indices,
        ) is None:
            return None
        return [agent for index, agent in enumerate(CLIENTS) if index in indices]
    choices = {str(index): agent for index, agent in enumerate(CLIENTS, start=1)}

    print(f"\n[2/2] Choose clients to {action}")
    print(operation)
    while True:
        for (index, agent), option in zip(choices.items(), options):
            mark = "x" if agent in selected else " "
            print(f"  {index}. [{mark}] {option}")
        reply = input("Toggle numbers (e.g. 1 3), all, none, q to cancel, or Enter to apply: ").strip().lower()
        if not reply:
            return [agent for agent in CLIENTS if agent in selected]
        if reply == "q":
            return None
        if reply == "all":
            selected.update(CLIENTS)
        elif reply == "none":
            selected.clear()
        else:
            numbers = set(reply.replace(",", " ").split())
            if not numbers or not numbers <= choices.keys():
                print("Use the client numbers shown above, all, none, or q.\n")
                continue
            selected.symmetric_difference_update(choices[number] for number in numbers)


def run_step(label: str, command: list[str], *, preview: bool = False) -> None:
    print(f"\n{label}", flush=True)
    completed = subprocess.run(
        [sys.executable, *command],
        cwd=ROOT,
        stdout=subprocess.DEVNULL if preview else None,
        check=False,
    )
    if completed.returncode:
        raise subprocess.CalledProcessError(completed.returncode, command)


def apply(action: str, scope: str, target: Path | None, clients: list[str]) -> None:
    args = ["--scope", scope]
    if target is not None:
        args.extend(("--target", str(target)))
    replace_shared_pair = scope == "project" and SHARED_PROJECT_AGENTS.issubset(clients)
    removal_order = clients
    if replace_shared_pair:
        # Codex cleans up its own legacy residue when it is the last owner.
        removal_order = ["antigravity", *(agent for agent in clients if agent != "antigravity")]
    removes = {
        agent: ["installers/uninstall.py", "--agent", agent, *args] for agent in removal_order
    }
    if action == "install":
        run_step("Building rd-skills", ["scripts/build.py"])
    for agent, command in removes.items():
        label = f"Checking removal for {CLIENTS[agent][0]}"
        if replace_shared_pair and agent == "codex":
            print(f"\n{label}", flush=True)
            preview_last_shared_project_removal(agent, target)
        else:
            run_step(label, [*command, "--dry-run"], preview=True)

    installs = {
        agent: ["installers/install.py", "--agent", agent, *args] for agent in clients
    } if action == "install" else {}
    for agent, command in installs.items():
        label = f"Checking installation for {CLIENTS[agent][0]}"
        if replace_shared_pair and agent in SHARED_PROJECT_AGENTS:
            print(f"\n{label}", flush=True)
            preview_shared_project_reinstall(agent, target)
        else:
            run_step(label, [*command, "--dry-run"], preview=True)

    for agent, command in removes.items():
        run_step(f"Removing managed files for {CLIENTS[agent][0]}", command)
    for agent, command in installs.items():
        run_step(f"Installing for {CLIENTS[agent][0]}", command)


def main() -> int:
    parser = argparse.ArgumentParser(description="Interactive rd-skills setup and removal.")
    parser.add_argument("action", choices=("install", "uninstall"))
    action = parser.parse_args().action
    print(f"rd-skills | {action.capitalize()}")
    try:
        project = Path.cwd()
        with open_terminal_menu() as menu:
            scope = choose_scope(project, menu)
            target = project if scope == "project" else None
            clients = choose_clients(action, scope, target, menu) if scope is not None else None
    except (EOFError, KeyboardInterrupt):
        print("\nCancelled. No files changed.")
        return 130
    if clients is None:
        print("Cancelled. No files changed.")
        return 0
    if not clients:
        print("No clients selected. No files changed.")
        return 0
    try:
        apply(action, scope, target, clients)
    except subprocess.CalledProcessError as exc:
        print(f"\n{action.capitalize()} stopped after a command failed (exit {exc.returncode}).", file=sys.stderr)
        return exc.returncode if exc.returncode > 0 else 128 - exc.returncode
    except KeyboardInterrupt:
        print(f"\n{action.capitalize()} interrupted.", file=sys.stderr)
        return 130
    except (InstallError, OSError) as exc:
        print(f"\n{action.capitalize()} stopped: {exc}", file=sys.stderr)
        return 1
    print(f"\n{action.capitalize()} complete for {', '.join(CLIENTS[agent][0] for agent in clients)}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
