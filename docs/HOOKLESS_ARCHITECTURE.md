# Hookless Architecture

Start with [How it works](HOW_IT_WORKS.md) for the user-facing mental model.
This page describes the product structure behind it.

rd-skills is a non-intercepting, host-native control plane for AI engineering
work:

```text
four role prompt templates (Control Plane Prompt and three worker prompts) + three Skill layers
```

It uses bounded dispatch, selectively loaded Skills, optional visible Markdown handoffs,
fresh validation, and independent review when justified. It does not install executable hooks,
an interception bridge, a second sandbox, private runtime evidence, or an
internal task-state engine.

There is one Runtime Skill surface: 1 Control plus 27 Professional top-level
Skills. Foundation and modifier-only Domain knowledge is selected JIT behind a
Professional owner. Each Professional Skill carries its supported role
templates and local selection rules. An AI can coordinate a set of these
Skills or use just one. The optional control Skill carries only the Main
prompt and coordination resources, including the global router. Main
dispatches the logical role and target Professional Skill entry. Only the
recipient loads that package's role prompt.
The host supplies all tools, permissions, and isolation.

This shape keeps control decisions inspectable and makes host-enforcement limits
explicit. It authors, builds, packages, installs, upgrades, and removes standard
Skill packages. Personal archives stay outside the product boundary.

Continue to [AI control boundaries](AI_CONTROL_BOUNDARIES.md) for authority,
permissions, evidence, and host enforcement. Use [Operating
model](OPERATING_MODEL.md) for routing, coordination, and completion, [Subagent
model](SUBAGENT_MODEL.md) for role execution, and
[Installation](INSTALLATION.md) for built-artifact boundaries.
