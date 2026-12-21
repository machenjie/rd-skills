<!-- Layer: foundation; source: src/foundation/capabilities/language-idiom-enforcement -->

# language-idiom-enforcement

## Decision Boundary

Select language-native idioms affecting correctness, ownership, failure handling, public contracts, or maintainability. Exclude formatting-only style, runtime selection, and performance proof.

## High-Value Rules

- **Resolve conventions per module.** Apply binding rules, compiler/linter settings, supported versions, and public contracts before inferring style from nearby code.
- **Make invalid states harder to represent.** Prefer native nullability, sealed/sum types, value objects, ownership, result, and collection semantics when they clarify local invariants.
- **Preserve failure and resource semantics.** Choose error propagation, wrapping, cleanup, cancellation, and lifetime patterns that retain context without leaking resources or swallowing control flow.
- **Match runtime concurrency conventions.** Align synchronization, task, cancellation, and shared-state idioms with the runtime; route measured scheduling or memory-safety questions to `language-performance-safety`.
- **Treat public naming and module shape as contracts.** Check exports, predicates, callbacks, generics, extension points, serialized names, and generated surfaces before normalizing style.
- **Bound documentation syntax.** Own repository-backed language doc syntax and public-surface rules; route semantic explanations to `code-clarity-maintainability`.
- **Justify deviations by constraint.** Keep non-idiomatic forms only when compatibility, generated code, framework protocol, performance evidence, or policy requires them, noting the blocking boundary.
- **Validate changed semantics, not style alone.** Run compile, static analysis, focused tests, and public-surface diffs covering affected ownership, error, or API behavior.

## Anti-Patterns

- Copy a sibling module's idioms, error model, or features across build targets without verifying compatibility.
- Replace clear domain meaning with clever syntax or abstractions unfamiliar to the owning codebase.
- Flag code non-idiomatic without naming the semantic risk, authoritative convention, and behavior-preserving alternative.

## Stop Conditions

Resolve conflicts from current contracts, supported versions, and consumers within authorized scope. Ask for a user decision only when sources leave behavior ambiguous or a breaking change needs approval; report unavailable semantic validation without blocking on style alone.

