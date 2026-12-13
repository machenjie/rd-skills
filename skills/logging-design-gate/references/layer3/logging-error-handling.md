<!-- Layer: foundation; source: src/foundation/capabilities/logging-error-handling -->

# logging-error-handling

## Decision Boundary

Define owned error translation/outcome and diagnostic event/correlation/redaction/volume/reconstruction; consume but do not own protected audit contracts.

## High-Value Rules

- Translate once at the owned boundary while preserving cause, caller action, outcome, and reconstruction correlation.
- Choose no new log until its audience, decision, owner, and outcome are named.
- Load only the Reference selected by the Targeted References table for the current decision or proof gap.

## Anti-Patterns

- Local success substituted for evidence of the logging error handling contract.

## Stop Conditions

- Escalate ambiguous ownership, broken correlation, unclear sensitive-data policy, possible secret/tenant leak, unbounded volume, or unreconstructable outcome.

