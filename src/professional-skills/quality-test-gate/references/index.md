# Quality Test Gate Reference Index

Reference type: index
Load when: choosing among local references that could change the current validation decision.
Do not load when: the root contract or a named reference already identifies the needed material.

| Reference | Load when | Do not load when |
| --- | --- | --- |
| [checklist.md](checklist.md) | Ordinary acceptance-to-test mapping needs a compact checklist. | The root checklist already covers the bounded change. |
| [test-output-and-gates.md](test-output-and-gates.md) | Migration, security, release, concurrency, multi-boundary proof, or artifact-provenance-only verification needs deeper calibration. | A local targeted test is sufficient and no artifact-provenance check is required. |
| [test-structure-boundaries.md](test-structure-boundaries.md) | Fixtures, mocks, golden data, shared helpers, private access, or test placement affect correctness. | No test-structure decision exists. |
