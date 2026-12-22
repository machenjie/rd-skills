<!-- Layer: foundation; source: src/foundation/capabilities/targeted-validation-selection -->

# targeted-validation-selection

## Decision Boundary

After `quality-test-gate` or the owning production task defines strategy and acceptance, select repository commands/coverage; record freshness facts while the execution instructions govern validation timing.

## High-Value Rules

- Map acceptance and risk to the smallest-sufficient evidenced commands and coverage.
- Record target, directory, effects, authority, stop, recovery, cleanup, and retained output before execution.
- Record the result and freshness facts.
- Select a repository fallback only from coverage evidence.
- Preserve unsupported coverage, proof limits, and residual risk.

## Anti-Patterns

- Local success substituted for evidence of the targeted validation selection contract.

## Stop Conditions

- Stop without evidenced coverage, resolved execution boundaries, or authority.
- Do not invent entrypoints, fallbacks, coverage, or timing.

