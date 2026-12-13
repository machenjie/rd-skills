<!-- Layer: foundation; source: src/foundation/capabilities/module-boundary-design -->

# module-boundary-design

## Decision Boundary

Own cross-module responsibility, state, surface, dependency, and decomposition. Owner-internal placement belongs to `implementation-structure-design`.

## High-Value Rules

- Name the boundary kind, authoritative mechanism, and enforcement owner.
- Record responsibility, state authority, surface, and allowed/forbidden edges.
- Route SDK compatibility and owner-internal structure to their specialist owners.

## Anti-Patterns

- Local success is not boundary-contract evidence.

## Stop Conditions

- Stop on unresolved authority, cycles, consumers, migration, or incident ownership.

