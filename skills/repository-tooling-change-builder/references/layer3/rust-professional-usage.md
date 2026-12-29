<!-- Layer: foundation; source: src/foundation/capabilities/rust-professional-usage -->

# rust-professional-usage

## Decision Boundary

Protect Rust ownership and lifetimes, unsafe contracts, panic and cancellation behavior, `Send`/`Sync` obligations, and FFI representation and ownership.

## High-Value Rules

- Model ownership, borrowing, mutation, and invalidation before adding clones, reference counting, or interior mutability.
- Define unsafe aliasing, alignment, initialization, provenance, lifetime, and thread invariants behind the safe surface.
- Define typed recoverable errors while preventing unwinding across incompatible FFI boundaries.
- Keep partial state and resources safe when dropping futures at await points. Do not rely on async cleanup from `Drop` or permit a second panic during unwinding.
- Give spawned and blocking work owned completion, failure observation, and shutdown while deriving `Send` and `Sync` through captured fields and callbacks.
- For atomic publication, trace possible reads-from edges and prove how memory orders and synchronization establish happens-before from payload writes to reads. A `Relaxed` flag alone cannot.
- Define FFI representation, allocation, buffers, errors, callbacks, thread affinity, and unwind behavior.
- Return the Rust safety decision, inspected language evidence, proof limits, and specialist routes even without References.

## Anti-Patterns

- Clone, `Arc`, `Mutex`, or interior mutability is added until the borrow checker accepts code while ownership remains unnamed.
- A narrow unsafe operation is wrapped by a safe API that accepts states its safety contract did not validate.
- Compile, lint, or one target-specific interpreter run is treated as proof for foreign callers, optimizer behavior, or supported architectures.
- Detached tasks, blocking work, guards across await, or cancellation leave a protocol transition or resource lifetime without an owner.

## Stop Conditions

- Route language, package, build, test, performance, and public compatibility decisions to their specialist owners.
- Route synchronization protocol design to `concurrency-control` when authorized. Otherwise return unresolved decisions to Main.
- Route ABI, operating-system, allocator, interrupt, or hardware invariants to `low-level-systems-extension`.
