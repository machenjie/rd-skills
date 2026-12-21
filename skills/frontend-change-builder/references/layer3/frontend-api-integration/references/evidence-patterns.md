# Frontend API Integration Evidence Patterns

Use this reference when frontend API integration closure depends on validation freshness, operation-level proof, or proof limits. It also covers race or auth evidence, prior source or task evidence claims, and tool permission boundaries. Keep it as an evidence map, not a second lifecycle matrix.

## Operation-To-Validation Map

| Integration claim | Minimum evidence | What it proves | What it does not prove |
| --- | --- | --- | --- |
| Request lifecycle is bounded | Operation list, timeout, cancellation trigger, stale-response rule, and test or review artifact | Inspected operations cannot obviously hang or overwrite current UI state | All browsers, providers, or production latency distributions are safe |
| Mutation retry is safe or disabled | Method, side-effect class, idempotency requirement, retry stop condition, unknown-timeout behavior, and test | Inspected mutation avoids obvious duplicate effects | Server dedupe implementation is correct unless separately verified |
| Auth expiry is recoverable | Expiry response, protected cache disposition and the session owner’s recovery path. Exercise sign-in directly for sessions without refresh, or the permitted bounded refresh and its failure path. | The inspected branch reaches the expected sign-in or denied state and avoids a refresh loop. | Deployed identity-provider behavior or token storage security |
| Response shape is validated | Schema or guard source, consumed fields, malformed fixture, invalid-shape state, and test | Inspected response cannot crash the render path for tested malformed shape | Server contract or all provider variants are compatible |
| Pagination remains coherent | Pagination type, sort/tiebreaker, cursor/filter binding, empty/end states, and edge test or residual risk | Inspected list behavior handles declared pagination edges | All concurrent inserts/deletes or deep page behavior are proven |
| Cache freshness is intentional | Cache key, user/tenant scope, freshness or stale allowance, retention or eviction policy, invalidation triggers, reset trigger, applicable library-option mapping, and test | Inspected cached data has explicit freshness, retention, and reset rules | Production cache pressure or all permission changes are covered |
| Telemetry is safe | Trace/log fields, redaction rule, destination allowlist, token/PII exclusion, and review artifact | Inspected diagnostics avoid obvious secret or PII exposure | External monitoring configuration is fully verified |

## Current Evidence And Freshness

- Treat repository inspection, prior task evidence, generated clients, mocks, stories, and prior validation as selectors until current API client, component, schema, mocks, and tests confirm them.
- Prior "React Query handles it", "client retries safely", "auth wrapper covers 401", or "mock matches contract" claims stay unverified. Acceptance holds only when current source and validation still match the changed operation.
- Mark evidence stale after edits to endpoints, generated clients, consumed fields, cache keys, auth handlers, retry wrappers, pagination, optimistic updates, mocks, tests, reports, or build outputs.
- Map triggered lifecycle, retry, auth, schema, cache, pagination, optimistic-update, telemetry, and handoff decisions for changed operations. Link each to command, test, report, review, or residual risk.

- If live API call, production auth test, third-party mutation, or browser credential change, record environment, owner approval, stop condition, rollback plan, and redaction rule.
- If production telemetry or monitoring query, keep access read-only or approved-connector-scoped, aggregate sensitive labels, and redact tenant/user/secret-bearing fields.
