# Service Worker and Cache Contracts

Use this Reference only for the named service-worker-and-cache-contracts decision.

## Decision Rules

- Treat service workers as interruptible event handlers: bind registration scope, version, install, activation, client handoff, cache keys, freshness, fallback, and deletion.
- Pass the required cache-preparation promise to `event.waitUntil()` during install.
- In the target browser, a rejected cache promise should fail installation. An existing active worker should still serve its previous cache.
- Prevent old and new code from consuming incompatible cache contents; define bounded offline fallback and recovery.
- Do not depend on persistent execution or infer that BFCache performs network revalidation.
- Bind lifecycle and cache claims to current target-browser tests and application-owned version evidence.

Return the service-worker state decision, cache recovery, exercised failure paths, validation plan, and residual risk.
