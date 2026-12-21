---
name: testability-seam-design
description: "`analysis-agent`/`task-agent`/`review-agent`: use when behavior needs deterministic seams for time, randomness, UUIDs, collaborators, or external I/O; skip when seams are adequate."
---

# testability-seam-design

## Registry Trigger

**Use when**

- Tests need a seam at a public behavior boundary via dependency injection, fake, stub, mock, or spy.
- Characterization tests cover unexported helpers whose behavior is observed through public boundaries.
- Tests need a deterministic clock, controlled randomness/UUIDs, or external I/O isolation with a reset contract.

**Do not use when**

- no task-local testability seam design decision is required
- fixture builder seed snapshot golden namespace sensitive-data or asynchronous data cleanup ownership is the unresolved decision

## Skill Role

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

## Output Contract

- testability-seam decision with behavior and failure mechanism, stable placement, controlled inputs, substitute fidelity, production-default preservation, accepted test-data decision, seam reset/observation obligations, evidence gain, and proof limits

## Targeted References

| Path | Type | Load when | Do not load when | Required by | Required output |
|---|---|---|---|---|---|
| [benchmarks and patterns](references/benchmarks-and-patterns.md) | benchmark-pattern | real boundary fake stub mock or deterministic seam remains undecided | one existing production seam exposes the failure mechanism | analysis-agent, task-agent, review-agent | option-comparison, selected-approach |
| [checklist](references/checklist.md) | decision-checklist | test design affects visibility doubles nondeterminism seam reset or characterization after test-data ownership is accepted | test-data ownership is unresolved or public behavior is testable without a new seam | analysis-agent, task-agent, review-agent | checklist-result, validation-plan |
| [evidence patterns](references/evidence-patterns.md) | evidence-pattern | double fidelity determinism or seam reset compliance with an accepted test-data decision needs proof | test-data ownership is unresolved or current tests prove each seam claim | analysis-agent, task-agent, review-agent | evidence-record, proof-limit, residual-risk |
