---
name: acceptance-standard-definition
description: "`analysis-agent`/`task-agent`/`review-agent`: use when completion needs measurable acceptance evidence; skip when no task-local acceptance standard must be defined."
---

# acceptance-standard-definition

## Registry Trigger

**Use when**

- define measurable acceptance criteria evidence and verification standard

**Do not use when**

- no task-local acceptance standard definition decision is required

## Skill Role

Convert desired behavior into falsifiable done standards proven by tests, review evidence, observability, or accountable stakeholder acceptance.

## High-Value Rules

- Reject vague criteria unless translated into observable outcomes, rejection conditions, and an evidence type.
- Bound acceptance for broad work to the selected slice; list deferred acceptance unless an accountable owner expands scope.
- Preserve any user-specified proof gate or verification order in the acceptance standard.
- Define condition, action, expected result, evidence, and decision owner when objective proof cannot settle product judgment.
- Select negative, denied, error, regression, and recovery criteria in proportion to affected risk.
- Mark a criterion ready when it names actor, condition, and reproducible pass-fail check.
- Keep implementation correctness and release readiness unaccepted until `quality-test-gate` or the specialist gate judges current proof. Record missing, stale, or inaccessible execution evidence separately.
- Trace non-functional criteria to their source, measured objective, control, or applicable standard rather than qualitative adjectives.

## Anti-Patterns

- Accept qualitative metrics without owner, unit, population, measurement point, window, condition, or cited objective.
- Apply criteria outside the task scenario or leave scope-changing conditions unresolved.
- Specify success without a rejection condition or owned residual risk.
- Rely on evidence a reviewer cannot reproduce from task-accessible sources.
- Omit denied authority, expired state, tenant isolation, invalid input, partial failure, or recovery criteria when risk triggers them.

## Stop Conditions

- Escalate unresolved SLA or partner contracts, ownerless controls, unrehearsable migration, irreversible effects, or unowned subjective judgment.
- Route scope conflicts to the product owner, cross-system criteria to architecture, regulated controls to `security-privacy-gate`, and reliability thresholds to SRE.

## Output Contract

- acceptance-standard criteria with condition, action, expected result, pass-fail rejection rule, and decision owner
- verification mapping with evidence freshness, missing/stale disposition, proof limits, residual-risk owner, and release consequence
- boundary statement that criterion readiness does not establish implementation correctness or release readiness; current proof judgment remains with `quality-test-gate` or the applicable specialist gate

## Targeted References

| Path | Type | Load when | Do not load when | Required by | Required output |
|---|---|---|---|---|---|
| [benchmarks and patterns](references/benchmarks-and-patterns.md) | benchmark-pattern | Competing criterion shapes change rejection, ownership, or release blocking | Actor, behavior, authority, and criterion shape are already settled | analysis-agent, task-agent, review-agent | option-comparison, selected-approach |
| [checklist](references/checklist.md) | decision-checklist | Criteria span denial, recovery, permissions, or nonfunctional thresholds | One bounded observable outcome has complete negative coverage | analysis-agent, task-agent, review-agent | checklist-result, residual-risk |
| [evidence patterns](references/evidence-patterns.md) | evidence-pattern | Acceptance depends on fresh validation or accountable stakeholder sign-off | Current artifacts directly prove every blocking criterion | analysis-agent, task-agent, review-agent | evidence-record, proof-limit, residual-risk |
