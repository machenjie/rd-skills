# Frontend Quality and Validation Evidence

Use this evidence-pattern Reference only for the named frontend-quality-and-validation-evidence decision.

## Evidence Contract

Identify the affected states for each component or route. Check loading, empty, success, error, validation, disabled, permission-denied, timeout and partial states where applicable.

For each state, describe what the user sees. Name the validator or test, link the resulting artifact and record its result. State what the evidence proves, what remains unverified and who owns the state.

- Exercise public behavior through accessible queries; do not make private hooks, CSS selectors, snapshots, or mock counts the primary proof.
- Bind cache, render, bundle, Core Web Vitals, request fan-out, memory cleanup, reliability, and performance claims to measurement or an explicit not-run risk.
- Reject snapshot-only interactive proof and claims that a frontend merely "feels fast."

Return current evidence, validation plan, proof limits, and residual risk.
