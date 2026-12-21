<!-- Layer: domain; source: src/domain-extensions/cloud-platform-extension -->

# cloud-platform-extension

## Decision Boundary

This focused Layer 3 Domain Skill modifies the selected Professional decision for `analysis-agent`, `task-agent`, and `review-agent` with confirmed cloud authority. It preserves that boundary and never becomes the Professional owner. Infrastructure source
remains with `platform-infrastructure-change-builder`.

## Professional Decision Rules

- Preserve the selected Professional as decision owner.
- Bind the active cloud resource, plane, identity, network, location, capacity, key, cost, provider API, and managed-service authority to the exact environment.
- Load only the active decision family's Reference.

## High-Value Gotchas

- Hierarchy, quota, region, key alias, managed-service label, or layered retry is not live isolation, capacity, recovery, authority, or safe replay proof.

## Stop / Escalation Conditions

- Stop when account/project/subscription, resource owner, authority, region, plane, or decision-critical live state remains unresolved; keep production mutation and release authority outside this modifier.

