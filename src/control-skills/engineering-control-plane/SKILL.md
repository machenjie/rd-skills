---
name: engineering-control-plane
description: Route engineering work to the right Skill and use a role prompt for analysis, implementation or review.
---

# Engineering Control Plane

## Role

Load `references/main-control-agent.md` once. Read the selected role prompt from the target Professional Skill. Report missing Skills or templates.
Use a general-purpose worker when available and useful, or apply the prompt in this session.
Host permissions bound every role.

## Decision Rules

The prompt owns implementation-first routing, evidence-based analysis and review,
Host authority, shared-workspace writes, validation, and completion.
Do not restate; choose a named targeted Reference or template.

## Targeted References

| Path | Type | Load when | Do not load when | Required by | Required output |
|---|---|---|---|---|---|
| [professional skill router](references/professional-skill-router.md) | targeted | select one Professional Skill | capsule already fixes route | main-control-agent | routing-decision |
| [direct task](references/direct-task-template.md) | template | delegation needs explicit task context | ordinary single-agent work already has sufficient context | main-control-agent | task-contract |
| [engineering brief](references/engineering-brief-template.md) | template | complex cross-agent decisions need stable communication | a direct answer or ordinary implementation is sufficient | analysis-agent | engineering-brief |
| [task dag](references/task-dag-template.md) | template | Task DAG plans dependencies | bounded task skips DAG | analysis-agent | task-dag |
| [implementation handoff](references/implementation-handoff-template.md) | template | a downstream consumer needs implementation results | ordinary result reporting is sufficient | task-agent | implementation-handoff |
| [utility capsule](references/utility-capsule-template.md) | template | utility needs no-edit capsule | no utility operation exists | task-agent | utility-handoff |
| [review handoff](references/review-handoff-template.md) | template | review requires independent handoff | no review task exists | review-agent | review-handoff |

## Stop and Escalate

Stop on new authority or unsafe evidence.

## Output Contract

Use no daemon, database, private evidence storage, runtime task state engine,
or hidden protocol record.
