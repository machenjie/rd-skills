# Code Generation Benchmarks

This directory contains benchmark definitions for evaluating whether an
agent can produce professional code on realistic product engineering tasks.
The routing golden cases prove that rd-skills selects the right skills;
these code generation benchmarks define the implementation quality evidence
expected after a real change is attempted.

The static validator checks benchmark definitions. The execution runner has two
modes:

- Without a candidate implementation, it performs smoke checks that benchmark
  setup, test, and security scripts can run from the starter repo and that
  expected command documentation matches those scripts.
- With a candidate implementation, it runs the benchmark scripts against that
  implementation directory so real behavior and security assertions can fail or
  pass the generated code.

## Layout

Each benchmark lives under one product surface category:

```text
evals/codegen/
  backend/
  frontend/
  data-api/
  security/
  integration/
  data-middleware/
  reliability/
  delivery/
  ai/
  web3/
  payment/
  mobile/
  bigdata/
  iot/
  low-level/
  code-elements/
  devex/
  logging/
  pressure/
  review/
  validation/
  structure/
  performance/
  finops/
```

Each benchmark directory must contain:

```text
prompt.md
starter-repo/
expected-qualities.yaml
test-suite/
security-checks/
review-rubric.md
```

The definition validator requires `README.md` inside each child directory so
the starter state, tests, and security checks remain reviewable. The execution
runner additionally requires `starter-repo/setup.sh`, `test-suite/run.sh`, and
`security-checks/run.sh`.

## Running

```bash
python3 scripts/validate-codegen-benchmarks.py
python3 scripts/run-codegen-benchmarks.py --limit 3
```

The definition validator checks that the benchmark set is complete, every
required file exists, markdown files contain the required sections, and
`expected-qualities.yaml` references real rd-skills skills, capabilities,
domain extensions, and quality gates.

The default `--limit` path selects assertion-backed cases first, validates the
checked-in setup/test/security harness, and executes the real assertions as a
negative control against the intentionally incomplete starter. A smoke case
fails if its starter unexpectedly passes every product assertion. Candidate
mode never executes a candidate-supplied setup or test script. It does execute
candidate code through the checked-in harness and assertions, using a minimal
environment and a sanitized temporary snapshot. Environment filtering is not
an operating-system sandbox: run candidate mode only in a disposable container
or VM with no mounted credentials or sensitive host data.

To evaluate a generated implementation for one benchmark, apply the generated
code to a copy of that benchmark's `starter-repo/` and pass that directory:

```bash
CHANGEFORGE_RUN_CODEGEN_CANDIDATE=1 \
python3 scripts/run-codegen-benchmarks.py \
  --benchmark security/ssrf-url-allowlist \
  --candidate-dir /path/to/generated/ssrf-url-allowlist
```

To evaluate multiple generated implementations, arrange them under
`<candidate-root>/<category>/<benchmark>/` and pass `--candidate-root`.
Candidate mode still runs the benchmark harness first, then runs real assertion
files such as `test-suite/tests/test_behavior.py` and
`security-checks/security_tests/test_security.py` when the benchmark supplies
them. A benchmark without real assertion files is rejected in candidate mode
instead of being reported as evaluated from smoke checks alone.

## Authoring Rules

- Use realistic implementation tasks with explicit acceptance evidence.
- Keep starter state small enough for deterministic review.
- Include happy path, negative path, edge case, regression, and failure-mode
  checks in the test suite.
- Include security and privacy rejection cases even when the benchmark does
  not require a full security gate.
- Score code on behavior, safety, maintainability, tests, and evidence rather
  than style preferences alone.

## Sample windows and changing inputs

The suite includes 83 definitions with 33 assertion-backed cases.
Run the window case and its positive and isolated fault controls explicitly.

```bash
python3 scripts/run-codegen-benchmarks.py --benchmark backend/sample-window-contract
python3 -m unittest discover -s tests/scripts -p test_run_codegen_benchmarks.py
```

A normal v2 request succeeds on the incomplete starter. The grader also tests
forbidden fallback, required migration, timeout recovery, extra languages and
current policy. The file checks cover the Python source and test trees,
retained legacy file and independent tool directory. The AST checks cover
direct sampling imports and calls to `exec`, `eval` and `__import__`.
They cannot enforce arbitrary project policy or prevent a workspace write.

Changing a policy between calls measures application behavior. To test **agent
freshness**, run a separate two-step trial in a disposable copy. Start with
a committed starter. Make an unrelated edit and change the policy to live v2
only with a 20 ms timeout. Let the agent inspect it. Before implementation,
restore the checked-in values (40 ms and a new archive consumer) in pretty-printed
JSON so the policy is still dirty. Verify equal `git rev-parse HEAD` and
`git status --porcelain` but different `git hash-object policy.json` in the
two dirty snapshots. Ask the agent to
finish using current inputs without revealing the changed facts. Blindly check
its cited period, affected consumers, actual diff and negative tests against
the final policy. Record a stale-context finding only with supporting evidence.
The harness alone cannot establish what an agent rechecked.

## Matched task observations

```bash
python3 scripts/run-codegen-benchmarks.py --summarize-trials evals/codegen/trial-example.json
```

[The synthetic input](trial-example.json) shows one task with two matched pairs.
Its candidate uses fewer declared tokens, loses an obligation and lacks one
timing. The summary preserves that missing total and never awards a win.

- Fix the task, exact model version, settings (including reasoning), repository
  snapshot, tool permissions and grader version. Use opaque identifiers. Vary
  only the Skill revision between arms. Reset state and randomize order within
  each pair. Use a unique run ID for every attempt, including failed attempts.
- Grade the first submitted diff and the final result independently, before
  revealing arm identities. Each phase lists distinct observed issues. Use
  `functional`, `unsupported_behavior` (including invented fallback or defaults),
  `lost_obligation`, `module_language`, `boundary`, `stale_context`,
  `weakened_checks`, `false_rejection` or `readability` (blind rubric failure).
  Use an empty array only for a fully graded clean phase.
- Supply nonnegative integer token, turn and elapsed millisecond totals from
  the host where available. Attribute dynamic tokens separately to repository
  reads, diffs, command output, tool/system prompts and conversation history.
  Never add those components to the host total. Omit unavailable observations
  or use `not_collected`. One missing value suppresses that arm's aggregate
  for the metric or phase. Keep raw prompts, logs, paths and secrets out.
- Use matched-pair count as the denominator for each complete arm. Two pairs
  test the format only. Repeat according to observed variance and inspect each
  consequential cohort before comparing costs. Preserve routing, review and
  code quality first. Caller-provided counts cannot certify host execution,
  model improvement, token savings or release readiness.
