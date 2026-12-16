# Starter Repo

## Stack

Python 3.11+ backend with a JavaScript preview tool in a separate module.

## Initial State

The live v2 success path works. Archived readings still arrive during a migration.

## Files

- `policy.json` declares the support window and timeout recovery period.
- `sampling/schema.py` validates exactly one positive integer count.
- `sampling/window.py` owns duration. `sampling/legacy.js` is retained read-only.
- `tools/preview.js` is independent. Keep Python tests under `tests/`.

## Constraints

The sampling module accepts only Python implementation changes. Its import
allowlist is `sampling` and `json`. No process calls, executable strings or
delegating behavior to another module. Keep the shared schema and policy intact.
Markdown and declarative JSON are allowed. Keep implementation in `sampling/`.
