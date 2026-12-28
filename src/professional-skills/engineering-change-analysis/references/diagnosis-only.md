# Diagnosis Only

## Analysis Requirements

Open selection uses `failure-diagnosis` by default or `references/runtime/selectors/complete.json` for known additional mechanisms (retry, concurrency, transaction, platform boundaries).

For emerging risks in direct use, add knowledge only via that selector. If assigned, report facts, impact and needed changes and await updates before changing selections.

Stay read-only in `diagnosis-only`. When switching from `source-backed-answer` or another mode, drop old mode requirements.

Trace the owning rule and relevant inputs, state transitions, side effects, failure handling and consumers.

## Output Contract

Return one Markdown diagnosis.

- `Problem` — observed failure, expected behavior, reproduction/observation bounds and constraints.
- `Source Evidence` — cite files, symbols, tests, traces, logs or commands per material claim.
- `Verified Cause` — distinguish facts from proven causal links. If unproven, say so and bound conclusions.
- `Unknowns and Proof Limits` — competing hypotheses, evidence gaps, freshness and validation limits.
- `Validation or Next Diagnostic Step` — smallest read-only check performed to confirm or refute cause, or smallest next step to close gaps.

Never repair, imply repair authority or prepare implementation. Omit Engineering Brief, implementation plan, First Executable Slice, Task Contract, Review Boundary and Task DAG.
