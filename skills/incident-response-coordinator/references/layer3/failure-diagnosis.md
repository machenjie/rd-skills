<!-- Layer: foundation; source: src/foundation/capabilities/failure-diagnosis -->

# failure-diagnosis

## Decision Boundary

Justify corrections without assuming downstream ownership.

## High-Value Rules

- Record symptoms, impact, onset, scope, healthy baseline and sources.
- Count missing signals as negative evidence only where detection was reliable.
- Derive distinguishing predictions per hypothesis. Seek contrary evidence and revise confidence accordingly.
- Track competing hypotheses and what refutes each. Match format to risk unless task or incident policy requires a table.
- Separate symptom, trigger, mechanism, root cause and contributors. Before claiming root cause, explain the observed boundary and what change would prevent or materially limit recurrence.
- Prefer controlled reproduction. If unsafe, unstable, destructive or environment-specific, require a causal evidence chain addressing alternatives.
- Require the smallest fix and a regression oracle for the verified mechanism. Separate broader improvements.
- Cite each claim's source, timestamp, version, topology, configuration and proof limits. For stale evidence, unresolved paths or external ownership, identify the next observer and what they must establish.

## Anti-Patterns

- Report triggers (deployment, request, operator action) without explaining enabling conditions.
- Treat correlation, a single successful retry, one familiar failure mode, or absence from sampled logs as causal proof.
- Treat apparent fixes as proof without testing mechanism, counterfactual and residual uncertainty.

## Stop Conditions

Under current incident policy, escalate financial, safety, security, privacy or regulatory risks, data destruction, conflicting evidence or harmful observation. Also escalate unavailable production evidence, unresolved authority or unowned risk.
