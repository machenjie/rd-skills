<!-- Layer: domain; source: src/domain-extensions/cross-platform-client-extension -->

# cross-platform-client-extension

## Decision Boundary

This focused Layer 3 Domain Skill modifies installed-client decisions for `analysis-agent`, `task-agent`, and `review-agent`; never standalone or primary. Main selects it and any needed platform Domains for confirmed targets; Task and Review consume that assignment.

## Professional Decision Rules

- Unknown targets after source inspection prohibit loading and require one bounded target question.
- Load only active ownership, bridge, parity, or target-evidence References and capsule-named platform Domains within Main's task-needed Layer 3 assignment.
- Return newly confirmed target needs to Main for selection.
- Keep cohesive targets together. Use Analysis when an unresolved ownership, dependency, validation, or integration decision could change execution or its split.
- Return signing, rollout, release, and rollback authority to `delivery-release-gate`.

## High-Value Gotchas

- Shared or compile-time success does not close target-specific runtime behavior; load the target evidence before closure.

## Stop / Escalation Conditions

Stop on unresolved target, owner, bridge, platform delta, artifact, or per-target evidence; inspect source before one bounded question.

