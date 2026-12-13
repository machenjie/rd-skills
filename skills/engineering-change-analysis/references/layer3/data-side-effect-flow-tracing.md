<!-- Layer: foundation; source: src/foundation/capabilities/data-side-effect-flow-tracing -->

# data-side-effect-flow-tracing

## Decision Boundary

Trace data authority and side effects through validation, mapping, decisions, state mutation, persistence, cache, events, external I/O, observation, failure, and recovery. Exclude detailed mechanism design.

## High-Value Rules

- **Start from authoritative input and intended effect.** Name source, identity, tenant or subject binding, canonical value, business decision, expected durable state, and externally observable outcomes.
- **Trace every reachable mutation boundary.** Follow direct and indirect writes through mappers, callbacks, lifecycle hooks, repositories, generated code, cache, events, files, network calls, logs, metrics, and cleanup.
- **Record order and consistency.** Identify transaction boundaries, commit points, publication, acknowledgement, cache invalidation, external effects, and which combinations can partially succeed.
- **Bind repeat behavior to logical identity.** Define duplicate requests, retries, replay, concurrent writers, late results, and whether each side effect is idempotent, deduplicated, compensated, reconciled, or prohibited.
- **Preserve unknown outcomes.** Treat timeout, cancellation, crash, and lost acknowledgement as unresolved when commit status is not proven, and locate the authority that can reconcile before repeat action.
- **Include negative and cleanup effects.** Trace denied and failed paths, resource release, rollback, compensating actions, tombstones, deletion, and observation so failure cannot leave hidden durable state.
- Trace reachable source and configuration paths, then verify persisted state and emitted effects with focused tests or fault injection. Assign a residual owner to each external path that remains unverified.

## Anti-Patterns

- Stop tracing at the service return while persistence hooks, events, cache, files, or external effects continue.
- Assume a transaction covers effects committed by another store, process, provider, or asynchronous consumer.
- Retry after timeout or partial failure without authoritative status and logical operation identity.

## Stop Conditions

Escalate when data or writer authority is unknown, a consequential side effect lacks ownership, partial success cannot reconcile, or repeat delivery can duplicate effects. Also escalate when deletion or compensation is irreversible, or external and generated paths cannot be inspected.

