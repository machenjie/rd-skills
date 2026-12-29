<!-- Layer: foundation; source: src/foundation/capabilities/indexing-query-optimization -->

# indexing-query-optimization

## Decision Boundary

Define beneficiary-query identity, plan evidence, distribution, index choice, pagination stability, write cost, rollout comparison, and proof limits. Exclude data-model redesign and production capacity claims.

## High-Value Rules

- **Map the beneficiary query.** Justify any read-path index using predicates, joins, sorting, pagination, tenant scope, frequency, and measured latency or resource cost.
- **Select engine-specific plan evidence.** Bind engine version, documented plan command, representative parameters, statistics freshness, and estimated, executed, or telemetry evidence class.
- **Bound unsafe plan execution.** Fall back to estimated plans or bounded telemetry with explicit proof limits when execution risks locks, side effects, or load.
- **Match index order to access semantics.** Derive leading keys, equality/range order, sorting, covering columns, selectivity, null handling, and partial filters from the query family.
- **Account for write and lifecycle cost.** Compare insert/update amplification, storage, cache pressure, online build/lock behavior, replication, maintenance, and removal ownership.
- **Make pagination stable under concurrent change.** Define deterministic ordering, tie breakers, cursor semantics, and duplicate/omission handling during concurrent writes.
- **Challenge plan stability across skew.** Validate cardinality skew, hot tenants, parameter sensitivity, stale statistics, range extremes, cold cache, and engine variations.
- **Verify rollout and removal fallback.** Compare pre/post workload signals and available plans, bound capacity claims, and specify rollback or index removal steps.

## Anti-Patterns

- Add a read-path index without a named beneficiary query, objective, and supporting plan or telemetry evidence.
- Tune for one sampled parameter while ignoring skew, parameter sensitivity, write cost, and competing queries.
- Use offset pagination or unstable sorting where concurrent writes silently duplicate or omit rows.

## Stop Conditions

- Escalate if the beneficiary query or objective is missing, or if neither a safe engine plan nor bounded telemetry is available.
- Before retiring an index, confirm with the relational owner which constraints and concurrent writes rely on it.
- Escalate when write cost threatens critical paths, online build/rollback is unsafe, pagination identity is ambiguous, or capacity claims exceed tested evidence.
- Do not claim measured runtime improvement from estimated plans or telemetry that cannot isolate the change.
