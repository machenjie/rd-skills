<!-- Layer: domain; source: src/domain-extensions/game-simulation-extension -->

# game-simulation-extension

## Decision Boundary

Focused Layer 3 Domain Skill: `analysis-agent` resolves rules; `task-agent` implements; `review-agent` checks evidence.

Apply simulation-state, clock, replay, and asset-lifecycle constraints to game clients, authoritative workers, and reusable engines.

## Professional Decision Rules

- Separate render frames from simulation steps and define the mapping from elapsed time to state updates.
- Bound catch-up work while preserving the accepted simulation-time policy.
- Specify input sampling and event identity across prediction, replay, and rollback.
- Keep irreversible external effects outside replayable simulation steps or reconcile them by stable identity.
- Define pause and slow-motion effects on simulation, audio, timers, and network state.
- Preserve scene, asset, and save compatibility through load, unload, migration, and recovery.
- Bound determinism claims by engine, numeric behavior, platform, concurrency, and input sequence.

## High-Value Gotchas

- Frame-rate independence does not prove cross-platform deterministic simulation.
- Replaying a state transition can duplicate achievements, purchases, or other external effects.

## Stop / Escalation Conditions

- Stop deterministic or replay claims when input order, state authority, or execution environment is unspecified.
- Escalate save migration that cannot preserve or recover accepted player state.

