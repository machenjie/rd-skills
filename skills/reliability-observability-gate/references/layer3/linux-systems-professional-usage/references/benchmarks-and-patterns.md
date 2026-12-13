# Linux Systems Benchmarks And Patterns

- systemd service, unit, timer, socket activation, and sandboxing documentation.
- Linux man-pages for signals, procfs, capabilities, namespaces, cgroups, limits, sockets, and permissions.
- CIS Linux Benchmarks for host hardening.
- Container runtime guidance for PID 1, cgroups, capabilities, seccomp, and read-only filesystems.
- FHS path conventions for state, cache, config, logs, and runtime files.

## Pattern Matrix

Choose rows by affected behavior. For a change confined to service logs, use the logs row and the unit settings that determine routing.

| Surface | Required pattern | Evidence |
| --- | --- | --- |
| systemd service | Effective settings for the changed unit behavior, such as identity, restart, timeout or hardening | Unit file and relevant `systemctl show` properties |
| container shutdown | signal forwarding and child reaping | SIGTERM test or runtime config |
| cgroup limits | Applicable CPU, memory, and process-count budgets | Effective cgroup controller values and runtime configuration |
| file-descriptor limits | Effective per-process descriptor budget | Process limits plus applicable supervisor/container configuration and exhaustion evidence |
| permissions | least privilege and explicit ownership | `stat`, unit user, install script |
| logs | authorized destinations per stream, redaction and intended duplication | effective stdout/stderr routing and a redacted delivery sample per configured sink |
| package script | idempotent upgrade and accepted recovery or explicit irreversible limits | install/remove dry run or test of the selected path |

## systemd Review

For startup and identity, inspect the affected `ExecStart`, `User`, `Group`, `WorkingDirectory` or `EnvironmentFile` settings. For restart or shutdown, check `Restart`, `RestartSec`, `StartLimitBurst`, `TimeoutStopSec` or `KillSignal` as applicable. Resource and access changes may involve `LimitNOFILE`, `NoNewPrivileges`, `PrivateTmp`, `ProtectSystem` or `ReadWritePaths`. For routing, inspect the effective logging settings.

## Container Host Review

Verify the host/container boundary involved in the claim. For example, shutdown depends on PID 1 and stop timeouts, saturation on effective cgroups and limits, and access on mounts, capabilities and security profiles. Check DNS when resolution is affected.
