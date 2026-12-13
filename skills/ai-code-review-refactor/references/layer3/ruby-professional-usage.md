<!-- Layer: foundation; source: src/foundation/capabilities/ruby-professional-usage -->

# ruby-professional-usage

## Decision Boundary

Protect Ruby control flow, dynamic calls, resource cleanup, and concurrent context.

## High-Value Rules

- Trace the real receiver, method lookup, visibility, and missing-method behavior before changing dynamic calls.
- Classify blocks, ordinary Procs, and lambdas for arguments, return, break, and escaping lifetime.
- Inspect lazy enumeration and repeated traversal before moving side effects across iteration boundaries.
- Match rescue scope to the intended exception family and preserve cleanup through `ensure`.
- Define separate ownership for shared object state, thread variables, and fiber-local context.
- Observe thread failures and completion through the actual concurrency owner.
- Validate runtime-specific scheduling assumptions against the selected Ruby engine and version.

## Anti-Patterns

- An escaped Proc returns into an expired caller or changes a loop's exit behavior.
- Default rescue is treated as catching every exception.
- Fiber-local state is assumed to follow every thread execution path.
- A long-running worker retains request objects or silently loses a background failure.

## Stop Conditions

- Resolve receiver lookup, escaping block control, and concurrent-state ownership before changing their effects.

