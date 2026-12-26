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

Read the matching role prompt first. Assigned workers follow the linked role prompt without redelegating. Without a coordinator, choose and switch this Skill's linked roles by goal and combine available Skills as needed. Fill the relevant prompt. Work here or delegate if authorized.
[Analysis](references/analysis-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved (inline `selector.json`, or sharded `decisions`: matching shard else `complete.path`/direct-shard rule; current role, positive `when`, no `unless`, `additional_layer3`, Domain auth; skip `layer3/index.md` and `integrity-manifest.json`).
Reference indexes: `references/runtime/reference-records/incident-response-coordinator.json`; `references/runtime/reference-records/<selected-layer3>.json` for each selected Layer 3.
Unresolved References: read these indexes directly. Reuse valid loaded indexes; read only unresolved missing ones. Judge each owner separately (omitted/null unresolved; exact lists incl. `[]` skip only that owner; new owners inherit no old `[]`). Paths are relative to this Professional root; apply record rules and `context_admissibility`, reading needed `record.path` before first use. Exact References: reuse bodies or read assigned Host paths (visible full content). Never splice installs or treat missing assets as empty; pause dependent work and report.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
