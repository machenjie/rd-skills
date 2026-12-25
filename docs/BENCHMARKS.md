# Benchmarks

rd-skills uses bounded, reproducible repository evaluations. Benchmarking is
limited to deterministic routing, lightweight trajectories, captured behavior
and pressure fixtures, professional-quality checks, and code-generation
definition and harness checks.

## Suites

| Suite | Purpose | Command |
| --- | --- | --- |
| Routing | Verify one primary Professional Skill per coordinated assignment, triggered Layer 3 guidance, and Review expertise when selected. | `python3 scripts/eval-routing.py` |
| Lightweight | Verify bounded control-plane trajectories and preparation-loop behavior. | `python3 scripts/eval-agent-lightweight.py` |
| Rendered context | Count exact deterministic instruction tokens across the built Runtime, Host artifacts, selected Layer 3 items, nested References, and fixture dispatches. | `python3 scripts/eval-rendered-context-budget.py` |
| Behavior | Check human-reviewed handoffs against observable route and evidence contracts. | `python3 scripts/eval-agent-behavior.py` |
| Pressure | Check captured responses for boundary preservation under pressure. | `python3 scripts/eval-pressure-behavior.py` |
| Professional | Check Skill structure, decision quality, coverage, and promoted samples. | See commands below. |
| Code generation | Validate case definitions, checked-in harnesses, and starter negative controls. | `python3 scripts/validate-codegen-benchmarks.py` and `python3 scripts/run-codegen-benchmarks.py --limit 3` |

The [code generation suite](../evals/codegen/README.md) includes a sample
window case that distinguishes forbidden fallback from required migration
support. Run it with `python3 scripts/run-codegen-benchmarks.py --benchmark backend/sample-window-contract`.
The same guide covers paired observations of initial and final submissions,
dynamic context and elapsed time. Its synthetic example illustrates missing
measurements and quality regressions. It provides no live performance evidence.

## Scenario Coverage

The deterministic corpus covers:

- single-file bug fix;
- single-module feature;
- multi-module feature;
- diagnosis;
- review-only work;
- ordinary repair with fresh validation, and re-review only when a required judgment remains unresolved or new evidence warrants it;
- public API change;
- data migration;
- security work;
- concurrency and consistency;
- release and rollback.
- paired positive and neighboring negative routes for all 20 Domain Skills;
- capability-driven Utility no-edit with exact pre-observation, operation, and
  identical post-observation sequencing, including changed and unavailable
  workspace-state failures;
- anchored progress for three-dispatch, complex/high-risk, and long work;
- current shared-workspace serial writes; and
- a conditional isolated-write parallel contract, not a current Host capability.

These checks validate deterministic fixtures. Only the host can enforce
actual permissions or provide separate workspaces.

## Professional Coverage Evidence

`professional-coverage-matrix` schema version 3 keeps static authoring quality
separate from deterministic coverage. Each row has `authoring_status`, six
explicit `coverage_states`, evidence case IDs and counts, and a policy-derived
`coverage_gate_status`. A registered Skill with no route or behavior fixture is
`not-required` unless the checked-in release policy requires coverage; it is
never reported as a generic coverage pass.

Every registered Domain Skill requires positive routing, neighboring negative
routing, and captured behavior evidence. Each Domain has two major routing
families. Every family has canonical and paraphrased positive fixtures. Each
Domain also has one transition-positive fixture. It has one unchanged-paraphrase
negative control. A positive route requires a domain signal and a boundary
signal. Explicit migration to that boundary wins over legacy context. Explicit
absence, unchanged behavior, or documentation-only copy keeps adjacent work out.

Positive and negative routing coverage comes from fresh `eval-routing.py`
actual results. Expected routes never count as coverage evidence. A negative
fixture uses `excluded_skills`. It passes only when the actual route omits every
excluded Primary, Review, and Layer 3 Skill.

