<!-- Layer: foundation; source: src/foundation/capabilities/testability-seam-design -->

# testability-seam-design

## Decision Boundary

Define the smallest production-safe control, reset, and observation seam for nondeterminism, collaborators, and external effects. Consume test-data lifecycle decisions from `test-data-management`; exclude test portfolios and architecture redesign.

## High-Value Rules

- **Start from the behavior and failure mechanism.** Name the observable outcome, uncontrolled input, and evidence the seam should enable before choosing injection, wrapper, fake, hook, or interface shape.
- **Place the seam at a stable ownership boundary.** Prefer an existing composition, adapter, clock, repository, client, scheduler, or policy boundary over exporting private helpers or widening production APIs only for tests.
- **Control nondeterminism at its source.** Inject or capture time, randomness, identifiers, environment, scheduling, and external responses where they enter the behavior, preserving production defaults and concurrency semantics.
- **Match substitutes to material semantics.** Model state, ordering, error, timeout, cancellation, retry, transaction, and authorization behavior needed by the risk.
- Use integration or contract testing when the risk needs proof of the real boundary that a substitute cannot provide.
- **Keep test control separate from business authority.** A seam may supply inputs or observations but should not bypass validation, permission, invariants, lifecycle, or side-effect ownership present in production.
- **Expose a seam reset contract.** Define only the control and observation needed to honor accepted `test-data-management` fixture, namespace, sensitive-data, asynchronous-cleanup, and lifecycle decisions.
- **Prove the seam improves evidence without distorting design.** Show the named failure becomes reproducible and the production path remains unchanged in public behavior, wiring, and resource ownership.

## Anti-Patterns

- Export a private method, add production flags, or expose mutable state solely to assert implementation details.
- Introduce a broad interface or dependency-injection layer when a smaller existing boundary controls the risk.
- Use a fake that returns desired values while omitting the state transition, failure, ordering, or ownership semantics under test.

## Stop Conditions

Escalate unowned seams, weakened trust or invariant boundaries, test/production wiring drift, unfaithful substitutes, unsafe seam reset, or claims requiring a real dependency. Route unresolved test-data lifecycle ownership to `test-data-management`.

