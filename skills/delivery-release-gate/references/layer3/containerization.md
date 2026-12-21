<!-- Layer: foundation; source: src/foundation/capabilities/containerization -->

# containerization

## Decision Boundary

Define image build-to-runtime contracts, retained content, runtime authority, process lifecycle, artifact identity, and proof limits. Exclude hosted promotion and cluster routing.

## High-Value Rules

- Bind build definition, context, base/dependency inputs, built image, registry identity, and deploy reference so validation and rollback target one artifact.
- Choose build/runtime isolation from reviewed runtime artifacts, libraries, certificates, diagnostics, and generated assets.
- Keep secrets out of retained layers, metadata, cache exports, logs, and copied config, choosing ephemeral build access or runtime injection by trust boundary.
- Derive runtime user, group, capabilities, ownership, and writable paths from application behavior; elevated authority or a writable rootfs needs rationale and an approver.
- Verify writable path access, health checks, and shutdown by running the built image as its declared user.
- Define PID 1 signal forwarding, child reaping, drain, termination timeout, and exit codes separately from startup, readiness, and liveness failure states.
- Govern mutable base tags, package indexes, downloads, and toolchains through provenance policy, then verify ABI/runtime compatibility after base or runtime updates.
- Inspect final image contents and layer history, scan that exact artifact, and state what runtime checks covered.

## Anti-Patterns

- Assuming a small image excludes secrets, incompatible libc, unsafe entrypoints, excess privilege, or untraceable provenance.
- Treating Dockerfile review as proof of build context, cache, generated content, registry digest, or deploy reference.
- Using process-only health checks or signal-swallowing wrappers that cause traffic loss or restart loops during rollout.

## Stop Conditions

- Escalate root or privileged execution without bounded need, suspected secret retention, unknown image lineage, unowned base-risk exceptions, or unsafe termination drain.
- Stop image approval when the built artifact cannot tie to inspected inputs and its deploy reference.

