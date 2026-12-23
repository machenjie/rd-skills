<!-- Layer: domain; source: src/domain-extensions/ios-ipados-platform-extension -->

# ios-ipados-platform-extension

## Decision Boundary

This focused Layer 3 Domain Skill supports `analysis-agent`, `task-agent`, and
`review-agent` for a confirmed iOS/iPadOS target. The selected Professional
remains owner; this root never selects a new route or review owner.

## Professional Decision Rules

- Analysis loads only active decision-family References.
- Load paired evidence companions only when triggered with a current verifiable prior decision from Brief, requirement, contract, or settled code/tests outside the reviewed change.
- Pause dependent checks on missing, stale, or conflicting prior decisions without inventing a Brief.
- Preserve Professional and Foundation ownership.
- Preserve all simultaneous families.
- Never reopen routing or infer watchOS, tvOS, or visionOS coverage.

## High-Value Gotchas

- Simulator, debug, or one device proves neither archive identity nor lifecycle,
  extension, accessibility, background, or mixed-version behavior broadly.

## Stop / Escalation Conditions

- Stop on an unresolved target, owner, boundary, accepted decision, or carrier.
- Stop when required archive or device evidence is unavailable.
- Return release authorization to its owner.

