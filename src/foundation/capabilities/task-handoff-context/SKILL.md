---
name: task-handoff-context
description: "Select evidence-bearing context for a downstream consumer after work when claims, artifacts, validation, unresolved decisions, or omissions must cross a boundary."
---

# task-handoff-context

## Registry Trigger

**Use when**

- completed work has decision-changing claims or evidence to transfer to a named downstream consumer for a stated purpose
- candidate transfer may be lossy, stale, contradictory, overinclusive, or missing material context

**Do not use when**

- context is being selected before or during the current decision
- the request is to define a control-owned transfer schema, format, or process

## Skill Role

Decide what context must cross a downstream boundary after work.
`task-context-selection` owns working context before or during a decision. This
Skill does not define field names, format, phases, routing, or closure.

## Inputs

- downstream consumer, purpose, and the decision or next action they own
- candidate decision-changing claims, exact artifacts, latest diff, and validation
- unresolved decisions, constraints, findings, owners, exclusions, and known conflicts

## High-Value Rules

- Select decision-changing claims after naming their downstream consumer and owned next action.
- Bind included claims to exact artifacts, source identity, latest diff when code changed, and fresh validation with coverage and proof limits.
- Preserve unresolved decisions, constraints, findings, owners, and next actions rather than summarizing them away.
- Select exclusions and omissions explicitly with their safety basis or downstream decision impact.
- Define staleness and reload triggers when material changes affect artifacts, diffs, validation, constraints, or findings.
- Keep contradictory evidence visible and specify which verification fact reconciles the conflict.
- Detect lossy transfer if compression drops artifact identity, qualifications, unresolved decisions, or proof limits.
- Report residual uncertainty and proof limits when the selected transfer cannot close a downstream risk.

## Anti-Patterns

- Treating a summary without exact artifacts, latest diff, or fresh validation as proof of inspected changes.
- Assuming passing evidence for one claim covers omitted constraints or findings.
- Dropping contradictions silently because shorter handoffs hide reconciliation risks.

## Execution Checklist

1. Identify consumer, purpose, exact artifacts, latest diff, and fresh validation before summarizing.
2. Verify unresolved decisions, omissions, reload triggers, contradictions, and proof limits remain explicit.

## Stop Conditions

- Return `insufficient` when the downstream consumer or purpose is unknown.
- Return `contradictory` when supplied evidence conflicts and the transfer cannot preserve both sides with a reconciliation path.

## Output Contract

- downstream-context transfer decision with consumer, purpose, included claims, exact artifacts and latest diff, fresh validation, unresolved decisions, constraints, owner, next action, findings, proof limits, exclusions, omissions, staleness and reload triggers, contradictions, lossy-transfer risks, and residual uncertainty

## Targeted References

| Path | Type | Load when | Do not load when | Required by | Required output |
|---|---|---|---|---|---|
| [task context](references/task-context-checklist.md) | decision-checklist | candidate transfer needs claim artifact freshness omission contradiction or loss comparison | consumer purpose included evidence exclusions and reload triggers are already explicit | analysis-agent, review-agent | checklist-result, residual-risk |
