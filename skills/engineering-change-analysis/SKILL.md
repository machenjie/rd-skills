---
name: engineering-change-analysis
description: "Use `analysis-agent` for diagnosis, source-backed answers, technical investigation, or prep when key questions still change implementation. Skip decided edits and post-Brief narrow specialist artifacts."
---

# engineering-change-analysis

## Role

For `analysis-agent`, return one mode's source-backed read-only result.

## Professional Decision Rules

- Select one analysis mode with its mode-contract body and active named References per ordinary analysis question. Switching modes (e.g., `source-backed-answer` to `diagnosis-only`) replaces the mode body cleanly without mixing old mode requirements.
- For ordinary `diagnosis-only` when selection is open, use the bounded diagnosis slice (`failure-diagnosis`), or apply `references/runtime/selectors/complete.json` directly when an additional local mechanism is already known at entry.
- When local concurrency, transaction, or similar mechanism risk emerges during diagnosis, supplement knowledge directly via `references/runtime/selectors/complete.json` in direct use while remaining read-only in `diagnosis-only`. If assigned, report concise facts, impact, and items to update and wait for an update before changing established selections.
- Preserve the read-only routing-asset-read exception without a mode contract.
- Skip the Reference index when exact References are assigned.
- Read only the relevant owner partition when References are unresolved.
- The selected reference supplies source proof, decisions, validation, and proof limits without creating a formal contract without a real consumer.

## Stop / Escalation Conditions

- After Core evidence closure, stop only when a mode conflict, user-owned choice, or gap invalidates the result.

## Output Contract

- Return the selected mode result with source evidence and Proof Limits.

## JIT Loading

Read the matching role prompt first. Assigned workers follow the linked role prompt without redelegating. Without a coordinator, choose and switch this Skill's linked roles by goal and combine available Skills as needed. Fill the relevant prompt. Work here or delegate if authorized.
[Analysis](references/analysis-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved (inline `selector.json`, or sharded `decisions`: matching shard else `complete.path`/direct-shard rule; current role, positive `when`, no `unless`, `additional_layer3`, Domain auth; skip `layer3/index.md` and `integrity-manifest.json`).
Reference indexes: `references/runtime/reference-records/engineering-change-analysis.json`; `references/runtime/reference-records/<selected-layer3>.json` for each selected Layer 3.
Unresolved References: read these indexes directly. Reuse valid loaded indexes; read only unresolved missing ones. Judge each owner separately (omitted/null unresolved; exact lists incl. `[]` skip only that owner; new owners inherit no old `[]`). Paths are relative to this Professional root; apply record rules and `context_admissibility`, reading needed `record.path` before first use. Exact References: reuse bodies or read assigned Host paths (visible full content). Never splice installs or treat missing assets as empty; pause dependent work and report.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
