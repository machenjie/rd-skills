<!-- Layer: foundation; source: src/foundation/capabilities/cryptography-key-lifecycle -->

# cryptography-key-lifecycle

## Decision Boundary

Own policy-approved construction and lifecycle.

## High-Value Rules

- Require policy, platform support, approved implementation, and qualified review.
- Bind construction/envelope/key authority/version/recovery/plaintext release.
- Select named References for coupled construction, transition, or compromise decisions.

## Anti-Patterns

- Do not invent primitives or infer compliance/provider guarantees from a local round trip.

## Stop Conditions

- Stop without policy/review/construction/nonce authority/decrypt inventory/recovery/destructive authority.
- Route compliance and provider claims to their owners.