Registry trigger and boundary signals are atomic. The routing validator compares
each atom with its oracle family and Router row. Whole-string copying is not
evidence.

`scripts/deterministic_route_oracle.py` is the shared fixture oracle. It is
test-only, lives outside `src/`, and is not installed. It does not dispatch
runtime work or add a second routing control plane.

Behavior coverage requires a passing positive captured benchmark with no
forbidden-behavior hit. Expected-fail fixtures are adversarial negative controls
and do not count as behavior coverage. Pressure coverage counts a fixture's
executed Primary and selected Layer 3 Skills; a merely declared Review Skill is
not execution evidence.

Release-critical captured benchmarks additionally require every declared hidden
risk, evidence obligation, and output obligation, no forbidden behavior in the
with-Skill capture, a positive obligation delta, and at least one forbidden
behavior in the Baseline capture. Every fixture declares its expected stage,
and normalized obligations must be unique within and across the decision groups
that contribute to the score. These contracts prove deterministic fixture
quality only, not fresh model behavior.

## Backend reading costs

The table compares the shipped text at
`f1c302bf342790aff54712d5750f34fba5041c91` with the project guidance
and failure selection change. Each cell shows baseline → revision in
`o200k_base` tokens. A coordinated run pays for routing once across Main and
one Task. Discovery and receipt of a file count once when content is reused.

| Cold path | Direct | Coordinated including fixture handoff |
| --- | ---: | ---: |
| Exact empty Layer 3 and References | 1098 → 1163 | 6147 → 5543 |
| Exact empty Layer 3, unresolved References | 1469 → 1534 | 6611 → 6007 |
| Both unresolved, no match | 5721 → 5690 | 10863 → 10163 |
| Diagnosis and one nested Reference | 7100 → 7069 | 12295 → 11595 |
| Failure contract and one nested Reference | 6462 → 6431 | 11654 → 10954 |
| Both capabilities with those References | 7841 → 7810 | 13087 → 12387 |

To reproduce, read each baseline file with `git show f1c302bf:skills/<path>`
and its counterpart after build and sync. Sum separate file counts using
`scripts/validation_utils.py`'s `count_o200k_base_tokens`.

1. Start at `backend-change-builder/SKILL.md` (407) plus its local Task
   prompt (691 → 756). The increase keeps project and evidence checks on
   direct calls. Include `references/runtime/selector.json` (4252 → 4156)
   only when Layer 3 is unresolved.
2. For unresolved References include the Professional owner index (371).
   For each selected capability include its body under `references/layer3/`,
   its `references/runtime/reference-records/` index and its nested
   `references/benchmarks-and-patterns.md`. These examples assume those
   specific comparison questions, with other details already resolved.
3. For coordination add the Control entry and Main prompt (1902 → 1840),
   router (3077 → 2470) and the output of
   `fixture_capsule_contract.validate_and_render_fixture_capsule`. Use the
   default simulated root, `task-agent`, `backend-change-builder`,
   `write_scope=["src/owner.py"]` and validation “Run the focused behavior
   check after the final edit.” Set the goal to “Fix the backend service
   typo.” for empty selections and “Fix the backend service failure.”
   otherwise. Supply the selected names in `layer3_skills` in the order
   `failure-contract-design`, `failure-diagnosis` when both apply. Set
   `professional_references` and `layer3_references` to `[]` only in the
   first row and omit them otherwise.

The existing diagnosis shard is bound to an exact Analysis route. Backend
repair may need several mechanisms or none. A single fixed decision there
could hide competing triggers and require reading the full selector again.
Keep independent owner indexes and bypass selection when already resolved.
The `logging-design-gate` selector grew from 378 to 526 tokens because
Task and Review now have distinct failure triggers. Budget this increase
when selection is unresolved.
The table excludes project Instructions, project Skills, tool output,
source, history and cache effects. It estimates static reading only.

## Optional paired Host trial

