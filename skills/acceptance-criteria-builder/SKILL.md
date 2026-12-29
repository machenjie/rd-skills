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

Assigned workers follow the linked role prompt without redelegating. Standalone, match descriptions to goal and behavior owner before full entry or role reads. If unclear, check authorized source first. Then choose and switch this Skill's linked roles by goal and combine available Skills as needed. Read the chosen role. Fill the relevant prompt. Work here or delegate if authorized.
[Analysis](references/analysis-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved (inline or matching `decisions` shard, else `complete.path`/direct-shard rule; current role, positive `when`, no `unless`, `additional_layer3`, Domain auth). The rd-skills build verifies the Layer 3 index and integrity manifest.
Reference indexes: `references/runtime/reference-records/acceptance-criteria-builder.json`; `references/runtime/reference-records/<selected-layer3>.json` per selected owner.
Unresolved References: read these indexes directly. Reuse valid indexes. Per owner read missing indexes unless lists are exact (including `[]`). Omitted/null stays unresolved. New owners inherit no `[]`. Paths are relative to this Professional root. Apply record rules and `context_admissibility`. Read needed `record.path` before use. Exact References: reuse bodies or read assigned Host paths in full. Never splice installs or treat missing assets as empty. Pause dependent work and report gaps.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
