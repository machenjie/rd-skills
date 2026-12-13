<!-- Layer: foundation; source: src/foundation/capabilities/dart-professional-usage -->

# dart-professional-usage

## Decision Boundary

Protect Dart value validity, asynchronous ownership, stream contracts, and isolate communication.

## High-Value Rules

- Validate dynamic values, null assertions, and late initialization at their actual runtime boundaries.
- Define the operation that owns Future completion and error observation.
- Distinguish single-subscription and broadcast streams before changing listeners or delivery expectations.
- Await cancellation cleanup when later resource use depends on subscription shutdown.
- Preserve error, done, cancellation, and backpressure behavior through stream transformations.
- Correlate isolate messages with operation identity and current state.
- Reject stale completion when a request, view, or worker generation has changed.

## Anti-Patterns

- Static null safety is treated as validating dynamic input or every forced assertion.
- A Future error is detached from the caller that reports success.
- A second listener is attached to a single-subscription stream.
- A resource is reused or removed before asynchronous cancellation finishes.

## Stop Conditions

- Resolve Future, subscription, and isolate ownership before accepting completion or cancellation behavior.

