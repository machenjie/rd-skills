<!-- Layer: foundation; source: src/foundation/capabilities/numerical-correctness -->

# numerical-correctness

## Decision Boundary

Protect numerical meaning across input domains, algorithms, representations, and independent verification.

## High-Value Rules

- Bind inputs to units, dimensions, shape, valid ranges, and finite-value policy.
- Define error-budget allocation across input uncertainty, approximation, rounding, and accumulation.
- Distinguish ill-conditioned problems from unstable algorithms before selecting a repair.
- Choose absolute and relative tolerances from scale and the reference value, including behavior near zero.
- Inspect overflow, underflow, cancellation, and precision conversions through intermediate values.
- Preserve required invariants across reduction order, parallel execution, and mixed precision.
- Compare against an independent reference, analytic solution, or justified metamorphic relation.
- Bound reproducibility claims by seeds, algorithms, devices, versions, and nondeterministic execution.

## Anti-Patterns

- One global epsilon hides unit differences, near-zero errors, or large-scale drift.
- A stable result solves the wrong model or accepts invalid shape and non-finite inputs.
- Matching the implementation against itself substitutes correlation for an independent oracle.
- A seed or one backend result is presented as portable bitwise reproducibility.

## Stop Conditions

- Stop numerical acceptance when units, input domain, error budget, or an independent oracle remains unresolved.

