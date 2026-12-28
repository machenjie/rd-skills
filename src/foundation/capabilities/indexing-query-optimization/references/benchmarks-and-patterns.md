# Indexing Query Optimization Benchmarks And Patterns
Use this reference when the capability output needs more detail than the `SKILL.md` body can carry efficiently. Keep the main skill body focused on routing, evidence, and quality gates.
## Benchmark Anchors
- PostgreSQL: `EXPLAIN (ANALYZE, BUFFERS)`, `pg_stat_statements`, `pg_indexes`, and `pg_stat_user_indexes` for plan, normalized slow-query, and index-usage evidence.
- MySQL: `EXPLAIN FORMAT=JSON`, slow query logs, and `performance_schema` for key selection, row estimates, filesort, temporary table, and runtime wait evidence.
- Use The Index, Luke and SQL Performance Explained: composite index rules, range-condition limits, keyset pagination, and index-only scan reasoning.
- Designing Data-Intensive Applications: B-tree, LSM-tree, write amplification, compaction, and storage-engine tradeoffs.
- Percona tooling: `pt-query-digest` for MySQL slow-query aggregation and recurring-query prioritization.
- Production migration practice: online/concurrent index builds, invalid-index cleanup, lock-duration review, and rollback/disable path.
## Index Type Selection Matrix
| Query or data pattern | Recommended index | Evidence required | Watchouts |
| --- | --- | --- | --- |
| Equality plus range or sort | Composite B-tree | Predicate order, selectivity, sort direction, plan scan type | Range predicates can stop use of later columns for filtering/sort. |
| Covering read path | B-tree plus `INCLUDE` where supported | SELECT columns, heap fetch count, index size | Covering too many columns bloats writes and cache. |
| Sparse active subset | Partial B-tree with `WHERE` condition | The named query predicate implies the partial condition for supported parameter shapes | Predicate mismatch makes the partial index invisible. |
| Case-insensitive or normalized lookup | Functional index on the exact query expression | Query and index use the same expression and declare the field's equality and ordering semantics | Use when expression plus collation, locale, case, and accent behavior implements those semantics; preserve exact identity for opaque fields. |
| Time-series append-only scan | BRIN or partition-local B-tree | Physical ordering correlation, range selectivity | BRIN is weak when physical order does not match filter order. |
| JSONB or array containment, JSONB existence | GIN | Match the operator class. Arrays and JSONB support `@>` for containment. JSONB existence checks (`?`, `?\|`, `?&`) need `jsonb_ops`. | High build cost and write cost; avoid for incidental JSON fields. |
| Full-text search | GIN on `tsvector`, or search engine handoff | Ranking/relevance requirement and query operator | Route to `search-analytics-design` when relevance/faceting is primary. |
| Planar or geospatial lookup | GiST/SP-GiST where supported | Check selectivity and operator class. PostgreSQL's built-in GiST `point_ops` supports `<@ (point, box)` for containment and `<-> (point, point)` for nearest-neighbor ordering. | Validate the coordinate system, units and distance model. Verify any extension the chosen type or operation requires. |
## Query Plan Analysis Checklist
Before proposing an index, select the current engine/version and its documented plan command. Record whether the selected mode estimates or executes the statement; a command named `EXPLAIN` is not assumed safe across engines or statement classes. Use representative parameters and execute within an approved data, side-effect, lock, and resource boundary. PostgreSQL can provide an estimated plan with `EXPLAIN (FORMAT TEXT)`. Add `ANALYZE, BUFFERS` only when actual execution is safe. MySQL can provide an estimate with `EXPLAIN FORMAT=JSON`. Use execution analysis only when the documented version and safety boundary permit it.

