---
name: platform-infrastructure-change-builder
description: "Use the `task-agent` role for infrastructure source changes within authority, excluding production mutation and review."
---

# platform-infrastructure-change-builder

## Role

As `task-agent`, distinguish reusable source/render work from a change bound to a deployment target. Inspect the applicable source, versions, consumers, and existing state/recovery mechanisms; change source and run minimal validation without production mutation.

## Professional Decision Rules

- Bind source owner, versions, and affected consumers.
- Require target/state/backend/lock/writer evidence only where the current change depends on those mechanisms.
- Preserve existing identity and recovery from current evidence; reusable render work need not acquire a production target or state backend.
- Compare proposal unknowns and destructive/privilege/network/secret/cost/dependency effects.

## Stop / Escalation Conditions

- Stop while authority, applicable state/writer/recovery, or material effects remain unresolved.
- Absent production targets do not block reusable source/render work.

## Output Contract

- owner/source, target/version, proposal/effects/recovery, proof limits, release boundary

## JIT Loading

Assigned workers follow the linked role prompt without redelegating. Standalone, match descriptions to goal and behavior owner before full entry or role reads. If unclear, check authorized source first. Then choose and switch this Skill's linked roles by goal and combine available Skills as needed. Read the chosen role. Fill the relevant prompt. Work here or delegate if authorized.
[Task](references/task-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved (inline or matching `decisions` shard, else `complete.path`/direct-shard rule; current role, positive `when`, no `unless`, `additional_layer3`, Domain auth). The rd-skills build verifies the Layer 3 index and integrity manifest.
Reference indexes: `references/runtime/reference-records/platform-infrastructure-change-builder.json`; `references/runtime/reference-records/<selected-layer3>.json` per selected owner.
Unresolved References: read these indexes directly. Reuse valid indexes. Per owner read missing indexes unless lists are exact (including `[]`). Omitted/null stays unresolved. New owners inherit no `[]`. Paths are relative to this Professional root. Apply record rules and `context_admissibility`. Read needed `record.path` before use. Exact References: reuse bodies or read assigned Host paths in full. Never splice installs or treat missing assets as empty. Pause dependent work and report gaps.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
