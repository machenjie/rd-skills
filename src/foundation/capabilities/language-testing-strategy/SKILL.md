---
name: language-testing-strategy
description: "`analysis-agent`/`task-agent`/`review-agent`: use when test results depend on runner, concurrency, timeout, cache, or isolation semantics; skip test-portfolio work."
---

# language-testing-strategy

## Registry Trigger

**Use when**

- Test evidence depends on runner discovery, process/thread/event-loop behavior, parallelism, deadlines, caching, instrumentation, or fixture lifecycle.
- An accepted test boundary needs language/runtime-specific harness behavior before its result is comparable locally and in CI.

**Do not use when**

- The open decision is the failure-to-test-level portfolio, oracle, or omission; use `test-strategy` and the relevant test-level capability.
- The runner and runtime behavior are fixed and no affected cache, isolation, concurrency, timeout, or tooling decision remains.

## Skill Role

Define test-runner and runtime execution semantics: discovery, scheduling, deadlines, async completion, isolation, cache freshness, instrumentation, and failure reproduction. Exclude proof-portfolio and case selection.

## High-Value Rules

- Verify runner version, config, discovery filters, shards, environment, and local/CI commands from current repository sources before comparing results.
- Match test concurrency to the runtime model and assign isolation owners for shared module, process, database, port, or global state. Support concurrency claims with concurrent runs rather than serial passes.
- Distinguish runner timeouts from system deadlines; ensure cancellation reaches the subject, owned work stops, and cleanup completes before exit.
- Await or join owned async work and surface background panics, rejected promises, exceptions, and subprocess failures before the test exits.
- Invalidate watch, incremental, test-result, transform, coverage, and build caches whenever source, config, environment, generated inputs, or instrumentation change.
- Own fixture lifecycles for temp paths, ports, env, clocks, randomness, locale, timezone, processes, and containers, including parallel isolation and failure cleanup.
- Select failure-specific test modes with reproducible first-failure evidence within repository limits.
- Return the execution decision with harness evidence, proof limits, and specialist routes even without loading a Reference.

## Anti-Patterns

- Pick a runner or flag from a generic catalog without verifying repository version and config.
- Report a cached, watched, serial, or filtered pass as proof for another CI shard or runtime mode.
- Let a runner timeout or retry mask hangs, leaks, deadlocks, or flakes as passes.
- Ignore scheduling, module-loading, or codegen shifts introduced by coverage or instrumentation.

## Stop Conditions

- Route portfolios to `test-strategy` and cases to `unit-testing`, `integration-testing`, `contract-testing`, `e2e-testing`, or `frontend-testing`.
- Route runner packages to `package-dependency-management`, CI cache keys to `build-tool-professional-usage`, and final sufficiency to `quality-test-gate`.

## Output Contract

- Language-test execution decision with runner discovery and scheduling; deadline, cancellation, and async completion; isolation, cache, and instrumentation; failure artifacts; proof limits and specialist routes.

## Targeted References

| Path | Type | Load when | Do not load when | Required by | Required output |
|---|---|---|---|---|---|
| [runtime tooling](references/runtime-tooling.md) | targeted | Test evidence depends on runner discovery concurrency deadline cancellation cache isolation or instrumentation semantics | Repository and CI use one established runner mode with no affected runtime-sensitive harness behavior | analysis-agent, task-agent, review-agent | validation-plan, proof-limit |
