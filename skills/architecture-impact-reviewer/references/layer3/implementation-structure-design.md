<!-- Layer: foundation; source: src/foundation/capabilities/implementation-structure-design -->

# implementation-structure-design

## Decision Boundary

Choose reuse, placement, visibility, extraction, generated-source separation, and test location inside one fixed owner. Do not redefine business rules, external contracts, or module architecture.

## High-Value Rules

- Consume an accepted need for structure from `minimal-correct-implementation`; this capability decides only semantic-compatible reuse and placement inside the accepted owner.
- Route exports, cross-owner/shared modules, public surfaces, dependencies, cycles, or distributable artifacts to `module-boundary-design` or `sdk-library-contract-design`.
- Load the object-decomposition, reuse-placement, or evidence Reference for its named open decision; after placement, route movement to `refactoring` and local clarity to its owner.

## Anti-Patterns

- Local success substituted for evidence of the implementation structure design contract.

## Stop Conditions

Stop when placement would change an accepted owner, public contract, model semantics, effect order, resource lifetime, persistence, API behavior, or another observable without authority and proof.

Stop when generated-source authority is unknown or a requested edit bypasses its accepted generator, template, or configuration authority.

