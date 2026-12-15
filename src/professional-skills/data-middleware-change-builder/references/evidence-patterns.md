# Data Middleware Evidence Patterns

Use this reference when a data or middleware plan needs proof beyond an unverified code-reading judgment. Keep evidence proportional to risk. Load only the rows, plans, logs, metrics, or reports needed to prove the claim.

## Evidence Map
- **Query or index change:** identify the operation, dataset or observation window and command outcome. A safe representative plan or bounded normalized telemetry can supply evidence when execution is unsafe or unavailable.
- Distinguish estimated and measured cardinality or latency, state distribution assumptions and escalate claims neither source supports.
- **Cache change:** exercise key scope, invalidation, allowed staleness and cache-down behavior. Conditional checks cover shared tenant isolation, configured expiry and concurrent refresh that can overload the origin.
- **Queue or stream change:** verify delivery semantics, offsets or acknowledgements, duplicate effects and required ordering. Exercise bounded retries and backoff for retryable failures. For permanent or unsafe-to-repeat effects, prove the selected terminal disposition, alerting and who may reconcile or replay.
- **Migration or backfill:** prove forward path, accepted recovery or containment path and irreversible limits, lock behavior, batching, resumability, reconciliation, execution window, and release watch signals.
- **Search or derived store:** prove the selected in-place or versioned transition, mapping compatibility, required replay or reindex progress, applicable recovery or containment, and drift reconciliation.

## Evidence Rules
- For executable or report-backed claims, record the validator, artifact, status, dataset freshness, and exact claim; for manual review, record the procedure, result, owner, and proof limits.
- Every evidence item also states what it does not prove: production cardinality, tenant skew, replay scale, replica lag, downstream consumer compatibility, or rollback under live traffic.
- Prefer existing repository tests, query-plan tooling, migration validators, and metrics dashboards before adding new support code.
- Do not accept screenshots alone unless the verified surface is a dashboard, alert, or UI-backed operational view.
- Pair screenshots with query, command, or report evidence when possible.
