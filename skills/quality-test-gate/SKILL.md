---
name: quality-test-gate
description: "Use `analysis-agent` for test strategy, `task-agent` for standalone tests or proof runs, and `review-agent` for coverage/freshness review. Supporting tests stay with the production owner."
---

# quality-test-gate

## Role

Map acceptance and failure paths to proving signals.

- **Analysis mode (`analysis-agent`):** Select the proof strategy.
- **Task mode (`task-agent`):** Prove the changed mechanism with current existing-check results or a necessary test change.
- **Review mode (`review-agent`):** Judge coverage and freshness.

## Professional Decision Rules

- Map each acceptance and material failure to one signal.
- Select the lowest level exercising the real boundary.
- Record stale, flaky, skipped, or partial evidence as limited.

## Stop / Escalation Conditions

- Stop before production mutation or authority overrun.
- Escalate unowned flaky, skipped, or partial evidence.
- Flag uncovered changed files or acceptance.

## Output Contract

- **Analysis mode (`analysis-agent`):** validation strategy; acceptance-to-signal mapping; uncovered acceptance.
- **Task mode (`task-agent`):** current check results and any necessary test change; covered behavior; remaining regression risk.
- **Review mode (`review-agent`):** coverage verdict; uncovered changed behavior; stale or missing proof.

## JIT Loading

Read the matching role prompt first. Assigned workers follow the linked role prompt without redelegating. Without a coordinator, choose and switch this Skill's linked roles by goal and combine available Skills as needed. Fill the relevant prompt. Work here or delegate if authorized.
[Analysis](references/analysis-agent.md) [Task](references/task-agent.md) [Review](references/review-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved (inline `selector.json`, or sharded `decisions`: matching shard else `complete.path`/direct-shard rule; current role, positive `when`, no `unless`, `additional_layer3`, Domain auth; skip `layer3/index.md` and `integrity-manifest.json`).
Reference indexes: `references/runtime/reference-records/quality-test-gate.json`; `references/runtime/reference-records/<selected-layer3>.json` for each selected Layer 3.
Unresolved References: read these indexes directly. Reuse valid loaded indexes; read only unresolved missing ones. Judge each owner separately (omitted/null unresolved; exact lists incl. `[]` skip only that owner; new owners inherit no old `[]`). Paths are relative to this Professional root; apply record rules and `context_admissibility`, reading needed `record.path` before first use. Exact References: reuse bodies or read assigned Host paths (visible full content). Never splice installs or treat missing assets as empty; pause dependent work and report.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
