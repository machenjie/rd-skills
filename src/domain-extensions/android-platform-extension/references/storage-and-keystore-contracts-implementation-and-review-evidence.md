# Storage and Keystore Implementation and Review Evidence

Load this Reference only when triggered and a current verifiable prior data/key `decision-record` must be
implemented or reviewed. Accept a current Brief decision, explicit requirement, accepted contract, or settled code and tests (never the change under review).

## Required Decision Input

Consume the current verifiable prior Android decision (accepted Brief, explicit requirement, accepted contract, or settled code and tests excluding the change under review). Pause dependent checks and escalate to the owning role if missing, stale, or conflicting; do not invent a Brief.

## Evidence

- Exercise missing, invalidated, rotated, and authentication-gated keys.
- Exercise restore on another device, upgrade/downgrade, account switch,
  partial migration, low storage, and corrupt records.
- Prove deletion removes all owned copies without deleting another account's
  data.

## Required Record

Return migration/recovery evidence, tested API/device scope, proof limits, and
residual risk.
