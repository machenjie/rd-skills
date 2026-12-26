---
name: experience-impact-modeler
description: "Use the `analysis-agent` role to map user-flow, interaction-state, accessibility, content, and recovery impact when experience behavior changes. Skip backend-only work with no experience effect and question-only requests."
---

# experience-impact-modeler

## Role

Support `analysis-agent` in mapping affected journeys, interaction states,
accessibility behavior, and recovery expectations.

## Professional Decision Rules

- Map entry, action, system feedback, success, failure, recovery, and exit states for every affected user role.
- Include loading, empty, disabled, permission, offline, retry, focus, keyboard, responsive, and accessibility behavior when triggered.
- Preserve the user task and information hierarchy before optimizing component structure.
- Separate design choices requiring user input from behavior already established in source.

## Stop / Escalation Conditions

- Stop implementation planning when actor, entry/exit path, state matrix, content decision, accessibility obligation, permission/denial path, or breakpoint behavior is implicit.
- Stop form or modal closure when focus destination, keyboard path, screen-reader announcement, validation timing, disabled state, and input preservation are missing.
- Stop analytics or experiment closure when required event, metric, or consumer evidence is missing.
- Require exposure, assignment, SRM, dashboard migration, guardrails, and rollback ownership only for the actual instrumentation, assignment, or release decisions that use them.
- Stop destructive/sensitive-flow closure when consequence copy, confirmation, denial path, audit/receipt, recovery/undo, or server-side enforcement owner is absent.

## Output Contract

- flow evidence
- affected states
- experience constraints

## JIT Loading

Read the matching role prompt first. Assigned workers follow the linked role prompt without redelegating. Without a coordinator, choose and switch this Skill's linked roles by goal and combine available Skills as needed. Fill the relevant prompt. Work here or delegate if authorized.
[Analysis](references/analysis-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved (inline `selector.json`, or sharded `decisions`: matching shard else `complete.path`/direct-shard rule; current role, positive `when`, no `unless`, `additional_layer3`, Domain auth; skip `layer3/index.md` and `integrity-manifest.json`).
Reference indexes: `references/runtime/reference-records/experience-impact-modeler.json`; `references/runtime/reference-records/<selected-layer3>.json` for each selected Layer 3.
Unresolved References: read these indexes directly. Reuse valid loaded indexes; read only unresolved missing ones. Judge each owner separately (omitted/null unresolved; exact lists incl. `[]` skip only that owner; new owners inherit no old `[]`). Paths are relative to this Professional root; apply record rules and `context_admissibility`, reading needed `record.path` before first use. Exact References: reuse bodies or read assigned Host paths (visible full content). Never splice installs or treat missing assets as empty; pause dependent work and report.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
