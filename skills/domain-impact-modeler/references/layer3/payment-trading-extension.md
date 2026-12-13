<!-- Layer: domain; source: src/domain-extensions/payment-trading-extension -->

# payment-trading-extension

## Decision Boundary

Apply this focused Layer 3 Domain Skill to affected financial state. Give
`analysis-agent`, `task-agent`, and `review-agent` money-movement, custody,
ledger, settlement, reconciliation, and regulatory constraints for affected
financial state.

## Professional Decision Rules

- Preserve the accepted financial invariant across authoritative state, duplicate effects, custody, owned transitions, ledger/accounting boundaries, inbound events, exact arithmetic, reconciliation, and accountable regulation.
- Load the named Reference for detailed closure.

## High-Value Gotchas

- A timeout, redirect, stale event, ownerless ledger, or rounding drift is not authoritative financial completion.

## Stop / Escalation Conditions

- Stop when source of truth, custody/accounting role, reconciliation or regulatory owner, or a possible double-charge, asset-loss, imbalance, unauthorized-movement, or regulated-data consequence remains unresolved.

