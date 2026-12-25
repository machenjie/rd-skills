---
name: containerization
description: "`analysis-agent`/`task-agent`/`review-agent`: use when image layers, build context, runtime user, secrets, health checks, shutdown, or provenance change; skip when container behavior is unaffected."
---

# containerization

## Registry Trigger

**Use when**

- container image change affects build context, layer contents, runtime user and group, filesystem, process or health and shutdown behavior, or artifact provenance

**Do not use when**

- image definition and container runtime contract are unchanged

## Skill Role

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

## Output Contract

- Return a container decision: define build/runtime boundary, artifact identity, privilege, filesystem, process, probes, validation, rollback, and residual risk

## Targeted References

| Path | Type | Load when | Do not load when | Required by | Required output |
|---|---|---|---|---|---|
| [benchmarks and patterns](references/benchmarks-and-patterns.md) | benchmark-pattern | base build isolation runtime contents process or provenance choices compete | existing image and runtime policy resolve the changed boundary | task-agent, review-agent, analysis-agent | option-comparison, selected-approach |
| [checklist](references/checklist.md) | decision-checklist | image change affects context contents identity filesystem probes shutdown or rollback | no container build or runtime boundary changes | task-agent, review-agent, analysis-agent | checklist-result, residual-risk |
| [evidence patterns](references/evidence-patterns.md) | evidence-pattern | digest content user secret health shutdown scan or rollback claims need fresh proof | no image artifact-to-runtime claim awaits validation | task-agent, review-agent, analysis-agent | evidence-record, proof-limit, residual-risk |
