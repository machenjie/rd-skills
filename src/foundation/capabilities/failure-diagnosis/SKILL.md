---
name: failure-diagnosis
description: "`analysis-agent`/`task-agent`/`review-agent`: use when symptoms, logs, metrics, regressions, or incidents need cause analysis; skip when no diagnosis decision exists."
---

# failure-diagnosis

## Registry Trigger

**Use when**

- A failure has competing explanations or an unverified cause

**Do not use when**

- No causal question remains

## Skill Role

Justify corrections without assuming downstream ownership.

## High-Value Rules

- Record symptoms, impact, onset, scope, healthy baseline and sources.
- Count missing signals as negative evidence only where detection was reliable.
- Derive distinguishing predictions per hypothesis. Seek contrary evidence and revise confidence accordingly.
- Track competing hypotheses and what refutes each. Match format to risk unless task or incident policy requires a table.
- Separate symptom, trigger, mechanism, root cause and contributors. Before claiming root cause, explain the observed boundary and what change would prevent or materially limit recurrence.
- Prefer controlled reproduction. If unsafe, unstable, destructive or environment-specific, require a causal evidence chain addressing alternatives.
- Require the smallest fix and a regression oracle for the verified mechanism. Separate broader improvements.
- Cite each claim's source, timestamp, version, topology, configuration and proof limits. For stale evidence, unresolved paths or external ownership, identify the next observer and what they must establish.

## Anti-Patterns

- Report triggers (deployment, request, operator action) without explaining enabling conditions.
- Treat correlation, a single successful retry, one familiar failure mode, or absence from sampled logs as causal proof.
- Treat apparent fixes as proof without testing mechanism, counterfactual and residual uncertainty.

## Stop Conditions

Under current incident policy, escalate financial, safety, security, privacy or regulatory risks, data destruction, conflicting evidence or harmful observation. Also escalate unavailable production evidence, unresolved authority or unowned risk.

## Output Contract

- bounded diagnosis with symptoms, timeline, evidence provenance, causal hypotheses, discriminating observations, verified or provisional cause, reproduction or equivalent proof, corrective rationale, proof limits, and residual owners

## Targeted References

| Path | Type | Load when | Do not load when | Required by | Required output |
|---|---|---|---|---|---|
| [benchmarks and patterns](references/benchmarks-and-patterns.md) | benchmark-pattern | A real symptom needs competing hypotheses or causal reconstruction | The verified failure mechanism is already established | task-agent, review-agent, analysis-agent | option-comparison, selected-approach |
| [checklist](references/checklist.md) | decision-checklist | Diagnosis spans triggers, contributors, timelines, and falsifying checks | No unresolved symptom or causal question remains | task-agent, review-agent, analysis-agent | checklist-result, residual-risk |
| [evidence freshness](references/evidence-freshness.md) | evidence-pattern | Cause claims depend on current logs, traces, commands, or source | No diagnostic conclusion awaits freshness review | task-agent, review-agent, analysis-agent | evidence-record, proof-limit, residual-risk |
| [development environment differential](references/development-environment-differential.md) | targeted | Local CI or developer environments disagree about the same command | The verified failure is independent of the execution environment | analysis-agent, task-agent, review-agent | decision-record, validation-plan, proof-limit |
