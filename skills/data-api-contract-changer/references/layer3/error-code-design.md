<!-- Layer: foundation; source: src/foundation/capabilities/error-code-design -->

# error-code-design

## Decision Boundary

Define stable external error identity, classification, safe detail, retry and remediation meaning, boundary mapping, compatibility, and consumer evidence. Exclude logging, transport design, and domain rules.

## High-Value Rules

- **Give each code one stable decision meaning.** Bind it to a caller-relevant condition, scope, authoritative source, and expected handling rather than an implementation exception or free-text message.
- Classify validation, absence, conflict, permission, and dependency conditions, distinguishing transient, permanent, unknown, or partial outcomes where relevant. Model retryability, user action, and support action independently where consumers need those decisions.
- Preserve machine-readable identity across translations and limit displayed detail to what the caller needs for correction or correlation. Exclude secrets, disclosures of object existence, internal identifiers, stack data, and topology.
- **Map at the owning boundary.** Translate internal causes to domain or external meaning once the necessary context is available, then apply transport semantics from the current protocol contract without leaking implementation categories.
- **Handle aggregate and field errors deterministically.** Define ordering, duplicates, paths, nested causes, partial success, and truncation so clients can render and act without parsing prose.
- **Preserve compatibility and unknown handling.** Treat code removal, reuse, changed retry meaning, changed field association, and newly introduced values as consumer contract changes with a mixed-version path.
- **Prove consumer behavior.** Exercise representative clients against validation, denial, conflict, retryable, permanent, unknown, partial, and unexpected conditions, including safe fallback for unrecognized codes.

## Anti-Patterns

- Reuse one generic code for unrelated conditions or encode changing implementation names in public identity.
- Make clients parse localized messages, stack fragments, or transport text to decide retry and remediation.
- Mark failures retryable without operation idempotency, aggregate retry budget, and authoritative outcome semantics.

## Stop Conditions

Escalate when condition authority is ambiguous, error detail can leak protected state, retry can duplicate consequential effects, or consumers depend on unstable text. Also escalate when transport and domain meanings conflict, or unknown-code fallback cannot remain safe.

