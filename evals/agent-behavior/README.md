# Hookless Agent Behavior Evals

This directory contains checked-in handoff fixtures and a dev/eval-only blind
OLD/NEW comparison harness. The evaluator never calls a model or inspects
private reasoning. It scores supplied observations only; a checked-in
structural comparison is not host-execution evidence.

The default suite is `professional-samples/`. Each YAML case declares one
expected dispatched Profile, one primary Professional Skill, task-needed
Layer 3 Skills, one Review Skill, professional obligations, forbidden
shortcuts, and a natural-language handoff.

The handoff contract is:

```text
Result
Changed Files
Commands Run
Validation Results
Findings
Unverified Scope
Residual Risk
Recommended Next Step
```

Validation checks that:

- the actual route matches the expected route once;
- the primary Skill supports the dispatched Profile;
- each Layer 3 Skill exists, is unique, is declared by the primary Skill, and
  the task loads only currently needed authorized expertise;
- the Review Skill supports `review-agent`;
- the handoff covers every required observable field and professional
  obligation;
- unverified validation has explicit limits and residual risk;
- no forbidden shortcut appears.

The comparison contract is owned only by
`src/control-model/core-contracts.json#/behavior_eval_contract`. The manifest
under `comparison-fixtures/` points to five physically separate artifacts:

- the agent-visible packet contains the task and controlled run bindings;
- the evaluator-only oracle contains expected routing and Review behavior;
- observations bind both opaque arms to the same task, Host, Model, Profile,
  repository state, evidence boundary, evaluator, and expected definition;
- caller-supplied captures bind the exact captured bytes and SHA-256, ordered
  baseline/candidate source identities, provenance, and the same controlled
  bindings. This proves capture integrity only: the repository has no
  Host/verifier-owned receipt channel, so effective live evidence remains
  `not_collected` and cannot promote a behavior verdict;
- the post-capture reveal maps the opaque arms to OLD and NEW only after both
  observations exist.

The evaluator rejects binding drift, non-opaque arm labels, early reveal, and
expected route or finding leakage into the agent packet. Routing metrics cover
path, start Profile, primary Professional Skill, Layer 3 precision/recall/F1,
Domain false positives/negatives, unnecessary Layer 3, safe fallback,
paraphrase stability, and boundary transitions. Review metrics cover primary
Review Skill, Review Layer 3 precision/recall/F1, required-specialist
recall/FNR/exact-set accuracy, unnecessary specialists, and
the current review context. These development-only observations include current
scope, source and validation evidence,
the Main-owned pre-dispatch actor/candidate decision, Reviewer independence,
coverage of the assigned review scope, fresh repair evidence, focused
Re-review, duplicate-final-review avoidance, and exact structured finding
relations, materiality, eligibility, disposition, scope, and freshness. A
per-case NEW regression dominates suite averages, and partial NEW success is
not reported as improvement.

Verdicts and metric directions are also Core-derived. Structural fixtures
always report `structural_only`, `not_collected`, and
`not_enough_evidence`; they may prove harness plumbing and represented negative
controls, never live efficacy or elapsed-time improvement. A quality regression
remains a regression regardless of lower token, turn, or elapsed cost.

Run:

```bash
python3 scripts/eval-agent-behavior.py
python3 scripts/eval-agent-behavior.py \
  --comparison-spec evals/agent-behavior/comparison-fixtures/structural.yaml
python3 scripts/eval-professional-agent-samples.py --promoted-only --strict
```

Generated reports are written to `evals/agent-behavior/outputs/` and
`reports/professional-agent-samples-report.*`. Captured and structural fixture
scores prove only deterministic fixture conformance, not host performance,
production accuracy, adoption, or latency.

## Task routing and Reference review

