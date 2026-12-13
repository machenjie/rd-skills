<!-- Layer: foundation; source: src/foundation/capabilities/interaction-state-modeling -->

# interaction-state-modeling

## Decision Boundary

Own states, transitions, recovery, accessibility signals, and evidence; exclude backend lifecycle and authorization policy.

## High-Value Rules

- Derive task-relevant observable states from current product and operation semantics.
- Keep unknown, partial, optimistic, and durable outcomes distinct until authority and reconciliation evidence close them.
- Load only the named state family whose decision problem is active.

## Anti-Patterns

- Do not substitute local success or a transport result for authoritative interaction-state evidence.

## Stop Conditions

Stop on unknown outcome or authority, unsafe repeat, data-losing recovery, unowned completion, unordered response, or unverified accessible recovery.

