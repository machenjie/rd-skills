<!-- Layer: foundation; source: src/foundation/capabilities/acceptance-standard-definition -->

# acceptance-standard-definition

## Decision Boundary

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

