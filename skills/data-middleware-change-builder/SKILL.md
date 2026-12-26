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

Read the matching role prompt first. Assigned workers follow the linked role prompt without redelegating. Without a coordinator, choose and switch this Skill's linked roles by goal and combine available Skills as needed. Fill the relevant prompt. Work here or delegate if authorized.
[Analysis](references/analysis-agent.md) [Task](references/task-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved (inline `selector.json`, or sharded `decisions`: matching shard else `complete.path`/direct-shard rule; current role, positive `when`, no `unless`, `additional_layer3`, Domain auth; skip `layer3/index.md` and `integrity-manifest.json`).
Reference indexes: `references/runtime/reference-records/data-middleware-change-builder.json`; `references/runtime/reference-records/<selected-layer3>.json` for each selected Layer 3.
Unresolved References: read these indexes directly. Reuse valid loaded indexes; read only unresolved missing ones. Judge each owner separately (omitted/null unresolved; exact lists incl. `[]` skip only that owner; new owners inherit no old `[]`). Paths are relative to this Professional root; apply record rules and `context_admissibility`, reading needed `record.path` before first use. Exact References: reuse bodies or read assigned Host paths (visible full content). Never splice installs or treat missing assets as empty; pause dependent work and report.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
