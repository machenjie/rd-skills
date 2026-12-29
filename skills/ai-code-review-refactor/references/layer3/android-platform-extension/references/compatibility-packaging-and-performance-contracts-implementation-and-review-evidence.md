# Compatibility, Packaging, and Performance Implementation and Review Evidence

Load this Reference only when triggered and a current verifiable prior compatibility/artifact
`decision-record` must be implemented or reviewed. Accept a current Brief decision, explicit requirement, accepted contract, or settled code and tests (never the change under review).

## Required Decision Input

Consume the current verifiable prior Android decision (accepted Brief, explicit requirement, accepted contract, or settled code and tests excluding the change under review). Pause dependent checks and escalate to the owning role if missing, stale, or conflicting; do not invent a Brief.

## Evidence

- Inspect the final APK/AAB, manifest merge, split identities, and signing
  identity for the selected variant.
- Task removes affected blocking work from the main thread; Review verifies the resulting behavior and evidence without editing.
- Measure current ANR and startup acceptance on representative hardware, API
  levels, memory classes, and architectures.
- Keep emulator, local APK, release AAB, Play-generated artifact, and field
  vitals as separate proof classes.

## Required Record

Return artifact identity, measurements, device matrix, unavailable proof,
authorization owner, proof limits, and residual risk.
