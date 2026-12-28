# Concurrency Control Evidence Patterns

- Validate changes against shared resources, actors, invariants and overlap scenarios. Record the mechanism, rejected alternatives, concurrent test command and residual interleaving risk.
- Prove duplicate prevention with overlap and replay outcomes at the chosen atomic, conditional or deduplication boundary. Document any idempotency record's key scope, storage, payload conflicts and retention.
- Test overlapping workers against actual concurrency limits and ordering. Check local pool admission, scheduling and completion. For brokers, check claim or partition ownership, lag, redelivery effects and terminal disposition as applicable.
- For distributed leases or leaders, verify provider guarantees, TTL, release, timeouts and fencing token source. Test stale-token rejection and report any advisory-only risk.

## Repairs
- Trace the wait cycle and how the repair breaks it. Replay the deadlock schedule, even if serial, verifying completion and the invariant.
- Trace the common order across paths for ordered locking.
- If the next try-lock fails, trace release of the held lock. Verify contended retries make progress or reach the specified terminal outcome.
- Prove a single owner finishes without awaiting work queued behind itself.
- For contention, compare waits or throughput under similar load. Record a same-pattern scan and recurrence signal for contention or deadlock repairs.

## Evidence
- Report the current command or validator, proof and limits. Include any output or report artifact and exit code.
- State evidence and graph-memory freshness when edits or age matter. Recommend remaining steps.
- Overlap safety needs current source plus concurrent, stress, race-detector or redelivery evidence. Serial tests, stale results, nearby code inspection and plausible locks cannot substitute.
