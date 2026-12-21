# rd-skills

rd-skills helps AI coding tools turn a plain-language engineering request into a scoped change backed by current code and relevant validation.

## Why rd-skills

You describe the outcome. rd-skills selects relevant professional guidance,
finds the owning code, and validates the change after the final edit. An ordinary
local task can finish there. Deeper Analysis and independent Review are added
when your request or a concrete unresolved question calls for them.

## Install

From your project directory, use Node.js and `npx` to choose Skills and a coding tool.

```bash
npx skills add machenjie/rd-skills
```

Choose just the Skills you need. Each of the 27 Professional Skills includes
its own role prompts and supporting material. Your AI can use one directly or
combine several. The optional `engineering-control-plane` Skill coordinates
work when you invoke it. With permission to use subagents, it dispatches
even a small fix to a worker. Each worker follows the assigned Professional
Skill and returns the result with validation evidence. Installing the
coordinator leaves direct use available.

For example, install only the backend Skill for a Codex project.

```bash
npx skills add machenjie/rd-skills --skill backend-change-builder --agent codex -y
```

No custom agent setup or local build is required.

This command installs the full set in a Codex project without prompts.

```bash
npx skills add machenjie/rd-skills --skill '*' --agent codex -y
```

See [Quickstart](docs/QUICKSTART.md) for individual Skills, user scope,
verification, and the optional Python installer.

For project-owned agent instructions and local Skills, see
[maintaining project guidance](docs/USAGE.md#maintain-project-agent-guidance).
Ordinary development can use the resulting guidance directly.

## First task

After installing the backend Skill, open or restart Codex and try this request.

```text
$backend-change-builder

Fix the duplicate order creation on payment retries.
Preserve the callback response and add a regression test.
```

To have rd-skills choose and coordinate specialists, install the control Skill
alongside them and start with this request.

```text
$engineering-control-plane

Payment callbacks sometimes create the same order twice.
Find the cause and fix it. Add the necessary regression test and verify the change.
```

For the same orchestration in Antigravity CLI, enter `/engineering-control-plane` in a normal session. See the [Quickstart host invocation table](docs/QUICKSTART.md#host-invocation) for each tool’s entry point.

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
| Codex | Skills only | `$engineering-control-plane` | Available | Artifacts checked; live loading not proved |
| Claude Code | Skills only | `/engineering-control-plane` | Available | Artifacts checked; live loading not proved |
| Copilot CLI | Skills only | `/engineering-control-plane` | Available | Copilot CLI only |
| Antigravity CLI | Skills only | `/engineering-control-plane` | Available | Artifacts checked; live loading not proved |
| Cline | Skills only | Not established | Not established | Artifact delivery only |
| OpenAI API | Zip packages | Not applicable | API integration owns orchestration | API integration only |

The table shows the optional control Skill's invocation on each supported surface. The Skills CLI chooses its own installation paths. The advanced Python commands take an explicit `--target` for project scope. Exact paths, scopes, and recovery rules live in [Advanced Installation & Recovery](docs/INSTALLATION.md).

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

This repository authors and validates rd-skills. The Skills CLI consumes the generated `skills/` directory. The Python installer reads `dist/`. Never install `src/` directly.

Static panel evidence does not prove real-host Skill loading, wall-clock performance, provider behavior, production accuracy, or installed user experience.

Community policies: [Contributing](CONTRIBUTING.md), [Governance](GOVERNANCE.md), [Security](SECURITY.md), and [Code of Conduct](CODE_OF_CONDUCT.md).
