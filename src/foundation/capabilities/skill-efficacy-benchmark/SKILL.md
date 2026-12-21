---
name: skill-efficacy-benchmark
description: "`analysis-agent`/`task-agent`/`review-agent`: use when Skill changes need baseline/treatment evidence for routing, defects, or regressions; skip without an efficacy claim."
---

# skill-efficacy-benchmark

## Registry Trigger

**Use when**

- skill efficacy benchmark baseline treatment agent behavior improvement claim routing quality evidence quality review defects token overhead turn overhead over routing under routing
- eval fixture professional benchmark skill benchmark no baseline unsupported efficacy claim skill authoring validation behavior regression

**Do not use when**

- no task-local skill efficacy benchmark decision is required

## Skill Role

Evaluate whether a Skill, role prompt, route, Reference, or benchmark improves agent behavior by comparing baseline and treatment on the same task.

## High-Value Rules

- Reject empirical efficacy claims without representative baseline and treatment evidence for the same task.
- A comparison missing its baseline or treatment is incomplete, has no evidence class, and supports no efficacy claim.
- A complete structural baseline/treatment comparison with live behavior not collected has evidence class `structural_only` and final verdict `not_enough_evidence`.
- A valid complete live comparison has evidence class `live_agent` and uses the Core behavior-evaluation verdict mapping. Nondiscriminating live comparisons are `no_effect`.
- Define task, allow-listed baseline/treatment bindings, metrics, verdict, caveats, and deltas with Core-derived blind bindings, separated oracle/captures, and verified capture digests.
- Measure token and turn overhead, or explicitly record `not_collected` with a caveat rather than silently omitting overhead.
- When routing, Review, or code quality regresses, classify the treatment as `regression`. Neither lower cost nor aggregate averages override a per-case NEW regression.
- Classify changed Skill, prompt, routing, reference, validation, and benchmark surfaces as behavioral unless current diff evidence proves docs-only impact.

## Anti-Patterns

- Cite structural schema validation as proof of live agent improvement.
- Compare unbounded reference treatments, non-Core bindings, or capture metadata lacking bytes, digests, and provenance.
- Use aggregate averages to mask a per-case NEW regression.

## Stop Conditions

- Escalate empirical efficacy claims lacking baseline/treatment data, or fixtures that pass via keyword matching instead of claimed behavior.
- Escalate silently omitted token/turn overhead (neither measured nor declared `not_collected` with caveat) or missing over-/under-routing risk.
- Escalate benchmarks containing raw prompts, secrets, user-specific archives, or unbounded command logs.

## Output Contract

- Return a Skill Efficacy Benchmark: evidence class, available baseline/treatment comparison, metrics, token/turn overhead, routing errors, final verdict, caveats, and regression command

## Targeted References

| Path | Type | Load when | Do not load when | Required by | Required output |
|---|---|---|---|---|---|
| [benchmarks and patterns](references/benchmarks-and-patterns.md) | benchmark-pattern | treatment and baseline agent behavior need a comparable benchmark design | no Skill efficacy comparison or behavior benchmark is requested | analysis-agent, task-agent, review-agent | option-comparison, selected-approach |
| [checklist](references/checklist.md) | decision-checklist | an efficacy evaluation needs routing behavior pressure and regression coverage | the benchmark design and required coverage are already fixed | analysis-agent, task-agent, review-agent | checklist-result, residual-risk |
| [evidence patterns](references/evidence-patterns.md) | evidence-pattern | an efficacy assertion requires reproducible treatment baseline and negative-control proof | no comparative Skill efficacy claim will be made | analysis-agent, task-agent, review-agent | evidence-record, proof-limit, residual-risk |
