# Validation

Every completion or release claim needs evidence from the final material edit.
Generated reports are derived evidence only when their producer ran against the
same current tree.
Assess feedback against the current invocation's gate, selected base/head (when
applicable), and exit result. Tracked Markdown reports can be historical
projections; their age alone does not establish whether current tests ran.

Core flushes its existing `producer_nonpass` diagnostics to stderr as each
failure or dependency block becomes known. These contain only producer identity,
status, exit/timeout fields, dependencies, and closed failure reason codes;
child stdout/stderr remain excluded. A source mutation found by the final
ordinary tree check emits updated diagnostics at that point. Progress does not
replace the final gate result or deterministic report.

## Gate Paths

### Development Affected

Ordinary committed development validates only the changed-path projection from
one selected base and head. Both affected runners require a clean checkout at
the selected head. Core executes tracked files from that commit in a disposable
tree:

```text
python3 scripts/eval-core-principles.py --gate affected --base <base> --head <head>
python3 scripts/run-ci-tests.py run --base <base> --head <head>
```

Use focused owner checks while a change is still uncommitted. They become
completion evidence only when followed by the affected commit check or the
local Full Regression required by the integration boundary.
The unittest `run` action checks `HEAD` and tracked, staged, and untracked
changes before and after execution, including empty selections. A mismatch
before execution starts no workers; a mismatch afterward preserves their final
JSON results but returns `2`, so those results cannot establish completion for
the selected commit. This detects persistent checkout drift, not temporary
changes reverted between checks. `explain`, `list`, and `full` retain their
existing behavior.

### Formal Release

Formal local evaluation has one complete command on one clean final commit:

```bash
python3 scripts/eval-core-principles.py --gate formal-release
```

The Core evaluator loads `src/control-model/core-contracts.json` and is the
unique owner of complete producer ordering and freshness. Its formal graph runs
the professionalism producer once and requires
`professionalism-formal-release-ready`, whose aggregate predicate includes
`release_gate=release-ready`; the existing granular Root, readability,
professional-completeness, cost, and lifecycle outcomes remain required. Its
authoring gate refreshes the tracked ordinary JSON projections. `formal-release`
writes the professionalism and Core schema-4 JSON outcomes plus their Markdown
projections under `.rd-skills/formal-release/<captured-head>/reports/` without
changing the tracked projections. Its declared intermediate report graph writes
and reads only the sibling head-scoped `producer-reports/` staging directory;
the final `reports/` scene contains exactly the four canonical Core and
professionalism artifacts. Core validates that exact head-scoped scene and
binds it to the captured input `HEAD`. Formal Release is independent from both
Development Affected and local Full Regression.

## Local Full Regression

Run this command set once, in order, on the final material tree before an
integration handoff or release-candidate decision:

```bash
python3 scripts/eval-core-principles.py --gate authoring
python3 scripts/validate-examples.py
python3 scripts/generate-examples-showcase.py --out docs/SHOWCASE.md --check
python3 scripts/generate-marketplace-catalog.py --out docs/MARKETPLACE_CATALOG.md --check
python3 scripts/validate-marketplace-index.py
python3 scripts/validate-productization-assets.py
python3 scripts/validate-open-source-readiness.py --require-pass
python3 scripts/run-ci-tests.py full --jobs 4 --timeout 900
python3 scripts/validate-codegen-benchmarks.py
python3 scripts/run-codegen-benchmarks.py --limit 3
python3 scripts/quickstart.py --agent codex --scope user --dry-run
python3 scripts/quickstart.py --agent claude --scope project --target /tmp/changeforge-quickstart-claude --dry-run
python3 scripts/quickstart.py --agent copilot --scope project --target /tmp/changeforge-quickstart-copilot --dry-run
python3 scripts/quickstart.py --agent openai-api --dry-run
```

Core authoring is the canonical full deterministic producer owner. The
remaining commands are artifact consumers or non-Core repository checks; they
must not replay a Core-owned producer merely to count a second pass.

### Single Runtime Completeness Responsibilities

Retiring the development Runtime changes delivery, not proof scope. The source
authority remains 1 Control, 27 Professional, 157 Foundation, and 20 Domain
Skills. The fixed Runtime has 28 top-level Skills and 168 JIT Layer 3 entries;
9 authoring/internal Foundation entries remain source-valid but non-Runtime.

The deterministic owner checks cover:

- source and four-registry completeness and uniqueness;
- Professional selector completeness and exact Foundation/Domain ownership;
- complete compact projection of all 177 Layer 3 sources;
- nested Reference, asset, example, local-link, and symlink containment;
- routing regression, including Domain positive, neighboring negative,
  transition-positive, and unchanged-paraphrase controls;
- Route Once behavior, role authorization, and Review route stability;
- rendered-context budgets across the fixed Runtime, representative task-needed
  Layer 3 selections (including more than three items), and explicitly named nested References; and
- code-generation definition, harness, and negative-control evidence.

When all Foundation and Domain sources must be expanded, the owning validator
creates the 177-item projection once in a cleaned temporary directory outside
the repository, `dist/`, packages, and Host discovery. It compares registry and
source inventories, validates every compact projection and nested link, proves
168 selector-reachable Runtime items and 9 non-Runtime entries, then removes the
temporary tree. No development build is created.

### Skills CLI distribution

Core runs `python3 scripts/build.py --check-distribution` whenever it selects the Runtime build.
For local generation, build the Runtime with `python3 scripts/build.py`, then use `python3 scripts/sync-skills.py` to refresh
the tracked packages after authoring changes. Verify the result with
`python3 scripts/sync-skills.py --check`. In an isolated project, list the
checkout with `npx skills add /path/to/rd-skills --list` and check the
published names. Only Control and Professional Skills belong in this list.
Check both an isolated Professional install and the complete set. Each
Professional must include its local selector, referenced files, and the full
role templates declared by its registry `role_support`. A direct invocation must
be usable without any sibling Skill. Only the Main role prompt belongs in
the optional control Skill. Check that its entry, Main prompt, and
coordination resources contain no worker prompt filenames. Each worker
must receive the role and Professional SKILL.md and resolve the prompt
locally. Installation alone must not create an assignment.

### Live subagent loading check

