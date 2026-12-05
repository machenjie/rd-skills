# rd-skills

rd-skills helps AI coding tools turn a plain-language engineering request into a scoped change backed by current code and relevant validation.

## Why rd-skills

You describe the outcome. rd-skills selects relevant professional guidance,
finds the owning code, and validates the change after the final edit. An ordinary
local task can finish there. Deeper Analysis and independent Review are added
when your request or a concrete unresolved question calls for them.

## Install

You need Python 3.11 or newer and a checkout of this repository. Start the interactive installer from the repository root.

- On macOS or Linux, run `./install.sh`.
- On Windows, run `.\install.bat`.

Use Up or Down to move, Space to toggle clients, Enter to confirm, or Esc to cancel. Global for the current user is the default, and detected CLI clients are preselected. For a project installation, run the script from that project's directory using the script's path in the checkout. Use `./uninstall.sh` or `.\uninstall.bat` to remove rd-skills. See [Quickstart](docs/QUICKSTART.md) for project examples and verification.

## First task

Open or restart Codex, then enter:

```text
$engineering-control-plane

Payment callbacks sometimes create the same order twice.
Find the cause and fix it. Add the necessary regression test and verify the change.
```

In Antigravity CLI, start the session with `agy --agent main-control-agent` and enter `/engineering-control-plane`. See the [Quickstart host invocation table](docs/QUICKSTART.md#host-invocation) for each tool’s entry point.

You can add paths, acceptance criteria, constraints, or a test command when you know them. You do not need to investigate the repository first.

## What rd-skills does

For an implementation request, rd-skills:

- reads the current code before changing it;
- finds the owning code and checks nearby consumers;
- applies guidance suited to the task and its risks;
- makes the smallest complete change it can support;
- validates after the final edit;
- uses independent Review when you request it or a concrete risk needs a second judgment; and
- reports changed files, results, limits, and any decision still needed from you.

The implementing agent discovers local files, owners, and tests as part of the task. It asks for deeper Analysis when an unresolved decision could change the implementation, and stops for any missing authorization or user-owned decision.

## Supported hosts

Supported hosts are `codex`, `claude`, `copilot`, `antigravity` (alias `agy`), `cline`, and `openai-api`.

| Host or surface | Artifact delivery | Live Skill invocation | Full rd-skills workflow | Limit |
| --- | --- | --- | --- | --- |
| Codex | Skills + Agent Profiles | `$engineering-control-plane` | Available | Artifacts checked; live loading not proved |
| Claude Code | Skills + Agent Profiles | `/engineering-control-plane` | Available | Artifacts checked; live loading not proved |
| Copilot CLI | Skills + Agent Profiles | `/engineering-control-plane` | Available | Copilot CLI only |
| Antigravity CLI | Skills + Agent Profiles | `/engineering-control-plane` | Available | Artifacts checked; live loading not proved |
| Cline | Skills only | Not established | Not established | Artifact delivery only |
| OpenAI API | Zip packages | Not applicable | API integration owns orchestration | API integration only |

The advanced Python commands take an explicit `--target` for project scope. Exact paths, scopes, and recovery rules live in [Advanced Installation & Recovery](docs/INSTALLATION.md).

## Reading path

Continue with [Quickstart](docs/QUICKSTART.md) to verify installation, then
[Usage](docs/USAGE.md) for everyday requests and [How it works](docs/HOW_IT_WORKS.md)
for the small set of ideas behind the behavior. The [documentation map](docs/README.md)
continues into architecture, operating and subagent models, and maintainer material.

## Learn more

- [Documentation map](docs/README.md)
- [Advanced Installation & Recovery](docs/INSTALLATION.md)
- [How the system is structured](docs/HOOKLESS_ARCHITECTURE.md)
- [Support](SUPPORT.md)

This repository authors and validates rd-skills. Install built artifacts from `dist/`; never install `src/` directly.

Static panel evidence does not prove real-host Profile startup, wall-clock performance, provider behavior, production accuracy, or installed user experience.

Community policies: [Contributing](CONTRIBUTING.md), [Governance](GOVERNANCE.md), [Security](SECURITY.md), and [Code of Conduct](CODE_OF_CONDUCT.md).
