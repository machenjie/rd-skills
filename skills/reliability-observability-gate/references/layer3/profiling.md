<!-- Layer: foundation; source: src/foundation/capabilities/profiling -->

# profiling

## Decision Boundary

Define the symptom, hypothesis, profiler selection, representative comparison, measured bottleneck, re-profile, resource transfer, overhead, and artifact lifecycle. Exclude performance budgets and implementation.

## High-Value Rules

- **Select evidence from the symptom and falsifiable hypothesis.** The measurement distinguishes compute, wait, allocation or retention, I/O, query, network, rendering, or unit-cost causes; familiarity alone is insufficient evidence.
- **Use a representative, comparable workload.** Match the request/data distribution, load shape, runtime/topology, dependency and cache/startup state, and relevant configuration before comparing baseline and candidate. After an intervention, re-profile under matched conditions.
- **Optimize only a measured bottleneck.** Tie the dominant cost or wait to an owned source/configuration path. An intervention must target that constraint.
- **Account for resource and cost transfer.** A local latency/CPU gain can shift memory, I/O, queueing, egress, provider usage, rejected work, or unit cost elsewhere. Measure the affected system boundary and degraded outcomes.
- **Bound profiling overhead.** Record sampling/instrumentation effect, load and duration boundary, blast radius, stop condition, and cleanup; profiling that perturbs the system can invalidate its own evidence.
- **Preserve behavior, security, and durability.** Compare outputs, errors, state, required work, and protection boundaries alongside performance; a faster path that drops or changes required behavior is a defect.
- **Classify and minimize capture.** Classify captured fields. Minimize and redact collection.
- **Own sensitive artifact lifecycle.** Enforce access and storage controls. Set retention/deletion or ephemeral cleanup.

## Anti-Patterns

- Select a familiar profiler or optimization before the symptom and hypothesis identify what evidence could falsify the suspected cause.
- Compare unmatched workloads or environments, report one improved metric without re-profiling, or ignore a new dominant bottleneck and shifted resource or cost.
- Capture sensitive or high-overhead production artifacts without authority, blast-radius and stop limits, redaction, accountable storage, and deletion or cleanup.
- Accidentally persist traces, snapshots, queries, identifiers, or billing data.

## Stop Conditions

Escalate an unrepresentative comparison, unknown profiling overhead or a proposed optimization that misses the dominant bottleneck. Escalate a production capture that lacks authorization or a stop mechanism, and any unresolved sensitivity or lifecycle question about its artifacts.

Escalate any proposal that weakens existing protections. Involve the responsible owner before changing a public contract, schema, external boundary, capacity control or restart policy.

