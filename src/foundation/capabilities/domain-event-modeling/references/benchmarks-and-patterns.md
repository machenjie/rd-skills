# Domain Event Modeling Benchmarks And Patterns

Load this reference when a durable fact, producer commit boundary, event schema, consumer/replay behavior, or payload policy changes. Do not load it for commands, transient internal notifications, or broker topology with no domain fact decision.

## Event Classification

| Class | Use when | Required owner/proof |
| --- | --- | --- |
| Domain event | A meaningful fact inside one bounded context becomes true. | Aggregate/context owner, fact boundary, durable history need, and internal consumers. |
| Integration event | A stable fact crosses a bounded-context or external contract. | Public schema/version owner, consumer inventory, compatibility and retirement. |
| Notification event | A fact triggers user/operator communication. | Source fact, minimized payload, delivery/retry owner, and privacy rules. |
| Audit record | Actor/action/subject evidence has append-only retention/access obligations. | Audit authority, immutability, access, retention, and correction semantics. |
| Analytics event | Measurement is not domain state authority. | Metric/grain owner, consent/minimization, dedupe, and deletion behavior. |
| CDC record | Committed storage change is the intended integration input. | Connector/offset/schema/tombstone owner and mapping from row change to meaning. |
| Workflow/Saga event | A durable step or compensation fact coordinates long work. | Correlation, timeout, compensation, stuck detection, and version owner. |

Name facts after what became true and state exactly when truth begins. Command-like names express intent, not an event. A derived fact names its source fact and transformation owner.

## Commit, Delivery, And Consumer Contract

- When state and publication must agree, persist an outbox or equivalent durable handoff in the state transaction.
- Consider CDC only when its offset, mapping, tombstone, and replay ownership fit.
- Require equally strong failure and recovery evidence for direct publish.
- The envelope carries stable event identity, source/type/schema reference, occurred time, subject/aggregate identity, tenant/routing scope when required, and correlation/causation context. Include only facts consumers need; exclude credentials, unnecessary PII, unbounded arrays, and mutable snapshots used as a substitute for a fact.
- Dedupe consumers at the durable side-effect boundary.
- Choose event identity, aggregate sequence, workflow step, or a natural unique business key from the current invariant.
- Do not treat broker “exactly once” as exactly-once payment, email, webhook, file, or ledger effects.
- Define the ordering boundary—aggregate, tenant, workflow, or none—and connect it to partition or message-group key and consumer concurrency. Global ordering remains a costly candidate rather than a default.
- Classify transient, rate/quota, poison-schema, duplicate, delayed/out-of-order, and unknown-outcome failures.
- For each applicable class, allow bounded retry only with evidence that repeating the work is safe. Otherwise choose no retry.
- Reconcile unknown outcomes by effect identity before repeating an effect.
- Pause dependent work when a required predecessor is missing and define how to resume safely.
- Specify an owned terminal disposition and safe diagnostics for each applicable class. Recorded duplicate suppression can be terminal when the durable effect is confirmed.
- If repair is needed, select a safe recovery path such as controlled replay or manual repair.

## Evolution, Replay, And Proof

When adding fields, verify that old consumers tolerate unknown fields in new events or receive a compatible projection. Define and test how new consumers safely handle missing fields in older or replayed events, including any defaults. Required/removed/renamed/type/semantic changes need a current compatibility strategy such as dual read/write, a new event type/version, consumer migration, or an explicitly accepted break. Verify mixed producer/consumer versions, generated artifacts, replay/backfill, and rollback.

Replay-safe projections may rebuild from durable history; irreversible consumers require a replay gate, dedupe, or a different repair path. Saga compensation is ordered, idempotent, reconcilable, and owned. Deletion, visibility, tenant, and privacy changes propagate within their current policy window.

Source and contract inspection do not prove broker acknowledgement, live ordering, production lag, consumer completeness, provider side effects, or replay at scale. State which producer/schema/consumer paths and runtime behaviors remain unverified.

Reject event-before-commit, command-shaped events, and unowned outbox or DLQ paths.
Reject callback-dependent mutable payloads and schema edits without consumer evidence.
Reject irreversible-effect replay without a gate and sensitive data copied “for convenience.”

Route lifecycle legality to `state-machine-modeling`.
Route topology and backpressure to `event-driven-architecture` or `message-queue-design`.
Route commit and compensation to `transaction-consistency` and schema rollout to `version-compatibility`.
Route privacy to `security-privacy-gate`.
Route operational lag and replay proof to `reliability-observability-gate`.
