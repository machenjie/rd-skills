<!-- Layer: foundation; source: src/foundation/capabilities/containerization -->

# containerization

## Decision Boundary

Define the image build-to-runtime contract, retained content, runtime authority, process lifecycle, artifact identity, and proof limits. Exclude hosted promotion and cluster routing.

## High-Value Rules

- Connect build definition, context, base and dependency inputs, produced image, registry identity, and deploy reference so validation and rollback name the same artifact.
- Choose build/runtime isolation from the reviewed runtime artifacts, libraries, certificates, diagnostics, and generated assets.
- Keep secret material out of retained layers, metadata, cache exports, logs, and copied config. Select ephemeral build access or runtime injection from the build and platform trust boundary.
- Derive the runtime user, group, capabilities, ownership, and writable paths from application behavior. Elevated authority or a writable root filesystem requires a rationale and an identified approver.
- Verify writable path access, health checks, and termination by running the built image as the declared user.
- Define PID 1, signal forwarding, child reaping where the process can spawn children, drain, termination timeout, and exit codes. The platform health contract distinguishes the intended failure state for each selected startup, readiness, liveness, or shutdown signal.
- Govern mutable base tags, package indexes, downloads, and toolchains through current provenance and update policy; prove ABI/runtime compatibility after base or runtime-content changes.
- Inspect the final image contents and layer history, and scan that same artifact. The validation record identifies what image inspection and runtime checks actually covered.

## Anti-Patterns

- A small image can still contain a secret, incompatible libc, unsafe entrypoint, excessive privilege, or untraceable artifact.
- Dockerfile review does not prove the final context, cache, generated content, registry digest, or deploy reference.
- A process-only health check or signal-swallowing wrapper can turn rollout or scale-down into traffic loss and restart loops.

## Stop Conditions

- Escalate privileged or root execution without bounded need, suspected secret retention, unknown image lineage, unowned base-risk exception, or termination behavior that can lose or duplicate in-flight work contrary to the workload contract.
- Stop image approval when the artifact cannot be tied to inspected inputs and the intended deploy reference.

