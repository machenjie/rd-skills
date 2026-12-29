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

Assigned workers follow the linked role prompt without redelegating. Standalone, match descriptions to goal and behavior owner before full entry or role reads. If unclear, check authorized source first. Then choose and switch this Skill's linked roles by goal and combine available Skills as needed. Read the chosen role. Fill the relevant prompt. Work here or delegate if authorized.
[Task](references/task-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved (inline or matching `decisions` shard, else `complete.path`/direct-shard rule; current role, positive `when`, no `unless`, `additional_layer3`, Domain auth). The rd-skills build verifies the Layer 3 index and integrity manifest.
Reference indexes: `references/runtime/reference-records/library-tool-product-builder.json`; `references/runtime/reference-records/<selected-layer3>.json` per selected owner.
Unresolved References: read these indexes directly. Reuse valid indexes. Per owner read missing indexes unless lists are exact (including `[]`). Omitted/null stays unresolved. New owners inherit no `[]`. Paths are relative to this Professional root. Apply record rules and `context_admissibility`. Read needed `record.path` before use. Exact References: reuse bodies or read assigned Host paths in full. Never splice installs or treat missing assets as empty. Pause dependent work and report gaps.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
