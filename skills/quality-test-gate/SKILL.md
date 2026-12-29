---
name: quality-test-gate
description: "Use `analysis-agent` for test strategy, `task-agent` for standalone tests or proof runs, and `review-agent` for coverage/freshness review. Supporting tests stay with the production owner."
---

# quality-test-gate

## Role

Map acceptance and failure paths to proving signals.

- **Analysis mode (`analysis-agent`):** Select the proof strategy.
- **Task mode (`task-agent`):** Prove the changed mechanism with current existing-check results or a necessary test change.
- **Review mode (`review-agent`):** Judge coverage and freshness. Before judging what results prove, read and apply each selected owner's `evidence-pattern` references when triggered, even after completing its checklist.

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

Assigned workers follow the linked role prompt without redelegating. Standalone, match descriptions to goal and behavior owner before full entry or role reads. If unclear, check authorized source first. Then choose and switch this Skill's linked roles by goal and combine available Skills as needed. Read the chosen role. Fill the relevant prompt. Work here or delegate if authorized.
[Analysis](references/analysis-agent.md) [Task](references/task-agent.md) [Review](references/review-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved (inline or matching `decisions` shard, else `complete.path`/direct-shard rule; current role, positive `when`, no `unless`, `additional_layer3`, Domain auth). The rd-skills build verifies the Layer 3 index and integrity manifest.
Reference indexes: `references/runtime/reference-records/quality-test-gate.json`; `references/runtime/reference-records/<selected-layer3>.json` per selected owner.
Unresolved References: read these indexes directly. Reuse valid indexes. Per owner read missing indexes unless lists are exact (including `[]`). Omitted/null stays unresolved. New owners inherit no `[]`. Paths are relative to this Professional root. Apply record rules and `context_admissibility`. Read needed `record.path` before use. Exact References: reuse bodies or read assigned Host paths in full. Never splice installs or treat missing assets as empty. Pause dependent work and report gaps.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
