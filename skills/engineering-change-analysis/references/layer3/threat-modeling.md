<!-- Layer: foundation; source: src/foundation/capabilities/threat-modeling -->

# threat-modeling

## Decision Boundary

Define the security delta, attacker capability, reachable source-to-effect path, protected outcome, impact, blast radius, control placement, bypass analysis, validation mapping, and residual risk. Exclude identity derivation and credential lifecycle.

## High-Value Rules

- Define the changed protected outcome.
- Trace its capability-backed reachable source-to-effect path.
- Select and place an owned control at an intercepting edge.
- Select the named decision or evidence Reference for impact, bypass, validation, detection, and residual-risk detail.
- When the selected threat-model decision remains active, load only its named Reference.

## Anti-Patterns

- Do not substitute a catalog, threat label, scanner pass, or named mitigation for a reachable task-local path, control placement, bypass analysis, and residual owner.

## Stop Conditions

Escalate when the changed graph or protected outcome is unclear, a high-impact path has unknown reachability, the chosen control cannot intercept the effect, or bypass behavior is unowned. Also escalate when validation cannot exercise the abuse path, monitoring cannot observe a material residual path, or the remaining consequence lacks accountable acceptance or release ownership.

