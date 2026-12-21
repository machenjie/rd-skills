<!-- Layer: foundation; source: src/foundation/capabilities/package-dependency-management -->

# package-dependency-management

## Decision Boundary

Define package authority, necessity, graph effects, lockfile integrity, lifecycle code, compatibility, provenance, licensing, and removal proof. Exclude vulnerability acceptance and pipeline trust.

## High-Value Rules

- Keep package decisions within repository authority and load the command-map, checklist, and evidence References only for their active decision problems.
- Preserve current compatibility and graph obligations.
- Route vulnerability, policy, legal, public-contract, credential, and release-registry decisions to owners.

## Anti-Patterns

- Reject manual locks, unjustified packages, unrelated graph churn, and import-only removal proof.

## Stop Conditions

Escalate when package authority is ambiguous, the resolved graph is not reproducible, a lifecycle hook or binary lacks acceptable provenance, or license obligations conflict. Also escalate when compatibility impact is unknown, removal evidence is incomplete, or the change affects public contracts, credentials, release registries, or a reachable security finding.

Stop package-risk closure until `dependency-vulnerability-scanning` or the accountable policy/legal owner returns an accepted decision for the selected graph and artifact scope. Without that decision, the handoff records the evidence gap and proof limit.

