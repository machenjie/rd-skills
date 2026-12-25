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

Assigned workers follow the linked role prompt without redelegating. Otherwise choose and switch this Skill's linked roles by goal and combine available Skills as needed. Work here or delegate if authorized. Fill the relevant prompt locally.
[Analysis](references/analysis-agent.md) [Task](references/task-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved.
Reference indexes: `references/runtime/reference-records/data-api-contract-changer.json`; `references/runtime/reference-records/<selected-layer3>.json` for each selected Layer 3.
Unresolved References: read these indexes directly. Paths are relative to this Professional root; apply record conditions and read needed record.path here. Exact References: reuse bodies or read assigned Host paths. Avoid catalog preload.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