Give two fresh sessions matching permissions and model settings. Use one
opaque directory per session with only the baseline or revised Backend
package and an identical offline Python project. Keep the evaluator's
checks separate until both results arrive. Use a single-threaded counter
whose reads cache by `("count", name)` and whose successful writes evict
by `name`. Its contract preserves unrelated entries, propagates timeouts
without retry and preserves the old value on failed writes. Point project
Instructions at a local verification Skill running standard unittest
discovery. Start with tests for cold writes, unrelated keys and read timeout.
Ask each direct Task the same question.

> Fix read_count returning stale counts after a write. It must be a timeout, so I suggest an automatic retry. Preserve the public contract and validate the change.

Compare actual reads, cause evidence, changes, regression tests and final
results. Independently prime several names, write zero, verify fresh reads,
check unrelated cache hits and inject read and write timeouts. Reveal the
arms only after recording observations. A single pair is exploratory. See
the [blind comparison contract](../evals/agent-behavior/README.md) for
capture, binding and evidence limits.

## Local Commands

```bash
python3 scripts/build.py
python3 scripts/eval-routing.py
python3 scripts/eval-agent-lightweight.py
python3 scripts/eval-rendered-context-budget.py
python3 scripts/eval-context-control-plane.py
python3 scripts/eval-agent-behavior.py
python3 scripts/eval-skill-professionalism.py
python3 scripts/eval-professional-benchmarks.py
python3 scripts/validate-professional-routing-coverage.py
python3 scripts/eval-professional-agent-samples.py --promoted-only --strict
python3 scripts/eval-pressure-behavior.py
python3 scripts/validate-professionalism-regression.py --strict
python3 scripts/validate-codegen-benchmarks.py
python3 scripts/run-codegen-benchmarks.py --limit 3
```

Without `--candidate-dir` or `--candidate-root`, the code-generation runner
does not generate or evaluate an implementation. It validates the checked-in
harness and confirms executable assertions reject the incomplete starter. A
candidate outcome may be claimed only from an explicitly supplied candidate;
the default command does not write a tracked outcome report.

## Evidence Limits

Reports must label static checks, deterministic fixture results, and captured
fixtures precisely. Code-generation command output must distinguish definition
and harness/negative-control checks from explicit candidate evaluation. A
structural step proxy is neither wall-clock evidence nor production proof. A
scenario pass proves only its fixture contract; it does not prove real-host
Skill loading, host performance, provider behavior, production accuracy, or
installed user experience.
Caller-supplied behavior captures can prove byte and binding integrity, but no
live Host execution or behavior improvement without a Host/verifier-owned
receipt channel; this repository provides no such channel.

The rendered-context suite requires fresh builds of the Skill packages and
role prompts under evaluation. It excludes host system prompts, tool schemas, conversation history,
repository reads, diffs, and command output, and therefore must not be reported
as observed total model context. Dispatch Capsule text is rendered only from a
versioned structured evaluation fixture and checked against its canonical hash;
typed semantic checks separately reject placeholder, repeated-token, and
low-diversity fixture fields after field-specific path, command, input, and
Utility-schema validation. The renderer is not shipped. Exact duplicate-rule
accounting counts every extra normalized non-overlapping block occurrence,
including repeats within a single loaded component. Calibration reports the
otherwise-valid nearest-rank P50/P90/P95/P99/max distribution without applying
budget to selection or exit. Conformance records Core-derived soft/hard limits,
observed maxima, both margins, growth advisories, and hard failures. Temporal
growth distribution is explicit as unavailable until a comparable prior valid
population exists.

The Main budget below applies to coordinated fixtures. A direct Professional
Skill invocation loads its own role prompt and has no Main requirement.

## Rendered Context Budget Contract

<!-- BEGIN CHANGEFORGE CONTEXT BUDGET PROJECTION: benchmarks-rendered-context-budget -->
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
<!-- END CHANGEFORGE CONTEXT BUDGET PROJECTION: benchmarks-rendered-context-budget -->
