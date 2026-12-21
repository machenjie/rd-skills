---
name: senior-programming-judgment-core
description: "`analysis-agent`/`task-agent`/`review-agent`: use for cross-cutting source-backed judgment only when no narrower capability owns it; skip trivial or narrower-owned work."
---

# senior-programming-judgment-core

## Registry Trigger

**Use when**

- No narrower capability owns the task-local, cross-cutting judgment. It may connect purpose, facts, or objects to states, rules, invariants, or boundaries. It may connect failures and side effects to reuse, placement, validation, observability, or residual risk.
- no narrower capability owns a structural decision spanning ownership state transitions failure paths side effects reuse validation or observability
- no narrower capability owns a Skill-authoring decision spanning profile registry build evaluation benchmark or closure evidence

**Do not use when**

- a narrower capability owns the task-local decision
- no task-local senior programming judgment core decision is required

## Skill Role

Resolve cross-cutting judgment only when no narrower capability owns it, covering purpose, facts, objects, invariants, boundaries, failures, effects, reuse, evidence, and residual risk.

## High-Value Rules

- **Start from purpose and facts.** Name the outcome, affected actors/systems, authoritative sources, assumptions, and proof limits before proposing structure.
- **Model behavior via objects, states, and rules.** Identify identity, ownership, relationships, transitions, invariants, authority, and invalid outcomes code must preserve.
- **Trace boundaries and side effects.** Follow validation, permissions, persistence, external calls, events, cache, files, time, randomness, failure, retry, cleanup, and recovery.
- **Reuse by semantic fit and ownership.** Prefer existing owning boundaries; justify new shared structure by distinct consumers, stable contract, placement, and change direction.
- **Choose the smallest complete change.** Include required implementation, migration, compatibility, cleanup, docs, and operational effects while excluding speculative generalization.
- **Map claims to falsifiable evidence.** Select tests, static checks, builds, contract diffs, telemetry, and negative proof capable of rejecting material claims.
- **State residual risk and handoff.** Separate verified, inferred, unverified, blocked, and externally owned facts, naming owners for unresolved risks.

## Anti-Patterns

- Treat code shape, framework convention, or familiar patterns as business-behavior authority.
- Add shared abstractions, state, dependencies, or processes without a current consumer, owner, and decision consequence.
- Claim completion from green commands while failure paths, side effects, consumers, and proof limits remain unexamined.

## Stop Conditions

Escalate unclear purpose or authority, conflicting invariants, unowned effects or consumers, changed trust/data boundaries, untestable claims, or risks owned by narrower specialists.

## Output Contract

- bounded engineering judgment with purpose and facts, objects and invariants, boundaries and side effects, reuse and placement, minimal complete change, validation evidence, and residual risk

## Targeted References

- No task-local Reference is indexed for this Skill.
