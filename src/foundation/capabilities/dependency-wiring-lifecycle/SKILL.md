---
name: dependency-wiring-lifecycle
description: "`analysis-agent`/`task-agent`/`review-agent`: use when construction, injection, lifecycle scope, clients, overrides, or shutdown ownership changes; skip unaffected wiring."
---

# dependency-wiring-lifecycle

## Registry Trigger

**Use when**

- dependency wiring lifecycle
- dependency wiring lifecycle checks
- Dependency wiring decisions involve the composition root, constructor injection, a factory or provider, or a service locator.
- Lifecycle scope determines whether to use a singleton or a reusable client pool.
- Startup validation, shutdown cleanup, a test override, or a circular dependency depends on configuration-driven wiring.

**Do not use when**

- no task-local dependency wiring lifecycle decision is required

## Skill Role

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

## Output Contract

- dependency-wiring decision with composition authority, graph direction, lifetime and context scope, reusable-resource ownership, startup and shutdown behavior, override fidelity, evidence limits, and residual owners

## Targeted References

| Path | Type | Load when | Do not load when | Required by | Required output |
|---|---|---|---|---|---|
| [benchmarks and patterns](references/benchmarks-and-patterns.md) | benchmark-pattern | Construction ownership, lifecycle scope, or provider patterns remain open | The composition root, lifetime scope and provider choice are all settled | task-agent, review-agent, analysis-agent | option-comparison, selected-approach |
| [checklist](references/checklist.md) | decision-checklist | Wiring changes clients, pools, shutdown, cancellation, or test overrides | No dependency edge or resource lifecycle changes | task-agent, review-agent, analysis-agent | checklist-result, validation-plan |
| [evidence patterns](references/evidence-patterns.md) | evidence-pattern | Lifecycle claims require fresh graph, startup, or cleanup proof | No reuse, scope, or shutdown claim needs validation | task-agent, review-agent, analysis-agent | evidence-record, proof-limit, residual-risk |
