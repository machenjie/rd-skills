<!-- Layer: foundation; source: src/foundation/capabilities/web-platform-professional-usage -->

# web-platform-professional-usage

## Decision Boundary

Own browser-runtime semantics; exclude component workflow, product state, language rules, servers, web security, and framework conventions.

## High-Value Rules

- Bind behavior to current supported-engine and version evidence.
- Keep browser policy separate from application authorization.
- Load only the named runtime decision whose behavior is open.

## Anti-Patterns

- Do not substitute local success, specification presence, or one-engine behavior for web-platform evidence.

## Stop Conditions

Stop on unknown browser versions, origin ownership, navigation, storage lifetime, cache authority, or event ordering; return security, language, or implementation ownership.

