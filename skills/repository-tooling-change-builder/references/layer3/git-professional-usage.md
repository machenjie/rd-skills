<!-- Layer: foundation; source: src/foundation/capabilities/git-professional-usage -->

# git-professional-usage

## Decision Boundary

Define worktree/index evidence, ownership, conflict resolution, history-mutation limits, nested/generated handling, and recovery proof. Exclude code correctness and administration.

## High-Value Rules

- **Inspect repository state before mutation.** Resolve branch or detached HEAD, upstream, worktree/index changes, conflicts, nested repos, sparse scope, ignored/generated files, and edit ownership.
- **Preserve unrelated user work.** Limit staging, cleanup, restoration, and conflict resolution to proven task-owned paths; stop when ownership is unclear.
- **Resolve conflicts by semantic authority.** Use merge-base comparison, source-owned regeneration, and combined-behavior checks instead of manual edits to generated outputs.
- **Verify shared-ref authority before history rewrites.** Confirm published, protected, reviewed, tagged, or consumed ref state before proposing history rewrites.
- **Bound force-with-lease updates explicitly.** Record exact remote ref, expected object ID, observed lease basis, and concurrent or server-policy proof limits.
- **Keep commits behaviorally coherent.** Separate generated churn, moves, refactors, behavior, migrations, and cleanup when mixing hides causality or recovery.
- **Preserve nested and generated integrity.** Keep submodule identity, source-to-output lineage, executable bits, renames, case behavior, and platform metadata intact.
- **Create a recoverable evidence trail.** Record pre-mutation refs, intended ref changes, conflict decisions, validation, and recovery refs without leaking unrelated diffs.

## Anti-Patterns

- Discard, overwrite, stage, or rewrite changes whose ownership and scope are unproven.
- Edit generated-file conflicts manually while leaving authoring source or generators inconsistent.
- Force shared history or collapse unrelated changes because local checks look green.

## Stop Conditions

- Escalate when edit ownership, conflict semantics, generated source authority, or shared/protected ref authority is unresolved.
- Escalate when nested repository state is inconsistent or consequential mutation lacks recovery evidence.
- Stop a force update if the remote tip advanced or the lease basis may have refreshed independently.