When execution is unsafe or unavailable, retain whichever evidence is available: the estimated plan, bounded normalized-query telemetry, or both. Record why execution was not performed. Mark actual rows, runtime, buffer/cache behavior, waits, and side effects as unverified where applicable. Then check these available signals:
- The engine-specific access or scan operator fits the target table and predicate selectivity.
- A full scan on a large table with a selective predicate is explained or rejected.
- Nested-loop or repeated inner access is checked for N+1 behavior or a missing foreign-key index.
- Sort, filesort, or the engine-equivalent operation is checked against the desired index order.
- Estimated and observed rows are compared when execution evidence is available; severe mismatch triggers the selected engine's statistics review or refresh path.
- Bitmap/recheck or analogous engine-specific work is assessed when the selected plan exposes it.
- Available buffer, cache, IO, scanned-row, and execution-time evidence is compared before and after.
- Production or representative data volume is named; dev/empty-table plans are marked not verified.
After adding an index:
- Re-run the same selected engine/version plan mode with the same parameters and representative data, or repeat the same bounded telemetry comparison when plan execution remains unavailable.
- If a plan is available, confirm it selects the intended path for the named query. Otherwise mark the plan choice unverified.
- Compare applicable estimated or observed rows, access and sort behavior, runtime, buffer/cache or IO, and scanned rows; label unobserved runtime effects explicitly.
- Monitor usage with `pg_stat_user_indexes`, equivalent MySQL usage data, or application query telemetry.
- Confirm that the low-use observation window represents the workload.
- Before retiring the index, identify the uniqueness rules, partial predicates, and dependent constraints with the relational owner.
## Pagination Comparison
| Method | Query pattern | Performance at depth | Stability | Use when |
| --- | --- | --- | --- | --- |
| Offset | `LIMIT 20 OFFSET N` | O(N), degrades as page depth grows | Unstable under inserts/deletes | Small tables or required page-number navigation. |
| Keyset or seek | `WHERE (ts, id) < ($last_ts, $last_id)` | O(log N) with matching index | Deterministic order requires a tie-breaker; cross-page consistency also needs immutable ordering keys, a snapshot/as-of boundary, or explicit update/dedup/refresh semantics | Large tables, infinite scroll, API cursors. |
| Keyset-backed opaque cursor | Opaque token carries accepted keyset state; other opaque cursors may encode offset or snapshot state | Depends on the actual predicate and index, not token opacity | Inherits the underlying keyset and mutation/snapshot contract; opacity and a tie-breaker alone do not prevent repeated or omitted rows | Public APIs that should hide physical columns. |
| Deferred join | Join full rows after selecting ordered ids | Compare plans and row fetches at the same depth and workload. Narrow keys can defer wide-row fetches, but a covered projection may gain only extra lookups. | Still unstable under writes | Legacy page-number UX when keyset is not feasible. |
## Evidence Patterns
- Slow-query repair: map the proposed index to the normalized query and compare its before/after access and sort plans when available. A latency or resource gain needs comparable execution measurements or attributable workload telemetry.
- New read path: repository method or SQL builder is inspected, query predicates and sort order are stable, index plan is justified, and pagination semantics are compatible with callers.
- Index drop: check read usage, undocumented callers, recovery and monitoring. Before retiring a unique index, prove replacement enforcement covers the same keys and predicate throughout cutover, including rejection of a concurrent conflicting write.
- For an N+1 repair, trace query counts per request before and after applying eager loading or batching at the ORM call site. Justify any remaining index proposal with evidence from its query.
- Write-heavy table: read benefit is compared with write rate, storage growth, maintenance/vacuum overhead, build risk, and SLO budget.
## Anti-Patterns To Reject
- Index on every filterable column with no named query.
- Index proposed from a plan on a 100-row dev table while production has millions of rows.
- Offset pagination on deep pages with no table-size disclosure.
- Leading index keys chosen from cardinality alone without showing how predicates, ordering, engine behavior, and workload justify the access path.
- N+1 query fan-out treated as an index-only issue.
- Dropping an index after a short or non-representative quiet period.
- Blocking index build on a hot production table without lock evidence.
