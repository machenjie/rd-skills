---
name: task-context-selection
description: "Select facts, artifacts, Layer 3 Skills, and References when decision context is stale, redundant, uncertain, or over budget; skip transfer and sufficient current context."
---

# task-context-selection

## Registry Trigger

**Use when**

- a working decision needs a minimum set of current facts, artifacts, Layer 3 Skills, or References
- candidate context is stale, irrelevant, redundant, uncertain, or exceeds the available budget
- interrupted work resumes with partial changes or an operation whose outcome is unknown

**Do not use when**

- current non-redundant context already supports the decision with no material omission
- context must be packaged or transferred downstream

## Skill Role

Select working context before or during one decision. Do not define routing,
phases, permissions, or downstream transfer; `task-handoff-context` owns
packaging context for another agent.

## Inputs

- the exact current decision, alternatives, and failure boundary
- candidate facts and artifacts with source identity and freshness basis
- candidate Layer 3 Skills and References, plus the available context budget

## High-Value Rules

- Include only context that distinguishes an alternative, constraint, or failure boundary in the current decision.
- Record source identity, freshness basis, and decision use for each included fact or artifact.
- Select Layer 3 Skills and References when their content supplies a non-redundant fact, method, constraint, or comparison needed now.
- Exclude irrelevant, stale, or redundant context while logging omissions that could change the decision.
- Refresh an included item when a material state change invalidates its freshness basis or decision use.
- Preserve authoritative evidence under budget limits by compressing or dropping replaceable narrative first.
- Report uncertainty and residual risk directly instead of filling gaps with plausible narrative.

## Anti-Patterns

- Treating volume of context as proof that an unsupported fact is reliable.
- Treating a recent timestamp alone as proof of freshness for current state.
- Loading familiar material without a named decision use, or dropping source identity and material omissions under budget pressure.

## Execution Checklist

1. Name the decision, compare candidate source/freshness/use, and keep minimum non-redundant evidence.
2. Record exclusions, omissions, refresh triggers, budget tradeoffs, and residual uncertainty.

## Stop Conditions

- Return `insufficient` when a material fact lacks source identity or a defensible freshness basis.
- Stop selection when available budget cannot hold the minimum decision evidence, naming displaced evidence and tradeoffs.

## Output Contract

- working-context selection with current decision, selected facts and artifacts, source, freshness, decision use, selected Layer 3 Skills and References, excluded context, refresh triggers, omissions, uncertainty, context-budget tradeoff, and residual risk

## Targeted References

| Path | Type | Load when | Do not load when | Required by | Required output |
|---|---|---|---|---|---|
| [context selection](references/context-selection-checklist.md) | decision-checklist | working context needs freshness or budget comparison or interrupted work resumes with partial changes or unknown outcomes | current context and refresh conditions are explicit with no unresolved interruption state | analysis-agent, task-agent, review-agent | checklist-result, residual-risk |
