# Duplicate Financial-Effect Control

Use this Reference only for duplicate financial effects or safe reuse of a financial result.

## Decision Rules

- Select duplicate controls for each retryable financial effect from defined business uniqueness, retry, unknown-result, concurrent-submission, result-reuse, provider, venue, workflow, and persistence guarantees.
- Bind the scoped retry key atomically to immutable transfer intent, including beneficiary, amount and currency or asset. Reuse a settled result only for the same intent. A mismatch returns a conflict without issuing a transfer or disclosing the previous result.
- Exercise concurrent submissions with identical keys for matching and changed intents. Check that a matching retry resolves the original effect, an unknown outcome is reconciled, and a changed request cannot settle against it.
