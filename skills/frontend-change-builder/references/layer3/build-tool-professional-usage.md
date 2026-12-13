<!-- Layer: foundation; source: src/foundation/capabilities/build-tool-professional-usage -->

# build-tool-professional-usage

## Decision Boundary

Define build graph, source/generated authority, inputs, toolchain identity, cache/parallel correctness, reproducibility, and evidence; exclude packages and hosted pipelines.

## High-Value Rules

- Define graph, generated authority, cache/action identity, and affected-test proof.
- Route enforcement constraints to `architecture-enforcement-tooling`.
- Define inputs, outputs, dependencies, generated policy, toolchain, and cache identity. Before consuming a shared hit, verify its publisher belongs to the trust domain authorized for that build.
- Prove clean, incremental, parallel, and hermetic behavior.
- Bound environment dependence.
- Compare source-bound artifacts rather than command success.
- Validate missing, stale, corrupt, partial, interrupted, and clean rebuild outcomes.

## Anti-Patterns

- Local success substituted for evidence of the build tool professional usage contract.

## Stop Conditions

Escalate unknown authority/inputs, racing or irreproducible output, unexpected network credentials, or unproved artifacts.

