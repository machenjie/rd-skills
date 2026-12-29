---
name: skill-authoring-expert
description: "`analysis-agent`/`task-agent`/`review-agent`: use to audit or change Skills, routing, registries, role prompts, Runtime, or validators. Skip ordinary product work."
---

# skill-authoring-expert

## Registry Trigger

**Use when**

- add, rename, split, slim, audit, or remove a Control, Professional, Foundation,
  or Domain Skill
- change routing, references, registries, role prompt artifacts, Runtime
  delivery, or Skill validation

**Do not use when**

- ordinary product implementation that does not modify rd-skills authoring assets
- user-specific content ingestion, indexing, mapping, or packaging

## Skill Role

Keep rd-skills source Skills and registries aligned with role prompts, the single Runtime build identity, Marketplace output, routing, and validators without adding runtime control machinery.

## Inputs

- requested behavior, affected Skill layer, and adjacent Skills
- four registry entries, routing fixtures, four role prompts, and current validation/output boundaries

## High-Value Rules

- Define root `SKILL.md` ownership around routing, decisions, escalation, output, and targeted Reference links rather than tutorial prose.
- Place conditional decision-changing depth in targeted References only when explicit load/skip signals apply, keeping frontmatter limited to `name` and precise `description`.
- Keep one primary Professional Skill per task and load Layer 3 modifiers only for named task-local risks.
- Edit authoring source and regenerate outputs so generated files and install layouts trace back to source, rejecting `dist/` as source truth.
- Synchronize affected registries, role prompts, and deterministic routing/behavior fixtures whenever an authoring contract or validator changes.
- Run Development Affected selectors on committed changes before merge, and Full Regression on final material trees before release decisions.

## Anti-Patterns

- Adding headings or keywords instead of decision-changing rules.
- Using broad Skill descriptions that cause over-routing, or vague anti-triggers that cause catalog loading.
- Copying rules across layers, creating conflicting owners and context bloat.

## Execution Checklist

1. Identify layer, owner, adjacent conflicts, and reuse options before adding structure.
2. Synchronize source Skills, registries, prompts, and deterministic regression fixtures for contract changes.
3. Run Development Affected selectors on clean commits and Full Regression before release handoffs.

## Stop Conditions

- Stop new structure when an existing Skill or Reference already owns the decision.
- Escalate public role prompt, Runtime delivery, installation, security, or Marketplace compatibility changes.
- Reject user-specific corpus ingestion, source installation, hidden delivery, interception, persistent task state, or unsupported efficacy claims.

## Output Contract

- layer and ownership decision
- trigger, anti-trigger, reference split, and routing impact
- source and generated files changed
- validation results, proof limits, compatibility risk, and next action

## Targeted References

| Path | Type | Load when | Do not load when | Required by | Required output |
|---|---|---|---|---|---|
| [evidence patterns](references/evidence-patterns.md) | evidence-pattern | Skill routing build or evaluation assertions require deterministic positive and negative proof | no Skill contract, routing, build, evaluation assertion, or generated artifact requires deterministic proof | analysis-agent, review-agent, task-agent | evidence-record, proof-limit, residual-risk |
| [pressure scenarios](references/pressure-scenarios.md) | targeted | a Skill must resist pressure to violate role scope safety or evidence boundaries | no pressure or boundary behavior is under evaluation | analysis-agent, review-agent, task-agent | validation-plan, evidence-gap |
| [routing maintenance](references/routing-maintenance-checklist.md) | decision-checklist | authoring or auditing rd-skills routing registries, fixtures, selector mappings, or owner conflicts | no rd-skills routing decision or routing claim needs authoring or assessment | analysis-agent, review-agent, task-agent | decision-record, checklist-result, residual-risk |
| [tdd for skills](references/tdd-for-skills.md) | targeted | a Skill routing behavior build or installation contract changes and current deterministic evidence does not expose the regression | the change cannot alter Skill routing behavior build or installation contracts or existing deterministic evidence already covers the regression | analysis-agent, review-agent, task-agent | validation-plan, proof-limit |
