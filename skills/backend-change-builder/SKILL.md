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

Read the matching role prompt first. Assigned workers follow the linked role prompt without redelegating. Without a coordinator, choose and switch this Skill's linked roles by goal and combine available Skills as needed. Fill the relevant prompt. Work here or delegate if authorized.
[Task](references/task-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved (for sharded `decisions`, open the matching shard else `complete.path`; check your role only, positive `when` groups with no `unless`, and `additional_layer3` as needed; skip `layer3/index.md` and `integrity-manifest.json`).
Reference indexes: `references/runtime/reference-records/backend-change-builder.json`; `references/runtime/reference-records/<selected-layer3>.json` for each selected Layer 3.
Unresolved References: read these indexes directly. Judge each owner separately (omitted/null is unresolved; explicit lists including `[]` skip only that owner). Paths are relative to this Professional root; apply record conditions and read needed record.path here. Exact References: reuse bodies or read assigned Host paths (visible and valid only). Never splice installs or treat missing required assets as empty; pause dependent judgment and report.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
