<!-- Layer: foundation; source: src/foundation/capabilities/git-professional-usage -->

# git-professional-usage

## Decision Boundary

Define worktree/index evidence, ownership, conflict resolution, history-mutation limits, generated/nested handling, and recovery proof. Exclude code correctness.

## High-Value Rules

- **Inspect state before mutation.** Resolve branch/HEAD, upstream, worktree/index diffs, conflicts, submodules, sparse scope, ignored/generated files, and ownership.
- **Preserve unrelated work.** Limit staging, cleanup, restoration, and conflict edits to proven task-owned paths; stop if ownership is unclear.
- **Resolve conflicts by authority.** Use merge-base comparison, source-owned regeneration, and combined-behavior checks rather than hand-editing generated artifacts.
- **Verify shared-ref authority.** Confirm published, protected, reviewed, tagged, or consumed ref state before proposing history rewrites.
- **Bound force-with-lease updates.** Record remote ref, expected object ID, observed lease basis, and concurrent or server-policy proof limits.
- **Keep commits coherent.** Separate generated churn, moves, refactors, behavior, migrations, and cleanup when mixing hides causality or recovery.
- **Preserve nested and generated integrity.** Keep submodule identity, source-to-output lineage, executable bits, renames, case behavior, and platform metadata intact.
- **Record a recoverable trail.** Capture pre-mutation refs, intended ref updates, conflict choices, validation, and recovery refs without leaking unrelated diffs.

## Anti-Patterns

- Discard, overwrite, stage, or rewrite changes with unproven ownership.
- Hand-edit generated conflicts while leaving authoring sources or generators out of sync.
- Force shared history or collapse unrelated changes because local checks pass.

## Stop Conditions

- Escalate unresolved edit ownership, conflict semantics, generated-source authority, or shared/protected ref authority.
- Escalate inconsistent nested repos, unrecovered consequential mutations, or force updates when the remote tip moved.

