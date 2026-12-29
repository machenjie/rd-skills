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

## When To Use

- standalone test implementation or validation strategy
- test fixtures, mocks, or validation infrastructure change independently of repository harness logic and CI runner infrastructure
- explicit proof coverage or current validation, even without production edits

## Do Not Use

- tests or fresh validation are supporting obligations of a production implementation
- validation already fresh and complete

## Required Inputs

- observable acceptance and non-goals
- validation entry points material risks and execution constraints
- **Analysis mode (`analysis-agent`):** current behavior, existing tests, and uncovered acceptance risks.
- **Task mode (`task-agent`):** changed paths, behavior or failure hypothesis, and repository validation entry points. A recurrence test also needs the accepted prior failure mechanism.
- **Review mode (`review-agent`):** changed behavior, supplied proof, and freshness marker.

## Professional Decision Rules

- Map each acceptance and material failure to one signal.
- Select the lowest level exercising the real boundary.
- Record stale, flaky, skipped, or partial evidence as limited.

## High-Value Gotchas

- A broad green suite can miss the changed mechanism.
- A mock or stale result can prove the harness instead of current behavior.

## Execution Checklist

- **Analysis mode:** Map acceptance and material failure paths to test levels.
- **Task mode:** Run applicable existing checks after the final material edit.
- **Task mode:** Add or change the smallest proving test only when existing checks miss a material mechanism.
- **Task mode:** Capture the current result and the behavior it proves.
- **Review mode:** Judge changed-file, negative-path, and freshness coverage.
- Record unproved scope with its owner and release consequence.

## Stop / Escalation Conditions

- Stop before production mutation or authority overrun.
- Escalate unowned flaky, skipped, or partial evidence.
- Flag uncovered changed files or acceptance.

## Output Contract

- **Analysis mode (`analysis-agent`):** validation strategy; acceptance-to-signal mapping; uncovered acceptance.
- **Task mode (`task-agent`):** current check results and any necessary test change; covered behavior; remaining regression risk.
- **Review mode (`review-agent`):** coverage verdict; uncovered changed behavior; stale or missing proof.

## Targeted References

| Path | Type | Load when | Do not load when | Required by | Required output |
|---|---|---|---|---|---|
| [checklist](references/checklist.md) | decision-checklist | Ordinary acceptance-to-test mapping needs a compact checklist | The root checklist already covers the bounded change | analysis-agent, task-agent, review-agent | checklist-result, validation-plan |
| [index](references/index.md) | index | competing quality test gate references require dependency, conflict, or output-fragment selection | the quality test gate root or a task-named reference already resolves selection | analysis-agent, task-agent, review-agent | reference-selection |
| [test output and gates](references/test-output-and-gates.md) | targeted | A named migration, security, release, financial, concurrency, public-contract, integration, or multi-boundary validation risk needs deeper calibration, or artifact-provenance verification is required | A local targeted test is sufficient and no artifact-provenance check is required | analysis-agent, task-agent, review-agent | gate-decision, residual-risk |
| [test structure boundaries](references/test-structure-boundaries.md) | targeted | Fixtures, mocks, golden data, shared helpers, private access, or test placement affect correctness | No test-structure decision exists | analysis-agent, task-agent, review-agent | validation-plan, proof-limit |
