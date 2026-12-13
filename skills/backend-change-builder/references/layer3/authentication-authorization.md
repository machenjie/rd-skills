<!-- Layer: foundation; source: src/foundation/capabilities/authentication-authorization -->

# authentication-authorization

## Decision Boundary

Own subject authority and authorization handoff; exclude credential lifecycle and permission policy.

## High-Value Rules

- Define subject authority, provenance, attribution, and freshness from current evidence.
- Preserve handoff context for its permission owner to decide action.
- Select one active named Reference.

## Anti-Patterns

- Local success is insufficient.

## Stop Conditions

Stop on ambiguous, caller-controlled, stale, overwritable, unowned, or unproved authority or handoff.

