---
name: architecture-impact-reviewer
description: "Use `analysis-agent` for module-boundary, dependency-direction, or unresolved owner-internal structure analysis, or `review-agent` for bounded architecture artifact review. Skip fixed-placement edits."
---

# architecture-impact-reviewer

## Role

- **Analysis mode (`analysis-agent`):** select a source-backed placement without claiming edits or approval.
- **Review mode (`review-agent`):** independently return `Approved`, `Returned`, or `Blocked`; never repair the artifact.

## Professional Decision Rules

- Preserve placement with its declared owner.
- Select named References for active consumer/data, dependency/enforcement, reversibility, or alternative risks.
- Record public/private surface and authority.

## Stop / Escalation Conditions

- Stop structural decisions missing applicable owner, surface, dependency, data, reversibility, or smaller-alternative evidence.
- Reuse authorization for ordinary read/search and respect Host permissions. For an inspected mutating or sensitive operation, require the applicable scope, recovery, and redaction evidence; these read-only roles do not perform the mutation.
- A blocked review names the missing evidence, unblock condition, repair owner, and handoff.

## Output Contract

- placement decision, architecture verdict, and structural risk
- **Analysis mode (`analysis-agent`):** placement decision, rejected alternatives, and dependency and consumer impact.
- **Review mode (`review-agent`):** architecture verdict, boundary findings, and unreviewed structural risk.

## JIT Loading

Read the matching role prompt first. Assigned workers follow the linked role prompt without redelegating. Without a coordinator, choose and switch this Skill's linked roles by goal and combine available Skills as needed. Fill the relevant prompt. Work here or delegate if authorized.
[Analysis](references/analysis-agent.md) [Review](references/review-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved (inline `selector.json`, or sharded `decisions`: matching shard else `complete.path`/direct-shard rule; current role, positive `when`, no `unless`, `additional_layer3`, Domain auth; skip `layer3/index.md` and `integrity-manifest.json`).
Reference indexes: `references/runtime/reference-records/architecture-impact-reviewer.json`; `references/runtime/reference-records/<selected-layer3>.json` for each selected Layer 3.
Unresolved References: read these indexes directly. Reuse valid loaded indexes; read only unresolved missing ones. Judge each owner separately (omitted/null unresolved; exact lists incl. `[]` skip only that owner; new owners inherit no old `[]`). Paths are relative to this Professional root; apply record rules and `context_admissibility`, reading needed `record.path` before first use. Exact References: reuse bodies or read assigned Host paths (visible full content). Never splice installs or treat missing assets as empty; pause dependent work and report.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
