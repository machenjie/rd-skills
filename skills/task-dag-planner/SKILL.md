---
name: task-dag-planner
description: "`analysis-agent` role: plan dependencies between semantic tasks that need ordering, integration or independent work; skip single edits and established plans."
---

# Task DAG Planner

## Role

For `analysis-agent`, turn established engineering decisions into an executable
dependency graph without changing the established behavior, invariants,
ownership, or non-goals.

Inspect decisions, semantic boundaries, blocking edges and workspace safety before scheduling.

## Professional Decision Rules

- Preserve established acceptance and start with a reversible, verifiable slice that unresolved decisions cannot invalidate.
- Inspect candidate-graph evidence for nodes, edges, blockers, duration evidence,
  shared-resource collisions, and uncertainty.
- Derive splitting, dependencies, parallel safety, ownership, and
  remaining tasks from the accepted decisions.
- Report a duration critical path only from evidence-backed weights in a common unit. Otherwise report dependency order and timing unknown.
- Do not silently modify acceptance, non-goals, ownership, invariants,
  placement, contract semantics, or rollback.
- Connect tasks by blocking facts. Compare feasible schedules for the same scope before claiming faster parallel completion.
- Require collision-free shared resources for defect-discovery parallelism.
- With shared or unknown workspace, serialize writes.
- Reject parallel writes sharing files, contracts, schemas, migrations, outputs, fixtures, lockfiles, or production resources.
- State each necessary task, accountable owner, scope, and validation; add formal fields only for a real downstream consumer.
- Define each node as one complete semantic change with one primary capability boundary.
- Do not use file, layer, test, or edit-step differences as task boundaries.
- Keep co-effective work together; split materially different professional domains.
- Give each parallel group integration, merge, and conflict-resolution owners
  plus an explicit workspace requirement.
- Add independent review only for an explicit request or a concrete semantic risk that needs independent judgment.
- When review is needed, state its question, scope, and the consumer that depends on its answer.
- Explain the evidence for material dependency and parallelism decisions, with proof limits.

## Stop / Escalation Conditions

- Stop when unknown ownership, acceptance, dependency, shared write, verification, or rollback changes safe scheduling.
- Stop on cycles, placeholders, overlapping writes, or a user-owned destructive or production decision.
- Return contradictory decisions and affected scope to their owner before scheduling dependent work.

## Output Contract

- Task DAG preserving the accepted decisions
- necessary tasks and evidence-backed dependency edges
- duration critical path with evidence or timing unknown
- safe parallel groups with supported schedule comparisons or unquantified opportunities
- integration, conflict-resolution, validation, rollback, and any justified review
- material uncertainty and proof limits
- the next executable change when no DAG is useful

## JIT Loading

Assigned workers follow the linked role prompt without redelegating. Standalone, match descriptions to goal and behavior owner before full entry or role reads. If unclear, check authorized source first. Then choose and switch this Skill's linked roles by goal and combine available Skills as needed. Read the chosen role. Fill the relevant prompt. Work here or delegate if authorized.
[Analysis](references/analysis-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved (inline or matching `decisions` shard, else `complete.path`/direct-shard rule; current role, positive `when`, no `unless`, `additional_layer3`, Domain auth). The rd-skills build verifies the Layer 3 index and integrity manifest.
Reference indexes: `references/runtime/reference-records/task-dag-planner.json`; `references/runtime/reference-records/<selected-layer3>.json` per selected owner.
Unresolved References: read these indexes directly. Reuse valid indexes. Per owner read missing indexes unless lists are exact (including `[]`). Omitted/null stays unresolved. New owners inherit no `[]`. Paths are relative to this Professional root. Apply record rules and `context_admissibility`. Read needed `record.path` before use. Exact References: reuse bodies or read assigned Host paths in full. Never splice installs or treat missing assets as empty. Pause dependent work and report gaps.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
