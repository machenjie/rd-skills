---
name: language-runtime-selection
description: "`task-agent`/`review-agent`: use when language/runtime choice changes semantics, concurrency, memory, deployment, or FFI; skip when runtime is fixed."
---

# language-runtime-selection

## Registry Trigger

**Use when**

- Selecting or adding a programming language or runtime can change workload fit, type and error semantics, concurrency, memory behavior, deployment, or interoperability.
- More than one repository-supported runtime remains feasible, or a new runtime is proposed to satisfy a hard constraint.

**Do not use when**

- The language/runtime is fixed and the open question is idiomatic usage, performance tuning, tests, packages, build mechanics, or configuration.
- The task changes a framework or platform without changing the programming language or runtime boundary.

## Skill Role

Select a language and runtime by workload fit, semantics, concurrency, memory, ecosystem, deployment, FFI, and exit risk. Exclude stack selection.

## High-Value Rules

- Select one implementation language per module by responsibility, ownership, build and delivery, keeping legacy secondary code read-only throughout migration. Approved migrations may coordinate edits across existing independently owned modules with per-module checks, consumer compatibility tests and an exit plan.
- Compare candidates against hard latency, throughput, memory, startup, platform, safety, and support constraints; justify any new runtime against the baseline.
- Compare type, error, numeric, and serialization semantics without treating compile-time types as external input validation.
- Compare concurrency, scheduling, cancellation, backpressure, and blocking behavior against failure and shutdown paths.
- Compare memory management, cleanup, startup cost, footprint, and crash recovery on target platforms.
- Verify ecosystem, toolchain support, lifecycle policy, supply-chain controls, debugging, and operational ownership.
- Define deployment, migration, rollback, and exit behavior plus any ABI/FFI, generated-contract, mixed-runtime-observability, or coexistence obligations the choice actually creates.
- Record versions, environment, sample, date, and unproved limits for benchmark and support claims.

## Anti-Patterns

- Let popularity override workload and failure-mode evidence.
- Treat compile-time types as external input validation.
- Extrapolate prototypes or public benchmarks without target artifact, scheduler, allocator, or concurrency proof.
- Hide extra build lanes, supply chains, FFI ownership, or retirement costs behind a new runtime.

## Stop Conditions

- Route stack choice to `technology-stack-selection`, tradeoffs to `solution-optimality-evaluation`, packages to `package-dependency-management`, idioms to `language-idiom-enforcement`, and safety to `language-performance-safety`.
- Return unresolved selection when feasibility, measurements, platform support, ownership, coexistence, or exit authority lacks evidence.
- Escalate unclear boundaries or authorization to module owners. Selection grants no migration authority.

## Output Contract

- language-runtime decision with selected and rejected candidates, hard-constraint evidence, semantic/concurrency/memory fit, ecosystem, and deployment/migration/exit plan
- cross-runtime FFI/coexistence obligations, specialist routes, proof limits, residual risk, and unresolved owner

## Targeted References

| Path | Type | Load when | Do not load when | Required by | Required output |
|---|---|---|---|---|---|
| [benchmarks and patterns](references/benchmarks-and-patterns.md) | benchmark-pattern | Competing language-runtime candidates differ in semantics concurrency memory deployment ecosystem FFI lifecycle or exit behavior | The language runtime is fixed and no runtime boundary or migration decision changes | task-agent, review-agent | option-comparison, selected-approach |
