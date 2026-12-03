# Concurrency Control Evidence Patterns

Use this reference when concurrency closure depends on parallel proof, lock/lease artifacts, graph-memory freshness, or changed-concurrency-to-validation mapping.

## Evidence Map
- **Shared-resource invariant:** prove resource, actors, invariant, overlap scenario, mechanism, rejected alternatives, concurrent test command, artifact, exit code, and residual interleaving risk.
- **Duplicate effect prevention:** prove the selected atomic, conditional, or deduplication boundary and concurrent/replay outcomes.
- **Idempotency record, when selected:** include its key scope, storage, relevant payload conflict, and retention contract.
- **Worker parallelism or ordering:** exercise overlapping work against the actual concurrency limit and ordering contract. For a local pool, inspect admission, scheduling and completion. For broker-backed work, check claim or partition ownership, lag, redelivery effects and terminal disposition where applicable.
- **Distributed lease or leader:** prove provider guarantee, TTL/release, fencing token source, stale-token rejection test, timeout behavior, and advisory-only residual risk when applicable.
- **Contention or deadlock repair:** prove reproducer, lock-wait or hot-row report, canonical lock order, before/after stress/profile result, same-pattern scan, and watch signal.

## Evidence Rules
- For an accepted concurrency claim, name the current command or validator and what it proves and does not prove. Add the output or report artifact and exit code when produced, evidence freshness when time or later edits affect validity, and a recommended next step when work remains.
- Serial-only tests, stale prior evidence, repository inspection proximity, or plausible lock choice do not prove overlap safety without current source and concurrent, stress, race-detector, or redelivery evidence.
