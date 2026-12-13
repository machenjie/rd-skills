<!-- Layer: domain; source: src/domain-extensions/saas-product-extension -->

# saas-product-extension

## Decision Boundary

Focused Layer 3 Domain Skill: `analysis-agent` resolves rules; `task-agent` implements; `review-agent` checks evidence.

Apply SaaS lifecycle constraints to subscription, entitlement, and usage decisions within the existing Professional owner.

## Professional Decision Rules

- Model organization, subscription, invoice, payment, entitlement, and usage as distinct facts with explicit relationships.
- Derive access from the product entitlement policy, not a single provider payment flag.
- Separate event occurrence, receipt, and policy effective times.
- Preserve pending plan changes until their contractual effective time.
- Reconcile duplicate, late, corrected, and reordered usage or billing events.
- Define how cancellation, restoration, refunds, and deletion affect rights and retained data.

## High-Value Gotchas

- A failed payment can coexist with valid grace-period access.
- A refund, canceled invoice, and canceled subscription need not imply the same entitlement transition.

## Stop / Escalation Conditions

- Stop access changes when the governing policy, effective time, or authoritative subscription identity is unresolved.
- Escalate contradictions between restoration, deletion, retention, and previously granted rights.

