<!-- Layer: foundation; source: src/foundation/capabilities/failure-diagnosis -->

# failure-diagnosis

## Decision Boundary

Bound symptoms, calibrate hypotheses, establish reproduction or equivalent causal proof, state proof limits, and justify corrective action without claiming downstream ownership.

## High-Value Rules

- Record the affected behavior, impact, onset, scope, healthy comparison, and source of the observations.
- Treat an absent signal as negative evidence when the observation method could reliably detect it within the affected scope.
- **Use hypotheses to choose discriminating observations.** Derive predictions from each plausible mechanism, seek both supporting and counter-evidence, and update confidence when observations conflict instead of searching only for confirmation.
- **Separate symptom, trigger, mechanism, root cause, and contributors.** Accept a root-cause claim only when it explains the observed boundary and a counterfactual change would prevent or materially contain recurrence.
- **Prefer controlled reproduction without making it universal.** When reproduction is unsafe, unstable, destructive, or environment-specific, require a coherent causal evidence chain, alternative explanations considered, and explicit proof limits.
- When several mechanisms remain credible, track the competing hypotheses and what evidence rules each one out. The format can fit the risk unless the task or incident policy specifies a table.
- **Require a credible causal boundary before correction.** The smallest correction closes the verified mechanism, includes its regression oracle, and stays separate from broader improvement.
- **Preserve uncertainty and freshness.** Cite the timestamp, version, topology, configuration and source identity supporting each causal claim. For an unresolved path, stale evidence or an externally owned mechanism, name who can obtain the next observation and what it must establish.

## Anti-Patterns

- Stop at a deployment, request, operator action, or other trigger without explaining the enabling system condition.
- Treat correlation, a single successful retry, one familiar failure mode, or absence from sampled logs as causal proof.
- Declare a cause after the fix appears to work while the failure mechanism, counterfactual, and residual uncertainty remain untested.

## Stop Conditions

Escalate financial, safety, security, privacy, regulatory, destructive-data, conflicting-evidence, or harmful-observation consequences under current incident policy. Also escalate unavailable production evidence, unresolved authority, or risk without an accountable owner.

