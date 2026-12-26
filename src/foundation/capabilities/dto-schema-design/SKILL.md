---
name: dto-schema-design
description: "`analysis-agent`/`task-agent`: use when DTO fields, validation, nullability, defaults, serialization, or compatibility change; skip persistence/domain-only work without an external schema."
---

# dto-schema-design

## Registry Trigger

**Use when**

- design DTO schemas fields validation defaults nullability and serialization

**Do not use when**

- no task-local dto schema design decision is required

## Skill Role

Design versioned transfer contracts decoupling API, event, form, SDK, and integration shapes from internal models. Define null/default semantics, validation, serialization, mapping, compatibility, and sensitive-field filtering.

## High-Value Rules

- **DTOs are contract boundaries, not internal models.** Database migrations, ORM renames, or domain refactors cannot automatically rename or expose DTO fields.
- Validate request DTOs via an allowlisted decoder or explicit mapper before domain logic runs. Protocol and compatibility policy govern unknown fields.
- **Keep null, absent, empty, and defaulted distinct.** Specify for each optional or nullable field whether `null`, missing, empty, or default means clear, no-op, unknown, or zero-content.
- Mandate protocol-required fields (including audit or routing fields) even when business logic could omit them. Define absence, default, and compatibility behavior for optional fields.
- Follow the protocol and preserve published wire names, field identifiers and accepted input aliases. Apply local casing conventions to new names where the contract leaves a choice.
- Choose field representations by meaning and consumer use:
  | Field | Representation and validation |
  | --- | --- |
  | Money | Exact decimal or scaled integer with currency/asset ID and scale/rounding/overflow rules |
  | Time | Instant, date-only, or local time with zone and DST policy |
  | Identifier | Stable, opaque value |
  | Enum | Explicit consumer handling for unknown values |
- **Evolve schemas compatibility-first.** Treat removal, rename, type change, optional-to-required, validation tightening, and semantic change as breaking until proven otherwise.
- **Control sensitive and permission-dependent fields.** Define allowed consumers, filtering or redaction, and denied-case checks for tenant, permission, PII, financial, health, token, and audit fields.

## Anti-Patterns

- Rename a public DTO field because its storage or domain counterpart changed.
- Collapse missing fields with explicit `null`, empty values, or defaults.

## Stop Conditions

- Escalate public or unknown consumers when missing evidence blocks a bounded compatibility judgment, or when consumer absence is unproved.
- Escalate unresolved permission, tenant, sensitive, or mutation-bearing fields to `security-privacy-gate`.
- Escalate PATCH nullability shifts, enum growth without unknown handling, new required fields, unversioned meaning changes, persistence leakage, or stale code generation.

## Output Contract

- DTO schema contract with fields types defaults validation and examples

## Targeted References

| Path | Type | Load when | Do not load when | Required by | Required output |
|---|---|---|---|---|---|
| [benchmarks and patterns](references/benchmarks-and-patterns.md) | benchmark-pattern | Field semantics, mapping, trust strictness, or compatibility needs selection | No DTO boundary or exposed field behavior changes | task-agent, analysis-agent | option-comparison, selected-approach |
| [checklist](references/checklist.md) | decision-checklist | DTO changes nullability, unknown fields, sensitivity, or generated consumers | Only internal model names change behind stable mappings | task-agent, analysis-agent | checklist-result, residual-risk |
| [evidence patterns](references/evidence-patterns.md) | evidence-pattern | Contract claims require fresh schemas, mappers, clients, or tests | No DTO compatibility or privacy claim awaits proof | task-agent, analysis-agent | evidence-record, proof-limit, residual-risk |
