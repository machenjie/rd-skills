<!-- Layer: foundation; source: src/foundation/capabilities/julia-professional-usage -->

# julia-professional-usage

## Decision Boundary

Protect Julia dispatch, array meaning, aliasing, missing-value handling, and reproducibility.

## High-Value Rules

- Validate dispatch and conversion against actual argument types, including abstract or mixed element types.
- Classify matrix operations separately from broadcasted element operations.
- Validate axes and singleton expansion against the intended physical or statistical shape.
- Trace views and aliases before in-place mutation.
- Define how `missing`, NaN, and invalid values affect predicates, reductions, and accepted results.
- Preserve the selected project, manifest, runtime, and random-state context for replay.
- Verify numerical properties separately from successful compilation or stable execution.

## Anti-Patterns

- Broadcasting produces a legal array with the wrong domain shape.
- A view is mutated as though it were an independent copy.
- `missing` reaches a Boolean decision without an explicit policy.
- The same seed is claimed to guarantee identical results across Julia releases.

## Stop Conditions

- Resolve dispatch, aliasing, broadcast shape, and execution-environment identity before accepting computed results.

