---
name: code-element-professionalism
description: "`analysis-agent`/`task-agent`/`review-agent`: use when variables, expressions, or statements can alter local semantics; skip structure, API, language, or runtime ownership."
---

# code-element-professionalism

## Registry Trigger

**Use when**

- A variable has ambiguous initialization, sentinel meaning, scope, lifetime, mutation, capture, alias, or shadowing.
- An expression or statement can hide defaulting, coercion, evaluation order, fallthrough, cleanup, termination, or local effect order.

**Do not use when**

- The unresolved decision is function, class, file, directory, module, signature, or public-API ownership.
- The issue depends on language/runtime semantics, performance, concurrency, transaction boundaries, or cross-system side effects beyond the local element.

## Skill Role

Protect local value-state distinctions, evaluation semantics, and exit obligations. Exclude flow design, placement, public contracts, language rules, performance, and distributed coordination.

## High-Value Rules

- Define each material variable's valid initial value, single concept, bounded scope, and owner for mutation, aliases, captures, cleanup, and reset.
- Keep missing, false, zero, empty, unknown, denied, expired, partial, error, and not-loaded distinct wherever behavior differs; avoid policy-changing defaults.
- Reject shadowing or reuse that hides errors, tenant, permission, transaction, resource, cursor, or lifecycle phase before commit, close, or return.
- Avoid hidden coercion, narrowing, precedence, or evaluation-order assumptions, and keep pure-looking reads free of hidden mutation, I/O, time, randomness, or secrets.
- Preserve termination, partial progress, caller-visible failure, and cleanup across success, error, cancellation, and timeout exits in branches, loops, retries, returns, throws, and fallthroughs.
- Record an explicit reason for ignored results, empty branches, no-op catches, or detached work rather than suppressing obligations or failures.
- Stop local review at commit, event, cache, notification, external I/O, lock, or async lifecycle boundaries.
- Route owning transaction, side-effect, concurrency, or reliability decisions to their specialist owners.

## Anti-Patterns

- Collapse distinct authorization, persistence, or response states into one sentinel or falsey fallback.
- Hide assignment, mutation, lossy conversion, side effects, or runtime-dependent evaluation inside concise expressions.
- Skip resource release, audit, rollback, error translation, or response work on early returns, broad catches, or fallthroughs.
- Invent a global constant, helper, object, or file locally instead of resolving the real owner.

## Stop Conditions

- Route readability to `code-clarity-maintainability`, structure to `implementation-structure-design`, public shapes to API capabilities, and refactors to `refactoring`.
- Route idioms to `language-idiom-enforcement`, runtime safety to `language-performance-safety`, and commit/effect order to `transaction-consistency` or `data-side-effect-flow-tracing`.

## Output Contract

- local code-element decision with affected element and inspected scope, preserved value-state and exit obligations, semantic risk and selected change, current evidence, proof limits, residual risk, and required specialist handoffs

## Targeted References

| Path | Type | Load when | Do not load when | Required by | Required output |
|---|---|---|---|---|---|
| [variables](references/variables.md) | targeted | A code-element decision depends on variable initialization sentinel scope mutation capture alias or lifetime semantics | The variable is an immutable local with an immediate unambiguous initializer and no escaped alias | task-agent, review-agent, analysis-agent | decision-record, evidence-gap |
| [expressions](references/expressions.md) | targeted | A material expression can change defaulting coercion evaluation order conversion or hidden effects | The expression is a language-conventional value computation with obvious semantics and no material side effect | task-agent, review-agent, analysis-agent | validation-plan, proof-limit |
| [statements](references/statements.md) | targeted | A statement can change termination cleanup error translation fallthrough commit-effect order lock scope or async lifecycle | The statement sequence is straight-line local code with no material exit resource transaction concurrency or async boundary | task-agent, review-agent, analysis-agent | failure-decision, residual-risk |
