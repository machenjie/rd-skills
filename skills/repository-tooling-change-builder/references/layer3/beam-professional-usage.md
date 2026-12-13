<!-- Layer: foundation; source: src/foundation/capabilities/beam-professional-usage -->

# beam-professional-usage

## Decision Boundary

Protect process identity, message correlation, supervision semantics, and distributed result uncertainty.

## High-Value Rules

- Give process state and external effects separate recovery contracts.
- Classify linked exit propagation separately from monitor notifications.
- Map replies to operation references and current process generations.
- Bound mailbox growth and inspect selective receives that leave unrelated messages behind.
- Choose supervision strategy and restart limits from actual child dependencies.
- Treat timeout and node disconnection as possible unknown outcomes.
- Verify cancellation, retry, and deduplication at the external effect owner.
- Validate OTP behavior and version assumptions against the deployed runtime.

## Anti-Patterns

- Supervisor restart is treated as undoing a payment, write, or other external effect.
- A cached PID remains authoritative after a child restarts.
- Repeated unmatched messages grow a mailbox while expected replies still arrive.
- Node disconnection is interpreted as proof that a command never executed.

## Stop Conditions

- Resolve process authority, delivery outcome, and supervision policy before retrying effects or accepting recovery.

