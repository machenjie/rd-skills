---
name: task-dag-decomposition
description: "Analyze candidate task nodes, dependencies, collisions, and critical path before a consumer accepts or rejects a final DAG."
---

# task-dag-decomposition

## Registry Trigger

**Use when**

- two or more candidate work units may form a graph, but node or edge evidence is unresolved;
- dependency, collision, resource-contention, critical-path, or parallel-opportunity claims need pre-DAG analysis.

**Do not use when**

- one acceptance outcome and produced output cannot be separated into useful candidates;
- a consumer has already accepted the authoritative graph and needs execution planning.

## Skill Role

Analyze nodes and edges as advisory pre-DAG graph evidence for consumer acceptance or rejection. This Skill does not emit final Task DAGs or schedule execution.

## Inputs

- acceptance outcomes and candidate outputs;
- evidence for producer-consumer edges, contracts, and order constraints;
- read, write, shared-resource, and collision surfaces;
- duration estimates, units, sources, and node/edge/timing uncertainty.

## High-Value Rules

1. Propose a candidate node when it owns an acceptance-linked outcome and produced output.
2. Classify dependencies as data, control, contract, or order edges.
3. Accept a dependency edge with current evidence of a downstream blocker; reject edges backed by preference, proximity, or chronology alone.
4. Map collision, shared-write, and resource surfaces across files, generated outputs, contracts, schemas, fixtures, stores, queues, and external resources.
5. Derive the candidate critical path from supported edges and comparable durations, marking timing unknown when durations are absent.
6. Identify parallel opportunities where no supported path dependency exists, retaining collision and resource evidence.
7. Flag cycles and ambiguous output ownership while preserving unresolved facts as uncertainty.
8. State proof limits and residual risk for material graph conclusions.

## Anti-Patterns

- Assuming distinct paths eliminate shared-resource or generated-output collisions.
- Treating chronology, preference, or proximity as proof of a dependency edge.
- Duplicating outputs across nodes, or treating missing edges as a ready parallel schedule.

## Stop Conditions

- Return insufficient node evidence when a candidate lacks an acceptance outcome or produced output.
- Return insufficient edge evidence when a required edge lacks source evidence for a downstream blocker.
- Return a cyclic or uncertain graph when supported edges form a cycle or resource identity is unresolved.

## Output Contract

- candidate-graph evidence with acceptance-linked nodes, produced outputs, evidence-backed data/control/contract/order edges, rejected edges, and collision/shared-write/resource surfaces. Include a candidate critical path with duration evidence or timing unknown, parallel opportunity, cycles, uncertainty, proof limits, and residual risk for consumer acceptance or rejection

## Targeted References

| Path | Type | Load when | Do not load when | Required by | Required output |
|---|---|---|---|---|---|
| [candidate graph evidence](references/candidate-graph-evidence.md) | evidence-pattern | candidate nodes edges collisions cycles critical path or parallel opportunity need source-backed comparison | candidate graph evidence and requested timing or parallel-opportunity conclusions are resolved with proof limits | analysis-agent | evidence-record, proof-limit, residual-risk |
