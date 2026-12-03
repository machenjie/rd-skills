# Git Evidence Patterns

- Worktree state: branch, upstream, status, staged diff, unstaged diff, and untracked paths.
- Ref state: merge base, source branch, target branch, relevant tag, or reflog ref when needed.
- Conflict evidence: conflicted paths, ours/theirs/base inspection, source-of-truth decision, and generated policy.
- Validation evidence: command, exit code, and what changed path or behavior it covers.
- Rollback evidence: revert path, backup branch, reflog entry, or why rollback is not available.

## Tool Permission Boundary

Inspect history and refs with commands such as `diff`, `show`, `log`, and `merge-base`. Plain `git status` can lock and refresh the index even when staged contents stay the same. Use `git --no-optional-locks status` to suppress that optional write during read-only inspection.

Local writes include `add`, `commit`, `merge`, `rebase`, `cherry-pick`, `reset`, `clean`, and worktree changes. Remote writes include push, tag push, branch deletion, and force-with-lease.

## Handoff Shape

Use:

```
Git Professional Usage Record
- Operation:
- State inspected:
- Ownership boundary:
- Decision:
- Validation:
- Rollback:
- Residual risk:
```

## Blocking Conditions

Block completion when unrelated user changes would be staged or discarded, a generated-artifact conflict lacks source authority, or a destructive command lacks rollback notes. The same block applies when remote history would be rewritten without branch ownership.
