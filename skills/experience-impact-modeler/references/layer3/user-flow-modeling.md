<!-- Layer: foundation; source: src/foundation/capabilities/user-flow-modeling -->

# user-flow-modeling

## Decision Boundary

Model ordered journeys through actor goal, preconditions, reachable entries, branch outcomes, interruption, re-entry, user-visible authority, side-effect states, and asynchronous recovery.

## High-Value Rules

- Define the actor, goal, starting state, preconditions, and every reachable entry.
- Define observable branch predicates with both user-visible and system outcomes.
- State what each relevant exit shows, persists, leaves unknown, and permits next.
- Define interruption, refresh, expiry, re-entry, input retention, sensitive cleanup, and focus behavior.
- Distinguish side-effect initiation, commit, unknown result, duplicate attempt, retrieval, partial completion, and compensation.
- Separate user disclosure and recovery from backend authority.
- Cover timeout, away, failure, return, and notification outcomes when work outlives the view.

## Anti-Patterns

- Mark a happy path complete while direct entry, interruption, unknown outcomes, partial completion, or re-entry stay implicit.
- Pick draft retention or sensitive-value cleanup by convention without an owner and lifecycle rule.
- Let retries, back navigation, refresh, or duplicates repeat side effects; flag missing server idempotency or status contracts instead of inventing client keys.
- Present hidden or disabled UI as authorization, or expose protected state in denials without a disclosure decision.

## Stop Conditions

- Stop fail-closed when an applicable fact decisive to the changed journey is unknown or unavailable.
- Accept evidence-backed non-applicability for disclosure authority, downstream consumers, and side effects.
- Treat missing journey validation as blocking only when it can alter branch, recovery, or re-entry behavior; avoid assumption-driven selection.
- Route actor, scenario, information, routing, view-state, authorization, idempotency, effects, acceptance, and proof decisions to specialist owners.

