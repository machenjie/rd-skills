<!-- Layer: foundation; source: src/foundation/capabilities/version-compatibility -->

# version-compatibility

## Decision Boundary

Define consumers, compatibility dimensions, mixed-version behavior, retirement, rollback readability, and evidence. Exclude contract design, migration execution, and release authority.

## High-Value Rules

- Inventory evidence-backed consumers, retained state/messages, and version skew.
- Classify mixed-version behavior, migration, rollback readability, and retirement across the affected structural and semantic compatibility dimensions.
- When a producer, consumer, or data version fails compatibility, check the promised support window with the contract owner.
- For a supported combination, choose a bridge, staged migration, or version boundary and verify the transition.
- Record an unsupported combination as a limit when the contract owner explicitly approves that boundary.

## Anti-Patterns

- Local success substituted for evidence of the version compatibility contract.

## Stop Conditions

- Stop when missing consumer/skew evidence prevents an owned bounded compatibility decision, or a promised coexistence, rollback, adoption, or retirement condition is unproved. Assess allowed and forbidden directions against the accepted support window and breaking-change authority; retain unknown-consumer limits.
- Escalate compatibility that affects public, regulated, financial, permission, or irreversible behavior.

