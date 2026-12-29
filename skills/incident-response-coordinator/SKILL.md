---
name: incident-response-coordinator
description: "Use the `analysis-agent` role for active multi-responder incident command, cadence, mitigation, communications, or handoff. Skip ordinary diagnosis, reliability design, release approval, post-incident docs, and execution."
---

# Incident Response Coordinator

## Role

Use `analysis-agent` to coordinate evidence, options, workstreams, and the shared record. It may analyze, but may not operate, approve production actions, or infer authority from urgency.

## Professional Decision Rules

1. Assign an incident ID and record scope, impact, onset, status, and policy-based severity, marking uncertain values provisional.
2. Name commander, technical lead, mitigation operator, communications lead, scribe, and authority owner; combined roles keep explicit responsibility.
3. Maintain timestamped evidence, freshness, hypotheses, actions, decisions, outcomes, and checkpoints in one shared incident log.
4. Give each concurrent workstream one owner, scope, dependency set, authority boundary, and reporting cadence.
5. Keep causal diagnosis, observability signal interpretation, and release/rollback approval with their specialist owners; consume their evidence in the log.
6. Keep mitigations proposed until a named authorized operator accepts them, recording impact, blast radius, reversibility, stop conditions, validation, and unknown outcomes.
7. Publish communications from one verified source separating confirmed facts, uncertainty, user impact, sensitive detail, and next update time.
8. Close after recovery is verified, active changes reconciled, temporary controls assigned owners, and closure or handoff records completed.

## Stop / Escalation Conditions

- Stop when no commander, authority owner, or action owner is named.
- Stop when a proposed action is destructive, irreversible, or unsafe without an authorized operator and recovery path.
- Return bounded workstream ownership when execution spans multiple tasks; `analysis-agent` does not dispatch or perform those tasks.
- Escalate live mutation, deployment, release, rollback approval, or privileged actions to the responsible operator and workflow.

## Output Contract

Return an `Incident Coordination Record` containing:

- scope, severity, status, roles, authority, and cadence;
- timestamped evidence, decisions, actions, outcomes, and communications;
- workstream owners, dependencies, permissions, and checkpoints;
- mitigation authority, recovery, stop, and verification requirements;
- closure or handoff state, residual risks, and proof limits.

## JIT Loading

Assigned workers follow the linked role prompt without redelegating. Standalone, match descriptions to goal and behavior owner before full entry or role reads. If unclear, check authorized source first. Then choose and switch this Skill's linked roles by goal and combine available Skills as needed. Read the chosen role. Fill the relevant prompt. Work here or delegate if authorized.
[Analysis](references/analysis-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved (inline or matching `decisions` shard, else `complete.path`/direct-shard rule; current role, positive `when`, no `unless`, `additional_layer3`, Domain auth). The rd-skills build verifies the Layer 3 index and integrity manifest.
Reference indexes: `references/runtime/reference-records/incident-response-coordinator.json`; `references/runtime/reference-records/<selected-layer3>.json` per selected owner.
Unresolved References: read these indexes directly. Reuse valid indexes. Per owner read missing indexes unless lists are exact (including `[]`). Omitted/null stays unresolved. New owners inherit no `[]`. Paths are relative to this Professional root. Apply record rules and `context_admissibility`. Read needed `record.path` before use. Exact References: reuse bodies or read assigned Host paths in full. Never splice installs or treat missing assets as empty. Pause dependent work and report gaps.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
