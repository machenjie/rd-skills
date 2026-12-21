# Concurrency Control Checklist

- Map each shared resource to actors, invariant, current source path, transaction or queue boundary, and overlapping execution scenario.
- Choose the narrowest control from atomic statements, optimistic versions, constraints, compare-and-swap, scoped locks, queue partitioning, outcome storage, leases, or fencing based on the actual invariant and platform guarantees.
- Record rejected mechanisms and why they were too broad, too weak, too slow, or owned by another capability.
- For each actor facing a concurrency conflict, define detection and caller-visible terminal outcomes. Specify retry, backoff, or timeout behavior when that actor can retry or wait.
- When equivalent submissions or workers can overlap, select a control from the actual overlap window and business identity. The choice also depends on in-flight behavior, winning-effect authority, loser outcome, result reuse, effect semantics, and storage guarantees.
- For lock-based coordination, inspect hold times, blocking I/O, contended resources and cleanup after partial acquisition. If actors can hold one lock while waiting on another, trace the acquisition order for a possible cycle.
- When cancellation, timeout, or lease expiry ends ownership, stop renewal. Verify current ownership before release. Fence later side effects from the expired owner.
- Define cleanup when renewal, cancellation, and completion race.
- When an event follows a state change, bind publication to committed state with a storage- and topology-supported mechanism. Expose and recover the crash window without allowing rolled-back state to produce a consumer-visible event.
- For any version, pointer, slot, or ownership value that can wrap or be reused, test ABA and stale-observer paths. Choose a generation, epoch, token identity, or equivalent non-reuse proof from lifetime and storage guarantees.
- When scheduling or contention can starve an actor or invert priority, define accepted degradation, mitigation authority, and terminal outcome from representative wait, queue, and priority-interaction measurements.
- Select deterministic overlap, stress, race, redelivery, cancellation, expiry, and starvation evidence from reachable risks. For executed validation, name the command, outcome, exit status, and artifact or report.
- When ownership, expiry, or ordering depends on time, identify the authoritative lease or token state and relevant platform clock behavior. Require current ownership evidence before effects instead of inferring ownership from wall-clock order alone.

## Anti-Patterns

- Protect the whole `read → decide → act` sequence with a store-enforced atomic operation or synchronization shared by every participating writer. Check lock scope against the process, replica and failure boundaries; a process-local lock cannot serialize an independent writer.
- Enqueue deduplication does not make consumer side effects exactly once.

## Execution Checklist

1. Identify resources, invariants, overlap, and atomicity gaps.
2. Specify the control and the response to conflicts. Include retry identity, nested lock order or stale-owner fencing where that mechanism relies on it.
3. Verify deterministic race outcomes and the forbidden stale or duplicate effect.
