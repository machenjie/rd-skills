<!-- Layer: foundation; source: src/foundation/capabilities/client-lifecycle-state-restoration -->

# client-lifecycle-state-restoration

## Decision Boundary

Own shared lifecycle and restoration boundaries; exclude platform callbacks, stores, offline sync, packaging, and release.

## High-Value Rules

- **Classify restoration.** Define lifecycle effects and snapshot authority.
- **Fence restored work.** Bind state and completion to identity and compatibility.
- **Reconcile interruption.** Restore intent without replaying effects; define reset transitions.

## Anti-Patterns

- Local success is not lifecycle-restoration contract proof.

## Stop Conditions

Stop on unknown snapshot authority, identity, compatibility, or effect status.

