<!-- Layer: foundation; source: src/foundation/capabilities/idempotency-retry-design -->

# idempotency-retry-design

## Decision Boundary

Define operation identity, record/effect coordination, unknown outcomes, late replay, retry budgets, and terminal resolution. Exclude transaction, provider, and queue design.

## High-Value Rules

- Bind business identity to record/effect coordination and concurrent state.
- Define unknown outcomes, replay horizon, aggregate retry budget, and owned terminal resolution.
- Select the named Reference for multi-boundary closure, proof, or competing mechanisms.
- When the selected idempotency or retry decision remains active, load only its named Reference.

## Anti-Patterns

- Do not infer identity, effect status, or replay safety from a transport key, timeout, or one retry layer.

## Stop Conditions

Escalate if the retry identity is ambiguous or its tenant or principal binding is unproved. Escalate if the idempotency record and business effect are uncoordinated, the outcome remains unknown, or the protection expires before replay ends.

Escalate unowned terminal work when it affects money, permissions, inventory or legal records, or when its effects are irreversible.

