<!-- Layer: foundation; source: src/foundation/capabilities/language-performance-safety -->

# language-performance-safety

## Decision Boundary

Define measured runtime cost, allocation and retention shape, scheduler interaction, blocking, cancellation, backpressure, resource lifecycle, concurrency evidence, and foreign-interface safety. Exclude architecture and production reliability claims.

## High-Value Rules

- **Measure the risk-carrying workload before optimizing.** Bind each claim to the current workload, metric, profile or trace, environment, versions, and before/after comparison; label unmeasured expectations as hypotheses.
- **Trace allocation through retention and collection.** Distinguish allocation rate, retained memory, copying, fragmentation, and collection effects, then compare them with task-specific latency and capacity objectives.
- **Protect scheduler and blocking boundaries.** If the runtime requires it, move blocking or CPU-heavy work off latency-sensitive executors. Define the receiving executor’s admission limits, cancellation behavior and overload response.
- **Bound growth and fan-out.** Derive limits for buffers, batches, queues, caches, retries, tasks, and per-request work from trusted inputs, observed distribution, capacity evidence, and failure consequence.
- **Own reusable resource lifecycle.** Define client, pool, stream, cursor, subscription, timer, file, and lock ownership across success, error, timeout, cancellation, and shutdown, including refresh and cleanup behavior.
- **Prove concurrency outcomes.** Exercise races, contention, cancellation, queue saturation, and allowed terminal states with current stress or fault evidence; reasoning alone does not establish scheduler behavior.
- **Treat unsafe and foreign boundaries as explicit contracts.** Record ownership, lifetime, alignment, thread rules, error and unwind behavior, validation, and the specialist evidence needed for the changed boundary.

## Anti-Patterns

- Tune from runtime reputation, microbenchmark folklore, or a local average that omits tail, saturation, retention, and production workload differences.
- Replace an unbounded queue with a bounded one without defining reject, wait, shed, or recovery semantics.
- Improve apparent speed by leaking resources, weakening cancellation, widening unsafe scope, or hiding overload.

## Stop Conditions

Escalate when the workload or objective is unknown, profiling cannot distinguish the bottleneck, overload could lose or duplicate consequential work, or unsafe ownership is ambiguous. Also escalate when concurrency evidence is unavailable, cleanup is unbounded, or the change can materially alter latency, capacity, availability, or native safety.

