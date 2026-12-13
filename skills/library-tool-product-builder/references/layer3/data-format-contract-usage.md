<!-- Layer: foundation; source: src/foundation/capabilities/data-format-contract-usage -->

# data-format-contract-usage

## Decision Boundary

Define format dialect, parser and serializer semantics, schema evolution, canonical meaning, resource bounds, generated-model lineage, and reader/writer compatibility. Exclude transport API design and storage migration.

## High-Value Rules

- **Name the effective format contract.** Identify dialect and version, schema source, parser and serializer implementations, validation mode, encoding, canonicalization, and the persisted or transmitted boundaries that depend on them.
- **Model semantic states explicitly.** Distinguish absent, null, empty, defaulted, unknown, duplicate, invalid, truncated, and unrecognized values wherever consumers or round trips treat them differently.
- **Protect evolution identifiers and meaning.** Evaluate structural and behavioral compatibility while preserving field identity, wire types, enum behavior, aliases, defaults, and unknown fields.
- **Test mixed reader and writer versions.** Exercise current supported combinations, round trips, unknown values, old persisted data, rollback, and generated models using representative fixtures and consumer evidence.
- **Bound parser work from untrusted input.** Define consequence-derived resource limits with explicit rejection and partial-input behavior.
- **Control canonicalization and comparison.** Specify normalization, ordering, numeric precision, timestamp, locale, whitespace, escaping, and signature-sensitive behavior before using textual equality or hashes.
- **Keep generated artifacts attributable.** Bind schema, generator, configuration, runtime library, and checked output to current versions, then classify semantic change separately from regeneration noise.

## Anti-Patterns

- Treat successful parsing as proof that producer and consumer assign the same meaning.
- Infer compatibility from schema validation alone while defaults, unknown fields, enum handling, canonicalization, or generated code change.
- Accept permissive parsing, silent coercion, duplicate keys, or unbounded expansion without an explicit contract and risk owner.

## Stop Conditions

Escalate when the dialect or schema authority is unknown, persisted data cannot be sampled safely, old readers or writers are unowned, or parser behavior differs across supported runtimes. Also escalate when canonicalization affects signing or identity, rollback can make data unreadable, or resource bounds cannot contain untrusted input.

