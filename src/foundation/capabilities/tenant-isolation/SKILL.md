---
name: tenant-isolation
description: "Use for cross-layer tenant isolation. Skip policy-only and SaaS-product lifecycle work."
---

# tenant-isolation

## Registry Trigger

**Use when**

- A tenant boundary crosses data, compute, async, derived, operational, or lifecycle surfaces, or cross-tenant negative evidence is missing on affected surfaces even when the boundary is unchanged.
- Shared resources need cross-layer proof.

**Do not use when**

- Route policy-only changes to `permission-boundary-modeling`.
- Skip when no tenant boundary changes and current cross-tenant negative evidence already covers affected surfaces.
- For a subscription, entitlement, usage, or seat decision, use the `saas-product-extension` modifier under the selected Professional. Keep the cross-tenant isolation decision here when both boundaries change.

## Skill Role

Select cross-layer tenant isolation from trusted context; permission policy remains with its owner.

## High-Value Rules

- Map active tenant surfaces to trusted context, isolation mechanisms, and pre-effect enforcement.
- Preserve tenant provenance across asynchronous work and keep reused execution tenant-clean.
- Preserve per-tenant attribution for privileged operations and lifecycle effects.
- Prove same-tenant success and wrong-tenant, forged, mixed-batch, privileged, deletion, and recovery failures.

## Anti-Patterns

- Local success substituted for evidence of the tenant isolation contract.

## Execution Checklist

- Map stores, caches, objects, indexes, queues, jobs, compute, telemetry, tools, exports, deletion, backups, and restores.
- Inspect queries, policies, keys, paths, envelopes, workers, dashboards, and privileged configurations.
- Exercise wrong-tenant, missing-context, forged-key, mixed-batch, replay, admin, delete, and restore cases at enforcement.

## Stop Conditions

- Stop on unknown tenant authority, scope, provenance, privileged bypass, or deletion/restore owner.
- Keep authorization policy with its owner. Escalate unresolved product or control-plane ownership to `engineering-change-analysis` when the SaaS modifier and established product authority leave it open.

## Output Contract

- tenant-isolation decision with context authority surfaces mechanisms privileged lifecycle negative proof limits and residual owners

## Targeted References

| Path | Type | Load when | Do not load when | Required by | Required output |
|---|---|---|---|---|---|
| [data storage cache and search isolation](references/data-storage-cache-and-search-isolation.md) | targeted | Database key query cache object or search-index isolation or cross-tenant negative evidence remains unresolved | No stored cached object or indexed tenant boundary changes and current negative evidence covers affected surfaces | analysis-agent, task-agent, review-agent | boundary-decision, validation-plan, residual-risk |
| [async queue and execution context isolation](references/async-queue-and-execution-context-isolation.md) | targeted | Tenant provenance crosses messages jobs callbacks workers retries replays or shared compute or cross-tenant negative evidence remains unresolved | No asynchronous or compute-context tenant boundary changes and current negative evidence covers affected surfaces | analysis-agent, task-agent, review-agent | boundary-decision, validation-plan, proof-limit |
| [operations telemetry and lifecycle isolation](references/operations-telemetry-and-lifecycle-isolation.md) | targeted | Admin support telemetry migration backfill export deletion restore or control-plane paths change or cross-tenant negative evidence remains unresolved | No privileged operational or tenant lifecycle data path changes and current negative evidence covers affected surfaces | analysis-agent, task-agent, review-agent | boundary-decision, validation-plan, residual-risk |
