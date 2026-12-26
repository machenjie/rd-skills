---
name: android-platform-extension
description: Use when an installed-client change has a confirmed Android target and changes Android platform behavior.
---

# android-platform-extension

## Role

This focused Layer 3 Domain Skill supports `analysis-agent`, `task-agent`, and
`review-agent` for a confirmed Android target. The selected Professional remains
owner; this root never selects a new route or review owner.

## When To Use

- Confirmed Android lifecycle, component/permission/background, storage/key,
  Compose, accessibility, compatibility/package, or form-factor behavior changes,
  or explicit read-only assessment of existing Android mechanisms is requested.

## Do Not Use

- Web/PWA, backend, infrastructure, non-Android, or language/framework-only work
  without a confirmed Android target; release or rollout authorization.

## Required Inputs

- Target/form factor, API/SDK/variant, package and source owner, active decision
  family, accepted decision carrier, artifact/device evidence, and proof limits.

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

## Execution Checklist

1. Confirm the target and active families from repository facts.
2. Load only the role-valid decision or evidence Reference set.
3. Record current artifact/device validation, non-inferences, and proof limits.

## Stop / Escalation Conditions

- Stop on an unresolved target, owner, boundary, accepted decision, or carrier.
- Stop when required artifact or device evidence is unavailable.
- Return release authorization to its owner.

## Output Contract

- Android owner and scoped decision/evidence, normal and failure behavior,
  artifact/device validation, source freshness, proof limits, and residual risk.

## Targeted References

| Path | Type | Load when | Do not load when | Required by | Required output |
|---|---|---|---|---|---|
| [lifecycle task and state contracts](references/lifecycle-task-and-state-contracts.md) | targeted | Activity process task back-stack configuration-change or saved-state behavior affects the decision | no Android lifecycle task navigation restoration or state ownership changes or is under explicit read-only assessment | analysis-agent | decision-record |
| [lifecycle task and state contracts implementation and review evidence](references/lifecycle-task-and-state-contracts-implementation-and-review-evidence.md) | evidence-pattern | triggered with a current verifiable prior Android lifecycle task and state decision from Brief, requirement, contract, or settled code and tests outside the reviewed change needs implementation or review proof | no lifecycle task or state implementation or review claim is being closed | task-agent, review-agent | evidence-record, proof-limit, validation-plan |
| [components permissions and background contracts](references/components-permissions-and-background-contracts.md) | targeted | Intent deep-link exported-component permission foreground-service persistent-work or notification behavior affects the decision | no Android entry authority permission background execution or notification behavior changes or is under explicit read-only assessment | analysis-agent | boundary-decision |
| [storage and keystore contracts](references/storage-and-keystore-contracts.md) | targeted | local storage backup account scope encryption or Android Keystore behavior affects the decision | no Android-local data key backup migration logout or recovery behavior changes or is under explicit read-only assessment | analysis-agent | decision-record |
| [storage and keystore contracts implementation and review evidence](references/storage-and-keystore-contracts-implementation-and-review-evidence.md) | evidence-pattern | triggered with a current verifiable prior Android storage and key decision from Brief, requirement, contract, or settled code and tests outside the reviewed change needs implementation or review proof | no storage or key implementation or review claim is being closed | task-agent, review-agent | evidence-record, proof-limit, validation-plan |
| [compatibility packaging and performance contracts](references/compatibility-packaging-and-performance-contracts.md) | targeted | API compatibility APK AAB signing Play packaging ANR startup or device-matrix proof affects the decision | no Android version artifact package signing performance or supported-device evidence changes or is under explicit read-only assessment | analysis-agent | decision-record |
| [compatibility packaging and performance contracts implementation and review evidence](references/compatibility-packaging-and-performance-contracts-implementation-and-review-evidence.md) | evidence-pattern | triggered with a current verifiable prior Android compatibility artifact and performance decision from Brief, requirement, contract, or settled code and tests outside the reviewed change needs implementation or review proof | no compatibility packaging or performance implementation or review claim is being closed | task-agent, review-agent | evidence-record, proof-limit, validation-plan |
| [jetpack compose contracts](references/jetpack-compose-contracts.md) | targeted | Jetpack Compose state navigation lifecycle side-effect or rendering behavior affects the Android decision | the UI uses Views only or Kotlin syntax changes without Android Compose behavior | analysis-agent | selected-approach |
| [jetpack compose contracts implementation and review evidence](references/jetpack-compose-contracts-implementation-and-review-evidence.md) | evidence-pattern | triggered with a current verifiable prior Jetpack Compose approach from Brief, requirement, contract, or settled code and tests outside the reviewed change needs implementation or review proof | no Compose implementation or review claim is being closed | task-agent, review-agent | evidence-record, proof-limit, validation-plan |
| [accessibility representation input and scaling](references/accessibility-representation-input-and-scaling.md) | targeted | Android Views or Compose semantics TalkBack Switch Access Voice Access keyboard D-pad accessibility focus alternatives font or display scaling or Android accessibility evidence affects the decision | only Android accessibility API names are mentioned or no Android accessibility behavior changes or is under explicit read-only assessment | analysis-agent | decision-record |
| [accessibility representation input and scaling implementation and review evidence](references/accessibility-representation-input-and-scaling-implementation-and-review-evidence.md) | evidence-pattern | triggered with a current verifiable prior Android accessibility decision from Brief, requirement, contract, or settled code and tests outside the reviewed change needs implementation or review proof | no Android accessibility implementation or review claim is being closed | task-agent, review-agent | evidence-record, proof-limit, validation-plan |
| [special form factor boundaries](references/special-form-factor-boundaries.md) | targeted | Android TV Wear OS or Android Automotive is an explicit supported target or requested coverage claim | the confirmed target is handheld or tablet Android with no special-form-factor claim | analysis-agent | boundary-decision |
| [special form factor boundaries implementation and review evidence](references/special-form-factor-boundaries-implementation-and-review-evidence.md) | evidence-pattern | triggered with a current verifiable prior Android special form-factor boundary from Brief, requirement, contract, or settled code and tests outside the reviewed change needs implementation or review proof | no special form-factor implementation or review claim is being closed | task-agent, review-agent | evidence-record, proof-limit, validation-plan |
| [components permissions and background contracts implementation and review evidence](references/components-permissions-and-background-contracts-implementation-and-review-evidence.md) | evidence-pattern | triggered with a current verifiable prior Android component permission and background boundary from Brief, requirement, contract, or settled code and tests outside the reviewed change needs implementation or review proof | no component permission or background implementation or review claim is being closed | task-agent, review-agent | evidence-record, proof-limit, validation-plan |
