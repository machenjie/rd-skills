# Relational Database Checklist

- Name the physical tables, keys, tenant scope, relationship cardinality, null/unknown meaning, deletion behavior, and authoritative writers changed.
- Map each engine-enforceable invariant to its constraint and each contextual invariant to its owning application/domain boundary.
- Define foreign-key update/delete actions, conflict translation, and the losing concurrent path for uniqueness, reference, check, or version failures.
- Confirm the actual engine/version, deployed DDL, ORM mapping, connection settings, isolation, and replica routing used by the changed path.
- Tie each proposed index to a named query, distribution and plan evidence, write cost, and an `indexing-query-optimization` handoff when depth is needed.
- Classify physical changes by lock, rewrite, validation, mixed-version, reader or writer, recovery, and rollback impact.
- Route sequencing to `data-migration-design`.
- Identify the separately authorized operator for production DDL or backfill.
- Prove relevant constraints and negative or concurrent outcomes with current schema and behavior evidence.
- Require production-plan evidence only for query or index claims that depend on it.
- State untested lock, contention, replica, and production behavior.
