<!-- Layer: foundation; source: src/foundation/capabilities/indexing-query-optimization -->

# indexing-query-optimization

## Decision Boundary

Define beneficiary-query identity, plan evidence, data distribution, index or query choice, pagination stability, write and storage cost, statistics, rollout, and regression proof. Exclude data-model redesign and production capacity claims.

## High-Value Rules

- **Map the beneficiary query** to its predicates, joins, projection, ordering, pagination, and tenant scope. Justify a read-path index with its frequency, result size, and measured latency or resource cost.
- **Select documented plan evidence for the engine and version.** Bind the current engine/version, its documented plan command, representative parameters, statistics freshness, and estimated, executed, or telemetry-derived evidence class.
- **Bound plan execution.** Treat estimated plans and/or bounded query telemetry with explicit proof limits as fallback when representative parameters or data, side-effect, lock, and resource boundaries make execution unsafe or unavailable.
- **Match index order to access semantics.** Derive leading keys, equality and range behavior, ordering, covering columns, selectivity, null handling, and partial conditions from the current query family rather than isolated folklore.
- **Account for write and lifecycle cost.** Compare each candidate's insert and update amplification, storage, cache pressure, lock or build behavior, replication, maintenance, backup, and removal ownership.
- **Make pagination stable under change.** Define deterministic ordering, tie breakers, cursor meaning, visibility, duplicates, omissions, and behavior when rows are inserted, deleted, or updated between pages.
- **Challenge plan stability.** Validate relevant cardinality skew, hot tenants, parameter sensitivity, stale statistics, range extremes, cold cache, and supported engine variations.
- Compare plans and workload evidence before and after rollout, noting regression signals and the limits on production capacity claims. The rollout plan also specifies how to fall back or remove the index.

## Anti-Patterns

- Add a read-path index without a named beneficiary query, objective, and safe plan evidence or bounded query telemetry that supports the decision.
- Optimize one sampled parameter while ignoring skew, parameter sensitivity, write cost, and competing queries.
- Use offset pagination or an unstable sort where concurrent data change can duplicate or omit results unnoticed.

## Stop Conditions

Escalate a read-path proposal if its beneficiary or objective is unknown, or neither a safe engine/version plan nor bounded query telemetry supports it. Before retiring an index, ask the relational owner which constraints and concurrent writes rely on it. Also escalate when write cost threatens critical paths, online build or rollback is unsafe, pagination identity is ambiguous, or capacity claims exceed tested evidence. Do not claim measured runtime improvement from estimated plans or telemetry that cannot isolate the change.

