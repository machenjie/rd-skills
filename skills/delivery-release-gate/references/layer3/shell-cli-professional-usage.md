<!-- Layer: foundation; source: src/foundation/capabilities/shell-cli-professional-usage -->

# shell-cli-professional-usage

## Decision Boundary

Protect shell-language execution, failure propagation, argument boundaries, secrets, temporary resources, destructive targets, reruns, and interface evidence. Consume non-trivial CLI interface decisions from `cli-daemon-interface-design`.

## High-Value Rules

- Verify the actual shell/dialect and caller contract. Treat `set -e` and `pipefail` as partial controls: explicitly handle expected failures in conditions, pipelines, substitutions, subshells, and cleanup without losing the original status.
- Quote scalar expansions and preserve argument boundaries with arrays and `"$@"`; never rebuild commands with `eval`. Keep secrets out of argv, xtrace, stdout, errors, and process listings, using the tool's supported protected channel.
- Validate shell safety through `mktemp` resources, signal-safe cleanup, canonical destructive targets, explicit authority, fail-safe reruns, and separated stdout/stderr behavior.
- Verify the accepted CLI output and exit contract from current consumers.
- Require machine-readable stdout only for an automation consumer.
- Route grammar, help, configuration precedence, output schema/versioning, and exit-code design to `cli-daemon-interface-design`.

## Anti-Patterns

- `set -e` is suppressed in several control-flow contexts, while pipeline consumers can terminate producers normally; untested strict mode can exit incorrectly or hide failure.
- An empty, relative, symlinked, or environment-derived destructive target can bypass a superficial string check.
- Cleanup traps can overwrite the command's real exit status.

## Stop Conditions

- Escalate production/release, elevated privilege, destructive resources, secret-bearing commands, or attacker-controlled evaluation when authority, rollback, or safer language/tooling is unresolved.
- Route unresolved non-trivial command grammar, help, configuration precedence, output compatibility, and exit semantics to `cli-daemon-interface-design`.

