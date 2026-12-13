# Professional Skill Authoring Standard

This standard extends the [base standard](SKILL_AUTHORING_BASE_STANDARD.md).

## Role

A Professional Skill owns complete professional judgment for one task type. It tells an analysis, task, or review agent what to inspect, how to choose the correct owner and minimal design, which failure modes matter, when to stop, how to validate, and what to return.

It is not a human training article, a catalog router, a phase workflow, or a container for all adjacent Foundation knowledge.

Each Professional registry entry declares sorted, closed-set
`required_expertise_tags` for its complete decision surface. A formal
Professional Completeness review needs two domain reviewers covering every
declared tag for this Skill and one separate Skill/Reference architecture
reviewer. Those three reviewers are selected per Skill from the round-wide
reviewer pool; one fixed domain pair need not cover the entire catalog.

Formal Professional Completeness evidence uses schema 3. Fresh Skills receive
target-scoped immutable discovery capsules, explicit candidate requests, final
review capsules, and the 2+1 votes above. Discovery exposes the complete ranking
and lightweight candidate boundaries; requested additions receive complete
source only in the final capsule, and ballots bind only that final artifact. A
Skill may carry only when its
complete review-visible binding and dependency materials are exact and the
decision points directly to a depth-zero fresh origin; schema 1/2 evidence is
audit-only. The current contract, machine-derived plan, bindings, provenance,
unique unforked chain head, storage closure, and recomputed review-cost evidence
must all be current. An all-carry round has zero fresh reviewers, ballots,
capsule-chain artifacts, and canonical input bytes.
The current contract stores one package-material binding and one review-unit
binding per target, deduplicates dependency materials in one compact catalog,
and stores only dependency IDs per finding. Legacy source/package/review-binding
aliases and earlier schema-3 contract fingerprints are audit-only; a contract
change requires a full-fresh 203-Skill review.

## Required Design

- Demonstrate a stable independent Primary Route and distinct task ownership;
  otherwise extend an existing owner.
- Declare supported roles in `role_support`. The build supplies the matching
  full role prompts under this Skill's `references/`.
- Keep direct use self-contained. Resolve needed guidance through this
  Skill's local selector and Reference records. A dispatched worker follows
  this entry for its assigned role and fills the matching local prompt. Keep the global router and Main
  prompt in the optional control Skill.
- Define positive and negative routing conditions.
- Require source-backed facts rather than guessed ownership or behavior.
- State owner, invariant, placement, failure, side-effect, and validation rules relevant to the work type.
- Include gotchas that change implementation or review decisions.
- Stop when scope, authority, risk, or validation leaves the Skill's boundary.
- Return changed/inspected scope, commands, results, findings, proof limits, residual risk, and next step as applicable.

## Root Budget

The governed body targets 550 words and 850 tokens. It hard-fails above 650
words or 1000 tokens. The exact Registry-generated Targeted References
projection is metadata and is excluded from these counts.

An over-target root is `REVIEW_DENSITY`, or `TIGHTEN_BODY` above 90% of its
triggered hard limit. A hard overage is `BLOCK`. The Readability Panel covers
each current Review or Tighten classification. Formal release requires zero
`tracked-tightening` decisions.

Do not use physical length alone as authored-content evidence. The audit keeps
physical `line_count`, governed `governed_line_count`, and canonical Registry
`projection_overhead_lines` separate, then publishes the independent
`review_state` and all ordered `review_reasons`.

## Layer 3 Loading

Name only plausible candidates in the registry. Load a candidate only when the
current task triggers its decision problem. Layer 3 selection is an ordered unique list for the current engineering need.
Duplicates and unauthorized items fail closed; never truncate necessary knowledge.
Skill count does not change Primary, role, decomposition, or Review.
Select knowledge for confirmation, invariants, concrete failure modes, and relevant
uncertainty; it need not change the final decision. Skip sufficiently covered
duplicates, background associations, and unsupported future risks. Keywords or
claimed model familiarity alone do not decide critical professional checks.
Consider known compatibility, concurrency, transaction, and recovery constraints
before affected design or edits; defer only later-operation Reference detail.
New source evidence may make Main add, remove, or replace affected selections
through the existing handoff, without automatic Analysis, redesign, or Review.
Authoring render budgets are not live Host capacity; batching does not unload
prior context or authorize silently dropping required knowledge. Foundation and modifier-only Domain items
remain behind the Professional selector and never become Runtime top-level
Skills. Preserve the Primary Route and scope of an explicit assignment.
Direct use can combine installed Skills without loading a global router.

## Role Separation

Analysis Skills answer the assigned source-backed question and state proof limits.
Implementation preparation includes ownership, constraints, placement, validation,
and rollback only where relevant to the decision; a diagnosis-only or source-answer
request does not require an implementation plan or First Executable Slice.
Implementation Skills inspect and change one bounded scope, then validate it.
When independent Review is selected, implementation Review Skills inspect the
actual diff and all changed files; pre-implementation Review Skills inspect the
bounded artifact, criteria, and supporting evidence. Neither repairs findings.
A single root may support more than one role only when its decision contract is
shared and the registry states that support.

## References

Move deep technology matrices, failure catalogs, framework/library/protocol
details, and specialized checklists to targeted references. Keep the root
compact enough to load on every routed task. Prefer an existing Targeted
Reference, Foundation/Domain owner, or Professional owner before creating a new
Professional Skill. Do not repeat the control prompt, full task contract, or
complete Layer 3 bodies.

## Review Questions

Before accepting a Professional Skill, verify that an agent can answer:

1. What should I inspect first?
2. Who owns the behavior and invariant?
3. What is the smallest correct implementation or review boundary?
4. What subtle failure is most likely?
5. What fact requires escalation?
6. What evidence proves the result?
