<!-- Layer: foundation; source: src/foundation/capabilities/java-jvm-professional-usage -->

# java-jvm-professional-usage

## Decision Boundary

Protect JVM runtime semantics. Leave architecture, persistence, public contracts, and generic concurrency to their owners.

## High-Value Rules

- Verify runtime callers through proxies or weaving; self-invocation can bypass advice.
- Preserve interrupt status or translate cancellation at an explicit task boundary.
- Own executor admission, rejection, failure observation, context propagation, and shutdown.
- Select virtual threads from workload and pinning evidence.
- Define cleanup ownership for static/thread-local state, executors, callbacks, and reflective caches through reload and shutdown.
- Define nullability, variance, and collection-element contracts across reflection, persistence, and generated boundaries.
- Bound serialization by format authority, versioning, polymorphism, unknown fields, size, depth, and compatibility.
- Preserve exception cause/category across async, reflection, proxies, transactions, and frameworks.

## Anti-Patterns

- Annotations are mistaken for advice execution.
- Swallowed interruption, substituted defaults, or logging alone lose cancellation.
- Executor or virtual-thread defaults hide lifecycle obligations.
- Cached/thread-local state retains requests, resources, or obsolete classloaders.

## Stop Conditions

- Return propagation, isolation, rollback, and after-commit design to `transaction-consistency`.
- Return ORM/data models to persistence owners; public serialization shape/version to contract owners.
- Escalate deserialization to Main/`security-privacy-gate` when type admission, trust, executable sinks, authority, resource exhaustion, or privacy changes leave control/proof unresolved.
- Keep ordinary format/compatibility validation with its owner.
- Return locks, allocation, and tests to `concurrency-control`, `language-performance-safety`, and `language-testing-strategy`, respectively.

