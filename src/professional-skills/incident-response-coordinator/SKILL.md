---
name: incident-response-coordinator
description: "Use the `analysis-agent` role for active multi-responder incident command, cadence, mitigation, communications, or handoff. Skip ordinary diagnosis, reliability design, release approval, post-incident docs, and execution."
---

# Incident Response Coordinator

## Role

Use `analysis-agent` to coordinate evidence, options, workstreams, and the shared record. It may analyze, but may not operate, approve production actions, or infer authority from urgency.

## When To Use

- Multiple responders or workstreams need one command structure.
- Impact needs a shared severity and update cadence.
- Diagnosis, mitigation, communications, and handoff need synchronization.

## Do Not Use

- ordinary single-owner diagnosis without active coordination
- reliability design or review without incident-command work
- release or rollback approval
- post-incident documentation after coordination is closed
- Do not use this Skill to mutate production, deploy, execute a destructive action, or bypass operator authority.

## Required Inputs

- Trigger, observed impact, scope, and known onset.
- Responders, operational authority, constraints, and communication channels.
- Evidence, active changes, mitigation proposals, and update cadence.

## Professional Decision Rules

1. Assign an incident ID and record scope, impact, onset, status, and policy-based severity, marking uncertain values provisional.
2. Name commander, technical lead, mitigation operator, communications lead, scribe, and authority owner; combined roles keep explicit responsibility.
3. Maintain timestamped evidence, freshness, hypotheses, actions, decisions, outcomes, and checkpoints in one shared incident log.
4. Give each concurrent workstream one owner, scope, dependency set, authority boundary, and reporting cadence.
5. Keep causal diagnosis, observability signal interpretation, and release/rollback approval with their specialist owners; consume their evidence in the log.
6. Keep mitigations proposed until a named authorized operator accepts them, recording impact, blast radius, reversibility, stop conditions, validation, and unknown outcomes.
7. Publish communications from one verified source separating confirmed facts, uncertainty, user impact, sensitive detail, and next update time.
8. Close after recovery is verified, active changes reconciled, temporary controls assigned owners, and closure or handoff records completed.

## High-Value Gotchas

- Role ambiguity leaves decisions or mitigations without an accountable owner.
- Parallel unlogged changes or stale timelines corrupt diagnosis and recovery evidence.
- Unsafe mitigation is mistaken for authorized execution, or communications diverge externally.
- Premature closure or lossy handoff drops authority, temporary controls, or verification obligations.

## Execution Checklist

1. Bound the incident and establish command, severity, authority, roles, and cadence.
2. Open the shared log and assign active workstreams with clear authority boundaries.
3. Synchronize evidence, hypotheses, mitigation proposals, communications, and recovery signals without operating production.
4. Close with verified recovery evidence or an explicit live commander handoff.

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

## Targeted References

| Path | Type | Load when | Do not load when | Required by | Required output |
|---|---|---|---|---|---|
| [command cadence and decision log](references/command-cadence-and-decision-log.md) | targeted | Establishing command, cadence, workstreams, or the shared incident record | One owner is performing ordinary diagnosis or the incident is already closed | analysis-agent | decision-record, proof-limit, residual-risk |
| [mitigation authorization and handoff](references/mitigation-authorization-and-handoff.md) | targeted | Coordinating mitigation, recovery verification, closure, or transfer of command | The task is only diagnosis release approval reliability design or post-incident documentation | analysis-agent | failure-decision, decision-record, residual-risk |
