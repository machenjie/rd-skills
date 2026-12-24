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

Keep rd-skills source Skills and registries aligned with role prompt
projections, the unique Runtime build identity, Marketplace output, routing,
and validators. When an authoring contract changes, evaluate the affected
prompts and fixtures for synchronized updates. Do not add runtime control
machinery.

## Inputs

- requested behavior and affected Skill layer
- adjacent Skills, four registry entries, routing fixtures, four role prompt
  artifacts, and the unique Runtime build identity
- current validation and generated-output boundaries

## High-Value Rules

- Define root `SKILL.md` ownership around routing, decisions, escalation, output, and targeted Reference links.
- References hold only decision-changing depth; every reference needs a loading signal.
- Frontmatter contains only `name` and a precise trigger/boundary `description`.
- Keep one primary Professional Skill per task and load Layer 3 only for named risks.
- Edit authoring source and regenerate without treating `dist/` as source truth.
- For a trigger, boundary, output, delivery, or validator behavior change, add
  missing deterministic evidence or reuse evidence that catches the regression.

## Anti-Patterns

- More headings or keywords do not make a Skill more professional.
- Reject broad Skill descriptions because they cause over-routing.
- Reject vague anti-triggers because they cause catalog loading.
- Copied rules create contradictory owners and inflate context.
- Generated files and installation layouts must trace back to authoring source.

## Execution Checklist

1. Identify the layer, owner, adjacent conflicts, and reuse option.
2. Define trigger, anti-trigger, required inputs, stop conditions, and output.
3. Keep the root concise and move only conditional depth to targeted references.
4. Update the Registry only when its contract changes; add or repair a
   routing/behavior fixture only when current evidence misses the changed behavior.
5. Run both Development Affected selectors on the clean change commit.
6. Run the declared Full Regression on the final material tree before integration handoff or release-candidate decision.

## Stop Conditions

- Stop new structure when an existing Skill or reference owns the decision.
- Escalate public role prompt, Runtime delivery, installation, security, or
  Marketplace compatibility changes.
- Reject any user-specific corpus behavior, source installation, hidden delivery,
  interception, persistent task state, or unsupported efficacy claim.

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
