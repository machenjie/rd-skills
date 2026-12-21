# Broker Delivery And Recovery Evidence

**Load when:** broker-specific acknowledgement, delivery, ordering, deduplication, retry, terminal failure, outbox, or replay behavior is material.

**Do not load when:** the task is synchronous retry without message/job delivery, or current broker configuration already proves the bounded behavior.

Use current broker/provider documentation and deployed configuration, actual processing time/failure classes, ordering and duplicate consequences, vendor quotas/limits, business recovery objective, and named recovery owner. From the first attempt, size any visibility timeout or lease and determine renewal needs from processing time and broker limits. Only when retry is selected, derive attempts, delay, backoff, jitter, and caps from current evidence. Example values are non-normative.

## Broker Decision Questions

1. What delivery guarantee applies to the configured path? Where do acknowledgement, offset, lease renewal, retention, and redelivery occur relative to durable side effects?
2. What partition, message-group, session, key, or queue topology defines ordering, and what happens to later messages when one item fails or is paused?
3. What is the real scope and lifetime of broker deduplication or transactional guarantees, and which downstream side effects still require application idempotency or reconciliation?
4. Which failures are transient, permanent, malformed, unauthorized, dependency-limited, or poison? Select retry or no-retry first. When retry is selected, attempts, delay, backoff, and jitter come from failure duration, limits, objective, ordering, and overload risk.
5. Once a broker path marks a failure terminal (immediately for non-retryable faults or after retry exhaustion), record an observable disposition and recovery owner. DLQ/dead-letter topic, quarantine/table, pause, reject/drop where policy permits, manual repair, compensating action, or controlled replay are candidates; DLQ is not universal.
6. When business state and publish intent must commit together, evaluate a supported coordination mechanism using relay-duplication, lag, schema-governance, and recovery proof rather than an assumed exactly-once effect.

## Replay And Failure Outcomes

- Projection/cache rebuild may use deterministic overwrite or upsert when source-of-truth and load protection are proven.
- Notification, webhook, entitlement, inventory, payment, or ledger effects require consequence-specific duplicate and reconciliation controls before replay.
- Manual commit/ack is selected only when automatic behavior can acknowledge work before the required durable outcome; verify the actual client/broker mode.
- When retry amplification can exhaust consumers or block an ordered partition, derive backpressure from observed overload and ordering risk. When the configured path reaches its selected terminal disposition, expose the outcome through an owned signal and operating procedure.

## Evidence Outcomes

- Inspect broker/topic/queue, producer acknowledgement, consumer group/subscription, ordering, retention, visibility/lock, delivery count, terminal routing, and replay configuration actually deployed.
- Select tests from paths triggered by the actual broker, topology, and effects. Triggered paths include duplicate/redelivery, crash before/after effect and acknowledgement, poison/malformed item, ordering blockage, lag/overload, broker outage, replay, and version skew.
- Where expiry permits redelivery, let the first attempt outlast its visibility timeout or lease with application retries disabled. Force overlap when handlers can run concurrently. Observe redelivery and check each durable effect against the consumer contract. For example, a billing contract may require one charge per operation key and a receipt for each delivery.
- State provider-limit, production-lag, regional-failover, large-replay, and operator-recovery proof limits of local tests with their owner.
