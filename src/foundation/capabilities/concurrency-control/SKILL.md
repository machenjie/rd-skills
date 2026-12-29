---
name: concurrency-control
description: "`analysis-agent`/`task-agent`/`review-agent`: primary-Skill-selected for races, locks, optimistic conflicts, or worker overlap; never task owner; skip without concurrency impact."
---

# concurrency-control

## Registry Trigger

**Use when**

- control concurrent writes races locks leases optimistic conflicts and queues
- local concurrent write failure, race, lock, or optimistic conflict

**Do not use when**

- no task-local concurrency control decision is required
- serialized single-writer execution with no concurrent overlap or retry race

## Skill Role

Preserve named invariants under overlapping writes, retries, leases, redelivery, and stale ownership.

## High-Value Rules

- Select the narrowest current-store control that preserves the named invariant under reachable overlap.
- Record each actor's response to conflicts, including repeat effects for retries, actual acquisition sequences for nested locks, and stale-holder rejection for expiring ownership.
- Prove allowed and forbidden concurrent outcomes.

## Anti-Patterns

- Local success substituted for evidence of the concurrency control contract.

## Stop Conditions

Escalate when money, inventory, permissions, quotas, or cross-service reservations can violate an invariant, a distributed lease lacks fencing, or recovery is unproven.

## Output Contract

- concurrency plan with protected operations, the selected mechanism, conflict and progress tests, evidence, and proof limits

## Targeted References

| Path | Type | Load when | Do not load when | Required by | Required output |
|---|---|---|---|---|---|
| [benchmarks and patterns](references/benchmarks-and-patterns.md) | benchmark-pattern | Lost updates, stale ownership, deadlocks, or contention need mechanism selection | No overlap or unresolved wait cycle requires a concurrency mechanism | analysis-agent, task-agent, review-agent | option-comparison, selected-approach |
| [checklist](references/checklist.md) | decision-checklist | Concurrency spans retries, cancellation or timeout, lease ownership or another time-derived ownership claim, lock order, version reuse or ABA, duplicate effects, or scheduling fairness | One serialized owner settles the invariant and no retry, cancellation, expiry, or progress question remains | analysis-agent, task-agent, review-agent | checklist-result, residual-risk |
| [evidence patterns](references/evidence-patterns.md) | evidence-pattern | A safety or progress claim needs evidence for overlapping work, ownership, contention, or a repaired wait cycle | No interleaving, ownership, contention, or progress claim awaits proof | analysis-agent, task-agent, review-agent | evidence-record, proof-limit, residual-risk |
