---
name: data-middleware-change-builder
description: "Use `analysis-agent` for post-plan consistency/recovery analysis or `task-agent` for database, cache, queue, search, or source-of-truth changes; skip unrelated work."
---

# data-middleware-change-builder

## Role

- **Analysis mode (`analysis-agent`):** Map ownership, failure, recovery, and proof.
- **Task mode (`task-agent`):** Apply the accepted state change.

## Professional Decision Rules

- Keep state, consistency, transaction, delivery, migration, and recovery with their owner.
- Require resumable progress and invariant validation before cleanup.
- Load one Reference for its open output.

## Stop / Escalation Conditions

- Stop on unowned state/recovery or unsafe tool execution.

## Output Contract

- **Analysis mode (`analysis-agent`):** state-ownership decision and consistency, migration, and recovery model.
- **Task mode (`task-agent`):** stateful boundary changes, replay and reconciliation evidence, and unresolved recovery risk.

## JIT Loading

Assigned workers follow the linked role prompt without redelegating. Standalone, match descriptions to goal and behavior owner before full entry or role reads. If unclear, check authorized source first. Then choose and switch this Skill's linked roles by goal and combine available Skills as needed. Read the chosen role. Fill the relevant prompt. Work here or delegate if authorized.
[Analysis](references/analysis-agent.md) [Task](references/task-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved (inline or matching `decisions` shard, else `complete.path`/direct-shard rule; current role, positive `when`, no `unless`, `additional_layer3`, Domain auth). The rd-skills build verifies the Layer 3 index and integrity manifest.
Reference indexes: `references/runtime/reference-records/data-middleware-change-builder.json`; `references/runtime/reference-records/<selected-layer3>.json` per selected owner.
Unresolved References: read these indexes directly. Reuse valid indexes. Per owner read missing indexes unless lists are exact (including `[]`). Omitted/null stays unresolved. New owners inherit no `[]`. Paths are relative to this Professional root. Apply record rules and `context_admissibility`. Read needed `record.path` before use. Exact References: reuse bodies or read assigned Host paths in full. Never splice installs or treat missing assets as empty. Pause dependent work and report gaps.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
