---
name: extensibility-design
description: "`analysis-agent`/`review-agent`: use when proven variation needs extension points, plugins, policy hooks, compatibility, or deprecation; skip when no extension decision exists."
---

# extensibility-design

## Registry Trigger

**Use when**

- design extension points configuration variation plugins and policy hooks

**Do not use when**

- no task-local extensibility design decision is required

## Skill Role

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

## Output Contract

- extensibility decision with variation evidence, narrow contract, authority and isolation, lifecycle and compatibility, failure containment, observability, retirement condition, and residual owners

## Targeted References

| Path | Type | Load when | Do not load when | Required by | Required output |
|---|---|---|---|---|---|
| [benchmarks and patterns](references/benchmarks-and-patterns.md) | benchmark-pattern | Strategy, plugin, webhook, or configuration extension patterns compete | No shared variation or extension contract is needed | analysis-agent, review-agent | option-comparison, selected-approach |
| [checklist](references/checklist.md) | decision-checklist | Extension changes invariants, privileges, lifecycle, compatibility, or observability | The variation remains private behind one stable implementation | analysis-agent, review-agent | checklist-result, residual-risk |
| [evidence patterns](references/evidence-patterns.md) | evidence-pattern | Extension claims require current implementers, contracts, and sandbox tests | No compatibility or extension-safety claim awaits proof | analysis-agent, review-agent | evidence-record, proof-limit, residual-risk |
