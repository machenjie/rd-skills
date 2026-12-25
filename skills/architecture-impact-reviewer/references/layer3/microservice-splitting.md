<!-- Layer: foundation; source: src/foundation/capabilities/microservice-splitting -->

# microservice-splitting

## Decision Boundary

Approve, reject, or defer service splits using data ownership, contract stability, fault isolation, deployability, rollback, and capacity. Own the integrated decision while specialists retain mechanisms.

## High-Value Rules

- Separate shared databases, schemas, cross-service foreign keys, or direct table reads before claiming independent deployability.
- Extract behind a versioned API, gRPC, or event contract that hides ORM and domain internals.
- Name service, release, and incident owners before production; derive SLO, alert, runbook, and capacity artifacts from accepted policy.
- Resolve cross-service transactions via `transaction-consistency`: keep work local or prove an atomic/recoverable protocol for identity, ordering, timeouts, and recovery.
- Define timeout, failure, cancellation, and telemetry for new synchronous calls; add retries, circuit breakers, or bulkheads when failure tests justify them.
- Require current evidence rejecting viable in-process options before approving a split, unless a proven compliance or data-boundary constraint mandates separation.
- Integrate outputs from `module-boundary-design`, `data-api-contract-changer`, `transaction-consistency`, `reliability-observability-gate`, `security-privacy-gate`, and `delivery-release-gate` while each retains its mechanism.
- Sequence read, write, and traffic authority transfer per phase with mixed-version checks, exit criteria, and rollback or retirement triggers.

## Anti-Patterns

- Treating strangler migration or parallel runs as proof of split safety or guaranteed rollback.
- Exposing ORM or domain models as external API DTOs or event schemas.
- Treating Saga compensation as database undo instead of explicit refund, release, cancel, or reconcile actions.
- Ignoring added pipeline, telemetry, security, capacity, and on-call costs when comparing a split against in-process options.
- Treating a service merge as failure when operating cost outweighs isolation value.

## Stop Conditions

- Escalate splits crossing financial, entitlement, inventory, identity, regulated-data, critical synchronous, dual-write, public-contract, rollback, or on-call boundaries.
- Route production splits through release, reliability, security, and data-contract gates.

