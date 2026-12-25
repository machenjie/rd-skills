<!-- Layer: foundation; source: src/foundation/capabilities/design-system-rules -->

# design-system-rules

## Decision Boundary

Define token semantics, component and variant fit, interaction-state consistency, responsive behavior, accessibility hooks, escape boundaries, and design-system evidence. Exclude product flow and implementation.

## High-Value Rules

- **Start from semantic intent and current system authority.** Map needed role, emphasis, state, density, motion, and interaction before adding new surface. The target mapping uses owned tokens, components, variants, and usage guidance.
- **Reuse by behavior, not visual resemblance.** Extend an existing component when interaction semantics, accessibility contract, state model, and ownership align. A distinct primitive is required when reuse would overload meaning or couple unrelated consumers.
- **Keep variants finite and composable.** Define each variant's named semantic axis, compatible state combinations, and owner. Prop combinations creating implicit component forks or contradictory behavior are rejected.
- **Preserve complete interaction and accessibility states.** Supported states of the affected component include focus, hover, pressed, selected, disabled, loading, and error. They also include high contrast, reduced motion, keyboard behavior, labeling, and announcement.
- **Derive responsive behavior from content and container constraints.** Define wrapping, truncation, reflow, touch target, zoom, text expansion, and localization behavior using current supported viewport and content evidence.
- **Make exceptions explicit and recoverable.** Bound local overrides by reason, affected surface, fallback, ownership, and convergence trigger so an exception does not silently become a parallel system.
- **Validate visual and behavioral compatibility.** Compare affected states and consumers with focused interaction, accessibility, and visual evidence, including regression limits for uninspected surfaces.

## Anti-Patterns

- Add a token, component, or variant because a single screen looks different without proving reusable semantic meaning.
- Encode product-specific business state into a generic primitive or expose unrestricted styling that bypasses system contracts.
- Infer keyboard, focus, announcement, responsive or localization behavior from one static screenshot. A contrast claim needs measured color pairs for the affected states and themes.

## Stop Conditions

Escalate unclear system authority, reuse that changes consumer semantics, or an unowned primitive. Escalate when an affected accessibility, responsive or localization behavior lacks a testable contract, or a broad shared change lacks regression evidence.

