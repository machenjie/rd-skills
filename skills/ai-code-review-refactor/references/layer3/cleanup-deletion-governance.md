<!-- Layer: foundation; source: src/foundation/capabilities/cleanup-deletion-governance -->

# cleanup-deletion-governance

## Decision Boundary

Define deletion reachability, compatibility and state exit conditions, generated and operational residue, cleanup sequencing, rollback limits, and proof of absence. Exclude broad refactoring and contract migration.

## High-Value Rules

- **Name the deletion unit and exit condition.** Distinguish code, contract, feature path, flag, fallback, data, config, metric, job, credential, or generated artifact alongside its removal proof.
- **Scan producers and consumers across mechanisms.** Inspect static references, dynamic loading, reflection, config, templates, generated code, scripts, plugins, persisted IDs, queues, dashboards, alerts, and external consumers.
- **Separate unreachable from unused.** Combine repository evidence with runtime, compatibility, ownership, or policy evidence for hidden or long-lived consumers; state where absence cannot be proved.
- **Respect state and mixed-version lifecycles.** Account for old records, queued work, caches, rollback versions, staged rollouts, dormant tenants, and replay before deleting readers, writers, or bridges.
- **Order cleanup around ownership transfer.** Remove code, tests, telemetry, config, docs, generated files, and operational remnants without leaving unowned state.
- **Preserve a bounded recovery path.** Name reversible steps, retained migration evidence, forward repair, and the point after which deleted state cannot be restored.
- **Verify absence after mutation.** Re-run targeted scans, builds, contract checks, behavior tests, generated-output checks, and telemetry queries with explicit freshness and limits.

## Anti-Patterns

- Delete from local text search while dynamic, generated, configured, persisted, or external consumption remains possible.
- Remove a flag or fallback while old state, rollback code, queued work, or dormant consumers still depend on it.
- Leave dead config, metrics, alerts, credentials, generated files, docs, or operator paths after deletion.

## Stop Conditions

Escalate unbounded consumption, unauthorized exit conditions, unreadable old or rollback state, irreversible deletion, governed data, or loss of the sole observation or recovery path.

