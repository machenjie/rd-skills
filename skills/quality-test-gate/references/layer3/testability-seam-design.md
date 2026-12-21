<!-- Layer: foundation; source: src/foundation/capabilities/testability-seam-design -->

# testability-seam-design

## Decision Boundary

Define the smallest production-safe control, reset, and observation seam for nondeterminism, collaborators, and external effects. Consume test-data lifecycle decisions from `test-data-management`; exclude test portfolios and redesign.

## High-Value Rules

- **Start from behavior and failure mechanism.** Name the observable outcome, uncontrolled input, and needed evidence before choosing injection, wrapper, fake, or interface shape.
- **Place seams at stable ownership boundaries.** Prefer existing composition, adapter, clock, repository, client, or policy boundaries over exporting private helpers for tests.
- **Control nondeterminism at its source.** Inject or capture time, randomness, IDs, environment, scheduling, and external responses at entry while preserving production defaults and concurrency.
- **Match substitutes to material semantics.** Model state transitions, ordering, errors, timeouts, cancellation, retries, transactions, and authorization relevant to the risk.
- **Keep test control separate from business authority.** Let seams supply inputs or observations without bypassing production validation, permissions, invariants, or side-effect ownership.
- **Expose a seam reset contract.** Support accepted `test-data-management` fixture, namespace, sensitive-data, async-cleanup, and lifecycle rules without inventing separate data ownership.
- **Prove evidence gain without design distortion.** Demonstrate the target failure reproduces cleanly while public behavior, production wiring, and resource ownership stay unchanged.

## Anti-Patterns

- Exporting private methods, adding test-only production flags, or exposing mutable state to assert internals.
- Introducing broad interfaces or DI layers when a smaller existing boundary controls the risk.
- Using fakes that return happy-path values while omitting state, failure, ordering, or ownership semantics.

## Stop Conditions

- Escalate unowned seams, weakened trust or invariant boundaries, test/production wiring drift, unfaithful substitutes, or unsafe resets.
- Use integration or contract testing when proof requires a real boundary a substitute cannot provide.
- Route unresolved test-data lifecycle ownership to `test-data-management`.

