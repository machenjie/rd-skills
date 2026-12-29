---
name: frontend-change-builder
description: "Use `task-agent` for bounded browser/PWA component changes (interaction, accessibility, API failures, security, proof). Skip backend-only, design-only, and extension/mini-program host contracts."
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

Assigned workers follow the linked role prompt without redelegating. Standalone, match descriptions to goal and behavior owner before full entry or role reads. If unclear, check authorized source first. Then choose and switch this Skill's linked roles by goal and combine available Skills as needed. Read the chosen role. Fill the relevant prompt. Work here or delegate if authorized.
[Task](references/task-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved (inline or matching `decisions` shard, else `complete.path`/direct-shard rule; current role, positive `when`, no `unless`, `additional_layer3`, Domain auth). The rd-skills build verifies the Layer 3 index and integrity manifest.
Reference indexes: `references/runtime/reference-records/frontend-change-builder.json`; `references/runtime/reference-records/<selected-layer3>.json` per selected owner.
Unresolved References: read these indexes directly. Reuse valid indexes. Per owner read missing indexes unless lists are exact (including `[]`). Omitted/null stays unresolved. New owners inherit no `[]`. Paths are relative to this Professional root. Apply record rules and `context_admissibility`. Read needed `record.path` before use. Exact References: reuse bodies or read assigned Host paths in full. Never splice installs or treat missing assets as empty. Pause dependent work and report gaps.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
