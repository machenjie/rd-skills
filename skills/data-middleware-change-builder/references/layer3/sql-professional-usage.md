<!-- Layer: foundation; source: src/foundation/capabilities/sql-professional-usage -->

# sql-professional-usage

## Decision Boundary

Protect SQL predicate and cardinality semantics, database invariants, parameter boundaries, numeric and temporal representation, dialect behavior, and SQL-visible compatibility.

## High-Value Rules

- Model predicates as `TRUE`, `FALSE`, or `UNKNOWN` across filters, joins, constraints, aggregates, and ordering.
- State row cardinality and multiplicity before joins, aggregation, windows, pagination, or upserts.
- Define deterministic tie-breakers for stable paging and first/last choices.
- Encode race-sensitive invariants in database constraints when the engine can own them.
- Declare transaction boundaries, isolation assumptions, lock order, retry class, read source, and visibility.
- Define units, precision, scale, rounding, instant/local meaning, timezone conversion, and driver representation.
- Parameter-bind external data values; map dynamic identifiers through a closed choice.
- Return a SQL semantic decision grounded in selected-engine/version verification, inspected evidence, and residual risk even when no Reference loads.

## Anti-Patterns

- A result from tiny development data is treated as proof of cardinality, plan stability, lock behavior, or production cost.
- `NOT IN`, an outer-join filter, an aggregate, or a uniqueness rule silently changes meaning when NULL or duplicate rows appear.
- `DISTINCT`, `COALESCE`, implicit casts, or floating-point storage hides an unresolved join, missing-value, type, precision, or consumer-contract defect.
- A fixed row threshold or engine-specific online-DDL recipe is applied without the current engine, version, data shape, lock behavior, and release path.

## Stop Conditions

- Route transactions, migrations, plans, indexes, and repositories to their specialist owners.
- Route public contracts, security, money, and timezone behavior to their specialist owners.

