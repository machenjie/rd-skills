<!-- Layer: domain; source: src/domain-extensions/android-platform-extension -->

# android-platform-extension

## Decision Boundary

This focused Layer 3 Domain Skill supports `analysis-agent`, `task-agent`, and
`review-agent` for a confirmed Android target. The selected Professional remains
owner; this root never selects a new route or review owner.

## Professional Decision Rules

- Analysis loads only active decision-family References.
- Load paired evidence companions only when triggered with a current verifiable prior decision from Brief, requirement, contract, or settled code/tests outside the reviewed change.
- Pause dependent checks on missing, stale, or conflicting prior decisions without inventing a Brief.
- Preserve Professional and Foundation ownership.
- Preserve all simultaneously active families.
- Never reopen routing or infer one form factor from another.

## High-Value Gotchas

- A debug or single-device result does not prove release artifact, process-death,
  permission-revocation, accessibility, or special-form-factor behavior.

## Stop / Escalation Conditions

- Stop on an unresolved target, owner, boundary, accepted decision, or carrier.
- Stop when required artifact or device evidence is unavailable.
- Return release authorization to its owner.

