---
name: engineering-control-plane
description: Coordinate engineering work by dispatching subagents to the right Professional Skills. Use only in the main session when coordination is requested.
---

# Engineering Control Plane

Reference Contract v2; Prompt owns rules.
Start with the [control prompt](references/main-control-agent.md). Coordinate only. Dispatch a general-purpose subagent under Host permissions. Pass the role and Professional SKILL.md to the worker. Report actual delegation blockers.

## Targeted References

|Path|Type|Load when|Do not load when|Required by|Required output|
|---|---|---|---|---|---|
|[router](references/professional-skill-router.md)|targeted|select one Professional Skill|capsule already fixes route|main-control-agent|routing-decision|
|[task](references/direct-task-template.md)|template|delegation needs explicit task context|ordinary single-agent work already has sufficient context|main-control-agent|task-contract|
|[brief](references/engineering-brief-template.md)|template|complex cross-agent decisions need stable communication|a direct answer or ordinary implementation is sufficient|analysis-agent|engineering-brief|
|[dag](references/task-dag-template.md)|template|Task DAG plans dependencies|bounded task skips DAG|analysis-agent|task-dag|
|[handoff](references/implementation-handoff-template.md)|template|a downstream consumer needs implementation results|ordinary result reporting is sufficient|task-agent|implementation-handoff|
|[capsule](references/utility-capsule-template.md)|template|utility needs no-edit capsule|no utility operation exists|task-agent|utility-handoff|
|[handoff](references/review-handoff-template.md)|template|review requires independent handoff|no review task exists|review-agent|review-handoff|
