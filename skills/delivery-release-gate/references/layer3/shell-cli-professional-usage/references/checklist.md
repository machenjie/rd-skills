# Shell CLI Professional Usage Checklist

- Use compatible safety options such as `set -euo pipefail`.
- Quote operands and check glob expansion. For names beginning with a hyphen, use the callee’s supported end-of-options marker or operand-specific API, or reject ambiguous input before invocation.
- Use safe temp files and cleanup traps.
- Validate destructive targets and provide dry-run where possible.
- For an accepted automation consumer, keep stable machine data on stdout and diagnostics on stderr.
- Verify the shell returns the accepted exit semantics for success, expected absence, partial failure, and invalid use.
- Prove idempotency or add safeguards for non-idempotent operations.
- Run ShellCheck or equivalent review where applicable.
