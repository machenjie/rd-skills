---
name: data-api-contract-changer
description: "Analyze an API, schema, migration, or compatibility decision with the `analysis-agent` role, or implement its bounded contract change with the `task-agent` role. Do not select it when no data or public-contract surface is affected."
---

# data-api-contract-changer

## Role

Own evidenced data and public-contract transitions.

- **Analysis mode (`analysis-agent`):** Decide compatibility and coexistence.
- **Task mode (`task-agent`):** Apply the accepted transition.

## Professional Decision Rules

- Classify the contract, consumers, deployed versions, and coexistence.
- Select an additive, versioned, or staged transition from compatibility and accepted recovery evidence.
- Preserve null, default, generated, replay, and old-client semantics.
- Verify producers, generated surfaces, and known consumers.
- Record unverified consumers.

## Stop / Escalation Conditions

- Stop on unresolved compatibility, consumer coverage, generated lineage, migration, recovery or irreversibility, validation, or authority.

## Output Contract

- contract transition, consumer impact, and compatibility evidence
- **Analysis mode (`analysis-agent`):** contract transition, consumer impact, and migration and recovery model.
- **Task mode (`task-agent`):** producer and consumer changes, compatibility evidence, and unverified consumers.

## JIT Loading

Read the matching role prompt first. Assigned workers follow the linked role prompt without redelegating. Without a coordinator, choose and switch this Skill's linked roles by goal and combine available Skills as needed. Fill the relevant prompt. Work here or delegate if authorized.
[Analysis](references/analysis-agent.md) [Task](references/task-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved (inline `selector.json`, or sharded `decisions`: matching shard else `complete.path`/direct-shard rule; current role, positive `when`, no `unless`, `additional_layer3`, Domain auth; skip `layer3/index.md` and `integrity-manifest.json`).
Reference indexes: `references/runtime/reference-records/data-api-contract-changer.json`; `references/runtime/reference-records/<selected-layer3>.json` for each selected Layer 3.
Unresolved References: read these indexes directly. Reuse valid loaded indexes; read only unresolved missing ones. Judge each owner separately (omitted/null unresolved; exact lists incl. `[]` skip only that owner; new owners inherit no old `[]`). Paths are relative to this Professional root; apply record rules and `context_admissibility`, reading needed `record.path` before first use. Exact References: reuse bodies or read assigned Host paths (visible full content). Never splice installs or treat missing assets as empty; pause dependent work and report.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
