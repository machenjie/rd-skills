<!-- Layer: foundation; source: src/foundation/capabilities/file-storage-processing -->

# file-storage-processing

## Decision Boundary

Protect access, resources, untrusted content, lifecycle, and cleanup across file and object storage without prescribing providers.

## High-Value Rules

- Classify file origin, active-content risk, archive exposure, consumers, and consequence before selecting MIME, structural, malware, or isolation gates.
- Enforce tenant and object authorization from authenticated server context across upload, download, processing, metadata, and delegated-access boundaries.
- Constrain direct uploads and approve only the validated generation. Authorize reads and derivatives against that immutable version, re-validating replacements.
- Select bounded transfer mechanisms from object size, memory budget, retry semantics, and provider limits; declared types still need content verification when mismatch alters risk.
- Derive signed-access method, object scope, bounds, expiry, and revocation response from sensitivity, current policy, and exposure consequence.
- Isolate active or parser-exposed content at the processing boundary with bounded resources, credentials, and network authority.
- Validate and sanitize object keys, filenames, and metadata for their actual storage, rendering, and interpretation sinks.
- Define owned raw, quarantined, processed, retained, and deleted states, covering abandoned transfers, failed processing, and orphan cleanup.

## Anti-Patterns

- Reuse prior approval after an object key points to different bytes.
- Trust advisory browser content types in place of polyglot, archive-traversal, expansion, and parser controls.
- Isolate processing without bounded resources, credentials, network authority, and failure cleanup.
- Grant signed access without an expiry and incident containment path for the chosen storage system.

## Stop Conditions

- Escalate regulated or executable content, public access, parser authority, tenant isolation, or unbound signed writes to `security-privacy-gate`.
- Escalate storage policy, identity, encryption-key, or production lifecycle changes to `delivery-release-gate`.
- Escalate throughput, processing, or cleanup exceeding measured resource or recovery bounds to `reliability-observability-gate`.
- Escalate legal-hold and erasure conflicts to the policy owner.

