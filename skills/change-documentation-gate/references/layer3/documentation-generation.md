<!-- Layer: foundation; source: src/foundation/capabilities/documentation-generation -->

# documentation-generation

## Decision Boundary

Support source-grounded documentation work with an explicit role boundary.

- **Task mode (`task-agent`):** Produce the changed owning documentation source from current evidence.
- **Review mode (`review-agent`):** Return a documentation verdict and findings from non-mutating inspection.

## High-Value Rules

- Trace factual claims to current source, schemas, generated artifacts, tests, command output, accepted decisions, or release plans.
- Match depth to audience: operators need recovery actions, API consumers need semantics, contributors need validation, and users need impact.
- Classify deprecated, experimental, environment-specific, unverified, or inferred behavior explicitly in affected documentation.
- Update misleading documentation with behavior or record an owner and release consequence.
- Make examples executable, generated, or explicitly illustrative with proof limits.
- State compatibility, order, rollback, forward-fix, and ownership when versions diverge.

## Anti-Patterns

- Local success substituted for evidence of the documentation generation contract.

## Stop Conditions

Return unresolved contract, security/privacy, compliance-authority, migration, production, incident, release, or recovery judgments to Main for the relevant owner. A documentation topic alone does not require another gate. Stop for exposed secrets, source conflicts, unvalidated generation, or ownerless release documentation.

