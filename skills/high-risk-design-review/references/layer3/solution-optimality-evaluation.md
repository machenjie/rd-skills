<!-- Layer: foundation; source: src/foundation/capabilities/solution-optimality-evaluation -->

# solution-optimality-evaluation

## Decision Boundary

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

