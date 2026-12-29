# Indexing Query Optimization Evidence Patterns

Use this reference when query/index closure depends on prior task evidence, repository inspection, observable action sequence, validation freshness, tool permission boundaries, or production evidence limits. Keep it as an evidence map, not a second indexing tutorial.

## Changed-Query-To-Validation Map

| Query or index claim | Minimum evidence | What it proves | What it does not prove |
| --- | --- | --- | --- |
| Target query is current | SQL text or ORM builder, repository/service call site, schema/index definitions, parameters, and caller frequency inspected | The optimization targets the inspected read path | Hidden ad hoc SQL, reporting jobs, or generated queries are covered |
| Plan bottleneck is real | Representative `EXPLAIN` or engine plan plus row counts, buffer/read signals, sort/join details, and data volume | The inspected plan explains the observed slow path | Peak production contention, cache warmth, or every parameter distribution is proven |
| Proposed index serves one named query | Index columns, order, partial condition, include columns, and named query are mapped together | The index has a concrete read beneficiary | The index is worth keeping after traffic changes |
| Composite order is justified | Equality/range/sort predicates, selectivity or cardinality, stable tie-breaker, and rejected column orders | The selected order matches the inspected access pattern | Future filters or alternate sort orders are optimal |
| Pagination is bounded | Table size, ordering columns, cursor/tie-breaker contract, and depth behavior are stated | The selected pagination strategy avoids the inspected deep-scan failure | Client compatibility or all UI/API semantics are safe |
| Write cost is acceptable | Write rate, index count, storage growth, maintenance/vacuum cost, and read frequency/SLO budget | The read benefit has been weighed against inspected write pressure | Production write spikes or long-term storage cost are fully known |
| Build/drop path is safe enough to propose | Selected online/concurrent or authorized offline method, lock and availability behavior, recovery or disable path, observation window, and owner | The change has a bounded release path for the inspected table | Real production lock contention or operator response is guaranteed |
| Removing an integrity-bearing index preserves writes | Catalog constraints and unique predicates, relational owner, uninterrupted replacement enforcement, and a concurrent duplicate-write probe | The replacement rejects conflicting writes within the covered predicate | Read-scan counts prove uniqueness or permit retirement |
| Validation is fresh | Command, working directory or environment, exit code, report/artifact path, and final-edit freshness | Evidence was produced after the material query/index change | Later source, fixture, report, or build edits are covered |

## Current Evidence And Freshness

- Use repository inspection, prior task evidence, prior agent runs, issue history, slow-query dashboards, and old validation reports for discovery.
- Confirm each claim against current source and the relevant plan or telemetry evidence.
- Accept a prior query or index claim only while current SQL or ORM shape and schema or index definitions still match. That match also covers table size, statistics, deployment path, and validation command. Examples include "index exists", "query is covered", "offset is acceptable", "N+1 was fixed", and "build is online".
- Mark evidence stale after edits to repositories, query builders, generated SQL, schemas, indexes, or migrations. Fixture volume, validators, reports, builds, telemetry queries, or pagination edits also stale it.
- Record inspected and skipped query surfaces: repository call sites, raw SQL, ORM scopes, reports, background jobs, dashboards, generated clients, external consumers, and manual analytics surfaces.
- For each final optimization claim, cite a current command, plan, telemetry query, benchmark artifact, source path, or owner approval.
- Otherwise, mark the claim unverified and name the unexercised data shape, environment, or residual risk.

- If local database plan or benchmark command, record dataset, schema version, parameters, cleanup, and absence of production credentials.

For production DB plans, index builds/drops, telemetry exports, deploys, or rollback commands:

- Require permission and an owner.
- Require a dry-run when available.
- Require a stop condition and a rollback/forward-fix path.
- Require a redaction rule.
