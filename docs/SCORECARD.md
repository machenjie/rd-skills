# Scorecard

This handwritten table defines release expectations. It is not generated
status and not a current-tree pass report. Current status comes only from fresh
producer output and the generated or captured artifacts indexed in
[Reports](../reports/README.md).

| Dimension | Required evidence | Release expectation |
| --- | --- | --- |
| Registries | four registry validators | 1 Control, 27 Professional, 157 Foundation, and 20 Domain Skills: 205 total and 204 non-Control |
| Runtime and role prompts | build, role prompt, and distribution validators | 28 top-level Skills synchronized with the build, supported worker prompts per Professional, and only Main as the control Skill's role prompt |
| Contracts | task-contract validator | Markdown Direct Task, Engineering Brief, Task DAG, and Review Handoff |
| Routing | deterministic routing evaluator | one primary Professional Skill per coordinated assignment; 326 canonical entries and 62 capability entries; 534 admissions are 114 Professional, 348 Foundation, and 72 Domain; the Foundation projection covers 148 unique Foundation Skills in the 177-entry Layer 3 catalog |
| Capability coverage | 125-entry matrix and deterministic coverage validators | 125 entries classify as 81 covered, 39 partial, 0 missing, and 5 intentionally unsupported; covered is catalog/routing evidence, not Professional Completeness |
| Content | link, size, audit, readability, and professionalism checks | no broken references, release-blocking readability disposition, or unresolved professional defect |
| Tests | full unit suite | all applicable tests pass on the final material edit |
| Code generation | definition and harness validation | checked-in harnesses run and assertions reject incomplete starters |
| Build | fixed Runtime plus temporary Layer 3 completeness validator | 28/168/9 top-level/targeted/routing-only delivery; 177 Foundation/Domain sources remain complete; no Layer 3 top-level or packaged surface |
| Installation | simulated installation validator and doctor | expected Skills and no obsolete managed residue |

Record producer command, source commit or diff state, freshness, skipped checks,
and proof limits in the release handoff. Any skipped check, stale report, or
partial suite is explicit unverified scope. Do not convert this expectations
table into a manual green status.

The scorecard cannot prove real-host Skill loading, wall-clock performance,
production accuracy, provider behavior, or installed user experience. See
[Validation](VALIDATION.md), [Benchmarks](BENCHMARKS.md), and
[Release](RELEASE.md).
