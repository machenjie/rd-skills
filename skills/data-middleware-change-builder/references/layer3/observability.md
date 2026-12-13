<!-- Layer: foundation; source: src/foundation/capabilities/observability -->

# observability

## Decision Boundary

Own privacy-safe decision-bearing signals and actions for the named risk.

## High-Value Rules

- Select signals from material impact.
- Bound sensitive fields, cardinality, and sampling.
- Propagate correlation only across evidence-bearing boundaries.
- Bind every alert to an owner and response.

## Anti-Patterns

- Local success substituted for end-to-end signal and action evidence.

## Stop Conditions

Stop when a critical path has no bounded signal or owned response.

