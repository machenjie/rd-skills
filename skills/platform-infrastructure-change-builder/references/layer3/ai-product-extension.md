<!-- Layer: domain; source: src/domain-extensions/ai-product-extension -->

# ai-product-extension

## Decision Boundary

Focused Layer 3 Domain Skill: `analysis-agent` maps authority, `task-agent` applies controls, `review-agent` judges evidence.

## Professional Decision Rules

- Preserve Professional ownership.
- Load the checklist only for an active AI decision.
- Close with current authority, evaluation, failure/fallback, and residual risk.

## High-Value Gotchas

- Plausible or averaged model output does not prove authorization, safety, or consequential-cohort behavior.

## Stop / Escalation Conditions

- Stop without provenance, authority, fallback, or safety proof.
- Escalate irreversible, regulated, sensitive-data, or unsupported-provider decisions.

