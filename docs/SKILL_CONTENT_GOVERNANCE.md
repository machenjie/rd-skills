# Skill Content Governance

rd-skills Skills are written for AI execution. The always-loaded root must provide the smallest complete decision contract; detailed or low-frequency material belongs in targeted references.

The product combines an engineering control loop with professional skill
injection. Direct use lets the AI select and combine visible Skills. The
optional Main prompt handles routing and coordination when invoked.
The selected roles perform the engineering work with bounded context.
Independent reads may run in parallel. Concurrent writes require Host isolation
and independent surfaces; shared-workspace writes remain serial.

## Reader Path

- New authors: read [Required Root Structure](#required-root-structure), [Root
  Content](#root-content), and [Targeted References](#targeted-references) before
  changing a Skill.
- Layer maintainers: use [Layer Rules](#layer-rules) to confirm placement and
  delivery boundaries.
- Validation and release operators: go directly to [Validation](#validation),
  then follow the linked authoring or formal-release owner. Do not treat the
  surrounding schema history as an operator checklist.
- For the concise writing contract, start with the [Skill authoring base
  standard](skill_authoring_standard/SKILL_AUTHORING_BASE_STANDARD.md).

## Required Root Structure

Every Professional and Domain Skill uses:

1. Role
2. When To Use
3. Do Not Use
4. Required Inputs
5. Professional Decision Rules
6. High-Value Gotchas
7. Execution Checklist
8. Stop / Escalation Conditions
9. Output Contract
10. Targeted References

Every Foundation Skill instead uses this smaller ordered core:

1. Registry Trigger
2. Skill Role
3. High-Value Rules
4. Anti-Patterns
5. Targeted References

`Inputs`, `Execution Checklist`, `Stop Conditions`, `Output Contract`, and
`Standards` are optional Foundation sections. Add one only when it contains a
capability-specific decision, proof outcome, escalation, or deliverable that is
not already supplied by the control plane or primary Professional Skill.

Frontmatter contains only `name` and `description` unless a repository validator explicitly adds a field.
Description discovery budgets are:

| Skill kind | Recommended | Hard gate |
| --- | ---: | ---: |
| Control | 220 characters | 300 characters |
| Professional | 220 characters | 300 characters |
| Foundation | 180 characters | 260 characters |
| Domain | 180 characters | 260 characters |

A description names when to select the Skill, when not to select it, and the
consuming role or owner-Skill boundary. The recommended budget is reported
as a content-efficiency advisory. The hard budget fails
`validate-skill-content-size.py` and cannot be excepted.

## Reconsidering hard ceilings

Open an authoring review when work reaches or exceeds a maintained hard
ceiling, or a change proposes to move one. This includes limits on content,
discovery, routing, rendered context, structural cost, review inputs, lineage
and artifact size. Keep soft targets, observed maxima and inventory counts
separate. Ordinary tasks never invoke this panel.

1. Locate the enforcing source, exact rule, unit, comparison and protected
   failure. Reproduce the boundary with complete examples. Measure the
   otherwise valid population before filtering by the ceiling. Include the
   distribution, outliers, affected tasks, counterexamples and a smaller
   alternative that preserves necessary knowledge if one exists. Separate
   simulated cost from Host observations. Preserve externally imposed limits
   and identity, independence and trust requirements. Unknown external
   capacity supplies no evidence for relaxing a limit.
2. Give three independent reviewers only the relevant rules, untruncated
   examples and measurements for each metric. Keep authors, executors, other
   votes and suggested answers outside their review contexts. Each reviewer
   assesses the current value and proposes an exact value with a rationale,
   including quality risks and evidence limits. Use separate runs for
   unrelated metrics or different reviewer qualifications.
3. In a fresh ignored `.rd-skills/expert-panel/<run-id>/`, write
   `limits.json` with full commit SHAs `base` and `head` plus an `items` map.
   Each slug identifies one metric or inseparable set of coordinates. Its
   fields are `source` (repository path tracked at base), `metric` (rule
   location, units and order), `current` (nonempty array of finite nonnegative
   numbers) and `evidence` (observations and reproducible references). Verify
   the stated values against the source and compare both revisions. The
   verifier checks the source path and packet binding. Reviewers check the
   measurements and authority.
4. Run the command below with the packet alone to obtain `packet_sha256`.
   Missing ballots give a nonzero exit. Collect each reviewer's own
   `1.json`, `2.json`, `3.json` in ascending voter ID order. Each contains
   `packet_sha256`, `voter` and `items`. A voter declares a unique `voter_id`
   and `agent_id`, a distinct `role` (`governance`, `quality`, `cost`), sorted
   unique `expertise` strings and `independent_review` set to true. Each item
   supplies a same-length `proposed` array and a nonempty `basis`. Repeat the
   current values to recommend keeping them. Rerun the command with all
   three ballots.

```bash
python3 scripts/task_route_review.py limits --run "$RUN_ID" --base "$BASE" --head "$HEAD_SHA"
```

Two reviewers must agree on the entire proposal for each item. Combining
unrelated coordinate votes could create a proposal nobody endorsed. Retain
`limits-decision.json`, individual reasons and dissent in the run or a
recipient-readable CI artifact. Missing evidence, unresolved safety concerns
or no majority leave the existing protection in force. Identity and expertise
declarations alone cannot authenticate reviewers.

A recommendation grants no waiver. Keep enforcing the existing rule until a
reviewed change updates the owning contract and consumers, verifies the last
accepted and first rejected values, and passes the applicable gates. Check
quality and completeness again on the full examples. Reopen affected reviews
when their evidence changes. Never truncate required context to fit a budget.

## AI Readability

AI-facing sentences target 24 words. A complex professional sentence may use
up to 32 words before tightening is expected. More than 40 words is a hard
failure. Every list item carries one primary decision; independent obligations
must be separate items.

The gate reads wrapped Markdown as logical units. It applies to the Main
Control Prompt, role template instructions, descriptions, Skill roots,
References, and compiled Layer 3 projections. Fenced code, standalone commands,
schema fields, table cells, and pure term enumerations are exempt. Inline code
is one atom, while links count their visible labels.

Weak front-loaded-action scoring and Readability currentness share one
normalized logical-unit projection. The static front window is the first 60
unfenced governed units, not the first 60 physical lines. Blank-line padding,
HTML comments, frontmatter size, prose wrapping, and Markdown decoration do not
move that boundary. Actual raw HTML comments and tags are removed before entity
decoding, so escaped comment or tag syntax remains visible evidence. Review
packets retain the continuous raw source lines and SHA-256 for provenance and
tamper checks; those coordinates and raw bytes do not decide currentness.

## Root Content

Keep rules that an agent needs on every selection:

- positive and negative routing boundaries;
- source-backed ownership and invariant decisions;
- minimal-correct design rules;
- high-cost failure modes;
- when the layer owns them, a short execution sequence, concrete stop
  conditions, and an observable output contract.

Remove background essays, generic engineering advice, repeated workflow prose, internal implementation details, and any rule that cannot change the current decision.
Foundation roots must not repeat the generic inspect/apply/return sequence,
task-contract inputs, primary-Skill return language, or generic evidence and
next-owner handoff. Repeated execution and role scaffolding remains actionable
in the content audit; it is not allowlisted merely because many Skills share it.

## Professional Independence

A Professional Skill must pass the transplant test: place its governed content
in an ordinary code repository whose agents know nothing about rd-skills, and
its professional judgments must still be valid. Professional content declares
capability and authority boundaries. Registry, role prompt, and control-plane
owners supply runtime routing, dispatch, and adaptation without changing that
domain knowledge.

The transplant test and a zero-finding result cover authored, governed domain
content. The canonical Registry-generated `Targeted References` adapter table
is physically embedded in the source root but logically excluded from that
content: it may select only an optional Reference and its depth. It may not
change the capability owner, invariant, failure behavior, acceptance condition,
domain verdict, or proof obligation. A manual, noncanonical, malformed, or
diverged table is not an adapter exception and remains governed content.

The audit covers every Professional root description and body, every physical
Professional Reference whether indexed or not, and all 18 Professional example
documents. Generic Engineering Brief, Task Contract, Task DAG, First Executable
Slice, Review Boundary, and Evidence Ledger knowledge is not self-coupling by
itself. A finding requires contextual evidence that a judgment depends on an
rd-skills-only role, level, versioned protocol, sibling route, branded schema,
or control-plane state.

Normal `python3 scripts/validate-skills.py` is the hard gate: each confirmed
finding is an error and produces a nonzero exit. Maintainers can inventory the
same deterministic source scope without weakening that gate:

```bash
python3 scripts/validate-skills.py --professional-independence-report
```

Report-only mode emits stable JSON and does not fail merely because findings
exist. Source-collection or schema errors still fail closed. This contextual
static detector can miss indirect or novel control dependencies and does not
inspect non-Markdown assets; a zero-finding report is bounded negative evidence,
not proof that every possible dependency is absent.

## Targeted References

A reference must answer one named decision problem. Its Registry entry owns
Reference Contract v2: path, type, load and skip conditions, required roles,
and required outputs. Every non-empty source section uses one canonical compact
table:

```markdown
| Path | Type | Load when | Do not load when | Required by | Required output |
|---|---|---|---|---|---|
| [checklist](references/checklist.md) | decision-checklist | task-specific load condition | task-specific anti-condition | task-agent, review-agent | checklist-result, residual-risk |
```

Registry order is row order. Headers, separator, six-column order, labels,
spacing, and comma-space joins are exact. Only a literal pipe has an escape:
`\|`. An empty `reference_index` retains the exact no-task-local-Reference
sentinel and never renders an empty table.
Each path matches `references/(<slug>/)*<slug>.md`; a slug contains only
lowercase letters, digits, and single hyphen-separated words. Whitespace,
brackets, parentheses, backslashes, pipes, dot segments, and non-Markdown
suffixes are rejected before serialization. At source EOF the section ends in
exactly one newline; before another H2 it ends in exactly two. A parsed
frontmatter body may reconstruct that terminator only when the original source
proves exact one-newline EOF and exact fragment provenance.
`Required by` names the exact consuming roles; it is not an audience
hint. `Required output` names the observable decision or evidence the consumer
must return before that Reference has completed its task-local purpose.
Suitable content includes deep failure matrices, technology-specific
checklists, migration or rollback detail, worked examples, and compiled Layer 3
guidance.

Use `scripts/sync-targeted-references.py --write` to update source projections.
Default mode is check-only. Bare links, manually diverged prose, `when needed`,
`when its subject changes`, the former five-line record, header or separator
drift, extra or missing columns, and noncanonical escapes are invalid.

The canonical section is Registry metadata projected into an AI-facing root.
It remains subject to exact-sync, link, and AI-readability validation. The root
collector preserves the complete source for document fingerprints, but blanks
that exact projection with line offsets intact before content budgets, decision
density, and Root semantic detection. This prevents Registry wording from
inflating authored Skill content or requiring duplicate semantic dispositions.
The projection may select only an optional Reference and its depth; it cannot
change the owner, invariant, failure behavior, acceptance condition, domain
verdict, or proof obligation supplied by authored content. No other section is
exempt: a bare link, manual loading rule, malformed table, or noncanonical
`Targeted References` body remains governed content and fails the applicable
contract.

Do not load a complete Foundation or Domain catalog. Do not use references as a second default-loaded body. Do not duplicate a Layer 3 Skill inside a Professional root.

`scripts/audit-skill-content.py` is the single report-producing collector for
both root Skill content and Reference content. It collects the deterministic
Root and Reference surfaces first, then retains
`semantic_disposition_application` as a separate audit sidecar. An invalid or
stale sidecar remains visible in the audit JSON and formal gate status; it does
not add errors to Root or Reference documents, advisories, disposition
contracts, or surface validation.

The strict validators consume fresh deterministic source, not the tracked audit
report or its application sidecar. `validate-reference-content.py` imports the
auditor's Reference collector, reads current source, and writes no report.
`validate-root-content.py` directly calls the auditor's Root collector for the
Main Control Prompt, Control/Professional/Foundation/Domain root bodies, and
each YAML `description` as a separate agent-facing document part. Its detector
is root-specific: it governs unconditional mechanisms, fixed
duration/threshold/status, fixed vendor/tool choices, mandatory artifacts,
tutorial density, long root examples, and context-free organization policy
without applying Reference preface or duplicate-block heuristics to roots. This
shared collector architecture replaces the proposed duplicate
`audit-reference-content.py`; do not add a second crawler or generated report.

Current Root disposition schema version 8 separates a content-independent
`source_selector` from mutable evidence. The selector contains owner, finding,
canonical path, document part, and rule identity; unmarked selectors also use
their semantic section. Candidate IDs are hashes of that selector only.
Occurrence membership, marker occurrence ID, discovered heading, and local
context remain evidence fingerprints: changing them preserves a marker-backed
candidate ID, does not apply the old disposition, and reports
`needs-confirmation`. Moving an unmarked rule to another semantic section or
changing owner, finding, path, document part, or rule identity creates a new
candidate identity. Canonical Registry projection is excluded as described
above. Manual loading prose and every other root section remain scanned.

The source-only marker
`<!-- rd-semantic-id:v2 finding=<closed-finding> rule=<rule-id> occurrence=<occurrence-id> -->`
binds the next logical unit when section identity alone is insufficient. A
marker-backed identity contains owner, declared finding, canonical path,
document part, and rule ID; its discovered heading is evidence only. If the
declared detector no longer matches, the candidate remains at the same identity
with changed evidence and requires confirmation. Unmarked candidates retain
their section-scoped identity. Finding, rule, and occurrence IDs use the closed
lowercase selector grammar; single-owner rules use that owner's prefix, grouped
rules use `group/`, and occurrence IDs are unique per semantic axis. Rule IDs
participate in stable identity, while occurrence IDs participate only in
evidence. Markers are removed from semantic, budget, readability, and
Professional-review projections, remain present in raw source provenance and
build-input freshness, and are stripped from built Runtime Markdown. Malformed,
ambiguous, orphaned, or colliding markers fail closed.

Historical retired Root disposition schema version 6 contained lifecycle schema version 4 with
bounded `previous` and `current` snapshot-version-4 records. A snapshot records candidate
identity, lineage, owning-document fingerprint, disposition, first-observed
release metadata, discriminated formal change reviews, and a closed
`bootstrap_refresh_reviews` chain. Review
evidence is provenance metadata; disposition rationale and Skill knowledge
remain in the existing entries. Ordinary audit and strict validation require
6/4/4. Only the bootstrap refresh and formal release recorders may migrate the
exact 5/3/3 or 4/2/2 predecessor shape to 6/4/4 while performing their requested
mutation. The 5/3/3 path validates each raw schema-3 snapshot and every non-empty
bootstrap chain before copying it, changes only the physical snapshot version,
then validates the migrated lifecycle. It handles a bootstrap in either bounded
snapshot position and preserves every historical review object, rationale,
origin, count, and recorded fingerprint. The 4/2/2 path retains the bounded
field-addition migration and creates an empty bootstrap-review list with its
schema-1 origin when applicable. Unknown fields, mixed schema triples, or an
invalid predecessor chain fail before writing. Rolling a release drops
older snapshot history, so this ledger is not a second baseline file or
knowledge base. Its schema-5 `detector_contract` uses
`root-semantic-detector-contract-v1` and hashes one deterministic, source-only
reachable-symbol projection rooted at document enumeration, document
fingerprinting, sentence/document candidate detection, and candidate folding.
The projection resolves lexical globals through the allowlisted auditor and
`validation_utils` modules, fails closed on missing, duplicate, malformed,
syntactically invalid, or unknown reachable symbols, and binds only the selected
`root_tutorial_density_min_words` member of the shared threshold map. Canonical
behavior AST excludes comments and docstrings. The already-evaluated Reference
and role contract models are projected by value, so their module initializers do
not recursively pull Core contract loading, validation, or documentation
rendering into Root currentness. Unreachable report writers, release-manifest
validators, Core hash utilities, other `validation_utils` code, and unused
thresholds are excluded rather than whole-file hashed. Stable repository
identities do not depend on a temporary module load name, Git state, wall-clock
evaluation timestamps, or a generated report. The global document-set fingerprint lets a
removed document be classified conservatively with the detector fingerprint
instead of treating a missing per-document hash as proof of a source rewrite.

The initial bootstrap has `previous: null`. Its existing dispositions use
`first_observed.status: unknown-pre-baseline`; therefore additions, removals, and
age are reported as null or unknown, never as historical zero. A current
bootstrap does not block authoring, but it is not formal-release-ready and
proves no pre-baseline history. When dispositions are current and resolved but
the bootstrap snapshot is stale, record an authoring-only refresh:

```text
python3 scripts/audit-skill-content.py --gate authoring \
  --refresh-root-disposition-bootstrap <reviewer> <rationale>
```

This option is mutually exclusive with release identity, date, and every formal
change-review flag. It requires `previous: null`, a bootstrap `current` without
release identity or formal `change_reviews`, a material live delta, and a
specific reviewer rationale. Stale or unresolved disposition entries and no-op
refreshes fail closed. Each version-1 refresh record binds prior/current state,
document, detector, candidate, and disposition fingerprints plus the minimal
sorted added IDs, removed prior entries, and prior overrides. Validation
reconstructs the complete chain backward from `current`, then verifies its
forward state links. The snapshot preserves the initial
`bootstrap_refresh_origin_state_fingerprint` and increments the closed
`bootstrap_refresh_review_count`; the count must match the list and the
reconstructed terminal state must match the origin. Deleted, reordered,
duplicated, overlapping, non-minimal, forged, or first-observed-rewriting
deltas fail.

Bootstrap-refresh review schema 1 has an immutable core-state hash projection
whose embedded snapshot schema is always 3, regardless of whether the physical
snapshot is schema 3 or 4. Base and chained fingerprints therefore remain
identical across the physical migration. A newly appended schema-1 review uses
the preserved chain tail and does not rewrite earlier objects. A future change
to hashed core fields requires a new refresh-review schema and an explicit
bridge; schema 1 must never be reinterpreted through the current physical
snapshot constant.

The origin, count, and chained hashes verify internal consistency and local
mutation of the tracked closed contract. These hashes are unkeyed; they do not
claim to resist an actor who coherently rewrites every evidence field. Review
still depends on the provenance of the reviewed tracked configuration.

Bootstrap refresh evidence is authoring evidence only. It never satisfies a
formal change review. The first formal release retains the complete bootstrap
chain, origin, and count in `previous`. Release `current` writes an empty chain,
null origin, and zero count; the next
release naturally evicts it with the bounded prior snapshot. To assign the required release identity and
roll the bounded snapshots after the Root source and detector are frozen, run:

```text
python3 scripts/audit-skill-content.py --gate formal-release \
  --record-root-disposition-release <release-id> \
  --released-on YYYY-MM-DD \
  [--change-review <candidate-id> <reviewer> <rationale>]... \
  [--source-replacement-review \
    <prior-id> <new-id>[,<new-id>...] <reviewer> <rationale>]... \
  [--source-removal-review \
    <prior-id> <reviewer> <rationale>]... \
  [--source-detector-replacement-review \
    <prior-id> <new-id>[,<new-id>...] <reviewer> <rationale>]... \
  [--source-detector-removal-review \
    <prior-id> <reviewer> <rationale>]...
```

Release dates are non-decreasing and cannot be in the future. A same-day
rollover is valid only when its release ID is different from every release ID
still present in the bounded current/previous snapshot chain; the chain order,
not a fabricated timestamp, records sequencing. Earlier dates, future dates,
and reused IDs fail closed. Same-day known ages are zero days, while inherited
`unknown-pre-baseline` entries remain unknown.

The recorder preserves prior first-observed metadata and marks only newly added
dispositions as first observed in the new release. Source-only removals and
unambiguous same-lineage replacements remain automatic source rewrites. When
one current candidate has multiple eligible source-only priors, repeat
`--source-replacement-review` or `--source-removal-review` until every prior in
that raw ambiguity group is adjudicated. A replacement selects a non-empty,
sorted, unique subset; a removal selects none. Explicit ownership is applied
before automatic inference, every prior has one review, and every successor has
at most one owner. Unselected additions become independent only after the whole
group is reviewed. Partial, unused, cross-lineage, non-added, disposition-
drifting, source-unchanged, detector-changed, or forged source-only reviews fail
closed. These reviews select single-origin provenance; they do not create a
multi-origin merge. Detector-only
removals remain unclassified until the current release snapshot contains an
exact accountable `change_review`; only then are they detector improvements. A
simultaneous source-and-detector change also remains unclassified unless it has
the matching named review. A replacement review selects a non-empty, sorted,
unique subset of current same-lineage additions. Each selected candidate keeps
the prior disposition and first-observed metadata. Unselected additions are
independent new dispositions first observed in the current release. A removal
review selects no replacements and remains valid even when the same-lineage
eligibility pool contains unrelated additions. Accepted dual-change reviews
enter `source_rewrites` while retaining their dual classification and reviewer.
A removal explained by neither source nor detector remains unclassified.

Every snapshot review uses the discriminated classifications
`disposition-change`, `detector-improvement`, `source-replacement`,
`source-removal`,
`source-and-detector-replacement`, or `source-and-detector-removal`. The recorder
derives the eligibility lineage, selected replacement IDs, prior/current document
fingerprints, and prior/current detector fingerprints; the CLI cannot report
those evidence values. Validation recomputes the exact evidence against the prior
snapshot and current source. Unknown, non-added, cross-lineage, duplicate,
multiply bound, unused, generic, stale, wrongly classified, or
disposition-drifting reviews fail closed. One prior may select multiple new
candidates, but one new candidate may bind only one prior. Repeated source-only
reviews adjudicate competing ownership; they never imply a many-prior merge.
The same prior ID cannot appear across review flags.
Post-bootstrap pending,
stale, invalid, or unclassified lifecycle state blocks formal release. The
recorder may consume a stale current snapshot, but only freshness is relaxed:
schema, duplicate, date, and review validation still fail closed. None of these
release requirements redefine Development Affected selection or the local Full
Regression authoring sub-gate.

Both recorders parse and hash one exact byte sequence for the complete
configuration. The managed writer requires that whole-file SHA-256 and the raw
source schema, checks the digest before constructing its bounded lifecycle and
schema-line update, writes and flushes a mode-preserving temporary file, then
checks the target digest again immediately before `os.replace`. A change to any
lifecycle, disposition, semantic application, Reference entry, comment, or
whitespace aborts without overwriting the concurrent bytes and removes the
temporary file. The digest is internal, not a CLI field or serialized review
claim. This optimistic check has a small residual race between the final read
and `os.replace`; eliminating it would require locking or platform-specific
compare-and-swap outside this repository contract. After a mismatch, reload and
recompute the comparison instead of retrying from stale in-memory state.

Root content schema version 7 counts every list item under Foundation
`High-Value Rules`, including nested items. Nesting cannot hide a constraint
from the 3-8 item, two-sentence, or decision-density contracts. Strict Root
validation uses the Foundation registry's explicit content class. A `compact`
root targets 400 words and hard-fails above 500; a `complex` root targets 500
words and hard-fails above 600. Every Foundation root also hard-fails above 900
tokens. Professional roots target 550 words or 850 tokens and hard-fail above
650 words or 1000 tokens. Domain roots target 500 words or 800 tokens and
hard-fail above 600 words or 900 tokens. Exact Registry-generated Targeted
References are excluded from these governed-body counts. A target overage is
`REVIEW_DENSITY`, or `TIGHTEN_BODY` above 90% of its triggered hard limit. A
hard overage is `BLOCK`. Structural hard gates have no exception entry, and
semantic dispositions cannot waive them.

These values remain the content-budget `classification`; they are not a claim
that the complete Skill needs no review. Audit schema 8 retains an independent
`review_state` with this closed precedence:

```text
BLOCK > TIGHTEN_BODY > REVIEW_READABILITY > REVIEW_CONTEXT > KEEP_WITH_ADVISORY > KEEP
```

The row retains every matched `review_reasons` value in the detector-declared
order. Readability is aggregated by Skill owner across the root, description,
and owned References. Context review distinguishes physical `line_count` from
`governed_line_count` and `projection_overhead_lines`; only a canonical
Registry projection can contribute projection overhead. Expert dispositions
remain release evidence and never reduce the deterministic review state.

Foundation registry schema version 6 requires every entry to declare exactly
one `content_class` and a closed-set `required_expertise_tags` list containing
its Foundation group tag. Professional schema 4 and Domain schema 5 require the
same qualification binding; each Domain entry also includes its own domain tag.
The tags are authoring evidence for expert-panel qualification matching and are
not runtime instructions. A `complex` entry must also explain the concrete coupled
decisions that cannot safely be governed as a compact card; a `compact` entry
must not carry a rationale. The class and rationale are authoring governance,
not runtime instructions, so builds validate them fail-closed but do not emit
them into installed Skill bodies or manifests.

`reference_content` schema version 4 preserves literal local-only preface facts
and adds the complete effective Reference Contract v2. Reference type, load
condition, do-not-load condition, required roles, and required outputs resolve
independently from local metadata, one exact
sibling index row, or one exact parent-root link, in that order. Provenance
retains every source path and line. Filenames, section headings, `Max Level`,
mechanically inverted conditions, generic “subject changes the current
decision” text, and fenced examples cannot establish effective metadata.
The collector rejects symlinked or non-regular source documents before reading
them, requires lexical and realpath owner containment, and hashes the current
registries, owner roots, sibling indexes, and registered Reference paths and
content into one deterministic SHA-256 source fingerprint. Consumers recompute
evidence acceptance, priority, selected values, status, and conflicts; report
claims are not accepted as their own proof.

The required default validator fails only structural defects:

- an indexed Reference is missing;
- a non-template Markdown Reference is orphaned from all registries;
- an indexed Reference has no H1;
- a non-template Reference has multiple H1 headings;
- a non-template Reference has an empty heading;
- effective-preface evidence is duplicated, ambiguous, conflicting, malformed,
  crosses its owner, or lets an index inherit a row it manages.

Template assets are allowed to remain unindexed and may contain multiple H1 or
empty placeholder headings. Those exceptions remain visible as reported facts;
a template with no H1 is still invalid.

The strict authoring gates are fixed at 60 lines for a targeted Reference.
The canonical Professional router adds only its independently declared data rows
to a fixed 14-line non-data allowance. That allowance preserves the prior
62-line contract minus its 34 Primary and 14 Domain rows at `1b0892b2`.
The current `load_authoring_router_contract` projection allows 52 Primary and
26 Domain rows, giving 92 lines with the non-data allowance.
`routing_scenarios.py` owns the non-release examples and exact Domain family groups.
Release examples retain their registry authority. Registry and oracle atoms,
family membership, anti-triggers and Markdown rows must agree exactly.
Only top-level rendered Markdown tables supply those rows. Commented, fenced,
indented or quoted content cannot satisfy declarations. Raw HTML containers are
excluded because they can hide otherwise parsed tables; complete comments outside
the required rows remain allowed. Extra, duplicate or missing rows cannot raise
the budget. The collector and routing projections share this pinned parser.
Each row must match its declared table header and actual rendered column count.
Authored cells must equal the parser's cell projection; truncated or padded
columns cannot supply route evidence.
Mode-contract References permit 80 lines, and Gate,
Checklist, or Decision headings permit 15 items. Missing effective reference
type, load condition, and do-not-load condition are also strict gates; literal
local-only coverage remains reported separately. Strict validation runs
`validate-reference-content.py --strict`, and the command must not pass while
any strict count is nonzero.
The resolved effective Reference type selects the 60/80-line budget; the legacy
local/filename advisory kind is used only while effective type remains unresolved.

The same collector reports four semantic candidate families. Malformed
governance fails default validation; selected unresolved families also gate
strict validation:

- `unconditional_absolute_candidate` finds `must`, `mandatory`,
  `non-negotiable`, `always`, `never`, `every`, `all`, and `only` outside
  fenced, example, and negative-example content. Hyphenated forms such as
  `read-only` are not `only` signals. Wrapped Markdown paragraphs and list
  items are evaluated as logical units with physical line ranges. Conditions,
  scoped Reference-loading or `only for/after/with/...` restrictions,
  questions, `not only` idioms, and negative/proof-limit context remain visible
  as downgraded rows.
  Detector-only downgrades additionally cover only: fully covered inline-code or
  exact lexical compounds; cells under the declared exact contextual headers;
  clause-local `prove`/`cover`/`prescribe` limits where every absolute token is
  governed; explicit Agent/Profile permission language; authority language in
  `Boundary record` cells; evidence-closure `Map every ... to ...` or
  `... in scope` rows from checklist/evidence/mode References; and short
  non-action classification fragments under the four declared headers. A mixed
  uncovered token, technical mandate, adjacent unlisted header, non-evidence
  `Map every` instruction, or action sentence remains unresolved.
- `fixed_number_candidate` finds money, time, percent, cost, SLO, and threshold
  values only when the literal is syntactically associated with the unit or
  policy term. Dates, RFC/standard/protocol versions, HTTP status codes,
  algebraic or process identifiers, inline-code spans, and true
  candidate/baseline/benchmark clauses are excluded. Other clauses in the same
  sentence remain eligible for detection.
- `exact_normalized_duplicate_block` groups decision-bearing Markdown blocks
  from at least two indexed Reference paths after normalizing only whitespace,
  case, bullet markers, and the owning Skill name. Blocks require at least
  three nontrivial lines and 36 tokens. Fences, examples, required prefaces,
  indexes, template assets, link-only blocks, and heading-only fragments are
  excluded.
- `templated_block_candidate` groups structural YAML key-path shapes and
  explicit Tool Permission, Handoff, Closure, Evidence, or Output table/field
  schemas across at least two owners. It compares schema structure, not matrix
  meaning, and remains distinct from exact normalized duplication.

Every Reference candidate records a stable ID derived only from its versioned
`source_selector`. Sentence selectors contain owner, finding, canonical path,
semantic section, and rule identity. Group selectors contain finding and a
content-independent structural shape identity. Evidence and normalized content
have separate fingerprints. Text, occurrence-ID, multiplicity, membership, or
normalized-body drift therefore retains the same candidate ID but prevents the
old disposition from applying and reports `needs-confirmation`. A selector
change creates a new identity. Line numbers remain display evidence only.
Duplicate groups preserve multiplicity while excluding line movement from
membership evidence. The schema-version 8 block reconciles detector-downgraded,
untriaged, needs-confirmation, rewrite, resolved, unresolved,
priority, group, occurrence, and token counts.
The schema-version 8 object also carries the exact closed
`reference-semantic-detector-contract-v1` object
`{contract_version, algorithm, value}`. Its value hashes the reachable closure
of the pure Reference candidate entrypoint, including sentence parsing,
absolute/fixed-number rules, duplicate/template rules, behavior constants, and
their selected thresholds. Unreachable reporting, lifecycle, and release
utilities do not perturb it. The object, detector contract, summary, candidate,
occurrence, disposition contract, disposition entry, and nested evidence shapes
are closed; unknown fields and legacy aliases fail default validation.

`config/skill-content-exceptions.yaml` remains the single governance file. Its
versioned schema-3 `reference_semantic_dispositions` entries name stable
candidate identity and selector,
skill owner, P0/P1/P2 priority, one of `rewrite`, `valid-contextual-rule`,
`false-positive`, or `time-bounded-exception`, accountable evidence, mitigation,
review date, and a record fingerprint protecting config integrity. Only time-bounded exceptions may carry a future ISO
`review_after`; all other dispositions require null. `rewrite` remains
unresolved; the other three dispositions resolve the candidate. Evidence drift
is a same-ID `needs-confirmation` state and never reuses the old decision.
Identity, selector, record-integrity, duplicate, malformed, ambiguous migration,
and expired-exception failures reject the active migration all-or-nothing.
Exactly 19 unmatched historical records are retained under
`semantic_disposition_legacy_evidence` with immutable commit/config/audit/
attestation anchors; they are provenance only and never apply or resolve a
candidate. Strict validation requires zero
unresolved fixed numbers, templated groups, and P0/P1 unconditional absolutes;
exact duplicate groups and non-family P2 rewrites are non-blocking advisories.

`config/professionalism-release-review.yaml` separately binds formal content
review, not semantic dispositions. Schema 5 contains independent readability
and professional-completeness attestations. Each attestation points to its own
kind-specific decision. Readability has one schema-2 packet and exactly three
ballots. Professional Completeness formal evidence is schema 3: a decision
binds its packet, machine-derived fresh/carry plan, current fresh immutable
discovery/request/final capsule chains and ballots, and every carried target's
direct fresh-origin evidence.
Readability schema-2 evidence binds exactly the current target-authority
manifest, Readability detector contract, and Actionability detector contract,
plus every density, readability, or weak front-loaded-action target. Root,
Reference, audit-summary, and report-presentation drift do not independently
change that three-key currentness binding. Its packet independently replays the
detector over the current closed source-selector inventory and binds each full
canonical sentence to its logical document-part context and exact source span.
Ballots decide every finding exactly once; any nested tightening derives each reviewer
document disposition before the document two-of-three majority. Professional
completeness schema-3 evidence binds
all 204 non-Control Skill packages, including complete root and indexed
Reference content, Registry responsibility and expertise contracts, source
anchors, examined failure and omission candidates, independently derived
adjacency evidence, and proof limits. Adjacency evidence embeds the complete
catalog ranking while requiring every Registry-declared relationship, every
source-declared relationship, overall Top 5, positive per-signal Top 2, and
rank-independent negative-route conflict. The `contiguous-phrase-v2` matcher
requires a common ordered pair of significant tokens within one Registry
entry. Generic or short tokens and line boundaries break a pair; it cannot
combine distant qualifiers such as runtime `user` and `artifact` provenance.
An exact single-token match remains valid only when each whole entry contains
that one significant token, such as `diff`. Every genuine conflict remains
required even below the overall or per-signal rank cutoffs. Registry declarations
and source declarations remain separate. Source declarations are directional
from target to candidate. They come only from the bound Root and indexed
References. The selector accepts exact inline-code Skill IDs only in imperative
route or handoff sentences and routing, owner, risk-gate, verification, or
handoff table cells. It excludes frontmatter, fenced code, example, history,
background, and generated Layer 3 sections. Unknown and self relationships
fail closed. Current selector v4 derives each target's bound from its required
union plus 13 retrieval slots, capped at the other catalog packages.
The union includes every modifier the target consumes, each explicit source
relation, and each recomputed negative-route conflict. The 13 slots preserve
Top 5 plus Top 2 for four signals. Both `layer3_candidates` and `used_by`
establish the consumer-to-modifier relationship. The reviewer sees both ends
in discovery. Reviewing a consumer requires the modifier's material. A modifier's
reviewer receives the consumer's material when a separate selection reason
requires it or the reviewer requests it from the ranking.
An embedded declaration cannot grant itself authority.
The formula is fingerprinted; observed fan-out is not a global review contract.
The catalog bound remains `floor(3500 * package_count / 162)`, currently 4385.
Historical selector v3 required full material in both directions. Historical
selector v2 retains its 57-target limit and prior fingerprints.
Each required candidate carries canonical selection reasons. A
reviewer may request another ranked candidate only after inspecting the
discovery capsule. The immutable candidate request records its discovery reason,
exact ranking evidence, and candidate-material fingerprint; an empty request is
also explicit. The final review capsule binds the discovery and request SHA-256
values and adds the requested package's complete source. A ballot binds only
that final capsule and must anchor both packages; it may not omit a required
candidate. Required and added review counts remain separate in the derived
decision evidence.

The exact r11 cap-50 packet and exact r14 selector-v1 packet remain auditable
through review-ID, packet-SHA-256, and old-contract-fingerprint allowlists.
Their adapters are invocation-local comparison views. They do not rewrite
artifact bytes or authorize a generic legacy selector bypass.

Schema-2 ranking and registered earlier schema-3 contracts retain their
`phrase-aware-v1` token-set comparison for historical audit. The preceding
schema-3 contract also retains its conservative material bindings. Its old
contract fingerprint cannot authorize current evidence, carry, or Formal
Release. Changing the negative-route contract requires all 204 packages fresh.
Relabeling old ranking metadata as the new version fails validation.

Schema-3 source grounding is stricter than the historical schema-2 structural
overlap check. Non-defect criterion, failure-mode, and omission evidence quotes
an anchor-local non-generic bigram; non-defect adjacency rationales quote one
from each package. Defect evidence has only the closed relaxed threshold in the
panel contract. Phrases never cross lines or anchors, and an extreme shared
generic token in the lexical stream also breaks phrase adjacency. An extreme
shared source-free template combined with low grounding fails validation.

Readability uses three independent senior reviewers with unique voter, agent,
and role identities; each ballot covers every target and cannot abstain. A
Professional Completeness fresh reviewer pool uses round-wide unique voter and agent
IDs and non-empty capsule-bound ballot subsets. For every fresh Skill, the aggregator must derive
exactly two domain reviewers whose closed-set expertise tags cover that target
and one reviewer whose only panel-axis tag is
`skill-reference-architecture`; the packet contains no reviewer pre-assignment
table. It decides each ordinary criterion independently by two-of-three,
retains the overall ballot majority, rationales, and dissent as audit evidence
only, and records artifact paths and SHA-256 values. Defects distributed across
different ordinary criteria do not combine into a correction. Any qualified domain-reviewer defect on
professional correctness, erroneous rules, material omissions, failure modes,
boundary conditions, or verification methods changes the final disposition to
`unresolved-professional-disagreement`, regardless of an accepting majority.
Schema 3 has no arbitration or override. Maintainers do not choose or override
the result. Schema 1 and schema 2 Professional decisions remain auditable but
cannot satisfy formal release or authorize carry. Earlier schema-3 review
contract fingerprints are likewise bounded historical evidence and cannot
authorize currentness, promotion, Formal Release, or carry. Exact carry requires an
unchanged review-visible binding and a direct depth-zero fresh origin; an
all-carry round has no reviewer pool, ballots, capsule-chain artifacts, or input
bytes. Professional carry is self-contained: each carried target binds exact
`origin_review_id`, `origin_commit`, `origin_verdict_digest`, and
authenticated compact vote fingerprints;
formal validation never requires a predecessor file or round chain. Formal
Fresh `origin_commit` is the clean, stable `HEAD` at which the validated
decision and current package, review, and dependency bindings are projected
into the attestation. It is not the reviewer-execution commit, decision-file
creation commit, later promotion commit, or fixed-artifact commit. Attestation
generation checks that `HEAD` and the nonignored tree remain unchanged and
clean through the projection write boundary. Carry preserves that direct fresh
origin commit; a later fixed-artifact commit does not rewrite it.
Formal readiness requires current contract/plan/bindings/provenance and recomputed
cost. Formal readiness requires zero `tracked-tightening`, unresolved
`detector-false-positive`, or `rewrite-required` readability decisions, zero
professional corrections, and zero unresolved professional disagreements
across 204 packages. Static qualification claims prove declared tag coverage,
not real-world identity, credentials, or experience.

Professional currentness is built by `professional_review_bindings()` from two
separate bindings. `content_fingerprint` binds the complete raw Root and indexed
Reference records, Registry authority, Reference authority, and required
expertise. It is provenance, artifact-integrity, tamper, and debug evidence; it
never selects fresh versus carry. `package_material_binding` instead hashes the
`professional-commonmark-material-projection-v4` result from
`professional_candidate_currentness_projection()`.

That currentness projection consumes structured authority directly. It includes
the exact package identity and layer, owned Root and indexed-Reference paths,
required expertise, and the complete normalized `registry_authority` row. The
Registry row therefore covers responsibility and role support, trigger and
anti-trigger signals, required inputs and outputs, escalation and boundary
signals, Layer 3 candidates, `used_by`, `task_routable`, routing authority, and
any other validated row field without reconstructing those facts from prose.
Its compatibility `responsibility_contract` is derived from that row and must
match it. The separate ordered `reference_authority` projection is produced
from Reference Contract v2 and preserves each Reference identity plus `type`,
`load_when`, `do_not_load_when`, `required_by`, and `required_output`. Its paths
must match the complete indexed Reference material set.

`professional_markdown_currentness_projection()` uses
`markdown-it-py==4.2.0` with `mdurl==0.1.2`, the `commonmark` preset, HTML token
recognition enabled, and linkify, typographer, and automatic breaks disabled.
The table rule is enabled only so tables can be recognized and rejected. Both
distribution versions are verified at execution; a missing or different
version fails closed without a fallback parser. The projection is not a
natural-language equivalence parser and does not add repository-specific prose
grammar.

The closed block-token subset is document, paragraph, heading with level,
blockquote, unordered list and list item with nesting and order, fenced code
with info and content, distinct indented code, and thematic break. The closed
inline-token subset is whitespace-aware text and softbreak fragments, distinct
hardbreak, emphasis or strong children without their presentation decoration,
inline code, direct links, images, and CommonMark autolinks. It preserves
lexical text, case, punctuation, word order, heading level, block and inline
type, order and nesting, code content, inline boundary whitespace, and exact
parser-produced link and image attributes. Unicode NFC, LF line endings,
horizontal whitespace and soft wrapping within the same parsed inline region,
emphasis or strong decoration, unordered-list marker spelling, heading marker
style, fence marker style, and thematic-break marker style are presentation.
Frontmatter remains a separate closed adapter: only exact column-zero `---`
delimiters and simple `name` or `description` scalar fields are accepted.

The parser first authenticates source-marker comments. Only exact, root-level,
single-line marker HTML tokens are removed; comments inside code, inline
comments, indented comments, and ordinary HTML remain material. The normalized
body is parsed again after removal. Ordered lists, GFM tables, raw HTML,
reference definitions or reference-style links, unknown or plugin tokens, and
unexpected token attributes, metadata, or nesting make the whole body one
`opaque-document`. That opaque value preserves every normalized character after
authenticated marker removal, including horizontal and blank-line whitespace
and the final newline. A spelling change, equivalent wording substitution,
prose compression, or any other possibly semantic change therefore changes the
material projection and requires affected review; Professional source must not
be rewritten to fit the projection.

`professional_adjacency_review_binding()` binds required candidate IDs, all
Registry neighbor IDs, and the selection-contract version. A consumer joining
or leaving therefore reopens the modifier's review even if the reviewer never
requested that consumer's material. `review_unit_binding` combines the target material,
that adjacency, and direct required-candidate material bindings. When a package
material projection changes, `plan_exact_professional_carry_forward()` marks
that target `target-material-changed`; targets that directly required it become
fresh through `required-candidate-material-changed`. Candidates authenticated
as reviewer-added by the prior decision use the same one-hop comparison and
produce `reviewer-added-candidate-material-changed`. Fresh status itself is not
propagated, so a dependent's dependent and unrelated packages carry when their
own review unit is unchanged. A raw `content_fingerprint` change with an
unchanged conservative projection also carries.

Only a `review_contract_fingerprint` change makes every existing package fresh
from a currentness-contract change, with `review-contract-changed`; absence of a
usable prior baseline separately requires bootstrap review. An attestation made
current under an earlier Professional review contract becomes stale,
historical-only evidence. It cannot authorize carry, promotion, currentness, or
Formal Release, and current and prior evidence remain separate until a fresh
review replaces the fixed attestation.

`package_fingerprint` is schema-2 and historical compatibility-only evidence;
it is not a current schema-3 target, decision, or carry field. Current schema-3
packet targets have one `review_binding` containing
`package_material_binding`, direct `dependency_material_bindings`, and the
single `review_unit_binding`. Raw material-record `sha256` values remain
provenance and integrity evidence. Decisions retain that review-unit binding
and the packet/ballot artifact chain, but no package or review-binding aliases.
Compact storage keeps one top-level
`review_contract_fingerprint`, one shared
`dependency_material_catalog`, and per-Skill package material, review unit,
dependency IDs, votes, result, expertise, and direct-origin provenance. It has
no `source_fingerprints`, per-finding dependency map, or duplicated origin
material. The tool derives these projections, validates closed fields, and
requires all 204 packages fresh whenever the Professional review contract
changes.

Professional compact schema-2 bytes use the physical
`professional-string-catalog-v1` codec. The schema version, kind, axis, review
ID, decision date, and review-contract fingerprint remain literal routing
fields. Every other string value that occurs at least twice is represented by a
negative reference into one sorted, unique canonical string catalog. This
catalog is serialization only: the shared attestation owner expands it before
the existing semantic and current-authority validation, then requires exact
canonical reprojection. A current Professional schema-2 object without that
codec, an incomplete or unused catalog, a literal eligible value, or an
alternative catalog/reference ordering fails closed. The codec does not change
the Professional review-contract fingerprint or authorize carry. Generation
and promotion rederive the same encoded bytes from the authenticated decision;
after promotion, the tracked artifact SHA-256 and clean `HEAD` bytes remain the
external anchor.

Readability compact storage keeps the
`readability-complete-normalized-binding-manifest-v4` digest as its sole source
authority. Each content or actionability target and each readability finding
stores one tool-generated `readability-normalized-review-unit-binding-v5`
digest over its identity and normalized local authority from that manifest. The
digest excludes
votes and outcomes; the document conclusion remains derived from finding votes.
The top-level `review_artifacts` object retains the packet SHA-256, exactly three
voter-keyed ballot SHA-256 values in voter order, and the decision SHA-256.
Attestation generation and promotion validate those immutable runtime artifacts,
rederive the compact Readability projection from the decision, and require exact
equality before the destination compare-and-swap. A direct compact parser proves
closed shape, current source authority, exact coverage, and internal results; it
does not independently authorize altered conclusions. After promotion, tracked
`HEAD` bytes and the Formal Release manifest content SHA-256 are the external
artifact anchor. Readability evidence created under the prior currentness,
manifest, or review-unit contract requires a fresh review and cannot authorize
currentness or Formal Release; compact storage remains schema 2.

The tracked Expert Panel inventory is exactly
`evals/expert-panel/readability.json`,
`evals/expert-panel/semantic-disposition.json`, and
`evals/expert-panel/professional-completeness.json`. Each file is one current
compact attestation, is at most 4 MiB, and uses replacement, not append. Full
packets, templates, ballots, capsules, decisions, and other review context exist
only under ignored `.rd-skills/expert-panel/<run-id>/`. A complete scene may be
retained as an optional CI or Release artifact outside the tracked tree. Git
history is the audit trail for replaced attestations: there is no keep-last-N,
dated, or `rN` repository archive. Formal release requires all three compact
attestations to be tracked, equal their `HEAD` blobs, clean, and current.
Pending or stale evidence remains non-blocking for `authoring_gate`, but keeps
`release_gate=release-not-ready`. Authoring blockers cannot be waived.

### Professional Review Cost Authority

`src/control-model/core-contracts.json` at
`final_goal_contract.professional_review_cost_fixtures` owns the professional
review cost policy and thresholds. Currentness derives from the measured
204-case inventory, exact-three review invariants, arithmetic and ceilings.
The earlier 188-case distribution records the original calibration only.
Currentness does not compare catalog, material, projection, case or
review-contract hashes with a checked-in cost snapshot.
`reports/professionalism-regression-report.json` is the sole machine-readable
professionalism readiness authority and is derived evidence; it does not own or
override the cost contract.
The measured fixture must satisfy every current ceiling independently of an
accepted panel verdict. A non-current fixture keeps the Professional release
blocker even when all 204 package findings are current and accepted. This
static cost result does not replace the final Core formal gate.

Compact carry planning keeps target eligibility separate from the authenticated
dependency material catalog. A candidate's stale review does not invalidate a
target that reviewed its unchanged material. The target must still pass its own
complete binding and every required or reviewer-added candidate material check.
This applies the existing one-hop rule without changing stored evidence or the
review contract.

When current Root or Reference evidence cannot carry an existing semantic
disposition forward exactly, use the orthogonal `semantic-disposition` panel.
The canonical `prepare` command below forces every current eligible candidate
on both axes into a fresh round. Stale old IDs remain packet provenance, not
voting targets. Every current target receives three independent votes with no
abstention. Build and check an immutable round with:

```text
python3 scripts/expert_panel_review.py prepare --panel-kind semantic-disposition --audit reports/skill-content-audit.json --review-id REVIEW_ID --created-on YYYY-MM-DD --semantic-re-review-axis root --semantic-re-review-axis reference --reviewer VOTER_1 AGENT_1 ROLE_1 EXPERTISE_1 --reviewer VOTER_2 AGENT_2 ROLE_2 EXPERTISE_2 --reviewer VOTER_3 AGENT_3 ROLE_3 EXPERTISE_3 --out .rd-skills/expert-panel/REVIEW_ID/packet.json
python3 scripts/expert_panel_review.py materialize-ballot --packet .rd-skills/expert-panel/REVIEW_ID/packet.json --audit .rd-skills/expert-panel/REVIEW_ID/inputs/skill-content-audit.json --template .rd-skills/expert-panel/REVIEW_ID/ballots/VOTER_1.template.json --template-sha256 TEMPLATE_1_SHA256 --manifest /private/tmp/REVIEW_ID/VOTER_1.manifest.jsonl --manifest-size MANIFEST_1_SIZE --manifest-sha256 MANIFEST_1_SHA256 --stdin-framing raw --out .rd-skills/expert-panel/REVIEW_ID/ballots/VOTER_1.json
python3 scripts/expert_panel_review.py materialize-ballot --packet .rd-skills/expert-panel/REVIEW_ID/packet.json --audit .rd-skills/expert-panel/REVIEW_ID/inputs/skill-content-audit.json --template .rd-skills/expert-panel/REVIEW_ID/ballots/VOTER_2.template.json --template-sha256 TEMPLATE_2_SHA256 --manifest /private/tmp/REVIEW_ID/VOTER_2.manifest.jsonl --manifest-size MANIFEST_2_SIZE --manifest-sha256 MANIFEST_2_SHA256 --stdin-framing raw --out .rd-skills/expert-panel/REVIEW_ID/ballots/VOTER_2.json
python3 scripts/expert_panel_review.py materialize-ballot --packet .rd-skills/expert-panel/REVIEW_ID/packet.json --audit .rd-skills/expert-panel/REVIEW_ID/inputs/skill-content-audit.json --template .rd-skills/expert-panel/REVIEW_ID/ballots/VOTER_3.template.json --template-sha256 TEMPLATE_3_SHA256 --manifest /private/tmp/REVIEW_ID/VOTER_3.manifest.jsonl --manifest-size MANIFEST_3_SIZE --manifest-sha256 MANIFEST_3_SHA256 --stdin-framing raw --out .rd-skills/expert-panel/REVIEW_ID/ballots/VOTER_3.json
python3 scripts/expert_panel_review.py validate --packet .rd-skills/expert-panel/REVIEW_ID/packet.json --audit .rd-skills/expert-panel/REVIEW_ID/inputs/skill-content-audit.json --ballot .rd-skills/expert-panel/REVIEW_ID/ballots/VOTER_1.json
python3 scripts/expert_panel_review.py validate --packet .rd-skills/expert-panel/REVIEW_ID/packet.json --audit .rd-skills/expert-panel/REVIEW_ID/inputs/skill-content-audit.json --ballot .rd-skills/expert-panel/REVIEW_ID/ballots/VOTER_2.json
python3 scripts/expert_panel_review.py validate --packet .rd-skills/expert-panel/REVIEW_ID/packet.json --audit .rd-skills/expert-panel/REVIEW_ID/inputs/skill-content-audit.json --ballot .rd-skills/expert-panel/REVIEW_ID/ballots/VOTER_3.json
python3 scripts/expert_panel_review.py aggregate --packet .rd-skills/expert-panel/REVIEW_ID/packet.json --audit .rd-skills/expert-panel/REVIEW_ID/inputs/skill-content-audit.json --ballot .rd-skills/expert-panel/REVIEW_ID/ballots/VOTER_1.json --ballot .rd-skills/expert-panel/REVIEW_ID/ballots/VOTER_2.json --ballot .rd-skills/expert-panel/REVIEW_ID/ballots/VOTER_3.json --decided-on YYYY-MM-DD --record-dir .rd-skills/expert-panel/REVIEW_ID/panel
python3 scripts/expert_panel_review.py attest --panel-kind semantic-disposition --review-id REVIEW_ID --decision .rd-skills/expert-panel/REVIEW_ID/panel/decision.json --audit .rd-skills/expert-panel/REVIEW_ID/inputs/skill-content-audit.json --out .rd-skills/expert-panel/REVIEW_ID/attestation.json
```

`prepare` atomically creates the copied audit and exactly the three unfilled,
create-once templates named by `VOTER_1`, `VOTER_2`, and `VOTER_3`; do not run
`template` afterward. Each independent reviewer writes only its assigned
manifest outside the repository. The task agent records that manifest's exact
size and SHA-256 and uses `materialize-ballot` to create the canonical ballot.
The majority record preserves all three rationales. It never writes semantic
disposition entries; in particular, a `rewrite` majority requires a source
edit. This panel is authoring lifecycle evidence only and cannot satisfy either
formal readability or professional-completeness attestation.

The audit derives its schema-1 `semantic_disposition_application` sidecar from
the canonical fixed `evals/expert-panel/semantic-disposition.json` attestation
and its exact bytes. Applied policy remains in the existing Root and Reference
disposition entries in `config/skill-content-exceptions.yaml`. After a real
majority decision, update those entries from the reviewed result and regenerate
the canonical audit; the panel CLI does not apply them. Compact validation
authenticates the three-vote result and source binding without requiring
runtime files from the tracked tree. Every non-`rewrite` target's current
`(axis, candidate_id)` disposition entry must match the majority exactly.
A `rewrite` target stays incomplete while
the old candidate exists; completion requires the old candidate and its entry
to disappear without any new eligible candidate or unrelated evidence drift.
Root strict and Reference strict do not consume this binding: they validate
their fresh deterministic collector results. The canonical audit retains the
binding as its application sidecar. Core Principles runs the audit producer
with `--gate authoring`; its authoring outcomes remain deterministic-content
checks, while its formal-only outcome requires both
`gate_status.formal_release.status=pass` and
`semantic_disposition_application.status=current`. Professionalism likewise
keeps a stale application out of authoring blockers, but preserves its exact
error as a release blocker and limitation; `--require-expert-content-review`
then exits non-zero. The binding records provenance only; Root and Reference
disposition entries remain the single source of truth for applied governance.

The packet retains four closed source fingerprints: Root and Reference candidate
manifests plus the two reachable-behavior detector contracts. Currentness
rechecks both semantic detectors, the complete eligible candidate ID set,
stable identity and its separate current evidence, and every review target and
exact carry-forward set. Governance-only fields are excluded from candidate
evidence. Reference `priority` is also excluded because the disposition entry
selects it. Same-ID text, occurrence, membership, normalized-content, or local
context drift reopens that target as `needs-confirmation`; selector drift is an
identity replacement. Neither path can silently apply old evidence.
Raw and detector-downgraded candidate counts remain review-time provenance;
their churn does not invalidate a round when the detector and complete eligible
candidate set and evidence remain unchanged.

Historical Semantic schema-1 artifacts remain readable only for audit and
strict reprojection. They cannot authorize currentness, application, promotion,
carry, or Formal Release. Current Semantic evidence uses artifact schema 2 and
compact storage schema 2; detector or candidate-binding drift fails closed.

## Layer Rules

- Control content owns dispatch, scheduling, progress, review/repair routing, and closure only.
- Professional content owns complete engineering judgment for one task type.
- Foundation content solves one reusable high-value engineering decision.
- Domain content solves one domain-specific invariant or failure problem.
- A targeted reference owns decision depth only when its load trigger selects it.

An acceptable enhancement helps the selected agent answer all six professional
judgment questions:

1. What should I inspect now?
2. Which owner and invariant control this decision?
3. What is the smallest correct design?
4. Which failure mode is easy to miss?
5. When must I stop or escalate?
6. What observable evidence completes the task?

Place each rule in its single owning layer or triggered reference. Do not copy
the same rule across layers, preload catalogs, create roles for thinking
dimensions, or add private protocol fields. Add guidance only when it changes a
concrete decision, prevents a costly failure, improves defect discovery,
shortens a critical path, or unblocks downstream work. General background stays
outside the loaded Skill path. Apply the existing [Professional
standard](skill_authoring_standard/PROFESSIONAL_SKILL_AUTHORING_STANDARD.md),
[Foundation standard](skill_authoring_standard/FOUNDATION_CAPABILITY_AUTHORING_STANDARD.md),
and [Domain standard](skill_authoring_standard/DOMAIN_EXTENSION_AUTHORING_STANDARD.md)
for layer-specific form; this document owns cross-layer placement. [Quality
Model](QUALITY_MODEL.md) and [Benchmarks](BENCHMARKS.md) own evidence
interpretation and proof limits.

Before adding a Skill, place new knowledge in this strict order:

1. an existing Targeted Reference;
2. an existing Foundation or Domain Skill;
3. an existing Professional Skill;
4. a new Professional Skill.

New frameworks, libraries, protocols, platform sub-capabilities, scenarios, and
gotchas default to one of the first three owners. They do not justify a new
Host-visible Skill. Add a Professional Skill only when the capability owns a
stable, independent Primary Route and a distinct task boundary that cannot be
owned coherently by an existing Professional Skill.

Foundation is a capability-modifier layer and Domain is `modifier-only`.
Neither becomes a Runtime top-level Skill. Layer 3 selection is an ordered unique list for the current engineering need.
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
prior context or authorize silently dropping required knowledge. Each
Professional Skill includes the role prompts it supports and loads only
needed Layer 3 items and Targeted References from its own package. Main
selects one Primary Professional per coordinated assignment. An explicitly
assigned worker preserves that route and scope without rerunning global
routing.
Multi-role Professional Skills declare role-neutral inputs once and
role-specific inputs through `required_inputs_by_role`; analysis cannot require
a future diff, and review cannot be dispatched without an actual diff or named
artifact appropriate to its mode.
They also declare role-specific outputs through `output_contract_by_role` while
keeping `output_contract` as the common union exposed by discovery surfaces.
Role-labelled output blocks must match their own role and cannot be swapped.

## Validation

Root and Reference strict validation always uses fresh source:

```bash
python3 scripts/validate-skills.py
python3 scripts/validate-capabilities.py
python3 scripts/validate-domain-extensions.py
python3 scripts/validate-skill-body-links.py
python3 scripts/validate-skill-content-size.py
python3 scripts/audit-skill-content.py --gate authoring
python3 scripts/validate-reference-content.py --strict
python3 scripts/validate-root-content.py --strict
```

These focused entrypoints remain available for diagnosed failures. They do not
replace Development Affected, local Full Regression, or the complete Core
Formal Release gate:

| Consumer | Authoring | Formal release |
| --- | --- | --- |
| Standalone content audit | `python3 scripts/audit-skill-content.py --gate authoring` | `python3 scripts/audit-skill-content.py --gate formal-release` |
| Core Principles | `python3 scripts/eval-core-principles.py --gate authoring` | `python3 scripts/eval-core-principles.py --gate formal-release` |
| Standalone professionalism diagnostic | `python3 scripts/validate-professionalism-regression.py --strict` | `python3 scripts/validate-professionalism-regression.py --strict --require-expert-content-review` |

Core's audit producer always uses the authoring audit invocation and evaluates
the retained sidecar only through its formal-only outcome. Run a standalone
producer only to diagnose a verified Core failure; a second unchanged producer
pass is not additional evidence. Running Core starts its declared producer
graph and refreshes the audit report.

Size and actionable-duplication findings are review signals, but required
decision content must not be removed merely to meet a line count. Raw shared
lines remain visible; only Targeted Reference policy lines are excluded from
actionable duplication. Move low-frequency depth, tighten repetition, and
preserve every layer-specific decision and proof contract.

The professionalism regression authority consumes both `reference_content`
and `root_content`, recomputes each source fingerprint from the current tree,
and rejects stale tracked audit evidence.
`reference_content_summary.strict_ready` and
`strict_ready_basis=reference-strict-v4` are Reference-only fields. Reference
structural readiness covers inventory,
effective-preface, size, and decision-item gates; Root structural readiness
covers the strict Foundation root budget and decision-density contract.

Reference and Root semantic triage are reported independently from structural
readiness. Triage is complete only when no candidate is unclassified and every
configured disposition is valid and applied. `rewrite` counts as triaged but not
resolved. Scoped strict blockers and incomplete triage enter the authoring gate.
Top-level `content_readiness` schema 10 publishes Reference, Root, both expert
axes, and aggregate views. Readability and professional completeness remain
independent disclosures and do not redefine the authoring gate. Formal release
requires both axes and the exact Semantic application binding to be current.
Readability covers every current
`REVIEW_DENSITY`, `TIGHTEN_BODY`, and readability advisory target. Professional
completeness covers all 204 non-Control packages. Neither panel can override an
authoring blocker. The complete release check is
`python3 scripts/eval-core-principles.py --gate formal-release`; its aggregate
`professionalism-formal-release-ready` outcome requires the producer process to
pass and the sole JSON authority to report `release_gate=release-ready`.
`scripts/validate-professionalism-regression.py` is the only producer of
`reports/professionalism-regression-report.json`; Core Principles owns the
complete ordered freshness run against current Root, Reference, coverage, and
default release-review inputs. Productization validates that saved JSON's
closed schema, internal semantics, blockers, gates, and expert bindings without
rerunning the producer. Formal-release orchestration writes schema-4
professionalism/Core JSON and Markdown projections under
`.rd-skills/formal-release/<captured-head>/reports/`. That ignored scene is
bound to the captured `HEAD` and validated locally; Markdown is not a readiness
authority, and Core authoring refreshes only tracked ordinary JSON.

Canonical fixed-attestation paths, not Readability or Professional policy
config, select Expert Panel evidence; the formal target remains all 204
non-Control packages. Formal release requires a current Semantic application
bound to the exact fixed-attestation bytes. Reuse all three compact attestations
while their strict current validators pass; replace an axis only after source,
detector, binding, or review-contract drift. Prior attestations remain auditable
through Git history only. These fixed attestations do not prove that the final
local formal gate passed.
