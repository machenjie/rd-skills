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

Read the matching role prompt first. Assigned workers follow the linked role prompt without redelegating. Without a coordinator, choose and switch this Skill's linked roles by goal and combine available Skills as needed. Fill the relevant prompt. Work here or delegate if authorized.
[Task](references/task-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved (for sharded `decisions`, open the matching shard else `complete.path`; check your role only, positive `when` groups with no `unless`, and `additional_layer3` as needed; skip `layer3/index.md` and `integrity-manifest.json`).
Reference indexes: `references/runtime/reference-records/platform-infrastructure-change-builder.json`; `references/runtime/reference-records/<selected-layer3>.json` for each selected Layer 3.
Unresolved References: read these indexes directly. Judge each owner separately (omitted/null is unresolved; explicit lists including `[]` skip only that owner). Paths are relative to this Professional root; apply record conditions and read needed record.path here. Exact References: reuse bodies or read assigned Host paths (visible and valid only). Never splice installs or treat missing required assets as empty; pause dependent judgment and report.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
