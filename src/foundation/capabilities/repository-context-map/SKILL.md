---
name: repository-context-map
description: "`analysis-agent`/`task-agent`/`review-agent`: discover source of truth, candidate owner, and change surface before planning; hand known candidates to impact inspection."
---

# repository-context-map

## Registry Trigger

**Use when**

- The source, effective build target, module conventions or generated boundary is unclear or may have changed.

**Do not use when**

- no task-local repository context map decision is required
- candidate owner and change surface are known and only consumer test contract or generated impact proof remains; use `repository-impact-inspection`

## Skill Role

Discover the minimum pre-plan repository context that identifies source of truth, candidate owner, change surface, conventions, generated boundaries, and remaining unknowns. Bounded impact proof remains outside this phase.

## High-Value Rules

- Follow applicable project rules into the affected system, module, component and task. Verify ownership through current build targets, deployment and behavior.
- Resolve each module's implementation language, version, platform and conventions separately. A directory, extension or sibling module cannot establish them.
- Preserve source identity and freshness for reused facts. Recheck critical inputs and refresh affected decisions when contents, environment or consumers change.
- Use bounded searches and direct reads until enough evidence supports the decision. A supplied exact path, symbol or owner prioritizes the first read but cannot establish ownership.
- For a stale graph, missing edge or graph/source mismatch, refresh the graph or explicitly fall back to direct source inspection.
- End discovery when current source confirms the relevant owning or change role. Once a candidate owner and change surface are known, hand consumer, test, contract, configuration, documentation, and generated-impact proof to `repository-impact-inspection`.
- Mark unknown ownership or uninspected boundaries as `FACT`, `INFERENCE`, `ASSUMPTION`, or `OPEN QUESTION` with a next investigation owner; unknown is not safe.
- Separate authoring sources from generated and installed artifacts. Do not treat the context map as completion evidence.

## Anti-Patterns

- Treating generated outputs as authoritative simply because they are affected.
- Copying local practice before resolving conflicts with live contracts. Old summaries can locate evidence but cannot settle those conflicts.

## Stop Conditions

- Return through Main to `architecture-impact-reviewer` only when the authoring source, generator, generation authority, or module dependency remains unknown after a bounded generated-artifact trace, or current source reveals a material contradiction.
- Escalate to `quality-test-gate` when changed-code-to-test mapping is unclear or affected-test selection may miss dependents.
- Return through Main to `security-privacy-gate` only when source evidence identifies a reachable trust or authority boundary, sensitive-data flow, or privacy lifecycle consequence whose unresolved control decision needs specialist judgment.
- Return through Main to `delivery-release-gate` when the mapped surface requires an unresolved release, production-exposure, migration-readiness, rollback, or recovery decision. Keep local build, install, and packaging ownership, implementation, and validation with the current owner when no release decision is required.
- Block planning when the runtime source of truth cannot be found.

## Output Contract

- Return a Repository Context Map: inspected files and searches, source of truth, candidate owner, change surface, conventions, generated boundaries, unknowns, evidence limits, and impact-inspection handoff

## Targeted References

| Path | Type | Load when | Do not load when | Required by | Required output |
|---|---|---|---|---|---|
| [task context evidence map](references/task-context-evidence-map.md) | evidence-pattern | source of truth candidate owner change surface or pre-plan context remains unclear | the candidate owner and change surface are known and only bounded impact proof remains | analysis-agent, task-agent, review-agent | evidence-record, proof-limit, residual-risk |
| [source generated boundary map](references/source-generated-boundary-map.md) | targeted | source generated artifact and authority boundaries are unclear | the authoritative source and regeneration path are explicit | analysis-agent, task-agent, review-agent | boundary-decision, residual-risk |
| [validation freshness handoff](references/validation-freshness-handoff.md) | targeted | validation predates the latest edit or must be transferred across an agent handoff | validation follows the latest edit and no handoff boundary exists | analysis-agent, task-agent, review-agent | validation-plan, proof-limit |
