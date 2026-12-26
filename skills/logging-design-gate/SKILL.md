---
name: logging-design-gate
description: "Use the `task-agent` role for bounded logging changes or the `review-agent` role to independently assess placement, schema, severity, redaction, correlation, and signal tradeoffs. Skip work with no logging impact and self-review requests."
---

# logging-design-gate

## Role

Support `task-agent` and `review-agent` for bounded logging decisions.

- **Task mode (`task-agent`):** Apply the accepted logging purpose, placement, and schema.
- **Review mode (`review-agent`):** Judge logging against purpose, safety, and signal criteria.

## Professional Decision Rules

- Keep the selected logging design gate decision within its declared owner, inputs, stops, and output contract.
- Emit a log only for a named diagnostic, audit, security, or operational question, at the single boundary owning the final outcome rather than at duplicate retry or wrapper paths.
- Derive level, stable schema, purpose-required fields, redaction, and correlation from current logger and data-classification policy; exclude raw secrets, payloads, and unnecessary identity.
- Bound rate, value space, cardinality, retention, access, sink, cost, and failure visibility with measured or platform evidence and a named owner.

## Stop / Escalation Conditions

- Stop without a named question, event owner, placement, consumer meaning, current data/sink policy, and negative proof.
- Stop unbounded volume/cardinality or sensitive evidence without measured bounds, authority, redaction, scope, and recovery.

## Output Contract

- **Task mode (`task-agent`):** logging changes; placement and redaction evidence; signal risk.
- **Review mode (`review-agent`):** logging verdict; unsafe event findings; unproven signal behavior.

## JIT Loading

Read the matching role prompt first. Assigned workers follow the linked role prompt without redelegating. Without a coordinator, choose and switch this Skill's linked roles by goal and combine available Skills as needed. Fill the relevant prompt. Work here or delegate if authorized.
[Task](references/task-agent.md) [Review](references/review-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved (inline `selector.json`, or sharded `decisions`: matching shard else `complete.path`/direct-shard rule; current role, positive `when`, no `unless`, `additional_layer3`, Domain auth; skip `layer3/index.md` and `integrity-manifest.json`).
Reference indexes: `references/runtime/reference-records/logging-design-gate.json`; `references/runtime/reference-records/<selected-layer3>.json` for each selected Layer 3.
Unresolved References: read these indexes directly. Reuse valid loaded indexes; read only unresolved missing ones. Judge each owner separately (omitted/null unresolved; exact lists incl. `[]` skip only that owner; new owners inherit no old `[]`). Paths are relative to this Professional root; apply record rules and `context_admissibility`, reading needed `record.path` before first use. Exact References: reuse bodies or read assigned Host paths (visible full content). Never splice installs or treat missing assets as empty; pause dependent work and report.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
