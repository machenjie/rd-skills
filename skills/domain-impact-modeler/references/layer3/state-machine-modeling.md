<!-- Layer: foundation; source: src/foundation/capabilities/state-machine-modeling -->

# state-machine-modeling

## Decision Boundary

Define lifecycle state meaning, transition authority, guards, concurrency, side effects, time, recovery, terminal behavior, persistence, and state-machine evidence. Exclude broad domain modeling and storage implementation.

## High-Value Rules

- **Define states by invariant and observable consequence.** Use a distinct state when allowed actions, required data, authority, side effects, or recovery differ; avoid labels that merely mirror UI steps or implementation flags.
- **Make lifecycle coverage explicit.** Show which valid conditions each state represents, how overlapping facts are resolved, and how unknown, legacy, corrupt, or partially migrated records are handled.
- **Name transition trigger and authority.** Record source state, trigger, actor or system authority, guard, target state, rejected outcome, and authoritative writer for each material transition.
- **Control concurrency and repeat delivery.** Define optimistic or pessimistic coordination, idempotency, duplicate and out-of-order triggers, stale writes, and allowed terminal results under concurrent attempts.
- **Coordinate transition and side effects.** Define compensation or reconciliation from mapped persistence, effect, acknowledgement, and crash boundaries.
- **Model time and recovery as state semantics.** Treat expiry, timeout, delayed work, cancellation, retry exhaustion, pause, resume, repair, and rollback according to authoritative clock and outcome evidence.
- **Prove transitions and forbidden paths.** Exercise valid, denied, duplicate, stale, concurrent, partial, recovery and terminal cases. Name any legacy or external path that the evidence leaves unverified.

## Anti-Patterns

- Encode independent facts in one status enum until combinations become ambiguous or invalid states appear.
- Allow callers to set target state directly while bypassing trigger authority, guard, and side-effect coordination.
- Infer completion from request acceptance, timeout, or one stored flag while external effects and recovery remain unresolved.

## Stop Conditions

Escalate when state invariants overlap ambiguously, transition authority is unknown, legacy data cannot map safely, or concurrent writers cannot be coordinated. Also escalate when side effects can diverge from state, or money, permission, safety, regulated-data, or irreversible transitions lack recovery ownership.

