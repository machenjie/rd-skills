<!-- Layer: foundation; source: src/foundation/capabilities/release-rollback -->

# release-rollback

## Decision Boundary

Own release identity, exposure, recovery, irreversible boundaries, and proof limits; consume `version-compatibility` and exclude mechanics.

## High-Value Rules

- Bind one release identity and current compatibility decision before exposure or recovery.
- Give each changed surface an owned rollback, disable, compensation, restore, reconciliation, or forward-repair path.
- Choose rollback only while old code reads current durable, provider, and retained state.

## Anti-Patterns

- Do not claim complete restoration from a previous artifact alone. A scoped rollback may retain explicitly identified additive state when compatibility with the restored code is proven; disclose retained state and recovery limits.

## Stop Conditions

- Stop on stale compatibility or unknown identity, authority, irreversibility, external reversal, partial recovery, or validation.
- Return compatibility and release authority to their owners.

