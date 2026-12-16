# AI Review Output And Gates

Load only for an exhaustive implementation or repair-diff review needing the detailed findings, evidence and required actions.

## Do Not Load

Skip when the compact root is sufficient. An unavailable actual diff blocks implementation review. This Reference owns implementation-diff review judgment; specialized domain decisions remain outside its authority.

## Output Contract

Return in this order:

1. **Findings:** list Critical/High/Medium/Low findings first; give path/line or symbol, class-specific proof, impact, severity, required outcome and non-implementing correction direction. State explicitly when none exist.
2. **Review decision:** assess specification before quality; choose `Approved`, `Returned for remediation`, or evidence-blocked `Blocked`; number remediation and bound approval/exclusions.
3. **Reviewed scope:** name actual diff, inspected changed files/source/tests, unreviewed reachable boundaries, and implementer/reviewer separation.
4. **Source-to-impact evidence:** connect each finding to acceptance/invariant through current diff, source, tests, contracts, validation, or authoritative metadata; separate fact, assumption, and unverified behavior.
5. **Behavior preservation:** for repair/refactor, state invariant/observable preservation, proof and changed-code coverage, intentional delta, and warranted same-pattern/reuse/placement scope.
6. **Repair and re-review:** resolve blockers within the existing implementation direction and require fresh validation. Re-review only for a new material question or an unresolved required judgment.
7. **Evidence limits and next action:** record each run and result, stale/skipped/unavailable checks, proof limits, residual risk, and next owner/action.

## Quality Gate

1. For functional defects require current evidence of an acceptance gap with reachable impact. Record missing proof separately.
2. Report engineering violations with the applicable rule and the source that breaches it.
3. Prove that removal preserves required outcomes, side effects and failure handling before reporting redundancy.
4. Require repair of functional defects and binding violations in scope. Calibrate severity by impact, exposure, reversibility and release risk. Keep style optional.
5. For possibly invented/version-sensitive API or contract use, require sufficient version-bound search, typecheck, build, or authoritative metadata.
6. When repair/refactor may change behavior, require bounded characterization, regression, contract, or semantic-diff evidence and name uncovered paths.
7. When recurrence evidence is credible, bind required same-pattern scope and exclusions to its mechanism.
8. Blocking findings require repair and fresh relevant validation. Request independent re-review only when a new material question or unresolved required judgment remains.
9. When assigned expertise or evidence is insufficient, hand off the triggered owner and proof; never load a gate by default.
10. Bind approval to the inspected diff, files, contracts, and paths; list partial scope and exclude unsupported production-safety or broad-equivalence claims.
