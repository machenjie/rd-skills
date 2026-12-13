<!-- Layer: foundation; source: src/foundation/capabilities/infrastructure-as-code-safety -->

# infrastructure-as-code-safety

## Decision Boundary

Own cross-tool state/identity/destruction/recovery; exclude adjacent and production authority.

## High-Value Rules

- Bind state authority and layer boundaries.
- Bind proposals to source/recorded/effective state, identity/effects/recovery, versions, and unknowns.
- Reject unproved tool equivalence, execution, or convergence.

## Anti-Patterns

- Local success is not IaC evidence.

## Stop Conditions

- Stop on unresolved authority, effects, recovery, or production mutation.

