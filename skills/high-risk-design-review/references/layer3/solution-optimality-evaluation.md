<!-- Layer: foundation; source: src/foundation/capabilities/solution-optimality-evaluation -->

# solution-optimality-evaluation

## Decision Boundary

Choose feasible solutions by hard constraints, total-change cost, reversibility, option value, and evidence limits, using accepted specialist conclusions as fixed inputs.

## High-Value Rules

- Define the problem, acceptance, hard constraints, non-goals, and decision owner without preferring a mechanism.
- Reject candidates with unproved correctness, compatibility, security, policy, or operability constraints; weighted scores cannot override hard-constraint gaps.
- Compare the selected option with the strongest feasible simpler or established alternative and any candidate capable of changing the decision.
- Compare total-change cost across implementation, coexistence, testing, release, operation, incidents, exit, deletion, and opportunity cost.
- Evaluate reversibility through rollback, migration, coexistence, information loss, and staged learning's option value under uncertain or costly exit.
- Compare combined solutions using accepted specialist conclusions as fixed facts and constraints, exposing evidence limits without reopening specialist selection.
- Record plausible omissions from discriminating resource and maintenance comparisons as decision limits.
- Require performance claims to identify workload, expected and worst cases, budget, environment, and measurement limits.

## Anti-Patterns

- Deferred cost or optimization has no owner, reopening condition, rollback clue, or residual-risk statement.

## Stop Conditions

- Route architecture-wide tradeoffs to `architecture-tradeoff-analysis`, existence to `minimal-correct-implementation`, and placement to `implementation-structure-design`.
- Route algorithm or data-structure selection to `algorithm-data-structure-selection`.
- Route language or runtime selection to `language-runtime-selection`, and fixed-runtime behavior to `language-performance-safety`.
- Route package or dependency choice to `package-dependency-management`.
- Route technology-stack commitments involving a framework, platform, datastore, infrastructure component, or managed service to `technology-stack-selection`.
- Route budgets to `performance-budgeting`, disputed bottlenecks to `profiling`, and executable proof to `quality-test-gate`.

