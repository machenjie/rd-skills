# Diagnosis Only

## Analysis Requirements

Stay read-only in `diagnosis-only`. Follow `SKILL.md` for mode switches and assigned or direct selection updates. Open selection uses `failure-diagnosis` by default or `references/runtime/selectors/complete.json` for additional mechanisms (retry, concurrency, transactions, platform boundaries).

Trace the owning rule and relevant inputs, state transitions, side effects, failure handling and consumers.

## Output Contract

Return one Markdown diagnosis.

- `Problem` — observed failure, expected behavior, reproduction/observation bounds and constraints.
- `Source Evidence` — cite files, symbols, tests, traces, logs or commands per material claim.
- `Verified Cause` — distinguish facts from proven causal links. If unproven, say so and bound conclusions.
- `Unknowns and Proof Limits` — competing hypotheses, evidence gaps, freshness and validation limits.
- `Validation or Next Diagnostic Step` — smallest read-only check performed to confirm or refute cause, or smallest next step to close gaps.

Never repair, imply repair authority or prepare implementation. Omit Engineering Brief, implementation plan, First Executable Slice, Task Contract, Review Boundary and Task DAG.
