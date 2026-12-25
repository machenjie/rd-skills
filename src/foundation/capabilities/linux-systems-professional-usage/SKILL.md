---
name: linux-systems-professional-usage
description: "`analysis-agent`/`task-agent`/`review-agent`: use when Linux processes, signals, files, permissions, cgroups, namespaces, kernel, or host runtime changes; skip non-Linux work."
---

# linux-systems-professional-usage

## Registry Trigger

**Use when**

- Linux services depend on systemd, journald, daemons, signal handling, PID files, or PID 1.
- Isolation or access involves cgroups, namespaces, procfs, sysfs, ulimit, sockets, sudo, capabilities, seccomp, SELinux, or AppArmor.
- Distro, kernel, init, container runtime, cgroup v2, unit settings, OOM, FD exhaustion, mounts, tmpfs, logrotate, or DNS resolution (`systemd-resolved`, `/etc/resolv.conf`) change runtime behavior.

**Do not use when**

- no task-local linux systems professional usage decision is required

## Skill Role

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

## Output Contract

- Return a Linux Systems Record with runtime evidence, affected service, process, filesystem, permission, resource or observability contracts, decisions, validation, and residual risk

## Targeted References

| Path | Type | Load when | Do not load when | Required by | Required output |
|---|---|---|---|---|---|
| [benchmarks and patterns](references/benchmarks-and-patterns.md) | benchmark-pattern | service supervision sandboxing path or container mechanisms remain undecided | target platform policy selects one supported Linux mechanism | task-agent, review-agent, analysis-agent | option-comparison, selected-approach |
| [checklist](references/checklist.md) | decision-checklist | change affects process signals filesystem privileges resources or service lifecycle | no Linux runtime or host boundary changes | task-agent, review-agent, analysis-agent | checklist-result, residual-risk |
| [evidence patterns](references/evidence-patterns.md) | evidence-pattern | environment service permission or resource claims need representative proof | current target artifacts and commands prove each affected claim | task-agent, review-agent, analysis-agent | evidence-record, proof-limit, residual-risk |
