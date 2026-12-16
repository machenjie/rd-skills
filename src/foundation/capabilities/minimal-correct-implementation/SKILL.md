---
name: minimal-correct-implementation
description: "`analysis-agent`/`task-agent`/`review-agent`: check unsupported behavior, structures or removals; skip when minimality is proven."
---

# minimal-correct-implementation

## Registry Trigger

**Use when**

- Accepted behavior may be met by deletion, reuse, standard or native behavior, an installed dependency, or direct local code.
- A change adds fallback, defaults, retry, validation or compatibility, or removes an existing obligation.
- A diff adds a wrapper, interface, registry, dependency, file, configuration branch, speculative variant, or deliberate shortcut.

**Do not use when**

- Current requirements and owner boundaries fully justify the changed behavior, structure and protected obligations.
- The open question is placement, pattern fit, package policy, public contract, clarity, or performance with no remaining necessity question.

## Skill Role

Decide whether each behavior or structure is necessary. Compare delete or omit, repository behavior, standard or native behavior, an installed dependency, direct local code, and new structure in that order. Preserve accepted behavior, invariants, safety, testability, and recovery. Leave placement, pattern relationships, dependency governance, public contracts, and language rules to their owners.

## High-Value Rules

- Define present need from current acceptance, non-goals, reachable consumers, and owner boundaries.
- Require a contract, supported consumer or demonstrated failure for each new behavior. Speculative variants, scale or reuse provide no such evidence.
- Check the owner's authority for defaults, validation and recovery. Require safe repeated effects for retries and explicit failure semantics for fallback.
- Preserve compatibility, protections and recovery until evidence covers all affected paths and retirement obligations. An empty search cannot justify removal.
- When support changes, verify normal outcomes alongside prohibited inputs and side effects to expose accidental extra behavior.
- Use the simplicity ladder for candidate comparison without trading ownership, effects, contracts, safety, compatibility, rollback, or proof for fewer lines.

## Anti-Patterns

- Accepting an old field because a v2 happy-path test passes, or deleting v1 support while a migration remains active.

## Stop Conditions

- After existence is accepted, route owner-internal placement to `implementation-structure-design`.
- Route a real variation, lifecycle, protocol, concurrency, or extension relationship to `design-pattern-selection`.
- Route dependency governance to `package-dependency-management`.
- Route behavior-preserving movement to `refactoring` after the destination is fixed.
- Route public compatibility to the API owner, clarity to `code-clarity-maintainability`, runtime cost to `language-performance-safety`, and cleanup lifecycle to `cleanup-deletion-governance`.

## Output Contract

- minimality decision with added or removed behavior and structure, current need, rejected alternatives, preservation proof, specialist routes, evidence limits and residual risk

## Targeted References

| Path | Type | Load when | Do not load when | Required by | Required output |
|---|---|---|---|---|---|
| [simplicity ladder](references/simplicity-ladder.md) | benchmark-pattern | Multiple minimal-correct candidates differ in ownership safety compatibility recovery or deletion behavior | One repository-conforming candidate already satisfies acceptance and protected obligations with no added structure | analysis-agent, task-agent, review-agent | option-comparison, selected-approach, residual-risk |
