---
name: file-storage-processing
description: "`analysis-agent`/`task-agent`/`review-agent`: use when uploads, object storage, streaming, MIME, scanning, access, retention, or cleanup changes; skip without file/storage impact."
---

# file-storage-processing

## Registry Trigger

**Use when**

- file upload object storage large file streaming MIME detection virus scanning signed URL media processing lifecycle retention cleanup

**Do not use when**

- no task-local file storage processing decision is required

## Skill Role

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

## Output Contract

- Return a file-storage decision: define classes, states, layout, access, scanning, transfer, processing, lifecycle, cleanup, observability, and tests

## Targeted References

| Path | Type | Load when | Do not load when | Required by | Required output |
|---|---|---|---|---|---|
| [benchmarks and patterns](references/benchmarks-and-patterns.md) | benchmark-pattern | Upload, transformation, sandbox, delivery, or retention controls need selection | Trusted repository files never cross an external boundary | task-agent, analysis-agent, review-agent | option-comparison, selected-approach |
| [checklist](references/checklist.md) | decision-checklist | File flows include quarantine, archives, signed URLs, or cleanup | No untrusted bytes or object-access path changes | task-agent, analysis-agent, review-agent | checklist-result, residual-risk |
| [evidence patterns](references/evidence-patterns.md) | evidence-pattern | Storage safety needs fresh malicious fixtures, policies, or scanner reports | No access, processing, or lifecycle claim awaits proof | task-agent, analysis-agent, review-agent | evidence-record, proof-limit, residual-risk |
