# Components, Permissions, and Background Implementation and Review Evidence

Load this Reference only when triggered and a current verifiable prior component/authority
`boundary-decision` must be implemented or reviewed. Accept a current Brief decision, explicit requirement, accepted contract, or settled code and tests (never the change under review).

## Required Decision Input

Consume the current verifiable prior Android decision (accepted Brief, explicit requirement, accepted contract, or settled code and tests excluding the change under review). Pause dependent checks and escalate to the owning role if missing, stale, or conflicting; do not invent a Brief.

## Evidence

- Exercise untrusted external input, denied and later-revoked permission,
  disabled notifications, background start, duplicate delivery, reboot,
  app-stop, and process termination.
- Verify the selected execution mechanism's cancellation, retry, deduplication,
  timeout, permission, and notification behavior at the current API/SDK range.

## Required Record

Return negative-path evidence, untested platform paths, proof limits, and risk.
