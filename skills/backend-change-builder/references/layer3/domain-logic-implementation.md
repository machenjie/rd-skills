<!-- Layer: foundation; source: src/foundation/capabilities/domain-logic-implementation -->

# domain-logic-implementation

## Decision Boundary

Implement the authority that accepts or rejects reachable state transitions, calculations, or policy results. Select aggregates, value objects, policies, or domain services only when their authority fits.

## High-Value Rules

- Select the authority that has the facts and lifecycle needed to reject an invalid decision for reachable callers. Object type, framework convention, or method size does not determine ownership.
- Scan API, admin, import, job, consumer, migration, fixture, ORM, and direct-write paths that can create or mutate the affected state. Record uninspected writers instead of assuming the named method is exclusive.
- Reject invalid state before durable or external effects through selected constraints, locks, versions, or idempotency that reinforce readable domain behavior.
- Define transitions and calculations with trusted inputs, allowed and denied outcomes, basis/version, units, precision, rounding, currency/timezone/effective-time semantics, and terminal behavior that the task actually changes.
- Return domain decisions, typed denials, or domain events without performing persistence, provider calls, queueing, file I/O, cache mutation, or transport mapping inside the rule authority.
- When a rule spans consistency boundaries, name the application, transaction, idempotency, compensation, or reconciliation owner. Do not claim a single aggregate guarantee that no local authority can enforce.
- Account for existing persisted values, old and new rule versions, replay, backfill, projections, and external consumers when rule evolution can reinterpret historical state.

## Anti-Patterns

- Rely on controllers, UI, service prechecks, fixtures, or ORM hooks as final invariant protection.
- Introduce a domain service, value object, or aggregate from pattern convention rather than authority and lifecycle evidence.
- Duplicate formulas, transition guards, or policy branches in reporting, mappers, jobs, or consumers.
- Treat happy-path tests or a database constraint as proof against bypasses, denials, historical data, and races.

## Stop Conditions

- Escalate disputed rule authority or cross-boundary invariants lacking a consistency owner.
- Escalate historical data violations or money, permission, entitlement, inventory, compliance, or irreversible state lacking denied and recovery semantics.