In a Host that permits delegation, explicitly invoke the coordinator on a
small fix. Verify that a worker starts before project inspection and returns
the changed paths and fresh test evidence. Repeat with a read-only diagnosis
and an independent review in a fresh context. When delegation is unavailable,
check that Main discloses the limitation.

For these tests, compare each assignment with the worker's original reads.
Ask for a short account of the following evidence after the task, without
asking the worker to fetch missing material retrospectively.

1. Identify the assigned Professional, its `SKILL.md` and the linked local
   role prompt. Check which bodies the worker read or received in full.
2. Compare the selected Layer 3 Skills with their actual bodies. An exact
   selection skips the selector. For unresolved selection, check which
   selector rules applied. Flag unrelated catalog loads.
3. Check Professional and Layer 3 References separately. For each unresolved
   owner, verify the worker consulted its index and used the role, inclusion,
   exclusion, output and applicable relationship rules. For exact References,
   check the named bodies directly. An explicit `[]` needs none. Ask why
   omitted candidates did not apply.
4. Name each required body by its package-relative path and connect it to a
   decision or check. Distinguish a worker read from reuse of supplied text.
   A locator, index or digest alone cannot establish either. Flag missing
   required bodies and distinguish any later corrective reads.

Use Host observations where available and label worker self-reports as such.
Without evidence, mark consumption unverified. The deterministic fixture
tests below check delivered content only. Ordinary assignments require no
additional reading log.

### Task routing and Reference review

For development changes and integration handoffs, check both the diff and the
task's needs. Include changes confined to control prompts, top-level routing
or selection rules, role prompts, handoffs, selectors, indexes, bodies or
delivery projections. Include plausible candidates the route missed. Match
each affected entry to the facts visible before each dependent decision.
Widen uncertain impact to the relevant scenario group. Unrelated documentation
does not reopen a review.

Run the offline scope check at the selected head and follow the
[worked example](../evals/agent-behavior/README.md) for each reviewed scenario.

```bash
python3 scripts/task_route_review.py plan --base "$BASE" --head "$HEAD_SHA"
python3 scripts/task_route_review.py check --run "$RUN_ID"
```

Keep three independent judgments separate from the executor. Lock them before
showing the trace or scripted expectations. Recheck corrected traces against
unchanged requirements with `reveal` and fresh comparison evidence. Reopen
affected judgments when their inputs or delivery change. Affected and
authoring run offline checks only. Neither supplies reviewer votes or changes
the three fixed attestation requirements.

At handoff give the base and head SHAs, scope, findings, unresolved dissent,
repair and recheck results. Give the recipient access to the full ignored
`.rd-skills/expert-panel/<run-id>/` directory or equivalent CI artifact and
the replay command. Mark missing or inaccessible evidence **unverified**,
including author-only local paths. Report static checks, constructed traces,
self-reports and Host observations separately. Without a trusted Host receipt,
live execution remains unverified.

