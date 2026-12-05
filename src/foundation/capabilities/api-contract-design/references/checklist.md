# API Contract Design Checklist

- Define operation name, method, path, and resource semantics.
- Define authentication and authorization requirements.
- Define request schema, response schema, and examples.
- Define status codes and stable error codes.
- Define collection filters, maximum page size and sort order with a unique tie-breaker.
- Scope cursors to the query and authorized reader. Document how inserts, deletions and sort-key changes affect the chosen snapshot or live traversal.
- Define idempotency key scope, retention, and replay behavior for side effects.
- Define compatibility, versioning, and deprecation behavior.
- Confirm the contract can be expressed in OpenAPI or equivalent form.
- Define contract tests for clients and server behavior.
