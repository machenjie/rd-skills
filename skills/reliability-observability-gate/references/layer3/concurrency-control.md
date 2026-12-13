<!-- Layer: foundation; source: src/foundation/capabilities/concurrency-control -->

# concurrency-control

## Decision Boundary

Preserve named invariants under overlapping writes, retries, leases, redelivery, and stale ownership.

## High-Value Rules

- Select the narrowest current-store control that preserves the named invariant under reachable overlap.
- Record each actor's response to conflicts, including repeat effects for retries, actual acquisition sequences for nested locks, and stale-holder rejection for expiring ownership.
- Prove allowed and forbidden concurrent outcomes.

## Anti-Patterns

- Local success substituted for evidence of the concurrency control contract.

## Stop Conditions

Escalate when money, inventory, permissions, quotas, or cross-service reservations can violate an invariant, a distributed lease lacks fencing, or recovery is unproven.