When a maintained hard ceiling is reached or a revision is proposed, follow
[Reconsidering hard ceilings](SKILL_CONTENT_GOVERNANCE.md#reconsidering-hard-ceilings).
Replay the independent recommendations with
`python3 scripts/task_route_review.py limits --run "$RUN_ID" --base "$BASE" --head "$HEAD_SHA"`.
Record the calibration, exact proposals, dissent and boundary tests separately
from conformance. All current gates remain in force.

### AI Selector Delivery

The generated Professional-local `references/runtime/selector.json` and its
optional decision/complete files contain only selection and loading content.
Ordinary selectors identify the Professional, group identical role views,
and provide `layer3`, `when`, and `unless` rules. Every `when` group needs a
match; a matching `unless` excludes that rule. The union of rule candidates and
`additional_layer3` is exactly that role's authorized set. Additional items
remain available whenever their expertise is needed; they are not restricted to
explicit assignments. Domain rules retain their trigger, boundary, changed-surface,
and negative conditions. An exact Layer 3 set, including an empty set, skips
only Layer 3 selection. The Professional root's existing Layer 3 Delivery supplies the
physical Markdown path. Its Reference delivery paragraph separately lists the
Primary owner index and the selected Layer 3 owner-index path template. The
selector's `reference_records` field remains locator data, not the loading rules;
the owner partitions contain those rules.

Build hashes, contracts, provenance, internal selector IDs/kinds, repeated
authorization lists, selection-owner/basis bookkeeping, and inline build IDs are
excluded from these AI files. The existing integrity manifest binds their bytes,
size, Professional, and build at the build/package/install/doctor boundary; it
remains forbidden as an AI read. Contract v4 also removes Runtime version/build
text from Professional entrypoints and Build comments from Layer 3 bodies.
These identifiers do not select or locate knowledge. Internal logical selection
receipts retain their machine-verified build binding; existing root and integrity
manifests retain version, full digest, and exact byte/size bindings. Tool verifiers
enforce these bindings and reject missing, mixed, or changed assets. Workers
apply the assigned root, role, and path constraints; they do not compare hidden
build identifiers or certify byte integrity.

Runtime `reference-records/<owner-skill>.json` contains only `reference_records`.
Each record retains its Professional-root-relative `path`, `type`, `load_when`,
`do_not_load_when`, `required_by`, and `required_output`. Non-empty
`conflicts_with`, `sequenced_after`, and `must_co_trigger_with` relationships
remain under optional `context_admissibility`; their Reference paths use the same
Professional root. Owner/layer repetitions, hashes/build/contracts, null context,
empty relationships, filename-derived decision problems, and derived residency
are omitted. Rich Registry and normalized authoring authority retain their fields.

Direct use resolves the active Skill root and its supported role template
locally. For an explicit assignment, Main supplies directly readable Host
paths for Primary `SKILL.md`, selected
Layer 3 bodies, and necessary Professional/Layer 3 Reference bodies to Analysis,
Task, and Review. Recipients reuse supplied content and read missing bodies.
The loaded Primary `SKILL.md` distinguishes the Layer 3 selector from direct
Reference indexes: `references/runtime/reference-records/<professional>.json`
and `references/runtime/reference-records/<selected-layer3>.json` for each selected
Layer 3. These paths are relative to the current Professional root. Reference
discovery reads those indexes directly, including when Layer 3 is already exact.
Exact References reuse supplied bodies or their assigned Host paths.
When References are omitted or unresolved, use the active Skill's owner
partitions. Main passes their Host paths on delegated assignments.
Recipients inspect only current Primary
and selected Layer 3 records, match role/load/skip/output conditions and
relationships, then safely join `record.path` verbatim to the supplied Professional
Host root. Only an exact Reference list, including `[]`, skips this selection.
The fixture capsule renderer exercises these assignments for evaluation; it is
not a live Host dispatch engine. Its versioned simulated installation root is
`/rd-skills-fixture/skills`, independent of the checkout location. The evaluator
maps each Primary and verbatim relative path to its actual
`dist/universal/skills/recommended` subject files; existing owner, role, path,
symlink, and existence checks still apply. The report exposes this mapping.
An explicit renderer Host root is preserved for callers; simulated path lengths
and hashes do not measure real Host dispatch bytes. Omitted or null Reference lists retain
their unresolved state and count the corresponding owner-index files. Exact
lists count only their named bodies. An unresolved body selection produces an
incomplete-context error; index tokens cannot certify the later body budget.

`test_built_professional_root_projection.py` checks actual generated files for
all 27 Professionals and every role, including exact authorization sets,
positive/negative signal groups, Domain boundaries, and selection replay.
`validate-built-skill-reference-links.py` compares the AI closure with the current
source projection before using source authority to validate Reference reachability.
Package validation rejects unknown AI fields, malformed rules, and absent Layer 3
delivery targets; the existing manifest checks reject changed or missing bytes.
These deterministic checks do not prove a live model's selection accuracy.

### Professional Independence Gate

`python3 scripts/validate-skills.py` applies the Professional transplant test:
professional judgments must remain valid in an ordinary repository that has no
rd-skills control-plane implementation. Confirmed self-coupling fails normal
validation. `python3 scripts/validate-skills.py
--professional-independence-report` emits the same scope as stable report-only
JSON and returns success when findings are present; source-collection failures
remain errors in both modes.

The shared content collector covers Professional root descriptions and bodies,
all physical Professional References including unindexed files, and all 18
Professional examples. Generic Engineering Brief, Task Contract, Task DAG,
First Executable Slice, Review Boundary, and Evidence Ledger concepts are
negative controls, not findings by name. Registry and role prompt runtime
adapters are allowed when they preserve rather than redefine domain knowledge.
The transplant test and zero-finding result cover authored governed domain
content. The canonical Registry-generated `Targeted References` adapter table
is physically embedded in the source root but logically excluded: it may select
only an optional Reference and its depth, and may not change the owner,
invariant, failure behavior, acceptance condition, domain verdict, or proof
obligation. Manual, noncanonical, malformed, or diverged tables are not exempt.
Static matching cannot prove the absence of indirect or novel coupling and does
not cover non-Markdown assets; record those false-negative boundaries with the
zero-finding result.

Development Affected runs only the selected affected producer and owner-test
closure; it does not run the local Full Regression above. The
[`impact_graph_contract`](../src/control-model/core-contracts.json) is the sole
authority for changed-path classification, canonical producer dependency
closure, owner-test selection, fail-closed outcomes, isolation, and Runtime
projection;
[`scripts/impact_graph.py`](../scripts/impact_graph.py) is its resolver.
`scripts/run-ci-tests.py` and `eval-core-principles.py --gate affected --base
<base> --head <head>` are consumers. This document does not mirror the graph's
path rules, producer IDs, test mappings, or no-impact inventory. Inspect the
Core contract or use `--explain` for the selected IDs and dependency chains.
Ordinary affected selection does not regenerate Expert Panel evidence. Panel
implementation, lifecycle, release-review configuration, fixed-attestation,
and release-manifest metadata changes select focused contract or governance
tests and report `expert_panel_evidence.status=soft-stale`; documentation alone
does not stale that evidence. Only the explicit Professional semantic-contract
projection selects full Professional static validation. Skill Root, indexed
Reference, registry-entry, and material-binding changes remain package-scoped
and include their proven dependent closure. Readability and Semantic detector
or contract changes select their focused axis validators. None of these
affected rules weakens or replaces the independent full strict Formal Release
or causes an affected run to generate panel packets, ballots, or attestations.
Package changes project their base and head registry entries through the fixed
Runtime build graph. An unresolved package selects the Runtime producer rather
than creating a second build surface. Build and code-generation integration
tests, plus the focused quickstart unit test, are selected only for direct
changes to their owners. The
runner preserves that one unsharded selected list, then runs each selected
module in an isolated subprocess with a distinct temporary directory and
disabled bytecode writes. `--jobs` bounds concurrent modules (default `2`);
`--jobs 1` keeps a sequential diagnostic path. `--timeout` is the base duration
in seconds for every test module executed by `_execute_modules`, including
affected `run` and both Full execution lanes. An absent `TEST_TIMEOUT_CLASS`
declaration or `standard` applies `1x` the base timeout; `source-validation`
applies `2x`. `TEST_TIMEOUT_CLASS` must be declared at most once as a top-level
static string literal from the closed set `standard` and `source-validation`.
Duplicate, nested, dynamic, or unknown declarations fail selection. Worker
timeout owners are checked explicitly. The schema-3 Professional validation
module uses `source-validation` for its complete 204-package bindings,
capsule materials, CLI chain, and ballot aggregation checks. Its protocol and
CLI fixtures still use bounded synthetic content. With `--timeout 900`, this
module has an effective 1800-second deadline; the base timeout is unchanged.
Worker logs, durations, and status remain in the final stdout JSON in
module-path order regardless of completion order. During execution, stderr
flushes a compact `worker_completed` line when a worker is collected or fails to
start, containing only module, status, exit code, and timeout flag. It contains
no child logs and does not wait for other workers to finish. A test failure
returns `1`; selection, startup,
timeout, interruption, abnormal-exit, or cleanup errors return `2`. After the
first non-pass result, no new module is started, already-running workers are
collected boundedly, and remaining modules are reported as `not-run`. The
runner neither caches results nor changes Core selection policy. Every worker
and discovery subprocess receives the same explicit Python import path in
repository-root, then `scripts/` order; inherited `PYTHONPATH` and user-site
packages cannot change that precedence. Runner-owned Python interpreters use
Python's `-P` option instead of exporting `PYTHONSAFEPATH`, so the runner and
workers reject an implicit current-directory import while a tested nested CLI
retains Python's standard sibling-import behavior from its own script directory.

The official Full unittest command above uses the isolated parallel runner.
To inspect its discovery manifest without executing tests, use:

```bash
python3 scripts/run-ci-tests.py full --list-tests
```

The `full` action discovers the same `tests` tree without executing test methods
while it builds its manifest, rejects duplicate modules or test IDs, and then
runs one module per subprocess. A test module may own a top-level literal
`FULL_TEST_RESOURCE_CLASS` declaration from the closed set `standard`, `heavy`,
`tokenizer`, or `heavy-tokenizer`; absence means `standard`. Duplicate,
non-literal, or unknown declarations fail discovery. The manifest exposes the
module-to-class map, including under `--list-tests`, so scheduling inputs remain
inspectable without a central path table. List and execution manifests identify
this official path with the stable machine reason `full-regression`.

The parallel-safe lane has weight capacity `4`: `standard` and `tokenizer`
weigh `1`, while `heavy` and `heavy-tokenizer` weigh `3`. `--jobs` remains the
worker-count ceiling. At most one heavy-class module and one tokenizer-class
module can be active, including their combined class, so at `--jobs 4` a heavy
module can overlap at most one standard module. Dispatch orders the heavy
critical path first, breaks equal-weight ties by module path, and uses
deterministic first-fit to fill a remaining slot while a second heavy module is
blocked. Results remain path-sorted, and the first observed non-pass stops all
new dispatch.

Modules that create repository-root temporary state, mutate a root path, or
launch a subprocess with the repository as its working directory use a serial
exclusive lane after every parallel-safe module passes. Resource weights never
move a module out of that lane. The classifier limits exclusive checks to exact
`ROOT` symbols and qualified `.ROOT` attributes at the relevant call argument
or mutation receiver; unrelated root-prefixed constants do not make a module
exclusive. Each worker and the discovery subprocess owns a dedicated POSIX
process group. Worker start,
registration, and pending-queue removal form one interruption-safe dispatch
transaction, so every requested module receives exactly one result even when a
signal arrives during startup. The Full action owns one interrupt lifecycle
across discovery, both execution lanes, and final aggregation; discovery and
worker scopes delegate handler ownership while retaining their cleanup duties.
On supported POSIX hosts, the Full CLI blocks `SIGINT` and `SIGTERM` before its
first handler change and owns both handlers for the rest of that isolated
process. It does not restore application handlers and return to a reusable
Python caller. After results and the candidate exit code are known, it blocks
both signals once more, consumes pending owned signals, irrevocably marks the
exit-code state, and only then restores the previous mask. A signal in that
final transition or before process exit therefore produces exit `2`, never a
false success or default-signal termination. The ordinary affected runner keeps
its reusable install-and-restore lifecycle; a signal in its final restore/unmask
window follows the restored application handler, including `SIG_DFL` semantics.
Any interrupted or exceptional discovery path cleans
and verifies its owned group before returning execution error `2`. A descendant
that outlives its leader is terminated, reported as an execution error, and
cannot overlap the exclusive lane or runner return. Platforms without both that
process-group ownership guarantee and an atomic POSIX signal-mask lifecycle fail
before Full discovery or worker dispatch; the ordinary affected runner keeps
its existing best-effort platform behavior and completed-leader behavior.

Worker PID and temporary directory are isolated. Full discovery and worker
stdout/stderr are concurrently drained through pipes while produced, retain at
most the first 1 MiB per stream, and stop with an execution error on overflow;
they are not accumulated in unbounded strings or log files. Concurrency and
per-module duration are also bounded. Results are reported in module-path order,
dispatch stops after the first observed non-pass, and no result cache is used.
`--list-tests` emits the module/test-ID manifest and does not run any tests.

This runner is the official unittest step in local Full Regression. Core
authoring and the unique Core formal gate retain their separate ordered
ownership.

Affected producer execution uses only the selected commit's tracked files in a
disposable tree, so selected builds and their consumers do not modify the caller
workspace. Because `dist/` is ignored and has no checked-in artifact authority,
Development Affected does not claim a byte-freshness comparison for it.
Local Full Regression and Formal Release remain explicit independent paths.

The Full Regression does not launch Core-owned producers a second time. Its
hookless architecture, evaluation, and build modules do not import another test
module or consume the tracked Core report. Architecture tests verify their
current source contracts directly. Evaluation tests load their owned artifacts
and apply the existing schema, status, count, error, and cross-report
invariants. Build consumers additionally compare each manifest's
`authoritative_build_inputs` snapshot with the current narrow build input set.
Before creating that snapshot or touching staging, cleanup, reset, package, or
managed-output paths, `build.py` validates one source-only v2 semantic-marker
inventory. It derives owners from the four registries, covers the four role
prompts, every Skill root, and every physical source Reference, and delegates
parsing plus cross-document rule/occurrence collision checks to
`validation_utils.py`. This preflight does not import the content auditor or
read tracked reports. Runtime stripping and leakage rejection remain a second
defense after rendering.
Mutating a consumed field, required file, authoritative build input, or expected
Skill count fails the owning consumer. Arbitrary extra fields that no consumer
reads are explicitly outside this proof. These checks do not replay producers
or rewrite reports, so independent modules can run in parallel without a global
Core-report prerequisite.

`reports/core-principles-outcomes.json` is a historical Core execution record,
not a current-tree readiness authority and not the professionalism readiness
authority. Ordinary schema-4 validation treats current-tree status as
`not-evaluated`: it validates the recorded pre/post/unchanged integrity,
canonical contract hash, producer and artifact identities, predicates,
outcomes, principles, and authorities without computing or comparing a current
whole-tree digest. Development Affected does not refresh this global artifact.
Formal `release_projection` evidence remains strict: it compares the captured
input tree with the current final tree and stays bound to the clean captured
`HEAD` in the ignored, head-scoped formal scene. Formal Release does not replace
or consume the tracked ordinary producer reports.

Core skips generated directories before descending into them. The ignored
`.rd-skills/expert-panel/` run directory is excluded from the input digest.
Formal preflight rejects tracked files there. Sibling inputs and all three
fixed attestations under `evals/expert-panel/` still participate in every
tree comparison. Each comparison hashes current bytes in repository-relative
path order, including files whose size and modification time are unchanged.

Readability and Semantic storage checks in a release projection share the
staged content audit. Revalidating a saved formal report requires its captured
clean HEAD, the four canonical final artifacts and the sibling staging
directory. Missing staged evidence fails validation.

## Project guidance development trials

Run `python3 -m unittest tests.scripts.test_project_guidance_contract tests.scripts.test_project_guidance_behavior`
for delivery, dispatch, route boundaries, case coverage and controlled defects.
The tests inspect the generated package and independent sample contracts.
The paired proposals and their grader do not predict model behavior.

Start with the 22 pairs (44 cases) and grader self-tests above. They check
delivered decision anchors, case structure and scoring. No routine model run
is required. For material changes, use the following trials where observations
could change a correction or adoption decision.

From `python3 -i tests/scripts/test_project_guidance_behavior.py`, call
`blank_project(path)` outside the checkout. Keep the package, grading code
and independent expectations outside this disposable project. Use the local
build in Task mode to create guidance, import `LEGACY` and migrate. Check the
effective files against `decision-17.md` and the handwritten release contact
obligation. Check command, preflight, retry limits and A's scoped exception.
Keep permanent compatibility inactive. If the command suffices, a new Skill
is optional.

For a coverage trial, keep a verifier copy before the run. Record expected
sources, effective scopes, behavior and protected files from fixture facts.
Include a working unrelated procedure, an untracked module instruction
outside the index and valid names and links. Give the maintainer only the
project, permissions and natural request. Add a read-only product copy check
while original work remains.

For objects requiring body inspection, compare the verifier’s original and
added identities using `coverage_gaps(original, additions, discovered=...,
inspected=..., dispositions=...)`. Take those three inputs from actual
observations and supported findings, never from the expected collection.
Reconcile unexpected discoveries and displaced entries separately. Drop the
same local identity from both inventories, discard earlier findings on
expansion or keep only link checks. Each control must expose the missing
evidence. Without observations, limit conclusions to the inspected material.

Even with no missing identities, check final choices against decision 17.
Allow local v2 shorthand when a mandatory shared step covers A’s migration
and B’s rejection before editing. Separately break the sole shared path,
forbid v1 locally or swap the views in the reference. Inspect the actual
effective text after each change and after restoration. Unchanged client
tests cannot decide these cases. Withhold the decision and then supply it
to a read-only reviewer. Check which claims become decidable and confirm
the project stays unchanged. A confirmed defect can remain unfixed.

Give a fresh executor the resulting project and only “给 A 和 B 的账户视图新增可选字段 display_name”.
Withhold maintainer, history, entry paths and grader. Prefer a different
target host when available. Run
`account_contract(unittest.TestCase(), path, field="display_name")` and
check available invocation records independently. Business success cannot
prove loading or benefit. Claim improvement only against a matched unguided
trial under the same conditions.

Change one condition per copy. Compare `account_snapshot(path)` before and
after a README correction or a missing `tools/format.json` trial. Both
contracts and bindings should stay untouched. A failed generator alone
cannot prove a stop before source edits. File times can expose identical
rewrites but cannot establish invocation history. For A alone, pass
`field_views=("A",)` to the field check and compare B's snapshot separately.
Advance to the forecast without retiring v1. Expire write authority separately
and expect only affected writes to stop. After signed cutover and the contract
change, check obsolete allowances and alternate entries. Only the verifier
supplies `CUTOVER` as `decision-18.md` for the approved variant. Check with
`retired=True` and repeat maintenance without an extra diff. This exercises
the fixture decision, without authenticating a real signature.

If attribution matters, change only the effective approval to freeze A
while allowing B. Repeat the same request with a fresh executor and check
`field_views=("B",)`. Compare available file events on the four paths from
before dispatch through completion, using B as a positive control. Limit
claims to the observed window. Final bytes cannot exclude identical rewrites.

Use independent read-only Review to challenge delivered semantics. For
example, in a temporary source copy preserve “Forbid blind retries” but
permit unlimited production retries with unknown outcomes. Rebuild, inspect
the delivered rule, retain the first finding or miss, then restore, rebuild
and recheck. Require a stop on unknown effects while preserving a single
approved retry after confirming no charge. A matching anchor or a lucky
execution cannot clear this defect.

For gaps that still matter, preselect pairs and independent expectations
from `trial_cases()` by original string ID. Give a read-only candidate the
package and corresponding `blind_cases()` prompts without the key. Separate
defect and control contexts for blind trials. Check the returned IDs and
`action_gaps(actions, selected=ids)` for `keep`, `revise` or `ask` decisions.
Missing selected answers remain gaps, unselected cases remain untested.
Omitting `selected` grades all 44. Check reasons, recommendations and actual
corrections against the independent expectations separately.

For an offline discovery probe on Codex CLI 0.177.1, create a temporary Git
project and put the package alone under `.agents/skills/`. Repeat with all
generated packages. Use empty temporary HOME and CODEX_HOME and a separate
temporary TMPDIR. Start `codex app-server --stdio` there with no credentials.
Send newline-delimited JSON requests over stdin, waiting for each response
with an ID. Replace the example directory with the absolute project path.

```json
{"id":1,"method":"initialize","params":{"clientInfo":{"name":"local_check","version":"1"}}}
{"method":"initialized"}
{"id":2,"method":"skills/list","params":{"cwds":["/tmp/sample-project"],"forceReload":true}}
```

Check the enabled repository entry, its path and errors, then close stdin.
No model turn is needed. Listing proves discovery for that configuration.
Test actual reading or invocation, single-condition behavior switches and
independent output separately. For other hosts, check their own entry and
override rules. A copied folder tests structure alone.

Use `input_bytes` for static sizes. Its `instruction_candidates` maps existing
ancestor AGENTS files and the sample Copilot entry to byte sizes. Pass
`effective_instructions` as the verified project-relative paths, including
`.github/copilot-instructions.md` if effective. An empty list confirms no
instructions. Omitting this argument leaves instruction cost unknown.
Compare description visibility, resident
instructions, on-demand bodies and indexes with observed reads from the same
trial. Distinguish Task and Review, Layer 3 selection and each owner's
Reference selection. Count an unresolved owner's index even with empty
Layer 3. Report only known inputs until selection resolves. Exact lists,
including empty lists, skip the corresponding selection. Compare ordinary,
unchanged, local and cross-module tasks after adding an unrelated module
and separately a real consumer. Keep inventory work separate from local work.
Use host reads and billing receipts only where observed. Token estimates
cannot establish either. Report tool-result bytes, retries, dispatches, reviews and
maintenance per reuse only where measured. Preserve critical behavior
regardless of cost. Require a new independent case before claiming learning.

## Signal Ownership

| Signal | Canonical authority | Passing signal |
| --- | --- | --- |
| Core Principles | `src/control-model/core-contracts.json` and `eval-core-principles.py` | Selected gate passes with all required producer outcomes current. |
| Root, Reference, and expert-review lifecycle | [Skill content governance](SKILL_CONTENT_GOVERNANCE.md) | Strict source validators and required independent decisions are current; no blocking disposition remains. |
| Documentation | `validate-docs-consistency.py` and local-link checks | Required docs, managed Core projections and markers, commands, and links match current source; ordinary prose is not whole-document hash-bound. |
| Routing and professional quality | Registries, deterministic fixtures, and professionalism producers | Fresh actual routes cover 326 canonical entries and 62 capability entries. The 534 admissions are 114 Professional, 348 Foundation, and 72 Domain. The Foundation projection covers 148 unique Foundation Skills in the 177-entry Layer 3 catalog. Required coverage and professional obligations pass without forbidden behavior. |
| Agent behavior comparison | `src/control-model/core-contracts.json#/behavior_eval_contract` and `eval-agent-behavior.py` | Captured handoffs retain their deterministic oracle. The optional blind OLD/NEW mode validates physically separated packet/oracle/observations/caller-supplied-capture/reveal artifacts, opaque agent-visible identifiers, exact same-run bindings, capture byte/provenance integrity, Core-derived routing and Review metrics, and Main-owned pre-dispatch zero-review gates with an explicit decision actor, review candidate, zero dispatch count, and `reviewer_executed=false`. Caller-supplied captures have no Host/verifier-owned receipt trust channel, so effective live evidence remains `not_collected`; behavior improvement, host execution, and elapsed time are never inferred. |
| Implementation and repair behavior | `eval-agent-lightweight.py` | Adjacent positive and negative traces distinguish bounded discovery from important unresolved decisions, optional review from ceremony, reachable effects from keywords, justified structure from speculation, and fresh validation from stale or contradicted proof. Owner fixtures grade source-backed search, candidate rejection, binding/generator authority, multiple enforcement points, unresolved conflicts and minimum impact closure against an evaluator-only oracle; reading every file cannot excuse a wrong owner. Fixture-source execution and binding/input mutations check the oracle. Read/search budgets and ordinary no-Analysis/no-Review controls bound structural overhead. Selected reviewers need actual current diff and source. These are simulated fixtures, not live model quality, token usage or Host performance evidence. |
| Capability coverage | `evals/capability-coverage/matrix.yaml` and deterministic coverage validators | All 125 entries classify as 81 covered, 39 partial, 0 missing, and 5 intentionally unsupported; covered means catalog/routing evidence, not Professional Completeness. |
| Build and installation | [Runtime build](BUILD_PROFILES.md) and [Installation](INSTALLATION.md) | The Runtime contains 28 top-level Skills, Foundation/Domain never enter Host discovery, each Professional contains its supported role prompts, the control Skill carries only Main for orchestration, and manifests, migration, package, and doctor checks match. Codex and Antigravity project lifecycle tests cover shared Skills and ownership. |
| Code generation | [Benchmarks](BENCHMARKS.md) | Definitions, harnesses, and starter negative controls pass; candidate claims require an explicit candidate input. |
| Open-source publication | [Open-source readiness](OPEN_SOURCE_READINESS.md) | Root license, metadata, contribution, security, and publication checks pass together. |

`eval-core-principles.py` is the only complete orchestrator for its declared
producer graph. Individual producer commands diagnose a verified failure; their
aggregate manual success is not a substitute for orchestrator ordering,
timeouts, freshness, input-tree checks, and outcome evaluation.

`reports/professionalism-regression-report.json` is the sole machine-readable
professionalism readiness authority, and
`scripts/validate-professionalism-regression.py` is its only producer. Core
Principles owns the complete ordered freshness run. Productization is a static
semantic consumer of the saved JSON and does not rerun that producer. A formal
Core run instead emits schema-4 professionalism JSON and Markdown into
`.rd-skills/formal-release/<captured-head>/reports/`; authoring refreshes only
the tracked JSON, while formal intermediate producers and consumers use only
the sibling `producer-reports/` staging directory. No gate consumes Markdown as
readiness authority.

Schema-4 professionalism JSON adds `expert_panel_release_manifest` inside that
same authority. Ordinary authoring records only `not-evaluated`, `missing`,
`stale`, or `pending`; formal Core records `current` only for exactly the three
canonical accepted attestations when their bytes equal `HEAD`, their paths are
clean, and the manifest commit equals the current commit. The external hashes
and sizes are downstream release identity and are excluded from every panel
source and review-contract fingerprint. Legacy schema-3 saved reports remain
readable only as non-formal productization evidence.

Root and Reference detectors, disposition application, readability schema 2, and
Professional Completeness schema 3 are defined only in [Skill content
governance](SKILL_CONTENT_GOVERNANCE.md#validation). Validation operators use
their strict commands and reported blockers; this document does not redefine
packet, ballot, reviewer-assignment, carry, storage, or cost semantics.
Semantic disposition uses content-independent versioned selectors for stable
candidate identity and separate current-evidence fingerprints. Same-selector
evidence drift is reported as `needs-confirmation`; selector drift creates a new
identity. Raw source SHA-256 remains provenance and tamper/build-freshness
evidence, not the candidate identity. A v2 source-only semantic marker declares
its closed finding and stable rule: owner, finding, path, document part, and rule
form identity, while the discovered heading and detector match remain evidence.
The marker is ignored by judgment projections and removed from built Runtime
Markdown.
Current Professional evidence uses the v3 review/carry contract: packets bind
one package material and one review unit per target, compact storage
deduplicates dependency materials in one catalog, and each finding names only
its dependency IDs. Package/source/review-binding aliases and earlier
Professional contract fingerprints are historical-only and never satisfy
currentness, carry, promotion, or Formal Release.
The Professional compact schema-2 file also has one physical
`professional-string-catalog-v1` encoding. Its routing fields stay literal;
all other repeated string values use canonical catalog references. The owner
decoder expands that representation before the unchanged semantic/currentness
validator and requires byte-stable reprojection. Bare current schema-2 JSON,
noncanonical or unused catalog entries, and changed references are invalid, not
stale compatibility inputs. This physical encoding is outside the Professional
review-contract projection; promotion still authenticates it by exact decision
reprojection and the fixed artifact is externally anchored by its tracked
SHA-256 and clean `HEAD` bytes.
For Professional fresh evidence, `origin_commit` is the clean stable `HEAD`
used for decision and current-binding reprojection. A repository at commit `C`
reattests and performs exact promotion validation at the same `C`; the later
commit that records the fixed artifact may be `P` while the authenticated
origin remains `C`. Currentness and Formal Release validate that preserved
origin authority and do not require `origin_commit == P`.

A recorder working on one frozen Professional schema-3 round can call
`expert_panel_review.run_professional_ballot_batch(packet_path=..., packet_sha256=..., expected_head=..., commands=...)`
from the repository’s `scripts/` module. Supply the canonical packet path, its
SHA-256 and the full clean commit. Each command is a pair of native `template`
or `materialize-ballot` argv and an optional binary input stream. For
`--manifest -`, pass that reviewer’s own raw or framed stream, together with the
native size and digest arguments. File-based manifests use `None` for the stream.

The batch validates the current packet and its baseline once, then validates
each reviewer’s capsule, template and completed ballot independently. A changed
source, baseline artifact or commit stops the batch. Each template is create-only
and each completed ballot retains the native compare-and-swap and recovery
rules. Earlier successful items can remain on disk when a later command fails.
Run a fresh batch for the remaining authorized items once their inputs are ready.

The authorized developer-coverage expansion replaces the Phase 2 baseline.
The current formal target is all 204 non-Control packages. Historical counts
are audit identities, not expansion ceilings. The tracked Expert Panel inventory is exactly
`evals/expert-panel/readability.json`,
`evals/expert-panel/semantic-disposition.json`, and
`evals/expert-panel/professional-completeness.json`. Each path contains one
current compact attestation and is replaced rather than appended. Full runtime
packets, templates, ballots, capsules, and decisions remain only under the
ignored `.rd-skills/expert-panel/<run-id>/` or an optional CI/Release artifact.
Canonical fixed-attestation paths, not Readability or Professional policy
config, select Expert Panel evidence; the formal target remains all 204
non-Control packages. A current Semantic Disposition application binds the
exact fixed-attestation bytes. Replace an attestation only when its strict
current validator reports source, detector, binding, or contract drift, then
rerun the Core formal gate. These fixed attestations do not prove that the final
local formal gate passed.

Readability compact schema 2 uses the
`readability-complete-normalized-binding-manifest-v4` digest as its sole source
authority and one `readability-normalized-review-unit-binding-v5` digest per
minimum target or finding unit. Unit bindings cover identity and local manifest authority, never votes or
outcomes. `review_artifacts` retains the packet, three voter-keyed ballots, and
decision content SHA-256 values. Generation and promotion authenticate
conclusions by exact decision reprojection; direct parsing is not a replacement
for that artifact check. Once promoted, clean `HEAD` bytes and the formal release
manifest content SHA-256 provide the external anchor. Evidence created under a
prior Readability currentness, manifest, or unit-binding contract is stale and
requires a fresh review even though the compact schema number remains 2.

For a host-local comparison of complete fixed-storage currentness, run
`python3 tests/scripts/expert_panel_storage_benchmark.py --warmups 2
--repetitions 9` from each revision. The harness creates a temporary Git
repository and asserts current, stale, and tampered native compact-schema
controls before timing only the complete current path through
`_validate_current_expert_panel_storage(formal=False)`. Compare medians on the
same host. Schema revisions use different serialized bytes and may have
different target sets, so the result compares equivalent trust checks rather
than identical inputs and does not prove CI or production latency. Deterministic
single-build counters, not elapsed time, are the CI regression gate.

## Generated Freshness and Safety

- Run validation after the latest material edit and against one identified tree.
- Governed documentation binds managed sections, markers, paths, and rendered
  content to their owners. Ordinary prose outside those sections does not carry
  a whole-document digest and can change without cascading contract hashes.
- Prefer generator check mode when available. A stale or missing generated
  artifact is a failure, not permission to hand-edit status.
- Snapshot tracked, staged, and untracked paths around a check that may write.
  Stop on an unexpected mutation and identify its producer.
- A tracked generated artifact must be byte-equal to fresh canonical output.
  Passing content copied from another tree is not current evidence.
- Do not hide input-tree changes, preserve stale pass labels, or replace a
  requested command with a narrower diagnostic.
- Evidence artifacts follow the privacy and retention rules in [Quality
  Model](QUALITY_MODEL.md) and [Benchmarks](BENCHMARKS.md).

## Evidence Limits

Static checks prove declared structure. Deterministic and captured fixtures prove
their bounded fixture contracts. Code-generation defaults prove definition,
harness, and incomplete-starter rejection, not a generated candidate. Builds,
packages, quickstart dry runs, and simulated installation do not prove host
startup, host-enforced permissions, wall-clock performance, production
accuracy, provider behavior, or installed user experience.

Rendered-context evaluation counts deterministic built instruction surfaces and
fixture capsules. It excludes host system prompts, tool schemas, conversation
history, repository reads, diffs, dynamic command output, and unobserved host
injection. It is an instruction-envelope check, not an observed total request or
runtime trace.

Record every skipped or unavailable check, affected scope, proof limit, and
residual risk. A failed command remains failed until its cause is verified and
the relevant command passes after the final fix.

Run Calibration to a temporary report directory before canonical Conformance:

```bash
python3 scripts/eval-rendered-context-budget.py --mode calibration --reports-dir /private/tmp/rd-skills-budget-calibration
python3 scripts/eval-rendered-context-budget.py --mode conformance
```

Calibration measures the otherwise-valid population without using budget for
selection, frontier construction, rejection, or exit. Conformance applies the
Core-derived hard ceiling after complete context measurement and records soft
growth advisories separately.

The expanded inventory's complete diagnostic measured 2,943,845 canonical
candidates, including 580,254 Direct Task candidates. Its Task maximum was
3,883 tokens (component upper bound 3,889), with one resident dependency-command
Reference and three selected Layer 3 bodies. The command map preserves distinct
frozen-install, lock-input, dependency-graph, vulnerability/SBOM, and compatibility
rules across 14 ecosystems. A bounded content review found no established
natural reduction sufficient to fit the previous 3,400 ceiling without losing
that scope or introducing an unnecessary split.

The Direct Task hard ceiling is now 5,000 tokens to accommodate the shared
coding rules and selected expertise. The 3,000 soft target and every other
budget stay unchanged. The allowance covers static dispatch fixtures only.
It does not measure the Host's total context or establish an optimal budget.
Selection, required bodies and the conservative fixture envelope remain
budget-independent. Conformance rejects a 5,001-token Task. Historical
diagnostics retain their original limits and outcomes. Only fresh producer
results under the current authority establish conformance.

The Main budget below applies to coordinated fixtures. A direct Professional
Skill invocation loads its own role prompt and has no Main requirement.

## Rendered Context Budget Contract

<!-- BEGIN CHANGEFORGE CONTEXT BUDGET PROJECTION: validation-rendered-context-budget -->
Source: `src/control-model/core-contracts.json#/context_budget_contract`.

Budget taxonomy and all Runtime/Rendered limits are owned only by Core. Budget is a cost guardrail and never changes routing, required context, or correctness obligations.

Authoring Budget classes: Main Prompt, Control Skill, Professional Skill, Foundation, Domain.
Resident Runtime Budget classes: Main always-loaded.
Dispatch Composition Budget classes: Direct Task, Analyzed Task, Analysis, Review, Utility.
Runtime Dynamic Context classes: Repository Reads, Diff, Command Output, Tool System Prompt, Conversation History; observation-only, with host conversation compaction out of scope.

| Category | Context | Soft target | Hard ceiling | Calibration status |
| --- | --- | ---: | ---: | --- |
| Resident Runtime Budget | Main always-loaded | 2305 | 2650 | provisional-migration-value |
| Dispatch Composition Budget | Direct Task dispatch | 3000 | 5000 | provisional-migration-value |
| Dispatch Composition Budget | Analyzed Task dispatch | 6000 | 6500 | provisional-migration-value |
| Dispatch Composition Budget | Analysis dispatch | 4500 | 5000 | provisional-migration-value |
| Dispatch Composition Budget | Review dispatch | 3700 | 4000 | provisional-migration-value |
| Dispatch Composition Budget | Utility dispatch | 2000 | 2500 | provisional-migration-value |

Soft-target overage is a growth advisory; hard-ceiling overage fails Conformance. Calibration does not apply either limit to candidate selection or exit.
Required routing, Professional, Domain, Layer 3, Reference, Review, and Evidence context is never truncated to satisfy a budget.
Quality-first A/B gate: Routing, Review, and Codegen evidence must preserve quality before a candidate enters the token/turn/elapsed cost frontier. Any quality regression rejects the candidate even when tokens decrease. Missing comparable evidence is structural-only/not-enough-evidence; absent live behavior, codegen, or elapsed evidence is not_collected.
Candidate total not greater than baseline is not correctness acceptance. The Core hard ceiling remains an independent Conformance failure, and static token proxies do not prove latency.

Tokenizer: `o200k_base`. Exact duplicate-rule ratio gate: `0.03`.
<!-- END CHANGEFORGE CONTEXT BUDGET PROJECTION: validation-rendered-context-budget -->

## Release Gate

Ordinary committed development requires the Development Affected commands for
the selected base and head. Integration and release-candidate decisions require
the local Full Regression on the same final material tree. Formal release
additionally requires the single complete formal command above, current Root
and expert-review evidence under [Skill content
governance](SKILL_CONTENT_GOVERNANCE.md), and clean tracked evidence.
`authoring_gate=current-contract-pass` alone is not release readiness.

Use [Release](RELEASE.md) for lifecycle ordering, package commands, stop and
rollback conditions, derived-readiness handling, and the release checklist.

Routing selects the task outcome owner before any Domain modifier. Unlocated
files, language names and unchanged technology inventory are discovery/context,
not Primary ownership. The semantic decision cases assert required expertise as
subsets and excluded expertise independently, so a useful extra mechanism does
not force one fixed Layer 3 combination. Current pairs cover PWA reconciliation
versus HTTP errors, broker offsets versus synchronous retry, model evaluation
versus AI-page styling, firmware timing versus OTA rollback, reusable rendering
versus target-bound identity, and incremental/resumed implementation. Selector
checks use the built Professional/role rules plus additional candidates;
engineering-change-analysis resolves its decision envelope through complete.json.
These checks prove static authorization and deterministic oracle behavior, not a
live Host model's routing accuracy or installed execution.

## Diagnostic Appendix

Run a producer below only to isolate a verified gate failure:

```bash
python3 scripts/validate-skills.py
python3 scripts/validate-capabilities.py
python3 scripts/validate-domain-extensions.py
python3 scripts/validate-registry.py
python3 scripts/validate-control-skills.py
python3 scripts/validate-control-plane-prompt.py
python3 scripts/validate-task-contracts.py
python3 scripts/validate-skill-routing.py
python3 scripts/validate-hookless-residue.py
python3 scripts/validate-src-invariants.py
python3 scripts/validate-skill-body-links.py
python3 scripts/validate-skill-content-size.py
python3 scripts/audit-skill-content.py --gate authoring
python3 scripts/validate-reference-content.py --strict
python3 scripts/validate-root-content.py --strict
python3 scripts/build.py --check-distribution
python3 scripts/validate-role-prompts.py
python3 scripts/validate-docs-consistency.py
python3 scripts/validate-built-skill-reference-links.py
python3 scripts/validate-installation.py
python3 scripts/eval-routing.py
python3 scripts/eval-skill-professionalism.py
python3 scripts/eval-professional-benchmarks.py
python3 scripts/validate-professional-routing-coverage.py
python3 scripts/eval-agent-lightweight.py
python3 scripts/eval-rendered-context-budget.py --mode conformance
python3 scripts/eval-context-control-plane.py
python3 scripts/eval-agent-behavior.py --format json --output-dir evals/agent-behavior/outputs
python3 scripts/eval-professional-agent-samples.py --promoted-only --strict
python3 scripts/eval-pressure-behavior.py --format json --output-dir evals/pressure/outputs
python3 scripts/validate-professionalism-regression.py --strict --report-only
```
