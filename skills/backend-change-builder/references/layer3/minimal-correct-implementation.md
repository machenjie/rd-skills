<!-- Layer: foundation; source: src/foundation/capabilities/minimal-correct-implementation -->

# minimal-correct-implementation

## Decision Boundary

Decide whether structure exists. Compare delete or omit, repository behavior, standard or native behavior, an installed dependency, direct local code, and new structure in that order. Preserve accepted behavior, invariants, safety, testability, and recovery. Leave placement, pattern relationships, dependency governance, public contracts, and language rules to their owners.

## High-Value Rules

- Define present need from current acceptance, non-goals, reachable consumers, and owner boundaries.
- Reject speculative variant, scale, or reuse stories as present requirements.
- Use the simplicity ladder for candidate comparison without trading ownership, effects, contracts, safety, compatibility, rollback, or proof for fewer lines.

## Anti-Patterns

- Local success substituted for evidence of the minimal correct implementation contract.

## Stop Conditions

- After existence is accepted, route owner-internal placement to `implementation-structure-design`.
- Route a real variation, lifecycle, protocol, concurrency, or extension relationship to `design-pattern-selection`.
- Route dependency governance to `package-dependency-management`.
- Route behavior-preserving movement to `refactoring` after the destination is fixed.
- Route public compatibility to the API owner, clarity to `code-clarity-maintainability`, runtime cost to `language-performance-safety`, and cleanup lifecycle to `cleanup-deletion-governance`.

