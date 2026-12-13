<!-- Layer: foundation; source: src/foundation/capabilities/r-professional-usage -->

# r-professional-usage

## Decision Boundary

Protect R shape, value, evaluation, and reproducibility contracts.

## High-Value Rules

- Bind vector lengths, dimensions, names, and units to the domain before arithmetic or joins.
- Reject unintended recycling even when the language permits the operation.
- Preserve dimensions and class semantics through subsetting and conversion.
- Distinguish missing values, NaN, infinities, and absent observations according to the analysis contract.
- Inspect lazy argument evaluation and retained environments when effects or mutable state matter.
- Record RNG kind, seed, runtime version, and relevant package versions for reproducible work.
- Validate numerical accuracy independently from successful R evaluation.

## Anti-Patterns

- A valid recycled result silently aligns the wrong observations.
- Dropped dimensions change a matrix operation into vector behavior.
- Missing values disappear through a default filter without a stated population rule.
- A saved seed is presented as a complete cross-version reproduction contract.

## Stop Conditions

- Resolve vector shape, missing-value policy, random-stream ownership, and environment identity before accepting numerical results.

