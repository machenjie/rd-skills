<!-- Layer: foundation; source: src/foundation/capabilities/ci-cd -->

# ci-cd

## Decision Boundary

Define hosted-pipeline enforcement, artifact identity, deployment authority, partial failure, and rollback limits. Exclude local builds and cluster semantics.

## High-Value Rules

- Define required checks by trigger, scope, protected target, outcomes, retry, and bypass authority; green does not prove provider enforcement.
- Bind revision and behavior inputs to build identity, provenance, registry and promoted artifacts, and rollback target; rebuild only under an explicit equivalence contract.
- Model event and runner trust before credentials: forks, reusable workflows, third-party actions, cache/artifact poisoning, permissions, environment, and protected branch.
- Include owners, dependents, contracts, generated inputs, toolchains, and behavior config in affected-work and cache selection; fall back safely when exclusion is unproven.
- Bind IaC, Helm, GitOps, or deploy plans to target and state, authority, concurrency, destructive effects, partial failure, and recovery limits.
- Preserve the redacted first failure and available artifacts across retry or quarantine. Replacements define signal, owner, remediation, and promotion consequence; retry-to-green does not restore proof.
- Faithfully encode the accepted approval, exposure, observation, stop, and post-deploy contract from `delivery-release-gate` and the accepted recovery contract from `release-rollback`.

## Anti-Patterns

- Local simulation does not prove hosted permissions, protection, approvals, runner identity, or provider enforcement.
- Upload does not prove deployed revision, config, migration, or runtime state.
- A clean plan or render does not prove apply authority, provider behavior, reversibility, or partial recovery.
- Masking, broad permissions, mutable actions, continue-on-error, or silent retries can hide a boundary.

## Stop Conditions

- Escalate credentials exposed to untrusted code, unauthorized bypass, ambiguous release identity, unrecoverable destruction, or unauthorized live deployment.
- Stop when required provider enforcement or artifact/deployment identity has only local static evidence.
- Stop when an applicable accepted release or recovery contract is absent or cannot be represented by the provider.
- Route release or recovery decision derivation to its owning gate.

