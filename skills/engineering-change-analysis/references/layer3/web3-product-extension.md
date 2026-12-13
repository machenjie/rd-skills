<!-- Layer: domain; source: src/domain-extensions/web3-product-extension -->

# web3-product-extension

## Decision Boundary

This focused Layer 3 Domain Skill gives `analysis-agent`, `task-agent`, and `review-agent` the Web3 kernel and named References.

## Professional Decision Rules

- Preserve the accepted on-chain invariant.
- Load each named Reference whose decision problem is active.

## High-Value Gotchas

- Hash or signature terms can falsely trigger Web3 without chain or custody evidence.

## Stop / Escalation Conditions

- Stop on unknown authority or material loss, privileged-key, irreversible, bridge/oracle, or audit uncertainty.

