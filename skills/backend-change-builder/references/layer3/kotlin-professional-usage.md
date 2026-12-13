<!-- Layer: foundation; source: src/foundation/capabilities/kotlin-professional-usage -->

# kotlin-professional-usage

## Decision Boundary

Own Kotlin language/library semantics; leave JVM runtime and Android policy to their owners.

## High-Value Rules

- When coroutine, cancellation, Flow, shared/state stream, or Compose-state decisions are active, load `coroutine-flow-state-contracts`.
- When nullability, Java interop, sealed/reified/value/data/variance, delegate, or DSL decisions are active, load `type-interop-and-dsl-contracts`.
- Bind the decision to current compiler/backend, libraries, caller, lifecycle owner, and target evidence.
- Stop on an unknown controlling version or boundary.

## Anti-Patterns

- Local compilation substituted for lifecycle, stream, type, or Java-caller evidence.

## Stop Conditions

- Route JVM runtime, Android policy, and generic concurrency, compatibility, security, persistence, performance, and testing to their owners.

