<!-- Layer: foundation; source: src/foundation/capabilities/degradation-circuit-breaking -->

# degradation-circuit-breaking

## Decision Boundary

Own bounded dependency-failure behavior under immutable gateway ceilings.

## High-Value Rules

- Consume gateway ceilings without redefining them.
- Derive local ceilings only when no gateway owns them.
- Bind phase timeouts and retry to current ceiling and failure evidence.
- Select fallback, isolation, and breaker behavior from product invariants, capacity, and recovery.
- Load only the named Reference for unresolved parameters, checks, or proof.

## Anti-Patterns

- Local success substituted for dependency-failure and recovery evidence.

## Stop Conditions

Stop when selected degradation behavior lacks an owned safety or recovery proof.

