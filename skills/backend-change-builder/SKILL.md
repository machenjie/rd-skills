---
name: backend-change-builder
description: "Use the `task-agent` role for bounded backend service, API, worker, and native/firmware runtime changes. Skip frontend-only and read-only work."
---

# backend-change-builder

## Role

Support `task-agent` in preserving invariants across bounded backend changes.

## Professional Decision Rules

- Trace the affected invariant through authorization, mutation, side effects, repetition, and failure using only the triggered named References.
- Preserve compatible error contracts when failure behavior changes.
- Select redacted observability from current API and platform policy.

## Stop / Escalation Conditions

- Stop when behavior, ownership, validation, or a triggered invariant remains implicit.
- Stop new structure until placement, ownership, dependency direction, and the simpler local option are evaluated.
- Stop sensitive or external actions without authority, redaction, recovery, and fresh evidence.

## Output Contract

- changed backend invariants and boundaries
- authorization, consistency, delivery, and recovery decisions
- negative-path and recovery proof limits
- residual operational risk

For targeted implementation fields and gates, load `references/backend-output-and-gates.md`.

## JIT Loading

Assigned workers follow the linked role prompt without redelegating. Otherwise choose and switch this Skill's linked roles by goal and combine available Skills as needed. Work here or delegate if authorized. Fill the relevant prompt locally.
[Task](references/task-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved.
Reference indexes: `references/runtime/reference-records/backend-change-builder.json`; `references/runtime/reference-records/<selected-layer3>.json` for each selected Layer 3.
Unresolved References: read these indexes directly. Paths are relative to this Professional root; apply record conditions and read needed record.path here. Exact References: reuse bodies or read assigned Host paths. Avoid catalog preload.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
