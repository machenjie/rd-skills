<!-- Layer: domain; source: src/domain-extensions/scientific-computing-extension -->

# scientific-computing-extension

## Decision Boundary

Focused Layer 3 Domain Skill: `analysis-agent` resolves rules; `task-agent` implements; `review-agent` checks evidence.

Apply model-validity and solver-evidence constraints while reusing established numerical error and representation methods.

## Professional Decision Rules

- Validate the modeled question and assumptions before evaluating solver output.
- Match solver preconditions to stiffness, constraints, smoothness, scale, and domain as applicable.
- Separate numerical error from model mismatch and measurement uncertainty.
- Treat convergence and termination reason as part of the result contract.
- Compare against analytical limits, reference solutions, conservation laws, or justified refinements.
- Record stochastic uncertainty using the actual sampling and dependence structure.
- Preserve data, parameter, code, dependency, and execution context needed to reproduce the claim.

## High-Value Gotchas

- A numerically stable solution can solve the wrong equations or use incompatible units.
- Normal process exit and a finite array do not prove convergence or scientific validity.

## Stop / Escalation Conditions

- Stop acceptance when the governing model, units, solver applicability, or failure meaning is unresolved.
- Escalate contradictions between converged output, physical constraints, and trusted reference evidence.

