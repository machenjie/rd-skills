# Accessibility Representation, Input, and Scaling Implementation and Review Evidence

Load this Reference only when triggered and a current verifiable prior Android accessibility
`decision-record` must be implemented or reviewed. Accept a current Brief decision, explicit requirement, accepted contract, or settled code and tests (never the change under review).

## Required Decision Input

Consume the current verifiable prior Android decision (accepted Brief, explicit requirement, accepted contract, or settled code and tests excluding the change under review). Pause dependent checks and escalate to the owning role if missing, stale, or conflicting; do not invent a Brief.

## Evidence

- Inspect merged and unmerged Compose semantics when merging or clearing changes.
- Inspect the effective Views/Compose representation.
- Exercise TalkBack or Switch Access, keyboard/D-pad traversal, and the maximum
  supported font/display scaling when each path is in scope.
- Across recreation, process-death restoration, and navigation return, verify a
  valid focus fallback and suppress stale or duplicate announcements.
- Combine automated checks with manual service evidence.

## Required Record

Return service/input/scaling evidence, unavailable devices and OS versions,
proof limits, and residual risk.
