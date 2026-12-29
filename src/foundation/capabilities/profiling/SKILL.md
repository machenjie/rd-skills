---
name: profiling
description: "`analysis-agent`/`task-agent`/`review-agent`: use when CPU, memory, I/O, database, network, rendering, or cost needs measured bottleneck evidence; skip without a profiling need."
---

# profiling

## Registry Trigger

**Use when**

- profile CPU memory IO database network rendering cloud cost unit economics and bottlenecks

**Do not use when**

- no task-local profiling decision is required

## Skill Role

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

## Output Contract

- profiling evidence with symptom and hypothesis, representative comparable workload, measured bottleneck, post-change re-profile when claiming an intervention or improvement, resource/cost transfer, overhead boundary, correctness guard, and owned sensitive-artifact lifecycle
- Report when the dominant constraint moves.

## Targeted References

| Path | Type | Load when | Do not load when | Required by | Required output |
|---|---|---|---|---|---|
| [benchmarks and patterns](references/benchmarks-and-patterns.md) | benchmark-pattern | Competing profiler signal workload or bottleneck patterns remain viable | One authorized representative method directly tests the hypothesis and root rules resolve the decision | task-agent, review-agent, analysis-agent | option-comparison, selected-approach |
| [checklist](references/checklist.md) | decision-checklist | Several comparison overhead transfer correctness or artifact-lifecycle decisions must close together | One bounded measurement has comparable evidence an owner a stop path and no unresolved artifact lifecycle | task-agent, review-agent, analysis-agent | checklist-result, residual-risk |
| [evidence patterns](references/evidence-patterns.md) | evidence-pattern | Hypothesis representative comparison bottleneck re-profile transfer overhead correctness or sensitive-artifact freshness claims need proof | Representative matched final measurements correctness checks and owned artifact cleanup close the claims | task-agent, review-agent, analysis-agent | evidence-record, proof-limit, residual-risk |
