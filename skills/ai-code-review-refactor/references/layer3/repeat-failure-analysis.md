<!-- Layer: foundation; source: src/foundation/capabilities/repeat-failure-analysis -->

# repeat-failure-analysis

## Decision Boundary

Analyze repeated failure from observable source, commands, diffs, findings, and current-task evidence. Do not create a persistent memory subsystem.

## High-Value Rules

- Classify observed facts, rejected hypotheses, and untested hypotheses separately.
- After two failures, do not repeat the same path without new evidence.
- Search the same pattern and affected consumers before applying a local repair.
- Change at least one material dimension: hypothesis, owner, patch location,
  instrumentation, reproduction, or validation method.
- Select the smallest feasible reproducer that can falsify the next hypothesis without losing the suspected mechanism.

## Anti-Patterns

- Local success substituted for evidence of the repeat failure analysis contract.

## Stop Conditions

- Stop when no new hypothesis or evidence distinguishes another attempt.
- Escalate when the next probe is destructive, privileged, production-facing,
  or outside the allowed scope.

