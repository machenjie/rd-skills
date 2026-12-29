---
name: integration-change-builder
description: "Use `analysis-agent` for post-plan shared-contract/handoff analysis or `task-agent` for runtime or external provider boundary changes; AI worker merges alone do not qualify."
---

# integration-change-builder

## Role

- **Analysis mode (`analysis-agent`):** Decide contract, authority, and failure behavior.
- **Task mode (`task-agent`):** Apply the boundary and reconciliation.

## Professional Decision Rules

- Keep integration decisions within declared owners, inputs, stops, and outputs.
- Align the producer, consumer, and provider contracts, including versions and applicable credential requirements. If the provider or protocol uses signing, bind its exact signed representation before changing the adapter or resolving implementation conflicts.
- Define timeout, retry, idempotency, ordering, verification, replay, unknown-outcome, partial-failure, compensation, and reconciliation behavior at the owning boundary.
- Validate the integrated diff, credential containment, mapping compatibility, and recovery behavior across affected consumers; isolated component success is insufficient.

## Stop / Escalation Conditions

Block unresolved authority or proof for affected provider, credential, ordering, duplicate/failure, sensitive-data, or adapter boundaries. Require signed-byte proof only when the current provider/protocol uses signing; do not introduce signing or reconciliation mechanisms absent from the contract. Escalate material production/provider/combined-impact/weak-recovery risk.

## Output Contract

- **Analysis mode (`analysis-agent`):** integration design; authority and failure decisions; reconciliation model.
- **Task mode (`task-agent`):** integrated boundary changes; conflict and credential decisions; unresolved provider risk.

## JIT Loading

Assigned workers follow the linked role prompt without redelegating. Standalone, match descriptions to goal and behavior owner before full entry or role reads. If unclear, check authorized source first. Then choose and switch this Skill's linked roles by goal and combine available Skills as needed. Read the chosen role. Fill the relevant prompt. Work here or delegate if authorized.
[Analysis](references/analysis-agent.md) [Task](references/task-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved (inline or matching `decisions` shard, else `complete.path`/direct-shard rule; current role, positive `when`, no `unless`, `additional_layer3`, Domain auth). The rd-skills build verifies the Layer 3 index and integrity manifest.
Reference indexes: `references/runtime/reference-records/integration-change-builder.json`; `references/runtime/reference-records/<selected-layer3>.json` per selected owner.
Unresolved References: read these indexes directly. Reuse valid indexes. Per owner read missing indexes unless lists are exact (including `[]`). Omitted/null stays unresolved. New owners inherit no `[]`. Paths are relative to this Professional root. Apply record rules and `context_admissibility`. Read needed `record.path` before use. Exact References: reuse bodies or read assigned Host paths in full. Never splice installs or treat missing assets as empty. Pause dependent work and report gaps.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
