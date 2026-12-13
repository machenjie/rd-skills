<!-- Layer: foundation; source: src/foundation/capabilities/filesystem-process-safety -->

# filesystem-process-safety

## Decision Boundary

Define portable application-runtime safety for local mutation and direct child processes from current platform, runtime, filesystem, trust, and consumer facts.

## High-Value Rules

- Preserve normal correctness whenever a current filesystem effect or direct child-process effect changes; a controlled same-trust environment does not remove correctness work.
- When local creation, replacement, durability, containment, link, permission, ownership, or cleanup semantics are active, load the `atomic-filesystem-commit-and-containment` Reference.
- When direct executable, argv, environment, working-directory, inherited-resource, stdio, exit, timeout, cancellation, descendant, result, or cleanup semantics are active, load the `child-process-invocation-and-completion` Reference.
- Load `trust-sensitive-filesystem-process-protection` only for current related concrete reachable trust evidence or a complete related `critical_unknown`.
- Identify a reachable writer whose authority crosses the resource's trust boundary. Mutability, a different path, possible replacement, or an unspecified unknown cannot establish a less-trusted writer.
- Assess concurrency, durability, retry, and recovery on their own evidence even when all writers share the same trust level.

## Anti-Patterns

- Reject API-name-only correctness claims, blind retry after an unknown result, pipe deadlocks, and kill-as-completion.
- Reject trust-sensitive proof demands based only on mutability, path spelling, future possibility, or a disconnected generic unknown.

## Stop Conditions

- Stop when the target, executable, platform guarantee, commit, descendant scope, or reconciliation owner cannot be bounded.
- Stop trust-sensitive work when a complete related `critical_unknown` leaves actor, authority, or reachable impact unresolved; a generic unknown remains a Proof Limit.
- Reject atomicity, durability, containment, termination, or result claims based only on an API name.
- Route uploads, shell behavior, Linux host operations, build graphs, and service rules to their existing owners.

