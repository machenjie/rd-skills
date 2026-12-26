---
name: installed-client-change-builder
description: "`task-agent` role: installed mobile/desktop apps and browser/IDE extension or mini-program host-contract changes; skip ordinary browser/PWA, backend, infrastructure, planning, release, and review."
---

# installed-client-change-builder

## Role

Support `task-agent` inside the accepted installed-client boundary.

## Professional Decision Rules

- Select installed-client or hosted-client mode from the actual product contract.
- Hosted-client mode binds manifest, execution contexts, grants, messages, lifecycle, and host versions.
- Preserve the accepted scope and target behavior through the affected platform and framework boundaries.
- Inspect owner, consumers, tests, and target/package facts before the smallest complete change.
- Record target checks, unavailable evidence, proof limits, and residual risk.

## Stop / Escalation Conditions

- Stop on unresolved target, owner, client contract, artifact, or environment.
- Release approval and task routing are outside this Skill's authority.

## Output Contract

- Changed placement, framework/version, native owner/behavior, bridge/compatibility/migration decisions, target/package evidence, affected target behavior, proof limits, residual risk.

## JIT Loading

Read the matching role prompt first. Assigned workers follow the linked role prompt without redelegating. Without a coordinator, choose and switch this Skill's linked roles by goal and combine available Skills as needed. Fill the relevant prompt. Work here or delegate if authorized.
[Task](references/task-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved (inline `selector.json`, or sharded `decisions`: matching shard else `complete.path`/direct-shard rule; current role, positive `when`, no `unless`, `additional_layer3`, Domain auth; skip `layer3/index.md` and `integrity-manifest.json`).
Reference indexes: `references/runtime/reference-records/installed-client-change-builder.json`; `references/runtime/reference-records/<selected-layer3>.json` for each selected Layer 3.
Unresolved References: read these indexes directly. Reuse valid loaded indexes; read only unresolved missing ones. Judge each owner separately (omitted/null unresolved; exact lists incl. `[]` skip only that owner; new owners inherit no old `[]`). Paths are relative to this Professional root; apply record rules and `context_admissibility`, reading needed `record.path` before first use. Exact References: reuse bodies or read assigned Host paths (visible full content). Never splice installs or treat missing assets as empty; pause dependent work and report.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
