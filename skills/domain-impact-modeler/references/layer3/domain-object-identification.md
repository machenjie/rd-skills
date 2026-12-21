<!-- Layer: foundation; source: src/foundation/capabilities/domain-object-identification -->

# domain-object-identification

## Decision Boundary

Establish where identity, lifecycle, invariants, ownership, permissions, persistence, events, and tests belong. Separate domain concepts from tables, API resources, DTOs, UI labels, generated schemas, and read models.

## High-Value Rules

- Reject naming and proximity observations as domain-authority evidence.
- Select the category or checklist Reference for disputed classification and multi-part closure.
- Load the evidence Reference for current writer, schema, and consumer proof.

## Anti-Patterns

- Local success substituted for evidence of the domain object identification contract.

## Stop Conditions

- Route language reference, value, equality, hash, and aliasing semantics to the language Skill.
- Route object-versus-function/module and accepted-owner method placement to `implementation-structure-design`.
- Route unclear invariants/lifecycle, actor rights, persistence, transfer/event contracts, and concurrent cross-aggregate ownership to their named business-rule, state, permission, data, schema/event, or consistency owners.

Escalate when object boundaries affect consistency, tenant ownership, money movement, regulated records, audit history, migration design, external API resources, or event semantics.

Escalate when term renaming or reuse can change permissions, data ownership, API/event meaning, metrics, audit interpretation, or cross-service writer authority.

Escalate when differing lifecycle, identity, or owner semantics for the same term leave its authority or translation unresolved. Accepted bounded-context meanings retain their explicit mapping.

