<!-- Layer: foundation; source: src/foundation/capabilities/tenant-isolation -->

# tenant-isolation

## Decision Boundary

Select cross-layer tenant isolation from trusted context; permission policy remains with its owner.

## High-Value Rules

- Map active tenant surfaces to trusted context, isolation mechanisms, and pre-effect enforcement.
- Preserve tenant provenance across asynchronous work and keep reused execution tenant-clean.
- Preserve per-tenant attribution for privileged operations and lifecycle effects.
- Prove same-tenant success and wrong-tenant, forged, mixed-batch, privileged, deletion, and recovery failures.

## Anti-Patterns

- Local success substituted for evidence of the tenant isolation contract.

## Stop Conditions

- Stop on unknown tenant authority, scope, provenance, privileged bypass, or deletion/restore owner.
- Keep authorization policy with its owner. Escalate unresolved product or control-plane ownership to `engineering-change-analysis` when the SaaS modifier and established product authority leave it open.

