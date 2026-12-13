<!-- Layer: foundation; source: src/foundation/capabilities/task-dag-decomposition -->

# task-dag-decomposition

## Decision Boundary

Analyze nodes and edges as advisory pre-DAG candidate graph evidence that a consumer accepts or rejects. This Skill does not emit the final Task DAG or schedule execution.

## High-Value Rules

1. Propose a candidate node only when it owns an acceptance-linked outcome and produced output.
2. Classify every proposed dependency as a data edge, control edge, contract edge, or order edge.
3. Before accepting or rejecting an edge, record current evidence. Acceptance requires a downstream blocker; preference, proximity, or chronology alone is nonblocking.
4. Map collision, shared-write, and resource surfaces across files, generated outputs, contracts, schemas, fixtures, stores, queues, and external resources.
5. Derive the candidate critical path from supported edges and evidence-backed durations in a common unit. Without duration evidence, report dependency order and mark timing unknown.
6. Identify parallel opportunity only where no supported path dependency exists. Retain collision and resource evidence for the consumer.
7. Detect cycles and ambiguous output ownership. Preserve unresolved facts as uncertainty.
8. State proof limits and residual risk for every material graph conclusion.

## Anti-Patterns

- Different file paths do not by themselves eliminate a collision.
- Chronology, preference, or architectural proximity does not by itself prove an edge.
- More nodes do not improve a graph when outputs or acceptance outcomes are duplicated.
- Absence of a supported edge does not establish an executable parallel schedule.

## Stop Conditions

- Return insufficient node evidence when a candidate cannot bind both an outcome and an output.
- Return insufficient edge evidence when a proposed dependency lacks a current source or downstream blocker.
- Return a cyclic or uncertain graph when supported edges form a cycle or resource identity remains unresolved.

