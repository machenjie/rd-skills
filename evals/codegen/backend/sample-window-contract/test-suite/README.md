# Test Suite

## Required Checks

Run the checked-in assertions against a candidate snapshot. Verify exact
exceptions, schema ownership and clock call counts alongside durations.

## Fixtures

Overlay `fixtures/passing/` on the starter for the positive control.
The runner tests inject isolated faults into this overlay.

## Expected Commands

- `bash ../test-suite/run.sh`

## Regression Cases

Reject silent field fallback, default counts, unsupported versions and swallowed
errors. For every registered pair reject mixed fields and numeric strings, and
preserve positive counts beyond 64 bits without an invented cap.
Preserve v1 migration and timeout fallback. Change the same policy twice
at equal size and timestamp, then replace a consumer beside unrelated data.
