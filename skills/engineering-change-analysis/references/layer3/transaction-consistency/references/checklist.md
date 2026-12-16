# Transaction Consistency Checklist

- For a transaction boundary under review, name the business or consistency invariant that determines its atomic scope; split or remove a boundary with no such invariant.
- For the named invariant, define the minimal data and operations required to commit atomically.
- Verify the selected isolation, lock, conflict, timeout, connection, datastore, and replica-read boundary, including read-your-writes and stale-read recovery derived from replication guarantees and the named invariant.
- Choose remote-call and commit ordering from the invariant, external protocol, lock and latency evidence, failure window, and available compensation or reconciliation.
- Choose optimistic checks, locks, constraints, conditional writes, or serialization from anomaly, contention, latency, and storage guarantees.
- Exercise concurrent uniqueness races, conflict visibility, and recovery where relevant.
- After a confirmed deadlock or serialization abort, retry at an idempotent outer boundary with fresh reads.
- If the client loses the COMMIT reply, look up the operation outcome by its durable identity. Replay only with proven deduplication or idempotence. Hand an indeterminate result to the reconciliation owner.
- Derive the retry budget and delay from contention, deadline, and datastore signals.
- Return the defined terminal conflict after that budget is exhausted.
- When an after-commit callback or equivalent hook starts an external effect, treat the committed transaction outcome as fixed. Expose callback failure, assign durable retry or reconciliation ownership, and make replay safe against duplicate effects and stale payloads.
- When an invariant crosses transaction managers, use participant guarantees and recovery evidence to choose a coordination strategy. Options include a distributed transaction, local transaction plus event, outbox, saga, compensation, or reconciliation.
- Record any failure windows that remain uncovered by that strategy and name their owners.
- Select anomaly and failure tests triggered by the named invariant and topology.
- Record unrun paths with their reason.

## Anti-Patterns

- An ORM annotation does not prove the effective isolation, autocommit, connection reuse, or replica-read behavior.
- A rollback-only test can hide committed interleavings, serialization failures, write skew, stale replicas, and event-before-commit defects.

## Execution Checklist

1. Map the invariant, read/write/side-effect order, concurrency actors, and exact partial-failure point.
2. Verify effective datastore and ORM semantics.
3. Define the relevant anomaly reproduction and expected outcome.
4. Map fresh reproduction results to the selected mechanism, retry behavior, proof limits, and residual risk.
