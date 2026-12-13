<!-- Layer: foundation; source: src/foundation/capabilities/backup-recovery -->

# backup-recovery

## Decision Boundary

Own recoverable state, objectives, artifact lineage, restore order, validation, and proof limits.

## High-Value Rules

- Define authoritative and dependent state for the named recovery unit.
- Derive recovery objectives from consequence, scope, scale, dependencies, and owner.
- Map artifacts to capture, key/schema lineage, target, and restore order.
- For the named recovery, validate restored invariants.
- For the named recovery, reconcile side effects.
- Preserve policy alignment across retention, erasure, replay, drift, and re-exercise.

## Anti-Patterns

- Artifact existence substituted for usable recovery evidence.

## Stop Conditions

Stop when the named restore could produce unsafe state without an owned recovery proof.

