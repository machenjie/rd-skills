<!-- Layer: foundation; source: src/foundation/capabilities/offline-sync-conflict-resolution -->

# offline-sync-conflict-resolution

## Decision Boundary

Own client authority, durable intent, reconciliation, checkpoints, transfers, and recovery; exclude backend transaction and idempotency policy.

## High-Value Rules

- **Choose authority.** Define read/write authority and pending-operation identity.
- **Resolve uncertainty.** Reconcile unknown, optimistic, and conflicted outcomes.
- **Commit progress.** Prove crash-safe page, tombstone, and checkpoint application under the accepted visibility and replay contract.
- **Bound checkpoints.** Reject checkpoint progress ahead of durable applied data.
- **Define recovery.** Bind transfers and user resolution to authoritative state.

## Anti-Patterns

- Local success is not offline-reconciliation contract proof.

## Stop Conditions

Stop on unknown authority, operation identity, conflict policy, deletion horizon, or result.

