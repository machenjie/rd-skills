<!-- Layer: domain; source: src/domain-extensions/low-level-systems-extension -->

# low-level-systems-extension

## Decision Boundary

Apply this focused Layer 3 Domain Skill at verified native or operating-system boundaries.
Provide `analysis-agent`, `task-agent`, and `review-agent` with memory, concurrency,
ABI/FFI, syscall, resource, and profiling constraints.

## Professional Decision Rules

- Preserve native ownership/lifetime, unsafe preconditions, ABI consumers, concurrency ordering, syscall/privilege, resource cleanup, arithmetic, and measured-performance invariants.
- Bound absence claims by the supported compiler/target/build matrix, analyzed state space, and unproved schedules, platforms, inputs, and foreign behavior.

## High-Value Gotchas

- ABI-compatible syntax can still change allocator ownership, callback lifetime, lock order, arithmetic behavior, or permitted recovery syscalls.

## Stop / Escalation Conditions

- Stop on unverified ownership, ABI consumers, concurrency topology, target, privilege, or recovery.
- Escalate exploitable memory, kernel/driver, deadline, or incompatible-consumer risk.

