# Controller API Implementation Checklist

Before applying this checklist, derive checks from the current route's transport boundary and owning service contract. Exclude adjacent mechanisms whose trigger is absent; route triggered business, authorization, persistence, or domain decisions to their owners.

## Scope And Boundaries

- Find the route, method and operation owner. Identify the authoritative sources for the API contract and generated artifacts.
- Follow the request through the middleware and auth chain. Locate the sources of the request context and correlation ID, then find the validator or schema for the operation.
- Trace the handoff to the service and mapper, and find the error catalog used by the endpoint.
- Parse transport inputs without embedding business decisions, persistence calls, transaction control, or provider calls.
- Delegate workflow, transactions, domain decisions, object authorization, and idempotency execution outside the controller.
- Reject raw request binding, controller-owned ownership decisions, repository calls, domain-object responses, and raw exception responses.

## Transport Responsibilities

- Invoke trusted validation before service invocation and map validation failures to stable field-level errors.
- Extract authentication context from trusted middleware/session/token state, not body/query-supplied identity.
- Forward subject, tenant, scopes/roles, correlation id, idempotency key, and validated command/query to the use case.
- Map service results to response DTO, status code, headers, content type, pagination, and rate-limit or retry metadata.
- Map known errors to the current or explicitly accepted client-safe error contract.
- Use RFC 7807/9457 Problem Details only when that protocol is selected.
- Hide stack traces, SQL/provider details, secrets, PII, tenant ids, and internal policy names.
- Enforce content negotiation, size/page limits, multipart/streaming limits, and idempotency header syntax at the transport boundary when applicable.

## Evidence And Tests

- Confirm repository inspection shows controller delegates business logic, persistence, authorization decisions, transactions, and provider calls.
- Reconcile prior task evidence, old API docs, generated controllers, copied handlers, and prior validation against current contract and route wiring.
- Reuse and run selected evidence for the affected success, validation failure, auth context extraction, status code mapping, error body format, headers, and service-not-called invalid cases.
- Add or change mocked-service controller unit tests only when a material coverage gap remains and that boundary faithfully proves the mechanism.
- Add or reference contract/security/integration evidence for API shape, object authorization, idempotency behavior, content negotiation, and large payload behavior when those risks are selected.
- Map each controller responsibility to validation evidence, what the evidence proves, what it does not prove, residual risk, owner, and recommended next step.
