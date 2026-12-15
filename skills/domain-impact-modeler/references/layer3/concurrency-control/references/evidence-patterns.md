# Concurrency Control Evidence Patterns

Use this reference for overlap, contention, lock or lease evidence, or progress after a deadlock repair. A single-owner repair may require replaying a known serial schedule. It also covers graph-memory freshness and validation of changed concurrency behavior.

## Evidence Map
- **Shared-resource invariant:** prove resource, actors, invariant, overlap scenario, mechanism, rejected alternatives, concurrent test command, artifact, exit code, and residual interleaving risk.
- **Duplicate effect prevention:** prove the selected atomic, conditional, or deduplication boundary and concurrent/replay outcomes.
- **Idempotency record, when selected:** include its key scope, storage, relevant payload conflict, and retention contract.
- **Worker parallelism or ordering:** exercise overlapping work against the actual concurrency limit and ordering contract. For a local pool, inspect admission, scheduling and completion. For broker-backed work, check claim or partition ownership, lag, redelivery effects and terminal disposition where applicable.
- **Distributed lease or leader:** prove provider guarantee, TTL/release, fencing token source, stale-token rejection test, timeout behavior, and advisory-only residual risk when applicable.
- **Deadlock repair:** reconstruct the wait cycle and explain how the change breaks it. When lock ordering breaks the cycle, trace the common order across participating paths.
- **Try-lock repair:** trace release of the held lock when the next nonblocking acquisition fails. Show that retries under contention make progress or reach the specified terminal outcome.
- **Single-owner repair:** show the owner can finish without waiting on work queued behind itself.
- **Deadlock regression:** replay the formerly failing schedule and verify both completion and the protected invariant.
- **Contention:** compare wait times or throughput under comparable load. For deadlock or contention repairs, record the same-pattern scan and a recurrence signal.

## Evidence Rules
- For an accepted concurrency claim, name the current command or validator and what it proves and does not prove.
- Include the output or report artifact and exit code when produced.
- State evidence freshness when time or later edits affect validity.
- Recommend a next step when work remains.
- Serial-only tests, stale prior evidence, repository inspection proximity, or plausible lock choice do not prove overlap safety without current source and concurrent, stress, race-detector, or redelivery evidence.
