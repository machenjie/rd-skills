<!-- Layer: foundation; source: src/foundation/capabilities/code-clarity-maintainability -->

# code-clarity-maintainability

## Decision Boundary

Make changed behavior and obligations traceable from its public entry point. Exclude placement, module/API ownership, language semantics, runtime safety, and behavior-preserving movement.

## High-Value Rules

- Before adding branches trace the owning entry point to each material terminal outcome. Validation, denial, fallback, retry, cancellation, cleanup, and response obligations stay visible where they can alter the result.
- When changing guards, extraction, inlining, or branch shape, verify evaluation order, short-circuiting, resource release, cancellation, and visible side-effect order.
- Preserve distinct semantic role, state, unit, authority, and failure meaning in names rather than turning domain rules or public failures into vague helpers.
- Extract or name a condition when it separates an owned decision. Direct code stays in place when extraction would hide effects, introduce indirection, or split one cohesive obligation.
- Comments record non-obvious contract, invariant, compatibility, or operational reason; tests assert public behavior and the regression mechanism rather than private call shape.
- Use complexity, length, and file-count signals to select inspection scope; approve only from traceability and preserved obligations, not a generic threshold.
- A split or merge preserves a discoverable entry point, one owner per decision, visible public/test/effect boundaries, and an obvious location for the next related change or deletion.

## Anti-Patterns

- Hiding the normal path under speculative guards or scattering a shared failure policy across unrelated helpers.

## Stop Conditions

- Route placement or public-contract ownership to `implementation-structure-design`, `module-boundary-design`, or the relevant API capability.
- Route behavior-preserving movement to `refactoring`, language semantics to `language-idiom-enforcement`, and runtime cost or safety to `language-performance-safety`.

