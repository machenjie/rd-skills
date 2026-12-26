# Jetpack Compose Implementation and Review Evidence

Load this Reference only when triggered and a current verifiable prior Compose `selected-approach` must be
implemented or reviewed. Accept a current Brief decision, explicit requirement, accepted contract, or settled code and tests (never the change under review).

## Required Decision Input

Consume the current verifiable prior Android decision (accepted Brief, explicit requirement, accepted contract, or settled code and tests excluding the change under review). Pause dependent checks and escalate to the owning role if missing, stale, or conflicting; do not invent a Brief.

## Evidence

- Exercise recomposition, configuration recreation, process-death restoration,
  back navigation, deep-link entry, lifecycle stop/start, and repeated effects.
- Prove stale navigation arguments and account-scoped saved state are rejected.
- Measure recomposition or layout cost on affected hot UI paths.

## Required Record

Return performance and failure evidence, Compose/library version, proof limits,
and residual risk.
