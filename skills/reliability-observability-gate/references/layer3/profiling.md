<!-- Layer: foundation; source: src/foundation/capabilities/profiling -->

# profiling

## Decision Boundary

Define symptom, hypothesis, profiler choice, comparable workload, measured bottleneck, re-profile, resource transfer, overhead, and artifact lifecycle. Exclude performance budgets and implementation.

## High-Value Rules

- **Choose measurement from a falsifiable hypothesis.** Distinguish compute, wait, allocation, I/O, query, network, rendering, or unit-cost causes rather than defaulting to a familiar profiler.
- **Compare representative workloads.** Match data distribution, load shape, topology, cache/warmup state, and config between baseline and candidate, re-profiling under matched conditions after edits.
- **Optimize only measured bottlenecks.** Trace dominant cost or wait to an owned code or config path and target that constraint directly.
- **Measure resource and cost transfer.** Check whether local latency or CPU gains shift memory, I/O, queueing, egress, rejections, or unit cost elsewhere.
- **Bound profiling overhead.** Record sampling overhead, load/duration caps, blast radius, stop condition, and cleanup so measurement does not distort results.
- **Preserve behavior, security, and durability.** Verify outputs, errors, state, and security boundaries alongside speed; a faster path that breaks behavior is a defect.
- **Classify and minimize capture.** Classify captured fields and minimize or redact sensitive data before collection.
- **Own sensitive artifact lifecycle.** Enforce access and storage controls with explicit retention, deletion, or ephemeral cleanup.

## Anti-Patterns

- Pick a profiler or optimization before defining a falsifiable hypothesis for the observed symptom.
- Compare unmatched workloads, omit post-change re-profiling, or ignore shifted bottlenecks and costs.
- Capture sensitive or high-overhead production artifacts without authority, stop limits, redaction, and cleanup.
- Persist traces, snapshots, queries, identifiers, or billing data accidentally.

## Stop Conditions

Escalate unrepresentative comparisons, unknown overhead, optimizations missing the dominant bottleneck, or unauthorized production captures lacking stop mechanisms or artifact lifecycle controls. Escalate proposals weakening protections, involving owners before changing contracts, schemas, capacity controls, or restart policies.

