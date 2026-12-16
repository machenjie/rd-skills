<!-- Layer: foundation; source: src/foundation/capabilities/code-review -->

# code-review

## Decision Boundary

Inspect a bounded latest diff or fixed code snapshot for consequential defects.
Check correctness, contracts, security, reliability, evidence, and maintainability. Exclude mutation, rerouting,
and release authority.

## High-Value Rules

- Define review scope from its latest diff or fixed snapshot, inspected paths, questions, and reachable consumers.
- Trace consequential input, authority, mutation, effect, failure, cleanup, and output paths.
- Verify source APIs and assumptions.
- Match evidence to the failure path, binding rule or equivalent existing behavior and classify `current-task`, `scope-blocker`, or `adjacent` before severity.
- Preserve Brief authority and separate actionable defects from optional improvement.

## Anti-Patterns

- Local success substituted for evidence of the code review contract.

## Stop Conditions

Stop when the requested review lacks its bounded surface, required authority, consequential semantics, or supporting evidence. For a concrete unresolved security, privacy, money, destructive-data, compatibility, concurrency, or production question, return the specialist need to Main; the risk label alone is not a stop condition.

