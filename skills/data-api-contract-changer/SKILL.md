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

Assigned workers follow the linked role prompt without redelegating. Standalone, match descriptions to goal and behavior owner before full entry or role reads. If unclear, check authorized source first. Then choose and switch this Skill's linked roles by goal and combine available Skills as needed. Read the chosen role. Fill the relevant prompt. Work here or delegate if authorized.
[Analysis](references/analysis-agent.md) [Task](references/task-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved (inline or matching `decisions` shard, else `complete.path`/direct-shard rule; current role, positive `when`, no `unless`, `additional_layer3`, Domain auth). The rd-skills build verifies the Layer 3 index and integrity manifest.
Reference indexes: `references/runtime/reference-records/data-api-contract-changer.json`; `references/runtime/reference-records/<selected-layer3>.json` per selected owner.
Unresolved References: read these indexes directly. Reuse valid indexes. Per owner read missing indexes unless lists are exact (including `[]`). Omitted/null stays unresolved. New owners inherit no `[]`. Paths are relative to this Professional root. Apply record rules and `context_admissibility`. Read needed `record.path` before use. Exact References: reuse bodies or read assigned Host paths in full. Never splice installs or treat missing assets as empty. Pause dependent work and report gaps.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
