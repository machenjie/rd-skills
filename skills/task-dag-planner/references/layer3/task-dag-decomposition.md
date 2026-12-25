<!-- Layer: foundation; source: src/foundation/capabilities/task-dag-decomposition -->

# task-dag-decomposition

## Decision Boundary

Analyze nodes and edges as advisory pre-DAG graph evidence for consumer acceptance or rejection. This Skill does not emit final Task DAGs or schedule execution.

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

