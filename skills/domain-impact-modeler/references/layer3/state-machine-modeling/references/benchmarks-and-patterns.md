# State Machine Modeling Benchmarks And Patterns

Load this reference when lifecycle legality, concurrent transitions, timeouts, recovery, or persisted state evolution changes. Do not load it for a stateless rule or a UI-only flag with no meaningful transition contract.

## Transition Record

| Field | Required decision |
| --- | --- |
| Object and authority | Name lifecycle owner, persisted/source state, initial state, and terminal states. |
| Transition | Record origin, target, authoritative trigger, actor, guard/rule owner, and denial reason. |
| Effects | Separate state mutation, durable event/audit, and external effect; name commit order and idempotency key. |
| Concurrency | Define stale-version, competing-actor, duplicate-trigger, and retry behavior. |
| Liveness | Every in-progress state needs an exit, timeout/deadline, recovery or compensation, and operator owner when applicable. |
| Evolution | Name old/new stored values, unknown-state behavior, mixed-version readers/writers, backfill, and rollback. |

Use a simple transition table and one enforcing authority by default.

- Consider hierarchical or parallel statecharts when lifecycles nest or run concurrently. A history state can resume a previous substate on re-entry.
- Consider BPMN or a workflow engine when long waits, timers, compensation, or human work justify the operating cost.

Event sourcing is appropriate only when durable fact history is the chosen source of truth, not merely for audit convenience.

## Failure And Proof

- For each modeled object and current-scope transition path, route state changes through the authoritative domain or policy transition contract. Deny origins or targets absent from that contract. Record unsearched producers and migration scripts as proof limits.
- Persist the transition and outbox or audit fact atomically when both must agree.
- Run irreversible external effects after commit through an idempotent boundary or a documented proven alternative. For an accepted remote-success-before-commit sequence, prove effect identity and the applicable rollback, replay, cancellation, or reconciliation path across the failure window.
- When an in-progress state can fail or stall, distinguish each applicable failure and recovery outcome.
- Give recovery an authorized transition, repair command, compensation, or owned runbook instead of relying only on direct database editing.
- Test the changed valid transitions and the applicable initial and terminal states.
- Use the affected lifecycle risk to select invalid origins, actors or guards and stale-version or duplicate-trigger cases.
- Include timeout, recovery, side-effect ordering and stored-state compatibility wherever that risk applies.
- Source inspection proves only the entry points searched; local tests do not prove every producer, real scheduler/broker timing, production interleaving, or mixed-version rollout. Name those limits and owners.

| Boundary | Reject the model when |
| --- | --- |
| State graph | The graph was copied from a similar object without evidence for this object's transitions. |
| State writes | Separate status assignments bypass the transition authority. |
| Commit timing | A pre-commit effect lacks an accepted identity or recovery contract. |
| Persisted values | A new state leaves supported readers or rollback versions unable to interpret it. |
| Privileged recovery | The recovery path lacks authorization or an audit trail. |

Route business rules to `business-rule-extraction` and permission guards to `permission-boundary-modeling`. Route commit/effect ordering to `transaction-consistency` or `data-side-effect-flow-tracing`, durable events to `domain-event-modeling`, and async recovery to `async-job-design`. Route migration to `data-migration-design` and executable coverage to `test-strategy` or `quality-test-gate`.
