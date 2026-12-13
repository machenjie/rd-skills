<!-- Layer: foundation; source: src/foundation/capabilities/data-migration-design -->

# data-migration-design

## Decision Boundary

Own data-state transitions and cutover safety; exclude business rules and production operation.

## High-Value Rules

- Bind source and target authority plus mixed-version readers and writers to one cutover state.
- Coordinate live writes and backfill through owned ordering, resumability, semantic validation, and recovery.
- Block destructive cleanup until readers retire and reconciliation, recovery, and ownership are proven.

## Anti-Patterns

- Do not treat moved rows or local success as semantic correctness, or race live writers with an unowned backfill.

## Stop Conditions

- Stop on unknown authority or writers, unsafe mixed versions or ordering, non-resumable execution, unproved validation or recovery, or unowned sensitive data.

