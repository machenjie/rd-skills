<!-- Layer: foundation; source: src/foundation/capabilities/dto-schema-design -->

# dto-schema-design

## Decision Boundary

Design versioned transfer contracts that decouple API, event, form, SDK, view, and integration shapes from domain and persistence models. Define null/default semantics, validation, serialization, mapping ownership, compatibility, and sensitive-field filtering.

## High-Value Rules

- **DTOs are contract boundaries, not internal models.** A database migration, ORM rename, or domain refactor must not automatically rename or expose DTO fields.
- Validate request DTOs with an allowlisted decoder or explicit mapper before domain logic can consume them. The mapper protects internal fields, and the protocol and compatibility policy govern unknown fields.
- **Null, absent, empty, and defaulted are different states.** For each nullable or optional field, specify whether `null`, missing, empty string/list/object, and default value mean clear, no-op, unknown, not-applicable, or zero-content.
- Require a field whenever the protocol mandates its presence, including audit or routing fields that the business logic could otherwise omit. Specify absence, default and compatibility behavior for optional fields.
- **Serialization format drives field conventions.** JSON and GraphQL normally use `camelCase`; Protobuf uses `snake_case`; XML/SOAP may use `PascalCase`. Mixed conventions in one DTO require a migration rationale.
- Choose each field's representation from its meaning and how consumers use it.
  | Field | Representation and validation |
  | --- | --- |
  | Money | Exact decimal or scaled integer with ISO currency, non-ISO currency, or other asset identity. Authoritative scale and validation rules for precision, rounding, and overflow |
  | Time | Instant, date only, or future local time with a specified time zone and daylight-saving policy |
  | Identifier | Stable, opaque value |
  | Enum | Explicit consumer behavior for unknown values |
- **Schema evolution is compatibility-first.** Add optional fields safely; treat removal, rename, type change, optional-to-required, validation tightening, and semantic change as breaking until proven otherwise.
- **Sensitive and permission-dependent fields are explicit.** Define allowed consumers, redaction or filtering, and denied-case validation for tenant, permission, PII, financial, health, token, and audit fields.

## Anti-Patterns

- Renaming a public DTO field solely because its storage or domain counterpart changed exposes clients to an unreviewed contract change.
- Treating a missing field as an explicit `null`, empty value, or default collapses distinct client operations.

## Stop Conditions

Escalate public or unknown consumers when missing evidence prevents an owned bounded compatibility judgment. Also escalate unresolved permission/tenant/sensitive/mutation-bearing fields, PATCH nullability changes, enum growth without unknown handling, new required fields, unversioned meaning changes, persistence leakage, stale generation, or unproved consumer absence.

