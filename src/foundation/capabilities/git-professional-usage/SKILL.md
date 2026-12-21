---
name: git-professional-usage
description: "`analysis-agent`/`task-agent`/`review-agent`: use when merges, rebases, conflicts, history rewrite, generated files, or recovery need evidence; skip when Git is irrelevant."
---

# git-professional-usage

## Registry Trigger

**Use when**

- PR review feedback needs current-commit triage, even when Git history remains unchanged.
- Resolve merge, rebase, or cherry-pick conflicts using merge base, ours/theirs, and source of generated outputs.
- Separate user changes, unrelated staged changes, and unstaged work across index, staged diff, submodules, and sparse checkout.
- Choose branch names, commit messages, or commit boundaries.
- Isolate a failure by bisecting.
- Check upstream ref and protected-branch policy before history rewrite or force-with-lease, plus release tags and signed tags.
- Assess overwrite and rollback risk before reset or revert using stash, reflog, or backup branch.

**Do not use when**

- task concerns no version-control behavior or history decision

## Skill Role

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

## Output Contract

- version-control decision with repository state, ownership boundary, semantic conflict resolution, bounded history mutation, coherent change grouping, generated and nested handling, recovery evidence, and residual risks

## Targeted References

| Path | Type | Load when | Do not load when | Required by | Required output |
|---|---|---|---|---|---|
| [benchmarks and patterns](references/benchmarks-and-patterns.md) | benchmark-pattern | Merge, rebase, recovery, generated-authority, or conflict strategies need calibration | Only read-only worktree inspection is required | review-agent, analysis-agent, task-agent | option-comparison, selected-approach |
| [checklist](references/checklist.md) | decision-checklist | Git work affects conflicts, destructive state, remotes, or generated files | No repository state mutation is authorized | review-agent, analysis-agent, task-agent | checklist-result, residual-risk |
| [evidence patterns](references/evidence-patterns.md) | evidence-pattern | Safety claims need current worktree, refs, validation, and rollback evidence | No Git mutation or recovery claim needs proof | review-agent, analysis-agent, task-agent | evidence-record, proof-limit, residual-risk |
| [review feedback triage](references/review-feedback-triage.md) | targeted | Current PR comments require validity triage implementation mapping or reply decisions | No review feedback needs disposition | analysis-agent, task-agent, review-agent | decision-record, validation-plan, proof-limit |
