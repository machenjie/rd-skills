<!-- Layer: domain; source: src/domain-extensions/windows-platform-extension -->

# windows-platform-extension

## Decision Boundary

This focused Layer 3 Domain Skill supports `analysis-agent`, `task-agent`, and
`review-agent` for a confirmed Windows application or service. The selected
Professional remains owner; service routing stays outside this root.

## Professional Decision Rules

- Analysis loads only active decision-family References.
- Load paired evidence companions only when triggered with a current verifiable prior decision from Brief, requirement, contract, or settled code/tests outside the reviewed change.
- Pause dependent checks on missing, stale, or conflicting prior decisions without inventing a Brief.
- `service-background-and-notification-contracts` may establish the owner boundary.
- Its evidence companion validates the accepted owner and never reroutes.
- Preserve co-triggered families.

## High-Value Gotchas

- Debug, one architecture, or the main executable proves no installed identity,
  dependent binary, service/session, DPI, or accessibility behavior.

## Stop / Escalation Conditions

- Stop on unresolved target, owner, identity/service/trust boundary, accepted
  decision, carrier, or required artifact/host evidence.

