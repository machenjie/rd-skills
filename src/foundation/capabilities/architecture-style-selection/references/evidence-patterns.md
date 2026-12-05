# Architecture Style Evidence Patterns

Use this reference when architecture-style closure depends on current topology proof, force-to-evidence mapping, migration evidence, or operational readiness.

## Evidence Map
- **Baseline style decision:** name the current architecture, ownership, deployment topology, forces and rejected simpler option. Link the governance-accepted decision record and its review owner. Use an ADR where the project requires one.
- **Distributed complexity escalation:** prove deploy/scale/fault/compliance/team force, operational readiness gaps, cost/reliability impact, and why modular monolith is insufficient.
- **Style migration:** prove migration pattern, phases, freeze point, dual-run owner, rollback or containment, retirement trigger, and validation artifact.
- **Org/compliance boundary:** prove team map, data classification, compliance perimeter, trust boundary, approval owner, and skipped specialist gates.
- **Drift reassessment:** prove current source, ADR/prior-task evidence freshness, DORA/SLO/cost/incident signal, keep/change decision, and next review trigger.

## Evidence Rules
- Every accepted style claim names current source or artifact, command/report when available, owner, freshness, what it proves, what it does not prove, and residual risk.
- Stale ADRs, repository inspection, prior task evidence, and architecture labels are selectors only until current source, deploy topology, ownership, or operational evidence confirms them.
