---
name: git-professional-usage
description: "`analysis-agent`/`task-agent`/`review-agent`: use when merges, rebases, conflicts, history rewrite, generated files, or recovery need evidence; skip when Git is irrelevant."
---

# git-professional-usage

## Registry Trigger

**Use when**

- PR review feedback needs current-commit triage with unchanged Git history.
- Merges, rebases, or cherry-picks have conflicts, including generated outputs.
- Dirty worktrees, staged diffs, submodules, or sparse checkouts need ownership separation.
- Branch names, commit boundaries, or bisect isolation need version-control decisions.
- History rewrites, force-with-lease, resets, reverts, or release tags need safety checks.

**Do not use when**

- task concerns no version-control behavior or history decision

## Skill Role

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

## Output Contract

- version-control decision with repository state, ownership boundary, semantic conflict resolution, bounded history mutation, coherent change grouping, generated and nested handling, recovery evidence, and residual risks

## Targeted References

| Path | Type | Load when | Do not load when | Required by | Required output |
|---|---|---|---|---|---|
| [benchmarks and patterns](references/benchmarks-and-patterns.md) | benchmark-pattern | Merge, rebase, recovery, generated-authority, or conflict strategies need calibration | Only read-only worktree inspection is required | review-agent, analysis-agent, task-agent | option-comparison, selected-approach |
| [checklist](references/checklist.md) | decision-checklist | Git work affects conflicts, destructive state, remotes, or generated files | No repository state mutation is authorized | review-agent, analysis-agent, task-agent | checklist-result, residual-risk |
| [evidence patterns](references/evidence-patterns.md) | evidence-pattern | Safety claims need current worktree, refs, validation, and rollback evidence | No Git mutation or recovery claim needs proof | review-agent, analysis-agent, task-agent | evidence-record, proof-limit, residual-risk |
| [review feedback triage](references/review-feedback-triage.md) | targeted | Current PR comments require validity triage implementation mapping or reply decisions | No review feedback needs disposition | analysis-agent, task-agent, review-agent | decision-record, validation-plan, proof-limit |
