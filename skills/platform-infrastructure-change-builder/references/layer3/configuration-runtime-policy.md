<!-- Layer: foundation; source: src/foundation/capabilities/configuration-runtime-policy -->

# configuration-runtime-policy

## Decision Boundary

Own typed, observable, reversible configuration; prevent invariant bypass.

## High-Value Rules

- Bind typed source, values, owner, default, precedence, apply boundary, and effective state.
- For protected invariants, use consequence-derived defaults, pre-effect validation, bounded variants, and atomic last-good recovery.
- Load only the named output Reference.

## Anti-Patterns

- Local success lacks configuration evidence.

## Stop Conditions

- Stop on invariant bypass or unsafe rollout/recovery.

