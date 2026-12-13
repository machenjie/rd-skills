<!-- Layer: foundation; source: src/foundation/capabilities/repository-impact-inspection -->

# repository-impact-inspection

## Decision Boundary

Inspect the known owner and change surface; trace affected consumers, tests, contracts, configuration, documentation, and generated outputs through native search and direct reads.

## High-Value Rules

- Require source-of-truth and candidate owner/change evidence from `repository-context-map` or equivalent direct inspection.
- From that candidate, follow imports, calls, references, tests,
  configuration, docs, and generated-source markers only as needed.
- Distinguish direct evidence, inferred impact, and uninspected scope.
- Treat generated output as non-editable until its source is identified.
- Stop expanding when each material acceptance and risk has an owner and proof path.

## Anti-Patterns

- Directory names are not ownership evidence.
- Search hits can be consumers, examples, dead code, or generated output.
- Absence of a reference hit is not proof of no dynamic consumer.

## Stop Conditions

- Stop when further search cannot change impact scope or validation.
- Route missing source-of-truth, candidate-owner, or change-surface discovery to `repository-context-map`.
- Escalate when dynamic ownership, unavailable dependencies, or generated tooling
  prevents a safe impact conclusion.

