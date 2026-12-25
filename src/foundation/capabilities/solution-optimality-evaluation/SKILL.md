---
name: solution-optimality-evaluation
description: "`analysis-agent`/`task-agent`/`review-agent`: use when feasible solutions differ in hard constraints, total-change cost, or reversibility; skip when no material option remains."
---

# solution-optimality-evaluation

## Registry Trigger

**Use when**

- Feasible options differ in hard constraints, resource behavior, total-change cost, ownership, or reversibility.
- Claims of simpler, faster, cheaper, safer, or more future-proof require comparison with the strongest feasible alternative.

**Do not use when**

- Code or structure existence is unresolved; use `minimal-correct-implementation`.
- Architecture-wide placement is unresolved; use `architecture-tradeoff-analysis`.
- Algorithm or data-structure selection is unresolved; use `algorithm-data-structure-selection`.
- Language or runtime selection is unresolved; use `language-runtime-selection`.
- The language and runtime are fixed while runtime behavior is open; use `language-performance-safety`.
- Package or dependency choice is unresolved; use `package-dependency-management`.
- The open decision is a technology-stack commitment involving a framework, platform, datastore, infrastructure component, or managed service; use `technology-stack-selection`.
- A measured bottleneck is unresolved; use `profiling`.

## Skill Role

Choose feasible solutions by hard constraints, total-change cost, reversibility, option value, and evidence limits using accepted specialist conclusions.

## High-Value Rules

- Define problem, acceptance, hard constraints, non-goals, and decision owner without preferring a mechanism.
- Reject candidates with unproved correctness, compatibility, security, policy, or operability constraints; weighted scores cannot override gaps.
- Compare the selected option with the strongest simpler or established alternative and any decision-changing candidate.
- Compare total-change cost across implementation, coexistence, tests, release, ops, incidents, exit, deletion, and opportunity cost.
- Evaluate reversibility via rollback, migration, coexistence, information loss, and staged learning under costly exit.
- Compare combined solutions using accepted specialist conclusions as fixed inputs without reopening specialist choices.
- Record plausible omissions from discriminating resource and maintenance comparisons as decision limits.
- Require performance claims to identify workload, expected and worst cases, budget, environment, and measurement limits.

## Anti-Patterns

- Leave deferred cost or optimization without an owner, reopening condition, rollback clue, or residual risk.

## Stop Conditions

- Route architecture tradeoffs to `architecture-tradeoff-analysis`, existence to `minimal-correct-implementation`, and placement to `implementation-structure-design`.
- Route algorithms/data structures to `algorithm-data-structure-selection`, runtimes to `language-runtime-selection`, and fixed-runtime behavior to `language-performance-safety`.
- Route packages to `package-dependency-management`, budgets to `performance-budgeting`, bottlenecks to `profiling`, and proof to `quality-test-gate`.
- Route technology-stack commitments involving a framework, platform, datastore, infrastructure component, or managed service to `technology-stack-selection`.

## Output Contract

- solution decision with hard-constraint screen, selected option, strongest rejected alternatives, total-change cost, reversibility and option value, comparative proof and limits, reopening condition, and residual risk

## Targeted References

| Path | Type | Load when | Do not load when | Required by | Required output |
|---|---|---|---|---|---|
| [benchmarks and patterns](references/benchmarks-and-patterns.md) | benchmark-pattern | Feasible solution candidates differ in hard constraints total-change cost reversibility resource behavior or evidence limits | One solution is fixed by current constraints and no material alternative can change the decision | task-agent, review-agent, analysis-agent | option-comparison, selected-approach |
