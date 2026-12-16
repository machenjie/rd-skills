<!-- Layer: foundation; source: src/foundation/capabilities/language-runtime-selection -->

# language-runtime-selection

## Decision Boundary

Select a language and runtime from workload fit, semantic guarantees, concurrency and memory model, ecosystem lifecycle, deployment artifact, cross-language boundaries, operational coverage, and exit risk. Exclude stack-wide platform selection.

## High-Value Rules

- Select one implementation language for a real module. Keep legacy secondary code read-only and limit cross-language choices to independent ownership boundaries.
- Screen candidates against hard workload, latency, throughput, memory, startup, platform, safety, contract, deployment, and support constraints. Compare against the approved runtime and justify a new runtime by a current constraint or independent boundary.
- Compare runtime semantics across types, errors, numerics, serialization, and external boundaries without treating compile-time types as input validation.
- Compare threads, coroutines, event loops, scheduling, cancellation, backpressure, synchronization, and blocking behavior against the workload's failure and shutdown paths.
- Compare allocation and ownership, GC or manual memory behavior, resource cleanup, startup and initialization, artifact footprint, and crash or recovery behavior on target platforms.
- Verify package ecosystem, toolchain and platform support, lifecycle policy, supply-chain controls, profiler and debugger coverage, release upgrades, and accountable operational support.
- Define deployment, migration, rollback, and exit behavior plus any ABI/FFI, generated-contract, mixed-runtime-observability, or coexistence obligations the choice actually creates.
- Record versions, environment, sample, date, and unproved limits for benchmark and support claims.

## Anti-Patterns

- Popularity, team familiarity, or language reputation substitutes for workload and failure-mode evidence.
- A type system is treated as validation for untrusted or versioned external data.
- A prototype or public benchmark ignores the built artifact, deployment topology, scheduler, allocator, dependencies, or target concurrency.
- A new runtime hides another build/deploy lane, package ecosystem, incident toolchain, FFI ownership, or retirement obligation.

## Stop Conditions

- Route stack, comparison, package, build, configuration, idiom, runtime-safety, test, and native-boundary decisions to their named owners.
- Return an unresolved selection when candidate feasibility, representative measurements, platform support, operational ownership, coexistence safety, migration or rollback, or exit authority lacks current evidence.

