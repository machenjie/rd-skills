---
name: delivery-release-gate
description: "Use `analysis-agent` for release plans, `task-agent` for delivery artifacts, or `review-agent` for deployment, real migration, compatibility, or rollback readiness. Skip local implementation or documentation without a release decision."
---

# delivery-release-gate

## Role

- **Analysis mode (`analysis-agent`):** select rollout, containment, and recovery.
- **Task mode (`task-agent`):** produce the accepted release artifact and rollback metadata.
- **Review mode (`review-agent`):** judge rollout and recovery readiness.

## Professional Decision Rules

- Name the release decision owner.
- Load the named Reference for the open output.
- Require authority before action.

## Stop / Escalation Conditions

- Block stale artifact/environment, authority, containment, compatibility/migration, infrastructure-state, or recovery evidence.
- Refuse destructive, privileged, irreversible, or secret-bearing production action absent authority, sandbox/preview, recovery, and redaction.

## Output Contract

- **Analysis mode (`analysis-agent`):** release plan; authority boundary; rollout and rollback decisions.
- **Task mode (`task-agent`):** release artifact; provenance, compatibility, and rollback metadata.
- **Review mode (`review-agent`):** go/no-go verdict; readiness gaps; unreviewed deployment risk.

## JIT Loading

Read the matching role prompt first. Assigned workers follow the linked role prompt without redelegating. Without a coordinator, choose and switch this Skill's linked roles by goal and combine available Skills as needed. Fill the relevant prompt. Work here or delegate if authorized.
[Analysis](references/analysis-agent.md) [Task](references/task-agent.md) [Review](references/review-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved (inline `selector.json`, or sharded `decisions`: matching shard else `complete.path`/direct-shard rule; current role, positive `when`, no `unless`, `additional_layer3`, Domain auth; skip `layer3/index.md` and `integrity-manifest.json`).
Reference indexes: `references/runtime/reference-records/delivery-release-gate.json`; `references/runtime/reference-records/<selected-layer3>.json` for each selected Layer 3.
Unresolved References: read these indexes directly. Reuse valid loaded indexes; read only unresolved missing ones. Judge each owner separately (omitted/null unresolved; exact lists incl. `[]` skip only that owner; new owners inherit no old `[]`). Paths are relative to this Professional root; apply record rules and `context_admissibility`, reading needed `record.path` before first use. Exact References: reuse bodies or read assigned Host paths (visible full content). Never splice installs or treat missing assets as empty; pause dependent work and report.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
