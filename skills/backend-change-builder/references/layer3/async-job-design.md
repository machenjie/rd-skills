<!-- Layer: foundation; source: src/foundation/capabilities/async-job-design -->

# async-job-design

## Decision Boundary

Define job identity, acceptance and commit boundaries, lifecycle, scheduling, concurrency, retry, cancellation, progress, overload, terminal recovery, and evidence. Exclude broker mechanics and event architecture.

## High-Value Rules

- **Define logical job identity and authority.** Bind task meaning to tenant or subject, inputs, version, initiator, and deduplication scope. Name the authoritative source allowed to create, cancel, retry, or inspect work.
- **Coordinate acceptance with durable intent.** Map crashes before and after request response, job record, enqueue, business effect, progress update, and acknowledgement so accepted work cannot disappear silently or execute twice.
- **Model lifecycle and unknown outcomes.** Define queued, leased or running, blocked, cancelling, completed, failed, exhausted, and repair states only where semantics differ, including stale leases and lost worker responses.
- **Bound concurrency and scheduling.** Derive worker, tenant, key, dependency, priority, fairness, deadline, and overlap controls from current side effects, capacity, and ordering requirements.
- **Classify retry and cancellation outcomes.** Distinguish transient, permanent, unknown, and partial outcomes.
- **Coordinate retry and cancellation with effects.** Preserve idempotency, aggregate retry budget, cancellation races, cleanup, and late completion behavior.
- Tie each progress update to the current attempt and completed work, preserving monotonicity where promised. The owner of a terminal outcome chooses reconciliation, compensation, quarantine, manual repair, or accepted loss.
- **Prove crash and overload paths.** Exercise duplicate acceptance, worker death, timeout, cancellation, retry exhaustion, poison input, queue saturation, and recovery relevant to the changed job.

## Anti-Patterns

- Return acceptance before durable intent exists or infer completion from enqueue or worker acknowledgement alone.
- Retry non-idempotent partial work, or let cancellation imply an effect stopped when commit status remains unknown.
- Hide exhausted work in an unowned queue, generic failed state, or alert with no repair or disposition path.

## Stop Conditions

Escalate when job identity is ambiguous, acceptance can lose work, partial effects cannot reconcile, cancellation races are unsafe, or concurrency can violate invariants. Also escalate when overload is unbounded or terminal work lacks an accountable recovery owner.

