<!-- Layer: foundation; source: src/foundation/capabilities/client-application-testing -->

# client-application-testing

## Decision Boundary

Own client interruption, artifact, environment, oracle, and cleanup decisions; exclude general strategy, release, platform, and accessibility-conformance decisions.

## High-Value Rules

- Derive the smallest client matrix for the named failure.
- For the named client failure, bind its oracle to clean state and a release-equivalent artifact.
- Select `client-test-matrix.md` only when client dimensions compete.

## Anti-Patterns

- Local success substituted for evidence of the client application testing contract.

## Stop Conditions

Stop without the matrix, artifact, OS control, or cleanup authority. Record skipped hardware, versions, accessibility, and destructive-install states as limits.

