<!-- Layer: foundation; source: src/foundation/capabilities/linux-systems-professional-usage -->

# linux-systems-professional-usage

## Decision Boundary

Verify Linux runtime behavior against actual process, supervisor, permission, filesystem, cgroup, namespace, container, and host boundaries.

## High-Value Rules

- Inspect target distro, kernel, supervisor, runtime, architecture, filesystem, user, cgroup, namespace, and packages where they affect the decision.
- Define supervised service identity, working state, configuration, restart/stop policy, resource limits, hardening, and log sink from current policy.
- Define signal ownership, cleanup, drain, escalation, and completion criteria from caller and supervisor contracts when termination or child processes change.
- Validate path, ownership, permission, umask, temp-file, socket, and lock safety under concurrent start, restart, or multi-user access.
- Separate host from container evidence across PIDs, cgroups, DNS, mounts, capabilities, security modules, and persistence, grounding diagnoses in representative command output.
- Derive affected CPU, memory, descriptor, process, disk, inode, or network limits from load budgets and exercise the corresponding exhaustion path.
- Select logging destinations from the deployed sink contract and minimize runtime privileges without breaking the proven host contract.

## Anti-Patterns

- Container entrypoints that swallow signals or fail to reap children, causing hung shutdowns and leaked processes.
- Supervisor restarts hiding crash loops when readiness, backoff, and failure logs are obscured.
- Assuming local path or lock semantics hold across overlay, network, tmpfs, labeled, or read-only filesystems.
- Inferring resolver, cgroup, or security-module behavior from application code without target-host evidence.

## Stop Conditions

- Escalate privilege, secret, public-socket, or security-module changes to `security-privacy-gate`.
- Escalate restart, saturation, or shutdown risk to `reliability-observability-gate`, and package/kernel/host rollouts to `delivery-release-gate`.
- Escalate kernel, driver, ABI, native-memory, or syscall work to `low-level-systems-extension`.

