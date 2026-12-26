# Indexing Query Optimization Checklist

- Name each target query and its latency or resource budget.
- Capture predicates, joins, sorting, grouping, pagination, and expected result size.
- Estimate cardinality, selectivity, skew, and tenant distribution.
- Match proposed indexes to predicate order, sort order, and covering needs.
- Identify write amplification, storage growth, and index build risk.
- Reject a read-path index lacking a named query or safe plan/telemetry evidence. An index enforcing a write invariant needs evidence of continued enforcement before removal.
- Use representative execution evidence when safe and available; otherwise use the accepted estimated-plan or bounded-telemetry fallback and state unmeasured behavior.
- For N+1 risk, compare query counts per request with one row and many rows. Verify result equivalence after batching or eager loading.
- Define regression tests, monitoring, and rollback or disable path.
