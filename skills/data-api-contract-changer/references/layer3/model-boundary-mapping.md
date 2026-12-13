<!-- Layer: foundation; source: src/foundation/capabilities/model-boundary-mapping -->

# model-boundary-mapping

## Decision Boundary

Own mapping, validation, semantic preservation, and leakage boundaries.

## High-Value Rules

- Define the source, target, mapping, validation, and policy owners.
- Preserve allowed fields and null, absent, empty, false, and default meaning.
- Select one named Reference for mapping choice, closure, or evidence.
- If the mapping decision remains active, load only its named Reference.

## Anti-Patterns

- Local success substituted for boundary and leakage evidence.

## Stop Conditions

Stop on unknown boundary ownership, public-consumer impact, sensitive leakage, or hidden mapper effects.

