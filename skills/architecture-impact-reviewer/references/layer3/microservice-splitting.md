<!-- Layer: foundation; source: src/foundation/capabilities/microservice-splitting -->

# microservice-splitting

## Decision Boundary

Approve, reject, or defer a service split from business/data ownership, contract stability, failure isolation, deployability, rollback, and operating capacity. Own the integrated decision and transition exit criteria while named specialists retain their mechanisms. Compare the selected benefit, such as reduced coupling or improved fault or resource isolation, with distributed-system and operating costs. A proven compliance or data-boundary constraint can require separation independently of those benefits.

## High-Value Rules

- Shared databases, shared schemas, cross-service foreign keys, or direct table reads block independent deployability until data ownership is separated or mediated through contracts/events.
- Extract only behind a versioned API, gRPC, or event contract that excludes ORM and domain internals.
- An independently deployed service names accountable service, release, and incident owners before production. Accepted service levels, failure modes, or platform policy determine its SLO, alert, dashboard, runbook, capacity, and escalation artifacts.
- Select transaction boundaries through `transaction-consistency`: keep work local or prove the accepted atomic or recoverable cross-participant protocol, including identity, ordering, timeout, participant failure, and recovery limits.
- Define timeout, failure, cancellation, and observability behavior for every new synchronous call. Add retries, circuit breaking, bulkheads, or degradation only when dependency criticality, overload, and failure tests justify the mechanism.
- Approve a split only when current evidence rejects viable in-process alternatives.
- Integrate accepted outputs from `module-boundary-design`, `data-api-contract-changer`, `transaction-consistency`, `reliability-observability-gate`, `security-privacy-gate`, and `delivery-release-gate`, with each specialist retaining its mechanism.
- Plan the transfer of read, write, and traffic authority between the old and new paths for each migration phase. Define the mixed-version checks, observable exit conditions, and triggers for rollback, forward repair, or retirement.

## Anti-Patterns

- Assume strangler migration or parallel run proves split safety or guarantees rollback to the in-process path.
- Expose ORM or domain models as external API DTOs or event schemas.
- Treat Saga compensation as database undo instead of an explicit refund, release, cancel, or reconcile action.
- Ignore the added pipeline, telemetry, configuration, capacity, security, and on-call cost when judging a split.
- Treat merging a service as failure when independent deployment never materialized or operating cost exceeds isolation value.

## Stop Conditions

Escalate splits crossing financial, entitlement, inventory, identity, regulated-data, critical synchronous, migration/dual-write, public-contract, rollback, ownership, or on-call boundaries. Route production splits through release, reliability, security, and data gates.

