<!-- Layer: foundation; source: src/foundation/capabilities/distributed-workflow-consistency -->

# distributed-workflow-consistency

## Decision Boundary

Define cross-service recovery contracts without replacing participant or transport owners.

## High-Value Rules

- Persist workflow, step, command, effect, attempt, tenant, version, and authoritative state before dispatch.
- Preserve command and effect correlation plus unknown outcomes until participant facts or reconciliation resolve them.
- Define idempotent forward, compensation, reconciliation, repair, stuck handling, audit, versioning, replay, and terminal evidence.

## Anti-Patterns

- Local success substituted for evidence of the distributed workflow consistency contract.

## Stop Conditions

- Stop on ambiguous identity, missing durable state, unknown effect authority, unsafe compensation, or unowned stuck work.
- Stop repair without authorization, audit, convergence checks, and repeat safety.
- Route atomicity, retry, schema, provider guarantees, and engine implementation to their owners.

