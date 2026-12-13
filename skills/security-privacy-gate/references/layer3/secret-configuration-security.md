<!-- Layer: foundation; source: src/foundation/capabilities/secret-configuration-security -->

# secret-configuration-security

## Decision Boundary

Own secret exposure, lifecycle, redaction, and recovery.

## High-Value Rules

- Map consumers and exposure paths before controls.
- Treat plausible exposure or unknown consumers as rotation gaps; masking or deletion is not revocation.
- Load named lifecycle/redaction/access/recovery References; exclude raw evidence.

## Anti-Patterns

- Local success substituted for evidence of the secret configuration security contract.

## Stop Conditions

- Stop on leaks, unknown consumers, broad decryption, unsafe rotation, unredacted sinks, unrecoverable keys, or uninspected production paths.

