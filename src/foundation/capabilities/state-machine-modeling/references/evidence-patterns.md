# State Machine Modeling Evidence Patterns

Use this reference when state-machine closure depends on lifecycle graph freshness, transition-to-validation mapping, migration or rollback proof, side-effect commit evidence, stale prior evidence, or proof limits. Keep it as an evidence map, not another transition-design guide.

## Lifecycle Surface-To-Validation Map

| Lifecycle claim | Minimum evidence | What it proves | What it does not prove |
| --- | --- | --- | --- |
| State set is authoritative | Domain object path, persisted representation, state owner, terminal/failure states, and writer scan | Inspected lifecycle has one declared source of truth | Future writers or uninspected support tools cannot bypass it |
| Transition legality is enforced | Transition table, enforcement method, illegal-transition fixtures, and denied reason behavior | Named valid and invalid transitions are covered in inspected paths | All concurrent or migrated records are safe |
| Guard rules are current | Guard owner, source facts, actor authority, positive and negative tests or review artifact | Inspected guards match current source and rule owner | Full business-rule extraction or policy approval is complete |
| Side effects follow the accepted transition protocol | Selected commit/effect order, transaction/outbox/event boundary, effect identity, duplicate handling, and failure-window tests or review of the applicable rollback, replay, cancellation, or reconciliation path | Inspected ordering and recovery match the accepted protocol, including a pre-commit effect only where its identity and recovery are proven | Downstream delivery, provider behavior, or all retries are proven |
| Migration/versioning is safe | Stored record counts or mapping, old/new state interpretation, selected recovery behavior, validation query | Changed state values have a declared compatibility path | Production distribution, every report, or all consumers are covered |
| Prior lifecycle evidence is fresh | Current paths, accepted/rejected prior task evidence and repository inspection delta, validator/report, and final-edit freshness | Reused transition model still matches inspected source | Later state, actor, event, or data edits remain covered |

## Evidence Quality Labels

- **Strong evidence**: current domain/writer/event/migration/test paths inspected, command or review artifact named, exit code or status recorded, final-edit freshness stated, and proof limits named.
- **Weak evidence**: diagram only, enum diff only, prior task evidence, happy-path transition test, or local search without writer/consumer coverage.
- **Missing evidence**: no transition table, no illegal-transition proof, no timeout/recovery proof, no side-effect commit boundary, no migration mapping, or no owner for unverified writers.
- **Invalid evidence** includes a pre-commit effect whose identity, ordering or applicable recovery contract is unproved. Check the accepted rollback, replay, cancellation or reconciliation path for that effect.
- Reject a model that permits ordinary writes to a terminal state, or treats a stale recollection of lifecycle rules as current fact.
- For a renamed stored state, reject a mapping that omits how a supported reader or the selected recovery path interprets it.

## Tool Permission Boundary

- Production repair transitions, data patches, replays, requeues, provider calls, and migrations require an authorized state scope and terminal stop condition. They also require available dry-run or staging proof, plus accepted recovery or explicitly non-reversible transition limits.
- When an authorized repair mutates lifecycle state, preserve its source and target state and actor or policy authority. Its applicable replay or idempotency stance and transitions the inspected repair path cannot reverse also stay preserved.

## Handoff Evidence Shape

```yaml
state_machine_evidence_closure:
  inspected_paths:
    - path: ""
      finding: ""
  accepted_prior_claims:
    - claim: ""
      current_evidence: ""
  rejected_or_stale_claims:
    - claim: ""
      reason: ""
  lifecycle_surface_to_validation_map:
    - surface: ""
      risk: states | transition | guard | side_effect | migration | freshness
      validator_or_artifact: ""
      exit_code_or_status: ""
      proves: ""
      does_not_prove: ""
      owner: ""
  tool_permission_boundary:
    action_class: ""
    state_mutation: ""
    redaction: ""
  residual_risk:
    - risk: ""
      owner: ""
      next_gate: ""
```
