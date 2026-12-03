# Task DAG Checklist

- Identify prerequisite decisions and missing information.
- Introduce a compatible field before a consumer starts using it. For removal, wait until deployed consumers and supported rollback versions have stopped depending on the field.
- Order migration, backfill, code path, and cleanup where real compatibility or data dependencies require it.
- Create independent slices where parallel work is safe.
- Attach acceptance criteria and tests to each task.
- Add observability or documentation tasks only when they independently satisfy acceptance or reduce a named risk.
- Add feature flag, rollout, and rollback tasks only when the change triggers them.
- Verify no cyclic dependency exists.
- Keep each task reviewable on its own.
- Add independent review only when explicitly requested or justified by a concrete semantic question; task count does not require it.
- If review is needed, state its question, actual scope, source evidence, and the consumer that depends on the answer.
- Record topological-sort or acyclicity proof and the collision scan.
- Qualify critical-path and parallel-time estimates with duration evidence, resource limits, and overhead, or mark timing unknown.
- Record the validation artifact, freshness, plan-execution consistency, and residual risk owner.
