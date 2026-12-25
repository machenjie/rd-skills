<!-- Layer: foundation; source: src/foundation/capabilities/i18n-timezone-money-safety -->

# i18n-timezone-money-safety

## Decision Boundary

Define locale authority, translation fallback, temporal semantics, timezone conversion, monetary representation, rounding, collation, and formatting boundaries. Exclude pricing, payment authorization, and storage migration.

## High-Value Rules

- **Separate canonical value from presentation.** Preserve language-neutral identifiers, instants, civil dates, quantities, currency, and numeric values through domain and storage boundaries. Localization happens only at the owned presentation or parsing boundary.
- **Name locale and timezone authority.** Resolve user preference, tenant or business context, device or request hints, and fallback precedence explicitly. Business timezone or language is not inferred from machine defaults.
- **Model temporal kind before conversion.** Distinguish instant, local time, date-only, duration, recurrence, and calendar period, covering DST gaps, overlaps, offset shifts, and clock uncertainty.
- **Carry currency and rounding semantics with money.** Preserve currency identity, precision or scale, calculation rounding stage, allocation behavior, display rounding, and reconciliation source from the current business contract.
- **Treat parsing, formatting, sorting, and searching as distinct contracts.** Define accepted localized input, canonical storage, display output, collation, normalization, and equality so presentation changes cannot alter identity silently.
- **Make fallback and missing content observable.** Distinguish untranslated, intentionally inherited, unsupported, and invalid resources; prevent fallback from hiding policy, legal, safety, or transactional wording gaps.
- **Test representative boundary cases from supported data.** Verify current locale families, scripts, plural categories, and calendars relevant to the task. Task-relevant timezone transitions, currency precision, negative values, and mixed-version resource behavior are also verified.

## Anti-Patterns

- Store formatted dates, localized numbers, or display strings as canonical business values.
- Apply one global locale, timezone, currency precision, or rounding rule across contexts with different authorities.
- Treat translated string equality, machine timezone, floating-point display, or a happy-path snapshot as semantic proof.

## Stop Conditions

Escalate when locale or timezone authority is ambiguous, temporal kind is unknown, money lacks currency or rounding ownership, or fallback can change legal or transactional meaning. Also escalate when persisted formatted data needs migration or supported locale and timezone data cannot exercise the affected boundary.

