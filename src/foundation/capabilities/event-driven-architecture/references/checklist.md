# Event-Driven Architecture Checklist

- Define producer, consumer, event schema, and delivery path.
- Define durable publish behavior and commit point.
- Specify the permitted outcome on redelivery, including key scope and retention when duplicate suppression requires a key.
- Define ordering guarantee, partition key, and out-of-order behavior.
- Define applicable retry/backoff and owned poison-message or terminal handling; specify dead-letter behavior when selected.
- Define replay procedure and side-effect safety.
- Define backpressure behavior and consumer lag thresholds.
- Define eventual consistency expectations visible to product behavior.
- Choose metrics, logs, traces or alerts that reveal the relevant failure or lag and identify who responds.
- Exercise recovery against the observable consumer outcome.
