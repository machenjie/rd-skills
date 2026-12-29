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

Assigned workers follow the linked role prompt without redelegating. Standalone, match descriptions to goal and behavior owner before full entry or role reads. If unclear, check authorized source first. Then choose and switch this Skill's linked roles by goal and combine available Skills as needed. Read the chosen role. Fill the relevant prompt. Work here or delegate if authorized.
[Task](references/task-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved (inline or matching `decisions` shard, else `complete.path`/direct-shard rule; current role, positive `when`, no `unless`, `additional_layer3`, Domain auth). The rd-skills build verifies the Layer 3 index and integrity manifest.
Reference indexes: `references/runtime/reference-records/installed-client-change-builder.json`; `references/runtime/reference-records/<selected-layer3>.json` per selected owner.
Unresolved References: read these indexes directly. Reuse valid indexes. Per owner read missing indexes unless lists are exact (including `[]`). Omitted/null stays unresolved. New owners inherit no `[]`. Paths are relative to this Professional root. Apply record rules and `context_admissibility`. Read needed `record.path` before use. Exact References: reuse bodies or read assigned Host paths in full. Never splice installs or treat missing assets as empty. Pause dependent work and report gaps.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
