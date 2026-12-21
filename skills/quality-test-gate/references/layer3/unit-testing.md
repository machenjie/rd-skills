<!-- Layer: foundation; source: src/foundation/capabilities/unit-testing -->

# unit-testing

## Decision Boundary

Prove local observable behavior through deterministic seams, faithful doubles, strong assertions, cleanup, and explicit unit-proof limits. Exclude real-boundary, journey, portfolio, and release decisions.

## High-Value Rules

- **Separate ordinary behavior proof from regression proof.** Recreate changed inputs, states, branches, or dependency responses and assert applicable caller-visible success, error, state, event, or forbidden-effect outcomes without inventing a prior failure.
- **Consume known-failure evidence conditionally.** When an accepted defect, incident, or review finding exists, use `regression-testing` for causal trigger, counterfactual, fixture, and same-pattern decisions.
- **Assert stable observable behavior.** Prefer public outcomes and important invariants over private call order or helper structure, and cover denied or absent effects where silent mutation would matter.
- **Control relevant nondeterminism.** Place owned seams around clock, randomness, identifiers, scheduling, environment, and mutable global state only where they affect the rule under test.
- **Match doubles to the risky contract.** Preserve required dependency semantics without inferring infrastructure behavior from a convenient fake.
- **Challenge consequential assertions proportionately.** Invert a guard or perturb a fixture when it materially improves confidence; require red-before-fix, mutation, or fault evidence only under the selected regression contract.
- **Own isolation and cleanup.** Reset changed state and release fixtures, scheduled work, or temporary resources across success, failure, and cancellation paths.
- **State the proof boundary.** Unit evidence covers inspected local behavior, not framework wiring, persistence constraints, serialization, network compatibility, provider behavior, production timing, or release readiness.

## Anti-Patterns

- Label an ordinary behavior test a regression guard without an accepted prior failure, or claim known-failure coverage without reproducing its trigger.
- Couple tests to private structure so behavior-preserving refactors break proof.
- Quarantine leaked-state failures or promote a green unit command to system proof.

## Stop Conditions

Escalate unclear behavior or invariants, unrepresentable causal failures, unowned seams, or unfaithful doubles. Escalate cleanup that can contaminate other evidence or claims requiring real integration outside unit scope.

