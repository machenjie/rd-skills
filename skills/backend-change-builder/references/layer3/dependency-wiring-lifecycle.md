<!-- Layer: foundation; source: src/foundation/capabilities/dependency-wiring-lifecycle -->

# dependency-wiring-lifecycle

## Decision Boundary

Define construction authority, dependency direction, lifetime scope, context propagation, resource ownership, startup and shutdown, test overrides, and wiring proof. Exclude package selection and architecture boundaries.

## High-Value Rules

- **Keep construction at an owned composition boundary.** Separate creation, config resolution, resource acquisition, and behavior so domain code avoids ambient lookups.
- **Match lifetime to state and concurrency.** Derive process, request, job, tenant, transaction, task, and operation scope from mutability, reuse, cleanup, and isolation.
- **Propagate context through owned boundaries.** Carry cancellation, deadline, identity, tenant, transaction, trace, and config explicitly to avoid cross-request leakage.
- **Own reusable clients and pools.** Define construction, sharing, refresh, health, credential/endpoint rotation, connection lifecycle, and metrics per library contract.
- **Order startup and shutdown by dependency.** Validate config and connectivity at startup, order acquisition and release, drain in-flight work, and expose partial-start or failed-shutdown state.
- **Keep test overrides bounded and equivalent.** Replace dependencies via the composition contract, preserving lifecycle and failure semantics without production bypasses.
- **Detect cycles and hidden construction.** Trace factories, providers, callbacks, lazy initialization, global registries, and framework hooks.
- **Prove graph and lifecycle behavior.** Verify changed wiring with focused startup, concurrency, drain, and cleanup evidence.

## Anti-Patterns

- Construct clients, pools, or stateful collaborators inside hot paths without explicit lifetime and cleanup owners.
- Use a service locator or mutable global to hide dependency, tenant, transaction, or override boundaries.
- Treat startup success as proof of refresh, concurrency, partial failure, drain, and shutdown safety.

## Stop Conditions

Escalate ambiguous construction, cross-trust lifetime leaks, unowned refresh or shutdown, ordering-based cycle workarounds, or unproved test/production wiring equivalence.

