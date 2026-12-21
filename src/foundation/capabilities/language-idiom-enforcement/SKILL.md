---
name: language-idiom-enforcement
description: "`analysis-agent`/`task-agent`/`review-agent`: use when idioms for errors, types, resources, modules, naming, concurrency, or APIs need enforcement; skip when idioms are unaffected."
---

# language-idiom-enforcement

## Registry Trigger

**Use when**

- Choose language idioms for error handling, type modeling, resource management, concurrency, or module boundaries.
- Resolve naming and casing for exported APIs, visibility, boolean predicates, and collections.
- Check formatting and standard-library usage when code uses an unverified API or departs from language conventions.

**Do not use when**

- no task-local language idiom enforcement decision is required

## Skill Role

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

Resolve conflicts from current contracts, supported versions, and consumers within authorized scope. Ask for a user decision only when sources leave behavior ambiguous or a breaking change needs approval. Report unavailable semantic validation without blocking on style alone.

## Output Contract

- language-idiom decision with current authority, affected semantic boundary, chosen pattern, justified deviations, compatibility effects, and validation evidence

## Targeted References

| Path | Type | Load when | Do not load when | Required by | Required output |
|---|---|---|---|---|---|
| [benchmarks and patterns](references/benchmarks-and-patterns.md) | benchmark-pattern | local convention and language idiom suggest competing public-surface choices | one established repository idiom determines the changed surface | task-agent, review-agent, analysis-agent | option-comparison, selected-approach |
| [checklist](references/checklist.md) | decision-checklist | changed code affects public contracts errors resources concurrency or boundaries | formatter and adjacent conventions cover the local-only change | task-agent, review-agent, analysis-agent | checklist-result, residual-risk |
| [evidence patterns](references/evidence-patterns.md) | evidence-pattern | idiom API stability or AI-symbol claims need current validation | post-edit checks and inspected local examples prove each claim | task-agent, review-agent, analysis-agent | evidence-record, proof-limit, residual-risk |
