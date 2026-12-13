<!-- Layer: foundation; source: src/foundation/capabilities/regression-testing -->

# regression-testing

## Decision Boundary

Protect an accepted prior failure at the narrowest boundary that preserves its
causal trigger and observable result. Exclude speculative guards and release verdicts.

## High-Value Rules

- Preserve the causal trigger, fixture, observable failure, and real boundary.
- Prove counterfactual value or state its limit.
- Scan same-pattern paths, classify their task relation, and assert allowed plus forbidden effects with deterministic or bounded observation.
- Broad retry, stale evidence, or a green adjacent behavior is not recurrence proof.

## Anti-Patterns

- Local success substituted for evidence of the regression testing contract.

## Stop Conditions

- Stop when reproduction is unsafe, requires irreversible/shared effects, or leaves material same-pattern exposure without accepted detection and ownership.

