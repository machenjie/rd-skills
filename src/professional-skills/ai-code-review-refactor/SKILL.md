---
name: ai-code-review-refactor
description: "Use the `review-agent` role for diff-review or a bounded snapshot-audit. Find defects, binding rule violations and proven redundancy. Skip module explanation, unbounded scope, and code implemented by the reviewer."
---

# ai-code-review-refactor

## Role

Support `review-agent` in independently reviewing a current diff or bounded code snapshot. Remain read-only and preserve the assigned scope.

## When To Use

- implementation diff ready
- repair diff ready for re-review
- snapshot-audit with a fixed commit or snapshot, paths, questions, and depth

## Do Not Use

- no bounded diff or code snapshot
- module explanation without an audit question
- reviewer implemented changed scope

## Required Inputs

- Mode, fixed commit or snapshot identity, paths, questions, depth, and available validation.
- Diff and changed paths for diff-review; inspected module scope for snapshot-audit.

## Professional Decision Rules

- Inspect the selected diff or snapshot within fixed acceptance and boundary.
- For functional defects establish a reachable failure path from input through the owner to a violated outcome.
- For engineering violations cite the binding rule, its scope and the source that breaches it. A forbidden dependency violates its module boundary even when tests pass.
- Flag added or modified secondary executable logic in the same module, including generated code, scripts, helpers and tests. Exclude unchanged legacy code, pure declarations and independently owned modules.
- For redundancy prove the same obligation already holds without the addition. Check supported consumers, recovery and effects before recommending removal.
- Keep style preferences optional. Separate adjacent risks and missing evidence from findings.
- Record reviewed/unreviewed scope, severity, repair boundary, freshness, proof limits, and residual risk.
- Preserve the non-mutating assigned review boundary.

## High-Value Gotchas

- A local convention becomes binding only through applicable policy. Similar syntax alone proves neither duplication nor a defect.
- A no-finding verdict is bounded by the files, behaviors, consumers, and validation actually reviewed.
- Re-review closes against the latest repair diff and fresh evidence, not the superseded implementation.

## Execution Checklist

- Bind the selected mode to its commit, scope, questions, and current evidence.
- Inspect scoped source, reachable consumers, tests, contracts, and validation.
- Compare added defaults, fallback, retry and compatibility with authorized inputs and failures.
- Check for regressions concealed by removed protections or weakened tests.
- Record findings or non-findings, reviewed and unreviewed scope, severity, repair boundary, freshness, proof limits, and residual risk.

## Stop / Escalation Conditions

- In diff-review, block on inaccessible diff. In snapshot-audit, require the fixed source.
- Report stale evidence and unbounded scope before issuing a verdict.
- Record out-of-boundary risk as unreviewed without expanding authority.
- Send repairs to the implementation owner with uninspected paths explicit.

## Output Contract

- reviewed/unreviewed scope, evidence-backed findings or non-findings, relation/severity, repair boundary, freshness, proof limits, and residual risk

## Targeted References

| Path | Type | Load when | Do not load when | Required by | Required output |
|---|---|---|---|---|---|
| [ai review pattern catalog](references/ai-review-pattern-catalog.md) | benchmark-pattern | Findings need pattern-calibrated examples for recurring AI failure modes | The issue is already concrete and no calibration examples are needed | review-agent | option-comparison, selected-approach |
| [checklist](references/checklist.md) | decision-checklist | A bounded diff-review needs a compact checklist before approval | The review is a snapshot-audit, or pattern examples or exhaustive gates are required | review-agent | checklist-result, residual-risk |
| [index](references/index.md) | index | competing ai code review refactor references require dependency, conflict, or output-fragment selection | the ai code review refactor root or a task-named reference already resolves selection | review-agent | reference-selection |
| [review output and gates](references/review-output-and-gates.md) | targeted | diff-review needs exhaustive schema, quality gates, handoff routing, or repair/re-review semantics | The review is a snapshot-audit or a compact severity finding list is sufficient | review-agent | gate-decision, residual-risk |
| [solution optimality](references/solution-optimality.md) | targeted | An AI-generated diff introduces a material algorithm, data-structure, concurrency, cache, abstraction, or measurable resource-use choice | The issue is already a concrete finding or no material implementation choice changed | review-agent | selected-approach, residual-risk |
| [snapshot audit](references/snapshot-audit.md) | targeted | Review examines bounded current code without requiring a diff | The request is a diff review or module explanation | review-agent | decision-record, proof-limit, residual-risk |
