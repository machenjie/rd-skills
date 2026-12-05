# File Storage Processing Checklist

- Select mode: upload intake, signed URL/download, large-file streaming, media/archive processing, lifecycle cleanup, or storage policy/encryption.
- Inspect current upload and download routes, storage policy, processors, scanners, cleanup jobs, and tests. Earlier inspection results and task assumptions need confirmation from the current source, diff, and fresh validation.
- Define allowed file classes, size limits, business purpose, retention, and privacy class.
- Define object storage layout for raw, processed, quarantine, rejected, and deleted states.
- Enforce authorization on upload, download, metadata, processing, and signed URL creation.
- Verify size, type and content policy for accepted file classes. Apply signature checks to identifiable formats and inspect archive structure when archives are accepted or unpacked.
- Select malware scanning, metadata stripping and quarantine for the actual content and exposure. A trusted transfer may rely on verified origin and integrity where policy permits.
- Scope signed URLs by method, approved object generation, expiry, content type and size where supported.
- Define direct upload, multipart upload, streaming, retry, and resume behavior.
- Define memory, temp disk, worker/pool, timeout, cancellation, and backpressure bounds for large-file or processing paths.
- Define lifecycle, legal hold, deletion, abandoned upload cleanup, and orphan cleanup.
- Map every file class, state transition, URL scope, scan gate, processor, lifecycle rule, cleanup path, and storage policy to validation evidence or residual risk.
- Reuse current tests for the selected mode and fill gaps for applicable failures. Cover unauthorized access, object replacement, unsafe or oversized files, failed scans, metadata stripping, streaming limits, sandbox timeouts or cleanup as applicable.
- Name handoff boundaries and evidence limits so design output is not over-claimed as implementation, real cloud policy proof, legal retention approval, or production load validation.
- Record command/tool or manual review procedure, artifact/report path, exit code or manual result, inspected output, and final-edit freshness. The record states what evidence proves and does not prove, rollback/containment path, and next handoff owner.
