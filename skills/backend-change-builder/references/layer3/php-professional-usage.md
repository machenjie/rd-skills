<!-- Layer: foundation; source: src/foundation/capabilities/php-professional-usage -->

# php-professional-usage

## Decision Boundary

Protect PHP value semantics, class resolution, error handling, and request or process state.

## High-Value Rules

- Bind coercion and comparison behavior to the target PHP version and boundary types.
- Distinguish missing values, null, false, zero, and empty strings where the contract distinguishes them.
- Inspect the actual entrypoint, autoloader order, class identity, and case-sensitive deployment behavior.
- Preserve intended handling for exceptions, engine errors, and cleanup failures.
- Define state lifetime from the actual process model, including static variables and retained objects.
- Release resources through explicit owner paths, including exceptional exits and repeated work.
- Verify affected behavior through the deployed SAPI or long-running execution model.

## Anti-Patterns

- Loose equality or implicit conversion turns invalid input into a valid identifier or amount.
- A successful local autoload hides case mismatches on the deployment filesystem.
- A worker assumes request teardown resets globals, caches, transactions, or subscriptions.
- Destructor timing is used as the sole proof that an external resource closed correctly.

## Stop Conditions

- Resolve target PHP/SAPI behavior before relying on coercion, autoloading, or request cleanup.

