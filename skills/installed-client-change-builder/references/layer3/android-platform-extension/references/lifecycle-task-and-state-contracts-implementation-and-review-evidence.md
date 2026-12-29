# Lifecycle, Task, and State Implementation and Review Evidence

Load this Reference only when triggered and a current verifiable prior lifecycle/task `decision-record`
must be implemented or reviewed. Accept a current Brief decision, explicit requirement, accepted contract, or settled code and tests (never the change under review).

## Required Decision Input

Consume the current verifiable prior Android decision (accepted Brief, explicit requirement, accepted contract, or settled code and tests excluding the change under review). Pause dependent checks and escalate to the owning role if missing, stale, or conflicting; do not invent a Brief.

## Evidence

- Recreate the Activity without killing the process, then restore after system
  process death with the prior task or entry Intent.
- Exercise back, task removal, and relaunch; reject stale account or obsolete
  navigation state without assuming identical callbacks.

## Required Record

Return recurrence proof, tested API/device scope, unavailable OEM paths, proof
limits, and residual risk.
