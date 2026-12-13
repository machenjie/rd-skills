<!-- Layer: domain; source: src/domain-extensions/macos-platform-extension -->

# macos-platform-extension

## Decision Boundary

This focused Layer 3 Domain Skill supports `analysis-agent`, `task-agent`, and
`review-agent` for a confirmed macOS installed application. The selected
Professional remains owner; this root never selects route or review owner.

## Professional Decision Rules

- Analysis loads only active decision-family References.
- Task and Review load paired evidence companions through the accepted carrier.
- Preserve Professional and Foundation ownership.
- Preserve all simultaneous families.
- Never reopen routing or infer updater, architecture, or distribution authority.

## High-Value Gotchas

- A signed main app proves neither nested code, architecture slices, helper
  identity, update recovery, nor installed behavior.

## Stop / Escalation Conditions

- Stop on an unresolved target, owner, boundary, accepted decision, or carrier.
- Stop when required artifact or hardware evidence is unavailable.
- Return release authorization to its owner.