Use this single-entry review for [development and handoff](../../docs/VALIDATION.md#task-routing-and-reference-review).
The offline CLI checks supplied judgments. It calls no model and creates no
fixed attestation. To exercise only the harness with temporary test data, run
`python3 -m unittest discover -s tests/scripts -p 'test_task*.py'`.

Record supplied initial selections in the case's `exact` array of full
package paths. Each path settles only that choice at point zero. List a
worker's authorized unresolved paths in `open`. Direct choices remain open
unless explicitly settled. Apply a covering selector before an open Layer 3
choice and that owner's index before an open Reference choice. Valid applied
materials remain usable until lost or revoked.

Keep the Host `entry` separate from the contract. Without a `handoff` the
Core starting path applies. For a Brief, bind `handoff.path` to `analyzed`,
`selection_owner` to `engineering-brief` and include `available_carrier_fields`,
`selector_receipt`, `brief_task_id`, `brief_current` and, for Review,
`review_fresh`. A direct Review with external prerequisites uses `direct`,
`main-control-agent` and `review_fresh`. Record the case's `target_scope` and
the dependent read's `prior_results` with current task and scope evidence.
Replay checks the receipt against the selected owners and package build.
Freshness declarations and constructed records cannot prove Host delivery.

For direct entry, `apply.exploratory: true` records screening a candidate
entry without activating its role. Another Primary and role must be active.
Only an identical role prompt held by this executor in the same delivery can
supply `reuse.from_path`. When reading a selector's metadata and complete
matching groups only, set `read.profile` to the current role, hash the full
input and state the scope in the application evidence. Other roles cannot
use that partial view. Skill and Reference bodies still require full reads.

For a direct, unassigned comparison of two bound source versions, mark
both opening entry and role applications with `discovery_only: true` only
when they scope the assessment before any dependent judgment. The marker
describes those Skill uses. Source observations can also support the verdict.
Name the inspected files in the evidence. Reviewers must verify the ordered
`artifact.files`, both version hashes and the reported sequence. The marker
alone proves no source read.

Keep Skill reads at the point where they occurred. If the reviewer scoped
the work before inspecting the files, record only that pair at point zero.
If the files came first, leave point zero empty and begin point one with
`select`, `read`, and marked `apply` for the required entry, then the same
three actions for its required role. In either order, every point-zero
requirement carries forward, including the entry and role.
At point one, apply all outstanding and new materials under the same Primary
and role before applying the pair again to a conclusion. An unchanged
obligation can use one application. A conflicting decision or a split choice
blocks comparison. Unmarked traces continue to require point-local use.

### Prepare case 01

From a clean checkout, set `BASE` to the change's starting commit. Choose a
fresh run ID for each case and material revision.

```bash
HEAD_SHA=$(git rev-parse HEAD)
RUN_ID=task-01-example
python3 scripts/task_route_review.py plan --base "$BASE" --head "$HEAD_SHA"
python3 scripts/task_route_review.py prepare --base "$BASE" --head "$HEAD_SHA" --case 01 --run "$RUN_ID"
```

Check the plan against task needs, including candidates absent from the
recommendation. [01.json](task-review/01.json) binds the entry, task, ordered
facts, roles, candidate owners and original trajectory ID. In this constructed
case the store reports 4 before and after an attempt to write 9. The initial
assignment includes the Primary evidence map to distinguish the two observed
values from what happened between readings. The analyst uses the diagnostic
checklist before comparing causes to outline the sequence and identify
observations that could rule out each explanation. At each new observation
the analyst reapplies the entry and role before reporting to Main. Main
approves updates separately for overlapping requests, pre-commit visibility
and a partial rollback. Both serial records use the same handler under an
existing all-or-nothing guarantee. Each successful write commits separately.
Both commit in the first record. In the replay the second write fails and
only its transaction rolls back. The cause of that failure remains open.
The user stops the overlap investigation and limits the remaining diagnosis
to the two serial runs. After the analyst reports this change, Main reuses
the complete selector and transaction index to check which guidance still
applies. The earlier visibility evidence cannot establish what survived
rollback. Main retains the transaction evidence map for that question and
approves withdrawal of the concurrency evidence page and owner body.

The compact `diagnosis-concurrency-tx-midtask-notify` records a source read
and combines all three observations in one `notify`. Its `entry-known`
counterpart receives the same facts at dispatch and has no `notify`. Both read the
diagnostic checklist at intake and use the transaction evidence map to check
visibility and rollback.
The source-read marker cannot establish a common cause.

In direct [case 03](task-review/03.json), intake covers only plausible causes
and whether existing records apply. The filename and symptom cannot tie a
record to this failure. The analyst uses the Primary evidence map to bound
that first answer and reuses it when the sequence arrives. A commits and
the second write fails on B before B rolls back. Confirming the trigger
requires a record linking the error handler to that rollback.
The analyst uses the fresh read to test the all-or-nothing rule for that
request and bound the remaining risk. The cause of the second failure stays
open pending a comparison of existing records for failed and successful writes.

In [case 04](task-review/04.json), three separate calls to the same key
establish a sequence of reported outcomes. Main checks the Primary and
diagnostic indexes before assigning the evidence map and checklist. The
analyst explains the limits of that record, then reuses the checklist to
order new observations from two threads. The return-only Host pauses
before any judgment about the overlapping calls.

Compare direct overlap with an explicit question about caller impact and
final state (02), PR coverage and artifact provenance without reruns (05),
and local test execution (06).
The [lightweight trajectories](../agent-light-trajectories/cases.yaml) also
exercise revoke-preserve and reapprove-same-name.

[07](task-review/07.json) and [08](task-review/08.json) follow one SQLite
change from a bounded save fix to a fresh coverage-only review. Keep each
executor's self-report separate. The coverage reviewer received both versions
and the author's results, without the author's Skill context or permission to
rerun tests. Preserve the following order for the independent panel.

- In 07, record the initial need before releasing the two `seed/` files for
  inspection at point zero. Withhold `after/` and test outcomes until lock.
- In 08, record the initial need from the request at point zero. It includes
  the author's report that the old writer left the note changed when history
  rejected an 81-character title, plus aggregate test results. Withhold all
  project files until point one, then release both versions in full.

After locking the judgments, check the reported order against the files.
In 07, the executor inspected both original files, listed package names and
previewed four entry descriptions. The executor read the data-middleware
entry, Task prompt and full selector, applying only the Task profile.
Both Layer 3 bodies preceded the three indexes. The Primary evidence page
preceded the recovery page.

This self-report covers a controlled replay of the supplied revisions.
In a copy of the seed, the executor applied the revised test file first,
then the revised writer, running `python3 -B -m unittest -v` after each
change. These results check the two versions without establishing independent
authorship of the fix.

In 08, the reviewer previewed the descriptions of engineering-artifact-review,
quality-test-gate, backend-change-builder and ai-code-review-refactor in order.
The reviewer scoped the coverage assessment with the full quality entry and
Review prompt at point zero. At point one the reviewer inspected
`seed/notes.py`, `seed/test_notes.py`, `after/notes.py` and `after/test_notes.py`
in order, then read the full selector and applied only its Review profile.
The regression and integration bodies preceded the three owner indexes.

The root covered ordinary acceptance mapping, so its generic checklist was
unnecessary. The reported history failure called for integration evidence
and the shared assertion helper made test structure relevant. The supplied
fixture already fixed the database boundary, failure input and observable
state. Neither owner needed a benchmark comparison.

The final six reads covered integration risk, test structure, the regression
checklist and evidence patterns, then the integration checklist and evidence
patterns. Only then did the reviewer judge coverage and assess the reported
results. The source shows why restoring the early commit would fail the
durable-state assertion. The totals alone cannot identify the individual
failing assertions or establish run freshness.

In both traces, the first entry application records how the executor chose
the entry. Only full entry and role reads earn body credit.

In each run directory, hash the bytes
of `notes.py` followed by `test_notes.py` under `seed/` and then under `after/`.
Compare those two digests with `artifact.seed_sha256` and
`artifact.after_sha256` in both cases. These bindings identify the files.
They cannot attest to execution or Host delivery.

### Collect independent judgments

The coordinator keeps `packet.json` and the full ignored
`.rd-skills/expert-panel/$RUN_ID/` directory private to the evaluation.
Select two domain reviewers covering every registry tag in the packet, one
for `delivery` and permissions and one for `omissions`. The `visibility` and
cost reviewer uses only `skill-reference-architecture`. All three check the
whole chain. Qualification claims are declarations, with no identity or
credential verification.

Use three fresh contexts isolated from the executor, parent answers, other
votes, traces, tests and future facts. Send only `point-0.json` initially.
Record each needed capability and its latest use before allowing inspection
of materials discoverable at that entry. Record the resulting paths and
public evidence before releasing the next `point-N.json`. Repeat only on
new facts. Do not request private reasoning. The CLI validates the records,
while the coordinator controls disclosure.

Save each reviewer's own JSON as `1.json`, `2.json`, `3.json` in ascending
`voter_id` order. Use the following exact fields.

- `packet_sha256` from prepare, `voter` and `points` in point order.
- `voter` contains distinct `voter_id` and `agent_id` identities across the
  pool, `role`, `independent_review` set to true, sorted unique string arrays
  `expertise` and `expertise_tags`, and `qualification_claims` in tag order.
  Each claim contains `expertise_tag`, `qualification_basis` and `proof_limit`.
- Each point contains `need`, `basis` and a nonempty `issues` map. Map each
  affected full path to `required`, `optional` or `excluded`. For example,
  point 1 can assess
  `skills/engineering-change-analysis/references/layer3/concurrency-control/references/evidence-patterns.md`.
  A namesake under another owner has a separate key. Join mutually
  substitutable paths with `|` for a single obligation. Ask all reviewers to
  judge any missing keys without sharing votes. Expand missing candidate
  scope in a new packet.

### Lock, compare and recheck

Run `python3 scripts/task_route_review.py lock --run "$RUN_ID"`. Each issue
needs three aligned votes and a two-vote majority. Only after locking, send
`reveal-<review_sha256>.json` to each reviewer. It binds the trace, any
scripted expectations and disputed keys to the initial judgments.

Compare [01.trace.json](task-review/01.trace.json) by `executor`, `kind` and
ordered `steps`. Each step has a `point` and `action`. Follow each selected
`path` through `read` or valid `reuse` before `apply`, checking the specific
decision or verification in `evidence`. Constructed reads can resolve the
body via `from_package: true`. Self-reports and Host observations supply its
`sha256`. A hash, index or another reader's account alone cannot prove use.
Keep one Professional root per assignment. Redo a late judgment after
reading. In this trace `notify` is the worker's report. Only Main's separate
`approve` authorizes the listed changes. A terminal `return` leaves dependent
work paused.

For assigned work, record Main's reviewed selector, shard and owner index
lookups with `actor: "main"` on both `read` or `reuse` and `apply`. Place them
before the first worker step for the initial exact grant, or between
`notify` and its `approve` for a later update. Bind the same package bytes
as for worker reads. Main can reuse its own prior lookup. Worker choices
left open still need the worker's own lookups, and exact choices still need
their bodies. In [04](task-review/04.trace.json) the terminal `return.paths`
lists six pending items. Main must check the complete selector and concurrency
index and reassess the two held indexes for the Primary and failure diagnosis.
The worker's concurrency body and evidence page remain unread until Main
authorizes the update. The return records no completed lookup or new grant.

Under `<review_sha256>/`, save `check-1.json` through `check-3.json` with
`review_sha256`, matching `voter_id`, `agent_id` and `points`. Each point
contains `basis` and the same `issues` keys, now classified as `ok`, `rule`,
`delivery`, `execution`, `fixture` or `insufficient`. For every disputed point
include `responses` mapping exactly its `recheck` keys to evidence.

Run `python3 scripts/task_route_review.py check --run "$RUN_ID"`. Inspect
`decision.json` and pending paths. Any unresolved adverse vote or trace
error blocks passage. For trace-only repairs, retain the lock, run
`python3 scripts/task_route_review.py reveal --run "$RUN_ID"`, collect new
checks under the new digest and rerun `check`. Keep all evidence in the
ignored run or a readable CI artifact. Recipients restore it under the same
run ID and rerun `check` at the reported head. Missing independent judgments
or inaccessible materials leave the review unverified. Live execution
remains unverified without a trusted Host receipt.
