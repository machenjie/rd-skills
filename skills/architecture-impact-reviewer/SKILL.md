---
name: architecture-impact-reviewer
description: "Use the `analysis-agent` role for module-boundary or dependency-direction analysis, or the `review-agent` role for independent assessment of a bounded architecture artifact. Skip isolated owner-internal edits with no structural impact."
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

Assigned workers follow the linked role prompt without redelegating. Otherwise choose and switch roles by goal and combine available Skills as needed. Work here or delegate if authorized. Fill the relevant prompt locally.
[Analysis](references/analysis-agent.md) [Review](references/review-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved.
Reference indexes: `references/runtime/reference-records/architecture-impact-reviewer.json`; `references/runtime/reference-records/<selected-layer3>.json` for each selected Layer 3.
Unresolved References: read these indexes directly. Paths are relative to this Professional root; apply record conditions and read needed record.path here. Exact References: reuse bodies or read assigned Host paths. Avoid catalog preload.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
