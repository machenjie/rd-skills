<!-- Layer: foundation; source: src/foundation/capabilities/form-validation-design -->

# form-validation-design

## Decision Boundary

Define field meaning, client and authoritative validation handoff, async ordering, submit identity, error mapping, recovery, accessibility, and form evidence. Exclude business-rule authority and API contracts.

## High-Value Rules

- **Define field meaning and canonical value.** Name source, optionality, empty and null behavior, normalization, units, locale, sensitive classification, and the authoritative business object or command each field affects. Avoid leaking sensitive state during error recovery.
- **Split immediate guidance from authoritative validation.** Use client checks for timely structural feedback while preserving server, domain, permission, uniqueness, and current-state decisions at their owned boundaries.
- **Order asynchronous validation safely.** Bind results to field value, form identity, user or tenant context, and request generation so stale responses cannot clear or replace newer errors.
- **Give submission a stable operation boundary.** Prevent accidental duplicates, preserve unknown outcomes, coordinate cancellation and retry with idempotency, and distinguish accepted, pending, completed, rejected, and failed states. Retain safe user input during error recovery.
- **Route ambient-credential mutations to security review.** When browsers attach credentials without an explicit per-request authorization act, require `web-security` and the selected security owners. Their decision defines request-integrity controls and proves cross-site denial.
- **Map errors to actionable recovery.** Preserve field, form, conflict, permission, dependency, and unexpected meanings. Focus or announce relevant feedback.
- Revalidate dependent fields after an edit. Reconcile stale drafts, concurrent changes and server normalization by retaining authorized edits, surfacing conflicts and clearing inaccessible fields.
- **Prove representative interaction paths.** Exercise keyboard and assistive use, invalid and boundary values, async races, duplicate submission, timeout, server rejection, recovery, and preserved-input behavior relevant to the task.

## Anti-Patterns

- Treat client validation as authority for permission, uniqueness, eligibility, current state, or consequential writes.
- Clear user input after an error or let a stale async response overwrite current field or form state.
- Disable submission with no discoverable reason, or show generic errors that cannot guide correction or safe retry.

## Stop Conditions

Escalate when field or business authority is unknown, submission can duplicate consequential effects, stale validation cannot be ordered, or sensitive values lack a handling policy. Also escalate when server errors cannot map safely, accessible recovery is unverified, or ambient-credential mutation lacks owned request-integrity and cross-site denied-path proof.

