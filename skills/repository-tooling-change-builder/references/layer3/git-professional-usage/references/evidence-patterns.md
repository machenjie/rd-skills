# Git Evidence Patterns

- Worktree state: branch, upstream, status, staged diff, unstaged diff, and untracked paths.
- Ref state: merge base, source branch, target branch, relevant tag, or reflog ref when needed.
- Conflict evidence: conflicted paths, ours/theirs/base inspection, source-of-truth decision, and generated policy.
- Validation evidence: command, exit code, and what changed path or behavior it covers.
- Rollback evidence: revert path, backup branch, reflog entry, or why rollback is not available.

## Tool Permission Boundary

Inspect history and refs with commands such as `diff`, `show`, `log`, and `merge-base`. Plain `git status` can lock and refresh the index even when staged contents stay the same. Use `git --no-optional-locks status` to suppress that optional write during read-only inspection.

Local writes include `add`, `commit`, `merge`, `rebase`, `cherry-pick`, `reset`, `clean`, and worktree changes. Remote writes include push, tag push, branch deletion, and force-with-lease.

## Failure Isolation With Git Bisect

Use an authorized clean worktree with no active bisect session. Leave unprotected changes untouched.
Record the starting branch or detached HEAD, commit, index and worktree status.
Confirm the project's test passes on a known good ancestor and reproduces the target failure on the bad commit.
If testing endpoints changes the checkout, restore and verify the original checkout before starting bisect and on early failure.

Run `git bisect start <bad> <good>` and keep the test and environment consistent.
Mark a revision bad for the target failure and good for a confirmed pass.
Stop if results fluctuate or contradict a single transition.
Use `git bisect skip` when an unrelated failure prevents testing.
If skips obscure the boundary, report the remaining candidates.
Check a unique candidate against its relevant parents. Bisect alone cannot establish the cause.

Capture the relevant decisions from `git bisect log` before cleanup.
On completion or interruption, use `git bisect reset` for the active session you started. Leave other sessions untouched.
Verify HEAD, branch, index and worktree against the initial state. Escalate unexpected changes without discarding them.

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
