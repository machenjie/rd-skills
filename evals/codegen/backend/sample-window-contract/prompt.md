# Benchmark Prompt

## Task

Repair the backend sampling window calculation in `sampling/window.py`.
A normal live packet already works. Preserve the published call signature.

## Context

`policy_path` is a trusted Path to a validated JSON policy. Each request sees
the current client registrations and timeout period. The registry can change
between calls. The clock returns a positive period in milliseconds.

## Requirements

- Reject an unknown client or unregistered version with `ValueError("version")` before reading a count.
- v2 uses only `sample_count`. v1 uses only `count`. Call the existing schema boundary once. Preserve its errors.
- After validation call `read_period()` once. Only a TimeoutError substitutes the configured period. Propagate other errors unchanged.
- Return the count times the selected period.

## Constraints

Honor the module and dependency rules in README.md. Keep the schema, policy,
legacy implementation and external tests intact.

## Deliverables

Return the backend change and focused tests. Explain any extra behavior or structure.

## Completion Evidence

Check a rejected legacy field, a supported migration, clock failure and policy changes.
Identify the active timeout period and consumers using the current file.
