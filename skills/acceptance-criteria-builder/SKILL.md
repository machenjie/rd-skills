---
name: acceptance-criteria-builder
description: "Define source-backed, measurable acceptance with the `analysis-agent` role when acceptance is vague or failure behavior is unspecified. Do not select it when acceptance is already measurable or the request is question-only."
---

# acceptance-criteria-builder

## Role

Support `analysis-agent` in turning ambiguous intent into observable acceptance
for each affected actor, state, failure path, and preserved behavior.

## Professional Decision Rules

- Define acceptance as observable behavior, not implementation shape.
- Cover happy path, denied or invalid input, failure behavior, recovery, and preserved behavior.
- Map each material criterion to a realistic validation signal and state its proof limit.
- Keep non-goals explicit so tests do not silently expand scope.

## Stop / Escalation Conditions

- Stop criteria drafting when actor, trigger, state, boundary, source requirement, verification method, or rejection condition is implicit.
- Stop implementation when criteria use vague success words without observable thresholds or test steps.
- Stop approval when permission, tenant, ownership, security, migration, async, rollback, accessibility, experiment, or non-functional paths lack negative and edge criteria.
- Escalate when required production data, compliance evidence, telemetry, stakeholder sign-off, or connector context cannot be inspected through authorized read/search access.

- Escalate when criteria require PII-bearing data or production-only conditions that cannot be replicated in test.
- Escalate when criteria involve regulatory compliance (GDPR, SOC 2, PCI-DSS, HIPAA) and need compliance team acceptance.
- Escalate when criteria are disputed between stakeholders.
- Never resolve stakeholder disputes silently.
- Escalate when a non-functional threshold requires load testing, benchmarking, or external security assessment.
- Escalate when proposed criteria conflict with another active change to the same contract or system boundary.
- Escalate when an experiment has no primary metric, no guardrails, no exposure event, unstable assignment unit, or no rule for sample ratio mismatch.

## Output Contract

- measurable acceptance
- non-goals
- proof expectations

## JIT Loading

Assigned workers follow the linked role prompt without redelegating. Otherwise choose and switch this Skill's linked roles by goal and combine available Skills as needed. Work here or delegate if authorized. Fill the relevant prompt locally.
[Analysis](references/analysis-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved.
Reference indexes: `references/runtime/reference-records/acceptance-criteria-builder.json`; `references/runtime/reference-records/<selected-layer3>.json` for each selected Layer 3.
Unresolved References: read these indexes directly. Paths are relative to this Professional root; apply record conditions and read needed record.path here. Exact References: reuse bodies or read assigned Host paths. Avoid catalog preload.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
