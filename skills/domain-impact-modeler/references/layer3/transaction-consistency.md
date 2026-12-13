<!-- Layer: foundation; source: src/foundation/capabilities/transaction-consistency -->

# transaction-consistency

## Decision Boundary

Protect named invariants through explicit transaction boundaries, isolation assumptions, effect ordering, conflict handling, and recovery proof.

## High-Value Rules

- Start from the named invariant and target anomaly. Confirm the actual database, storage engine, ORM behavior, connection settings, default isolation, and retry semantics before selecting isolation or locking.
- Bound atomic work to writes and reads that must succeed together. A transaction, conditional write, optimistic check, outbox, saga, or compensation is a candidate only when actual atomic boundaries and partial-failure consequences justify it.
- Keep remote or slow I/O outside held locks when latency and contention evidence make it unsafe.
- Define intent, commit, side-effect ordering, conflict handling, and recovery explicitly for the accepted transaction protocol.

## Anti-Patterns

- Local success substituted for evidence of the transaction consistency contract.

## Stop Conditions

- Escalate money, inventory, quota, ownership, cross-service atomicity, multi-row lock ordering, or failed-compensation risk when the invariant, recovery owner, or current datastore evidence remains unclear.

