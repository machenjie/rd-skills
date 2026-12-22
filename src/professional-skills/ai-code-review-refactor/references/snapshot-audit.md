# Snapshot Audit

- Bind the audit to a fixed commit or clearly identified code snapshot.
- State paths, modules, audit questions, depth, and available evidence.
- Inspect source, callers and state transitions for functional failures.
- Use applicable policy and build targets for engineering violations.
- Require evidence of a change before attributing secondary-language edits. A mixed snapshot alone cannot show when a language was introduced.
- Verify equivalence before alleging redundancy.
- Record each finding's class, supporting evidence, path, consequence and required action.
- Separate concrete defects from unresolved hypotheses and optional improvements.
- Track inspected and uninspected scope; sampling cannot support a whole-repository assurance claim.
- Report a bounded no-finding result when no candidate survives source verification.
- Keep the audit read-only and return repairs to the implementation owner.
- Exclude module explanation requests that carry no audit question; route those requests to source-backed analysis instead.

A snapshot requires no invented diff. Reproduction or tests may strengthen a finding, but failed setup alone does not establish a product defect.
