<!-- Layer: foundation; source: src/foundation/capabilities/state-management-design -->

# state-management-design

## Decision Boundary

Own state authority, identity, scope, transitions, persistence, cleanup, and evidence; exclude backend lifecycle, cache architecture, and permissions.

## High-Value Rules

- **Classify state.** Define authority, lifetime, and scope.
- **Bind ownership.** Define freshness keys from consumer and identity boundaries.
- **Close transitions.** Define async, optimistic, persistence, and cleanup behavior.

## Anti-Patterns

- Local success is not state-management contract proof.

## Stop Conditions

Stop on ambiguous authority, cross-identity state, unowned persistence, or unverified cleanup.

