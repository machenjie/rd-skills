<!-- Layer: foundation; source: src/foundation/capabilities/consumer-impact-analysis -->

# consumer-impact-analysis

## Decision Boundary

Identify known and unknown consumers of a changed contract. Report the compatibility, migration and rollout constraints each consumer places on its owners, with evidence and proof limits.

## High-Value Rules

- Own the affected surface, consumer inventory and risk evidence. Give the contract owner the failing compatibility directions and the release owner the rollout and rollback constraints.
- Bound absence/readiness/deprecation/removal to current evidence; retain unknown external risk.
- Load only the active decision's named Reference.

## Anti-Patterns

- Local success substituted for evidence of the consumer impact analysis contract.

## Stop Conditions

Hand the mixed-version evidence to `version-compatibility` for bridge selection and the contract owner for the binding transition. Route rollout or removal, sensitive scope, and proof gaps to `delivery-release-gate`, `security-privacy-gate`, and `quality-test-gate` respectively. Stop on unowned external risk.

