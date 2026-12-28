# Concurrency Control Evidence Patterns

- Prove shared-resource invariants under overlap.
- Record resources, actors, scenarios, mechanism, rejected alternatives, concurrent test command and residual interleaving risk.
- Prove duplicate prevention with overlap and replay outcomes at the chosen atomic, conditional or deduplication boundary. Document any idempotency record's key scope, storage, payload conflicts and retention.
- Test actual concurrency limits and ordering with overlapping workers. Check local pool admission, scheduling and completion. For brokers, check applicable claim or partition ownership, lag, redelivery effects and terminal disposition.
- For distributed leases or leaders, verify provider guarantees, TTL, release, timeouts and fencing token source. Test stale-token rejection and report any advisory-only risk.

## Repairs
- Trace how repairs break the wait cycle. Replay the deadlock schedule, even if serial, verifying completion and the invariant.
- For ordered locking, trace common order across paths.
- Trace held-lock release if the next try-lock fails.
- Verify contended retries progress or reach the specified terminal outcome.
- Prove a single owner finishes without awaiting work queued behind itself.
- For contention, compare waits or throughput under similar load.
- Record a same-pattern scan and recurrence signal for contention or deadlock repairs.

## Evidence
- Report the current command or validator, proof, limits and any output or report artifact and exit code.
- State evidence and graph-memory freshness when edits or age matter. Recommend remaining steps.
- Overlap safety needs current source plus concurrent, stress, race-detector or redelivery evidence. Serial tests, stale results, nearby code inspection and plausible locks cannot substitute.
