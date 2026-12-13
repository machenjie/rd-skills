<!-- Layer: foundation; source: src/foundation/capabilities/api-contract-design -->

# api-contract-design

## Decision Boundary

Own resource semantics, trusted context, failures, replay, pagination, and compatibility.

## High-Value Rules

- Define operation, resource, consumer, trusted identity, and writable fields.
- Define request, response, error, repeat-delivery, pagination, and completion meaning.
- Select one named Reference for protocol choice, closure, or evidence.
- If the API decision remains active, load only its named Reference.

## Anti-Patterns

- Local success substituted for consumer-contract evidence.

## Stop Conditions

Stop on unknown ownership, identity, replay, pagination, completion, compatibility, or specialist authority.

