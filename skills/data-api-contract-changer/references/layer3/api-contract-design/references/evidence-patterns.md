# API Contract Evidence Patterns

Use this reference when API contract closure depends on generated artifacts, consumer evidence, or changed-contract-to-validation mapping.

## Evidence Map
- **Operation shape change:** prove the old/new diff in the authoritative contract representation and implementation or provider boundary.
- **Operation shape evidence:** include applicable examples, validation outcomes, and generated artifact or client diffs.
- **Error, auth, or permission contract:** prove the applicable status/code matrix, denied examples, retryability, redaction, and negative contract tests.
- Require a `security-privacy-gate` outcome only for a proved security boundary or privacy lifecycle impact requiring that owner's judgment.
- **Collection traversal:** check tied sort keys and page-size bounds. Between pages, insert, delete and move a row in sort order. Compare omission and repetition with the documented snapshot or live contract, and reject a cursor reused with another query or authorization scope.
- **Idempotent operations:** exercise replay and conflicting reuse of a key. Check generated examples and client-visible compatibility for each affected contract.
- **Generated client or SDK:** prove generator command, checked-in diff, representative client compile/test, versioning note, and release owner.
- **Deprecation or breaking change:** prove consumer inventory, telemetry, migration guide, sunset/deprecation headers, rollout gate, and rollback or containment path.

## Evidence Rules
- For each evidence item supporting a final API-contract claim, record its source, outcome, consumer scope, proof limit, and residual-risk owner.
- Preserve identifying fields from evidence-producing reports or artifacts.
- When API readiness relies on earlier evidence, confirm the changed operation against its current authoritative contract representation.
- Confirm current implementation or provider evidence independently.
- Confirm relevant consumers.
- Include generated artifact or client evidence when the workflow produces those surfaces.
- Disclose missing or unverified contract, implementation, provider, consumer, and deployed-version evidence.

## Anti-Patterns

- Do not expose internal representations or call a contract additive without consumer-semantic proof.
