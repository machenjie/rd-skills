# Release Evidence Patterns

Use this reference when a release plan needs concrete proof for approval, rollback, audit retention, incident hotfix, or repeated failed-attempt closure. Keep evidence bounded to the release obligation and avoid copying full command output into the handoff.

## Evidence Map
- **Pipeline or artifact:** record pipeline run, immutable artifact tag or digest, build provenance, test gate, exit code, and artifact location. The record also states what the run does not prove about production config.
- **Config or secret:** record typed config validation, target environment diff, secret reference source, rotation compatibility, redacted output rule, and rollback or disable path.
- **Migration or backfill:** record forward command, rollback command or forward-fix decision, old/new version compatibility, lock/runtime impact, reconciliation signal, and owner.
- **Helm, Kubernetes, or IaC:** record rendered diff or plan, policy/security review boundary, state lock or GitOps sync status, apply command, rollback scope, drift check, and unowned external state.
- **Canary or post-release watch:** record promotion and abort thresholds, request volume, SLO/error/latency signal, watch owner, duration, dashboard/report artifact, and rollback trigger.
- **Incident release.** Record who owns each incident role and who communicates with customers. Distinguish mitigation from resolution.
- **Incident or regulated release.** Record approval and the deployment audit event. Add SBOM or scan evidence where policy requires it. Name the retention owner and date the release evidence.

## Closure Rules
- Every accepted release proof names command or pipeline, validator when available, output/report artifact, exit code or status, evidence freshness, and evidence limit.
- For a material failed deploy, migration, canary, or rollback attempt, record failure signature, observed status, and containment. When another retry is proposed, add hypothesis, changed route, and why the retry is safe; add the next owner when recovery work crosses ownership.
- A release can proceed only when unresolved evidence gaps are explicitly approved, owned, and tied to a rollback or stop condition.
