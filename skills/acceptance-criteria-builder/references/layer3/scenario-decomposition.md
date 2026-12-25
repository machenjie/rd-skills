<!-- Layer: foundation; source: src/foundation/capabilities/scenario-decomposition -->

# scenario-decomposition

## Decision Boundary

Define the smallest scenario set that exposes material behavior, boundary states, failure mechanisms, abuse, recovery, and operational consequences. Exclude detailed use cases and test portfolios.

## High-Value Rules

- **Start from changed behavior and consequence.** Name actor or trigger, pre-state, action, expected state or effect, and why a deviation matters before expanding scenarios.
- **Partition by distinct decision or failure mechanism.** Define scenarios changing authority, invariant, state transition, side effect, recovery, consumer, or observable oracle. Generic category completion is avoided.
- **Cover material boundary states.** Include missing, empty, minimum or maximum, duplicate, stale, conflicting, partial, denied, and unsupported conditions only where the affected contract distinguishes them.
- **Model time and concurrency where reachable.** Expose timeout, cancellation, replay, reordering, simultaneous action, late result, retry exhaustion, and mixed-version behavior that can change the terminal state.
- **Include abuse at changed trust boundaries.** Map untrusted input, identity or tenant confusion, resource amplification, disclosure, and bypass paths.
- Route deeper attacker analysis to the security owner when those paths leave a material security judgment unresolved.
- **Describe recovery and operations as outcomes.** Capture detection, containment, retry or reconciliation, rollback or forward repair, cleanup, ownership, and unresolved state without prescribing a universal incident process.
- **Keep traceability explicit.** Link each retained scenario to current rule or contract evidence, an observable oracle, and the Professional or Foundation owner that decides implementation or proof.

## Anti-Patterns

- Produce a broad happy, sad, and edge catalog with no task-specific decision or failure mechanism.
- Treat every hypothetical combination as equally important or omit a consequential negative path because the normal flow is clear.
- Turn scenario decomposition into UI choreography, test commands, or a fixed operational checklist.

## Stop Conditions

Escalate when changed behavior, authoritative rule, initial state, consequential side effect, trust boundary, or observable terminal state is unknown. Also escalate when money, permission, safety, regulated data, destructive action, or irreversible external effects lack an accountable scenario owner.

