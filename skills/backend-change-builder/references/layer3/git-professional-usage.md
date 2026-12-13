<!-- Layer: foundation; source: src/foundation/capabilities/git-professional-usage -->

# git-professional-usage

## Decision Boundary

Define worktree/index evidence, change ownership, semantic conflict resolution, history-mutation limits, generated/nested repository handling, recovery, and version-control proof. Exclude code correctness and administration.

## High-Value Rules

- **Inspect repository state before mutation.** Resolve current branch or detached state, upstream, worktree and index changes, conflicts, nested repositories, sparse scope, ignored or generated files, and ownership of pre-existing edits.
- **Preserve unrelated user work.** Limit staging, cleanup, restoration, and conflict resolution to proven task-owned paths, and stop when ownership cannot be established safely.
- **Resolve conflicts by semantic authority.** Resolve source ownership through merge-base comparison, source-owned regeneration, and combined-behavior validation.
- **Bind history mutation to shared authority.** Determine published/protected/reviewed/tagged/consumed ref state, including exact remote ref, expected object ID, separately observed stable lease basis, and concurrent/server-policy proof limits for force updates.
- **Keep commits behaviorally coherent.** Separate generated churn, movement, refactoring, behavior, migration, and cleanup where combining them would hide causality, review, recovery, or bisection evidence.
- **Handle nested and generated surfaces explicitly.** Preserve submodule or workspace identity, source-to-output lineage, executable bits, renames, case behavior, and platform-sensitive metadata.
- **Create a recoverable evidence trail.** Record pre-mutation identity, intended ref changes, conflict decisions, validation, and available recovery references without exposing unrelated diff content.

## Anti-Patterns

- Discard, overwrite, stage, or rewrite changes whose ownership and scope are not proven.
- Resolve generated-file conflicts by hand while leaving the authoritative source or generator inconsistent.
- Force shared history or collapse unrelated changes because the resulting tree appears correct locally.

## Stop Conditions

Escalate when work ownership is ambiguous, shared or protected history lacks authority, conflict semantics are unknown, or generated source authority is unknown. Also escalate when nested repository state is inconsistent or consequential mutation lacks recovery evidence. Stop a force update when the remote tip advanced or the lease basis may have refreshed independently.

