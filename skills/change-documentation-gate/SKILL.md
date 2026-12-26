---
name: change-documentation-gate
description: "Use `task-agent` to create or edit source-backed docs, or `review-agent` to review doc accuracy and coverage (including migration docs only without rollback/release readiness). Skip code-only work."
---

# change-documentation-gate

## Role

Support `task-agent` and `review-agent` for source-owned documentation accuracy,
including standalone documentation and guidance maintained after behavior changes.

- **Task mode (`task-agent`):** Create or edit the requested documentation at its owning source.
- **Review mode (`review-agent`):** Judge the requested guidance against its sources, audience task, and currentness.

## Professional Decision Rules

- Honor standalone documentation requests without inventing a behavior delta; unchanged runtime behavior is not a reason to skip them.
- For behavior changes, update affected documentation or justify a no-docs decision from audience impact. Keep implementation with its selected Primary and unresolved business or architecture decisions with their owners.
- Place facts in the owning source and regenerate derived documentation instead of duplicating unstable details.
- Keep examples consistent with current names, defaults, errors, and version behavior.
- Match validation to the changed content: text diffs, affected links, changed commands/examples, or diagram meaning and target format. Render when presentation or generated output is affected; a prose correction needs no unrelated checks.
- Apply migration, runbook, ADR, release, or disclosure checks only to the affected artifact and its actual risk.

## Stop / Escalation Conditions

- Stop release when changed audience behavior lacks documentation or a source-backed no-docs rationale.
- Stop a no-docs decision when affected audiences or documentation sources have not been inspected; this decision does not replace an explicit documentation request.
- Stop publishing when docs expose secrets, internal topology, tenant-sensitive details, unapproved security posture, or customer/audit data without safe-disclosure review.
- Resolve evidence required by the affected artifact before closure. Migrations need recovery; runbooks need expected signals and escalation; ADRs need decision authority; incident/compliance records need applicable approval or retention.

## Output Contract

- **Task mode (`task-agent`):** documentation changes; source mapping and validation limits; outstanding affected documentation, if any.
- **Review mode (`review-agent`):** documentation verdict; accuracy and coverage findings; unverified claims and validation limits.

## JIT Loading

Read the matching role prompt first. Assigned workers follow the linked role prompt without redelegating. Without a coordinator, choose and switch this Skill's linked roles by goal and combine available Skills as needed. Fill the relevant prompt. Work here or delegate if authorized.
[Task](references/task-agent.md) [Review](references/review-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved (inline `selector.json`, or sharded `decisions`: matching shard else `complete.path`/direct-shard rule; current role, positive `when`, no `unless`, `additional_layer3`, Domain auth; skip `layer3/index.md` and `integrity-manifest.json`).
Reference indexes: `references/runtime/reference-records/change-documentation-gate.json`; `references/runtime/reference-records/<selected-layer3>.json` for each selected Layer 3.
Unresolved References: read these indexes directly. Reuse valid loaded indexes; read only unresolved missing ones. Judge each owner separately (omitted/null unresolved; exact lists incl. `[]` skip only that owner; new owners inherit no old `[]`). Paths are relative to this Professional root; apply record rules and `context_admissibility`, reading needed `record.path` before first use. Exact References: reuse bodies or read assigned Host paths (visible full content). Never splice installs or treat missing assets as empty; pause dependent work and report.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
