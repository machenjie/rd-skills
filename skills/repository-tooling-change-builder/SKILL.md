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

Assigned workers follow the linked role prompt without redelegating. Otherwise choose and switch this Skill's linked roles by goal and combine available Skills as needed. Work here or delegate if authorized. Fill the relevant prompt locally.
[Task](references/task-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved.
Reference indexes: `references/runtime/reference-records/repository-tooling-change-builder.json`; `references/runtime/reference-records/<selected-layer3>.json` for each selected Layer 3.
Unresolved References: read these indexes directly. Paths are relative to this Professional root; apply record conditions and read needed record.path here. Exact References: reuse bodies or read assigned Host paths. Avoid catalog preload.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
