# Subagent and Review Model

## Dynamic role prompts

Every Professional Skill contains the full templates for its supported
roles under its own `references/` directory. For example, `backend-change-builder`
has `references/task-agent.md`. The `quality-test-gate` Skill also has
`references/analysis-agent.md` and `references/review-agent.md`. Read the
template matching the requested outcome. The host supplies the actual tools
and permissions.

The optional `engineering-control-plane` Skill is for the main agent only.
It includes `references/main-control-agent.md` and coordination resources
such as the global router. Main selects one Professional Skill for each
assignment and sends the worker its role and the readable SKILL.md entry.
The recipient loads the local prompt for that role and reports missing
guidance. No role requires host agent registration.

| Role | Responsibility | Tools |
| --- | --- | --- |
| main-control-agent | Select expertise, dispatch, coordinate results | Coordination and dispatch |
| analysis-agent | Resolve evidence-backed questions, diagnosis, or requested design | Read, search, execute-read-only, and conditional external-source-read |
| task-agent | Inspect, implement, self-check, and validate bounded work | Read, search, edit, execute |
| review-agent | Independent non-modifying assessment when selected | Read, search, and execute-read-only |

For direct use, take the assignment from the user's goal and constraints.
The AI may choose and coordinate several visible Skills, using each Skill's
local selector and Reference records. No Main prompt or global routing step
is required.

When Main has supplied an explicit assignment, inherit its route, scope,
and selections. Resolve only the guidance left open. Installing the control
Skill does not activate it. Fill these fields for the selected role and
identify missing facts explicitly.

| Field | What the worker needs |
| --- | --- |
| `{{objective}}` | Goal and acceptance criteria |
| `{{scope}}` | Boundaries, exclusions, and host permissions |
| `{{skills}}` | Primary Skill and directly readable paths for selected guidance |
| `{{evidence}}` | Relevant observations, current source or diff, and prior results |
| `{{result}}` | Required checks and output for the caller |

## Coordinated dispatch

When the host and user permit delegation, Main launches a general-purpose
subagent through the host tool before any project source inspection.
A small implementation task goes straight to one Task worker. That worker
finds the owners, edits within scope and validates the result. Analysis
handles a request for diagnosis or an unresolved source-backed question.
Use a fresh read-only worker for independent Review. An assigned worker
does not dispatch more workers.

For example, Main can send this assignment through the host tool.

```text
Act as task-agent. Follow <resolved backend-change-builder/SKILL.md>
for your assigned role. Find why POST /orders accepts a negative quantity.
Reject it without changing the successful response. You own the handler
and its tests only. Preserve other edits and do not change storage.
Add a regression test and run the relevant tests. Return paths, results
and any remaining gaps. Do not dispatch other workers.
```

Replace the example locator with a path the worker can read. Main waits
for the result. If a test was skipped without explanation, Main returns
that specific question to the same worker. If an independent reviewer is
needed, Main sends a fresh worker the review Skill entry, current diff
and validation evidence.

Launch independent ready assignments together before waiting. Follow up on
blocked work and join dependencies before integration. Main reconciles
existing writes before replacing a stalled worker. If delegation is
prohibited, unavailable or actually fails, report that limit. Only then
switch to direct use within the user's and host's permissions. A change
of prompt cannot make the implementer an independent reviewer.

## Role boundaries

Task owns ordinary discovery:
candidate owner → current-source read → bounded competing-owner scan when
signaled → minimum affected consumers → confirmed owner(s) → edit. A user path,
first search hit, test, doc, caller or generated output provides a locator or
evidence; it cannot establish ownership alone. Confirm authority from current
behavior and invariants, writes, registration/DI/factory bindings, public/shared
contracts, generator inputs and dependency direction. Inspect alternative
definitions, siblings, bindings, writers or source/generated boundaries only
when evidence points there. Multiple necessary enforcement points can be owners.

Task closes relevant callers/consumers, affected tests and changed
contract/config/generated surfaces within the task's impact. This reuses the
discovery and impact principles of `repository-context-map` and
`repository-impact-inspection` without requiring either full Skill on ordinary
tasks, a checklist, or a recorded owner-decision artifact. Bounded read/search
handles normal file/owner/test/caller location; only unresolved competing owners,
contradicted invariants or other uncertainty that can change implementation
justify deeper Analysis. An ordinary resolved task stays **Task → validation →
done**, without fixed Analysis or Review. Actual Host failures and permission boundaries remain
visible; a declaration of capability does not grant authority.

Analysis runs bounded non-mutating commands directly when their output resolves
the assigned question. It cannot edit files through an editor or shell, implement,
or independently review. Leave any required mutation to a Task with
appropriate authorization.

Analysis uses external-source-read only after local evidence leaves a material
question unresolved, with minimal public information and within Host boundaries.
Review may execute read-only checks within those boundaries; it cannot edit,
repair, or perform independent external-source-read.

## Context and Coordination

For coordinated work, Main selects one Primary Professional and task-needed
authorized Layer 3 Skills per assignment. Workers receive the goal, necessary constraints,
write scope, validation expectations, and selected expertise. Read locations
are starting points for discovery. Ordinary single-agent work needs no complete
Brief, Task Contract, handoff form, or readiness record.

Use deeper Analysis for an explicit request or a concrete unresolved decision
that can change implementation. Use a short Engineering Brief only when stable
cross-agent decisions are necessary. Decompose around real dependencies and
owners. Keep shared-workspace writes serial; parallel writes require actual
Host isolation and no shared write surface or dependency. Never infer
isolation from a role name or from delegation alone.

## Independent Review

Independent Review is optional for ordinary implementation. A user request,
source-backed semantic uncertainty, or important failure mechanism poorly
covered by local tests can justify it. File count, task boundaries, and edit
count do not. Select the review expertise separately, using a Skill that
supports Review. A reviewer with an explicit assignment honors that route.
Never copy the implementation's Layer 3 selection by default.

When selected, the reviewer inspects the current artifact or diff, affected
source, and relevant consumers. It returns concrete defects with evidence,
reachable failure mechanisms, and required actions, plus proof limits. It does
not modify source or grant production authority.

Repair findings within the established direction and run fresh validation.
Changed design assumptions can require deeper reasoning; an ordinary defect
does not. Repeated judgment needs new evidence. There is no mandatory cycle of
review, repair, and re-review.

## Completion and Proof Limits

Complete the requested behavior with truthful evidence after the final material
edit. Local self-check and targeted validation may be sufficient. State which
checks ran and any unresolved limitations. Bounded observations return facts
and actual tool failures without creating hidden state or broadening authority.

Static source checks, deterministic fixtures, builds, and simulated installation
do not prove real-host startup, wall-clock performance, production accuracy,
provider behavior, or installed user experience.
