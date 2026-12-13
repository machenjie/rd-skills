<!-- Layer: foundation; source: src/foundation/capabilities/typescript-professional-usage -->

# typescript-professional-usage

## Decision Boundary

Protect TypeScript runtime semantics.

## High-Value Rules

- Derive runtime shape/compatibility from producer, trust/version and generation/storage/parsing guarantees. Gaps require owned validation/invalid-input outcomes; declarations prove no runtime shape/safety.
- Structural assignability can admit extra capabilities, erase nominal identity, or conflate absent/present-undefined. Add discriminants, exact parsers, brands, or `satisfies` only for concrete invariants.
- `any`, assertions, non-null operators, and suppressions need inspected evidence; boundary escapes (trust/storage/generated/public) need owners and cleanup triggers.
- Require observation of owned promises/background tasks; propagate supported cancellation (`AbortSignal` or equivalent); settle cleanup/state on rejection, timeout or stale completion.
- Classify safe integers, fractions, `NaN`, infinities, decimal money, `bigint`, serialized numbers, and units at behavior-changing conversions/comparisons.
- Check emitted imports (type-only/runtime), side effects, ESM/CJS/conditional exports, module resolution, declarations, and generated entrypoints on every supported runtime/build target.
- Verify public/generated types through named consumer compilation using selected config/files/module graph.
- Test version skew for contracts affecting or mismatching supported runtime behavior; source/emission evidence can prove unchanged boundaries.

## Anti-Patterns

- Types/compilation substitute for runtime validation.
- Structural compatibility moves domain/database objects or authority across DTO/SDK/storage/message boundaries.
- Unobserved promises, broad catches/defaults, or stale completion hide rejection, cancellation, or user-visible state.
- Type tests miss emitted-module/numeric-serialization failures.

## Stop Conditions

- Absent decisive runtime/consumer/emission/validation evidence, fail closed; types/assumptions cannot select behavior.
- Route API/SDK, product-state, money/timezone, security, package/build/bundler, runtime-performance/testing to their owners.

