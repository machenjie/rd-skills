# Failure Diagnosis Benchmarks And Patterns

Verify the cause of real symptoms before repair.

## Causal Record

- Record user/operator symptoms, impact, cohort, onset, end or current state, rate and evidence timestamp.
- Distinguish immediate triggers (deploy/config/data/traffic/dependency/action) from necessary or sufficient causal mechanisms. Contributors increase likelihood, duration, scope or recovery cost without causing failure alone.
- Build timelines from current deployment, configuration, infrastructure, dependency, schema, provider, alert, customer, metric and traffic evidence only where it distinguishes hypotheses.
- For each hypothesis record prediction, confirming and refuting evidence, freshness, status, proof limit and next discriminating check. Timing, deployment, “human error” or first guesses alone cannot establish cause.

## Incident And Repair Boundary

- Reserve incident roles, severity, cadence, communications, status and postmortems for customer-impacting or production-critical events under current policy.
- In major incidents the incident commander coordinates roles and decision log. The technical lead owns diagnosis, mitigation options and recovery confirmation. The communications lead owns status updates.
- Record how mitigation reduced impact, the recovery signal and rollback or side-effect risks. Restart, rollback, failover, cache clearing or added capacity can restore service without resolution.
- Remove or contain the verified mechanism through testable actions with owners and validation. Postmortem/CAPA actions also require deadlines or revisit triggers and verification evidence.
- After verifying cause, scan sibling paths and fixtures only where recurrence is plausible, even for single-file fixes.
- Regression tests should reproduce the trigger or faithful minimal mechanism before repair and pass after final edits. Disclose unavailable pre-fix failure evidence or production conditions.

## Proof Limits And Routes

Timing, logs, traces, metrics, local reproduction and mitigation recovery individually establish scoped observations. Causality, complete contributor coverage, lasting production recovery and cause removal need further proof.

Route telemetry, rollout, regression evidence, structural recurrence and durable incident learning to named specialists.
