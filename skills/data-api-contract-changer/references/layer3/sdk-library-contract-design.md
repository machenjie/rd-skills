<!-- Layer: foundation; source: src/foundation/capabilities/sdk-library-contract-design -->

# sdk-library-contract-design

## Decision Boundary

Own contract compatibility, generated lineage, adoption, and consumer proof.

## High-Value Rules

- Classify exported types, defaults, errors, runtimes, packaging, and behavior.
- Bind source, configuration, and artifact.
- Include generator identity and reviewed generated diff when generation owns the changed surface.
- Select adoption and rollback from current consumer evidence.
- If the library decision remains active, load only its named Reference.

## Anti-Patterns

- Local success substituted for packed-consumer evidence.

## Stop Conditions

Stop when missing surface, consumer, lineage, adoption, recovery, or publication-authority evidence prevents an owned bounded decision. Record uninspected external consumers and supported-scope limits without claiming exhaustive compatibility.

