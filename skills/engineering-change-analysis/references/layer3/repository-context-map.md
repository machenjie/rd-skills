<!-- Layer: foundation; source: src/foundation/capabilities/repository-context-map -->

# repository-context-map

## Decision Boundary

Discover the minimum pre-plan repository context that identifies source of truth, candidate owner, change surface, conventions, generated boundaries, and remaining unknowns. Bounded impact proof remains outside this phase.

## High-Value Rules

- Before planning, use bounded repository searches and direct reads to inspect only enough source, registry, generated-boundary, and convention evidence to identify the source of truth, candidate owner, and change surface.
- Use a supplied exact path, symbol, or owner to prioritize the first direct read rather than establish ownership.
- End discovery when current source confirms the relevant owning or change role.
- Once a candidate owner and change surface are known, hand consumer, test, contract, configuration, documentation, and generated-impact proof to `repository-impact-inspection`.
- Mark unknown ownership or uninspected boundaries as `FACT`, `INFERENCE`, `ASSUMPTION`, or `OPEN QUESTION` with a next investigation owner; unknown is not safe.
- Separate source authoring content from generated built content and installed artifacts.
- Do not treat the context map as completion evidence.

## Anti-Patterns

- A repository map is not a broad inventory. It is the smallest evidence set that makes the plan reviewable.
- Generated outputs are impact surfaces, not automatically sources of truth.
- Tests, docs, and context freshness are part of the map because stale evidence and stale reader guidance cause false completion.
- Stale graph, missing graph edge, or graph/source mismatch requires graph refresh or explicit direct-source fallback.

## Stop Conditions

- Return through Main to `architecture-impact-reviewer` only when the authoring source, generator, generation authority, or module dependency remains unknown after a bounded generated-artifact trace, or current source reveals a material contradiction.
- Escalate to `quality-test-gate` when changed-code-to-test mapping is unclear or affected-test selection may miss dependents.
- Return through Main to `security-privacy-gate` only when source evidence identifies a reachable trust or authority boundary, sensitive-data flow, or privacy lifecycle consequence whose unresolved control decision needs specialist judgment.
- Return through Main to `delivery-release-gate` when the mapped surface requires an unresolved release, production-exposure, migration-readiness, rollback, or recovery decision. Keep local build, install, and packaging ownership, implementation, and validation with the current owner when no release decision is required.
- Block planning when the runtime source of truth cannot be found.

