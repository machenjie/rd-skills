<!-- Layer: foundation; source: src/foundation/capabilities/extensibility-design -->

# extensibility-design

## Decision Boundary

Prove real variation and define extension authority, isolation, lifecycle, compatibility, containment, observability, and retirement. Exclude speculative roadmaps and implementation.

## High-Value Rules

- **Prove variation before abstracting.** Name current consumers, change reasons, ownership, and likely evolution. Prefer direct code or config when variation is unproven.
- **Keep extension contracts narrow and semantic.** Define inputs, outputs, lifecycle, state, error, cancellation, ordering, resource, and compatibility behavior without exposing internals.
- **Split host from library compatibility.** Own host registration, discovery, negotiation, isolation, lifecycle, and retirement. Route distributed SDK or library compatibility to `sdk-library-contract-design`.
- **Bind executable artifact trust.** Apply policy- or threat-model-selected origin, authenticity, and integrity checks with failure rejection. Authenticate metadata on existing update channels.
- **Contain extension failure.** Bound isolation, partial effects, retry, disablement, fallback, and host recovery by failure consequence.
- **Rehearse rollback for consequential activation.** Verify last-known-good recovery for mutable extensions or live config, recording risk-based rationale if omitted.
- **Version for mixed populations.** Derive negotiation, compatibility, deprecation, and removal from current consumers and policy rather than fixed calendars.
- **Make discovery deterministic and retirement observable.** Define identity, precedence, conflict handling, and attributable telemetry. Retire an extension only when current evidence meets its exit condition.

## Anti-Patterns

- Add a plugin or hook for hypothetical variation or deferred product decisions.
- Grant extension code ambient filesystem, network, secret, tenant, or mutation authority.
- Freeze internal models into a broad API whose compatibility cost exceeds proven variation.

## Stop Conditions

- Escalate unclear ownership, executable trust or tenant crossings, corrupting failure, unknown populations, unavailable isolation, or unobservable retirement.
- Escalate executable installs or updates lacking selected trust proof, or update channels lacking authenticated metadata.
- Escalate unproved last-known-good recovery for mutable activation, or inapplicable-control claims lacking concise rationale and inspected evidence.

