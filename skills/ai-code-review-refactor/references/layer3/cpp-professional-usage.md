<!-- Layer: foundation; source: src/foundation/capabilities/cpp-professional-usage -->

# cpp-professional-usage

## Decision Boundary

Protect C/C++ resource and object lifetimes, undefined-behavior boundaries, exception cleanup, concurrency publication, ABI/FFI representation, and target-dependent semantics.

## High-Value Rules

- Bind deterministic resource acquisition and release to a scoped owner; make external-ABI transfer explicit.
- Define validity for pointers, references, views, iterators, callbacks, and moved-from objects across invalidation events.
- Prove lifetime, bounds, overflow, initialization, aliasing, alignment, representation, and race safety beyond compilation.
- Define exception or status boundaries, unwind cleanup, destructor failure, and caller translation.
- Fix ABI layout, calling convention, symbols, allocators, buffers, errors, callbacks, threads, and binding authority.
- State happens-before, publication, synchronization ownership, cancellation cleanup, and object lifetime.
- Define language standard, compiler flags, visibility, platform assumptions, and generated artifacts for explicit targets.
- Return the C/C++ safety decision with inspected native evidence, proof limits, and specialist routes even when no Reference loads.

## Anti-Patterns

- `shared_ptr`, a raw handle, or a custom deleter is introduced because ownership remains undecided.
- A view, iterator, callback capture, or foreign buffer escapes the storage or thread lifetime that makes it valid.
- A local build, one sanitizer lane, or one compiler is generalized to unsupported optimizer, architecture, or platform combinations.
- Source compatibility or unit-test success is presented as binary compatibility for exported layout, symbols, exceptions, or allocators.

## Stop Conditions

- Route language, package, build, test, and performance decisions to their specialist owners.
- Route synchronization protocols to `concurrency-control`.
- Route kernel, driver, allocator, interrupt, lock-free, hardware, or deep ABI/FFI design to `low-level-systems-extension`.

