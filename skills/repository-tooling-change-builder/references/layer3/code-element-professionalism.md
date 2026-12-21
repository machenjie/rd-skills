<!-- Layer: foundation; source: src/foundation/capabilities/code-element-professionalism -->

# code-element-professionalism

## Decision Boundary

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

