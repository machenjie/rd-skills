<!-- Layer: foundation; source: src/foundation/capabilities/contract-testing -->

# contract-testing

## Decision Boundary

Prove executable compatibility on named provider-consumer surfaces. Exclude broad consumer discovery, contract design, and release verdicts.

## High-Value Rules

- Name provider, consumers, contract source, coexisting versions, and compatibility direction; provider self-test is insufficient.
- Pair provider proof with named consumer/generated-client semantic proof; retain unrepresented consumers.
- Load only the named Reference for active strategy, closure, or evidence.

## Anti-Patterns

- Local success substituted for evidence of the contract testing contract.

## Stop Conditions

- Stop when unknown/deployed consumers, retained messages, undocumented behavior, or unavailable environments prevent an owned bounded claim.

