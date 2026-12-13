<!-- Layer: domain; source: src/domain-extensions/commerce-fulfillment-extension -->

# commerce-fulfillment-extension

## Decision Boundary

Focused Layer 3 Domain Skill: `analysis-agent` resolves rules; `task-agent` implements; `review-agent` checks evidence.

Apply resource conservation and order-fulfillment state constraints without replacing financial or product-policy authority.

## Professional Decision Rules

- Express conservation across available, reserved, fulfilled, returned, and retired resources using the product model.
- Identify the transition that owns each allocation and release.
- Make replayed cancellation or return incapable of releasing the same resource twice.
- Resolve reservation expiry and late payment through explicit product policy.
- Snapshot accepted price and promotion terms at the contractual point.
- Keep payment, order, and fulfillment states distinct across partial outcomes.
- Determine resale eligibility from the returned resource condition and location.

## High-Value Gotchas

- Payment completion does not prove fulfillment completion or restore an expired reservation.
- A quantity returned to accounting may remain unavailable for resale.

## Stop / Escalation Conditions

- Stop when allocation authority, conservation rules, expiry policy, or return eligibility is undefined.
- Escalate an unresolved oversell, double-release, or irreversible fulfillment conflict.

