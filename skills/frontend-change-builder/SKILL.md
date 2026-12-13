---
name: frontend-change-builder
description: "Use the `task-agent` role for bounded frontend component or browser changes involving interaction, accessibility, API failures, security, or regression proof. Skip backend-only work and design exploration without implementation."
---

# frontend-change-builder

## Role

Support `task-agent` in owning bounded frontend interaction states within declared owners and acceptance.

## Professional Decision Rules

- When any named frontend decision remains unresolved, keep the change with its owner and load only the active named References whose contracts supply the required outputs.
- No shared UI, hook, store, client, flag, or dependency without consumers, reuse, and deletion evidence.

## Stop / Escalation Conditions

- Stop implementation on unresolved authority, owner, behavior, or proof.
- Stop unbounded or unapproved tool actions.

## Output Contract

- changed boundaries, current evidence, proof limits, and residual UX risk

## JIT Loading

Assigned workers follow the linked role prompt without redelegating. Otherwise choose and switch roles by goal and combine available Skills as needed. Work here or delegate if authorized. Fill the relevant prompt locally.
[Task](references/task-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved.
Reference indexes: `references/runtime/reference-records/frontend-change-builder.json`; `references/runtime/reference-records/<selected-layer3>.json` for each selected Layer 3.
Unresolved References: read these indexes directly. Paths are relative to this Professional root; apply record conditions and read needed record.path here. Exact References: reuse bodies or read assigned Host paths. Avoid catalog preload.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
