---
name: library-tool-product-builder
description: "Use the `task-agent` role for distributed libraries, SDK internals, public CLIs, and developer tools with fixed public contracts. Skip repository-only tools, services, contract changes, and production release decisions."
---

# Library and Tool Product Builder

## Role

Support `task-agent` in implementing independently distributed library and tool behavior through its published artifact and external consumer.

## Professional Decision Rules

- Trace the defect from the consumer entrypoint through algorithm, state, and resource ownership.
- Preserve public values, errors, cancellation, and lifecycle semantics under the agreed contract.
- Keep packaging metadata, exports, dependencies, and runtime files consistent with the built artifact.
- Exercise the artifact from a minimal external consumer outside the source tree.
- Distinguish source tests, package validity, and consumer behavior as separate evidence.

## Stop / Escalation Conditions

- Resolve public contract changes before implementing them.
- Report unsupported consumers or environments as explicit proof limits.

## Output Contract

- Source and artifact changes with compatibility and lifecycle decisions.
- Source tests, package identity, and external consumer results.
- Cleanup, recovery, unverified environments, and residual risk.

## JIT Loading

Read the matching role prompt first. Assigned workers follow the linked role prompt without redelegating. Without a coordinator, choose and switch this Skill's linked roles by goal and combine available Skills as needed. Fill the relevant prompt. Work here or delegate if authorized.
[Task](references/task-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved (inline `selector.json`, or sharded `decisions`: matching shard else `complete.path`/direct-shard rule; current role, positive `when`, no `unless`, `additional_layer3`, Domain auth; skip `layer3/index.md` and `integrity-manifest.json`).
Reference indexes: `references/runtime/reference-records/library-tool-product-builder.json`; `references/runtime/reference-records/<selected-layer3>.json` for each selected Layer 3.
Unresolved References: read these indexes directly. Reuse valid loaded indexes; read only unresolved missing ones. Judge each owner separately (omitted/null unresolved; exact lists incl. `[]` skip only that owner; new owners inherit no old `[]`). Paths are relative to this Professional root; apply record rules and `context_admissibility`, reading needed `record.path` before first use. Exact References: reuse bodies or read assigned Host paths (visible full content). Never splice installs or treat missing assets as empty; pause dependent work and report.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
