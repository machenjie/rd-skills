---
name: repository-tooling-change-builder
description: "Use the `task-agent` role for repository tools, development workspace/build/dependency changes, or Git collaboration. Keep product behavior, infrastructure, and production release decisions with their owners."
---

# Repository Tooling Change Builder

## Role

Support `task-agent` in implementing repository tooling, reproducible development workspaces, and bounded Git collaboration.

## Professional Decision Rules

- Bind generated output to authoritative source, tool versions, and reproducible bootstrap order.
- Compare actual build inputs and resolved dependencies when local and CI results differ.
- Preserve user work before Git mutation; resolve semantic conflicts at their source owner.
- Keep subprocess completion, cancellation, cleanup, and rerun behavior explicit.
- Prove harness oracles with valid and invalid controls.

## Stop / Escalation Conditions

- Resolve unknown ownership, destructive authority, bootstrap order, or recovery before the affected mutation.
- Hand off newly discovered product, infrastructure, or production release decisions.

## Output Contract

- Changed files, mode, source authority, consumer, and compatibility decisions.
- Validation outcomes, recovery path, untested environments, and residual risk.

## JIT Loading

Assigned workers follow the linked role prompt without redelegating. Standalone, match descriptions to goal and behavior owner before full entry or role reads. If unclear, check authorized source first. Then choose and switch this Skill's linked roles by goal and combine available Skills as needed. Read the chosen role. Fill the relevant prompt. Work here or delegate if authorized.
[Task](references/task-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved (inline or matching `decisions` shard, else `complete.path`/direct-shard rule; current role, positive `when`, no `unless`, `additional_layer3`, Domain auth). The rd-skills build verifies the Layer 3 index and integrity manifest.
Reference indexes: `references/runtime/reference-records/repository-tooling-change-builder.json`; `references/runtime/reference-records/<selected-layer3>.json` per selected owner.
Unresolved References: read these indexes directly. Reuse valid indexes. Per owner read missing indexes unless lists are exact (including `[]`). Omitted/null stays unresolved. New owners inherit no `[]`. Paths are relative to this Professional root. Apply record rules and `context_admissibility`. Read needed `record.path` before use. Exact References: reuse bodies or read assigned Host paths in full. Never splice installs or treat missing assets as empty. Pause dependent work and report gaps.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
