# Async Job Evidence Patterns

Use this reference when async job closure depends on repository inspection, prior task evidence, observable action sequence, validation freshness, tool permission boundaries, or production-scale evidence limits. Keep it focused on evidence and handoff shape, not as a second async job tutorial.

## Evidence Freshness Rules

- Treat repository inspection, prior task evidence, runbooks, dashboards, old incidents, generated reports, and prior validation as selectors until current source confirms the job topology.
- Mark evidence stale after edits to enqueue sites, schemas, idempotency stores, workers, or broker config. Status, retry, DLQ, runbook, dashboard, fixture, report, or validator changes also stale it.
- Accept a prior "job is safe" claim only when current implementation and verification still match. That covers the enqueue path, worker handler, status store, idempotency key, observability signal, and validation command.
- Re-run affected checks after final material edits or state the not-run limit, owner, and residual risk.

## Async Claim-To-Evidence Map

| Claim | Minimum evidence | What it proves | What it does not prove |
| --- | --- | --- | --- |
| Durable enqueue is atomic | Source state path, enqueue/outbox/CDC/recovery owner, rollback case, command, exit code, artifact/report path | The inspected path avoids committed state with missing work under the tested case | Every broker outage, crash timing, or production transaction anomaly is covered |
| Duplicate delivery is safe | Idempotency key, payload hash/conflict rule, duplicate fixture, command, exit code | The inspected logical job produces one durable effect for duplicate delivery | All downstream providers or manual replay paths are idempotent |
| Retry policy is bounded | Failure classes, backoff/jitter, max attempts, max wall-clock, terminal state, test/report | Retry exhaustion reaches an owned state for named failures | Production retry storm, quota exhaustion, or dependency-specific behavior is fully modeled |
| DLQ and replay are recoverable | DLQ fields, alert owner, retention, runbook, replay throttle, replay validation | Operators can triage and replay the inspected failure class safely | Full production backlog drain or every tenant/resource skew case is safe |
| Cancellation and compensation are safe | Safe points, committed side effects, compensator order, cancellation fixture, report path | The inspected cancellation path avoids new side effects or compensates committed ones | Arbitrary external side-effect timing or human interruption is covered |
| Deploy skew is compatible | Payload version, worker compatibility, workflow version/drain plan, replay test or not-run disclosure | In-flight work survives the inspected deploy/version path | All old payloads, long-running workflows, or rollback windows are proven |
| Queue saturation is bounded | Fill the queue, observe admission or rejection, then restore capacity and track accepted jobs through recovery | The tested policy accounts for accepted work and exposes overload to callers | Sustained production throughput or all tenant distributions |
| Observability is actionable | Selected progress/failure signals, bounded labels, and an artifact showing the named operating gap is closed; alert threshold and dashboard/runbook owner when an actual response duty requires them | The inspected job exposes the named diagnostic signal | The live alert will page correctly under every production incident |

- If queue/broker/database integration tests, record dataset, local or sandbox environment, cleanup, credential boundary, timeout, and redaction rule.
- For production telemetry, broker dashboards, DLQ replay, or controlled production-scale benchmarks, record owner, bounded scope, timestamp, and applicable redaction and retention limits.
- Require recovery or containment evidence for actual effects of replay, benchmarks, or other mutating proof collection; read-only inspection does not create a rollback operation.
