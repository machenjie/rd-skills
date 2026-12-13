# Linux Systems Evidence Patterns

Select evidence for the runtime behavior being changed or claimed. A log-routing check traces each affected stream to its authorized sinks using effective settings and redacted delivery samples.

- Environment: distro, kernel, architecture, init, cgroup version, container/runtime, filesystem, and user.
- Service: unit file or supervisor config, restart policy, timeouts, env files, limits, and hardening.
- Process: PID tree, signal handling, child reaping, readiness, sockets, and fd limits.
- Filesystem: path ownership, permissions, mounts, temp directories, logs, and secrets.
- Observability: log sink, metrics, alert threshold, and runbook command.

## Tool Permission Boundary

Classify commands as read-only (`systemctl status`, `journalctl`, `ps`, `ss`, `lsof`, `cat /proc`, `stat`) or state-mutating (`systemctl restart`, package install/remove, sysctl write, chmod/chown, mount, kill`). State actual authority, isolation, the selected recovery path, and irreversible limits for state-mutating commands.

## Handoff Shape

```
Linux Systems Usage Record
- Runtime surface:
- Environment evidence:
- Affected contract and evidence:
- Validation:
- Residual risk:
```

## Blocking Conditions

Block a shutdown claim if signal handling, drain or completion remains unverified. Block a resource or saturation claim if the effective limit or exhaustion behavior is unknown.

Block and escalate observed unjustified root execution or broadly readable secret files. A package or service mutation requires accepted recovery or an explicitly owned irreversible boundary.
