---
name: microservice-splitting
description: "`analysis-agent`/`task-agent`/`review-agent`: use when a service split affects ownership, deployment, scaling, isolation, contracts, or data; skip without a split decision."
---

# microservice-splitting

## Registry Trigger

**Use when**

- evaluate service split boundaries ownership deployment data and operational cost

**Do not use when**

- no task-local microservice splitting decision is required

## Skill Role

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

## Output Contract

- State the split decision (approve, reject, or defer), business and runtime boundaries, and reasons for rejection or deferral.
- Identify code, data, contract, release, and incident owners, the source of truth, and consistency authority.
- Map dependency and contract changes by phase, including mixed-version behavior, rollback, retirement, and exit conditions.
- Cite failure-isolation and operational-readiness evidence, its proof limits, and owners of residual risks.

## Targeted References

| Path | Type | Load when | Do not load when | Required by | Required output |
|---|---|---|---|---|---|
| [benchmarks and patterns](references/benchmarks-and-patterns.md) | benchmark-pattern | ownership scaling consistency or deployment forces leave extraction options viable | modular-monolith repair satisfies every material split force | analysis-agent, task-agent, review-agent | option-comparison, selected-approach |
| [checklist](references/checklist.md) | decision-checklist | extraction changes data ownership contracts transactions operations or release independence | no independently deployed service boundary is proposed | analysis-agent, task-agent, review-agent | checklist-result, residual-risk |
| [evidence patterns](references/evidence-patterns.md) | evidence-pattern | split independence compatibility or operability claims need current proof | current topology contracts owners and validation prove each claim | analysis-agent, task-agent, review-agent | evidence-record, proof-limit, residual-risk |
