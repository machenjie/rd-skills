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

Assigned workers follow the linked role prompt without redelegating. Otherwise choose and switch this Skill's linked roles by goal and combine available Skills as needed. Work here or delegate if authorized. Fill the relevant prompt locally.
[Task](references/task-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved.
Reference indexes: `references/runtime/reference-records/library-tool-product-builder.json`; `references/runtime/reference-records/<selected-layer3>.json` for each selected Layer 3.
Unresolved References: read these indexes directly. Paths are relative to this Professional root; apply record conditions and read needed record.path here. Exact References: reuse bodies or read assigned Host paths. Avoid catalog preload.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
