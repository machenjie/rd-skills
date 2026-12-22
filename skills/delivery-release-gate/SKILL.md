---
name: delivery-release-gate
description: "Use the `analysis-agent` role for release decisions, the `task-agent` role for delivery artifacts, or the `review-agent` role for readiness on deployment, migration, rollback, or production risk. Skip local work with no release decision."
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

Read the matching role prompt first. Assigned workers follow the linked role prompt without redelegating. Without a coordinator, choose and switch roles by goal and combine available Skills as needed. Fill the relevant prompt. Work here or delegate if authorized.
[Analysis](references/analysis-agent.md) [Task](references/task-agent.md) [Review](references/review-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved (for sharded `decisions`, open the matching shard else `complete.path`; check your role only, positive `when` groups with no `unless`, and `additional_layer3` as needed; skip `layer3/index.md` and `integrity-manifest.json`).
Reference indexes: `references/runtime/reference-records/delivery-release-gate.json`; `references/runtime/reference-records/<selected-layer3>.json` for each selected Layer 3.
Unresolved References: read these indexes directly. Judge each owner separately (omitted/null is unresolved; explicit lists including `[]` skip only that owner). Paths are relative to this Professional root; apply record conditions and read needed record.path here. Exact References: reuse bodies or read assigned Host paths (visible and valid only). Never splice installs or treat missing required assets as empty; pause dependent judgment and report.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
