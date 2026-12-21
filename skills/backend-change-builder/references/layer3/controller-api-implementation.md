<!-- Layer: foundation; source: src/foundation/capabilities/controller-api-implementation -->

# controller-api-implementation

## Decision Boundary

Implement transport parsing, structural validation handoff, trusted identity extraction, application invocation, protocol responses, error mapping, resource bounds, and controller evidence. Exclude business and authorization decisions.

## High-Value Rules

- **Keep the controller at the transport boundary.** Parse protocol input, construct validated application input, pass trusted context, invoke the owned use case, and map its result without embedding product or persistence decisions.
- **Treat external fields as untrusted until the right owner accepts them.** Bound decoding, coercion, multiplicity, size, format, content type, and malformed-input behavior, then hand business validation to the application or domain boundary.
- Derive the subject from trusted authentication and treat caller-supplied tenant selectors as untrusted. Accept the selected tenant only through verified claims or an authorization-owner membership check, rejecting conflicting caller fields.
- Pass resource-action decisions to the authoritative authorization owner.
- **Map responses from the current contract.** Preserve status class, headers, body, content negotiation, pagination or streaming semantics, caching, and no-content behavior without returning persistence or internal domain representations.
- **Map failures by stable external meaning.** Translate recognized validation, absence, authentication, authorization, conflict, domain, dependency, and unexpected failures according to the current API contract while redacting internal detail.
- **Bound streaming and expensive work.** Define body, multipart, decompression, buffering, upload, download, cancellation, timeout, and connection-lifecycle behavior from current capacity and abuse constraints.
- **Test transport behavior at the boundary.** Exercise routing, parsing, malformed input, trusted context, application invocation, response mapping, redaction, cancellation, and affected contract fixtures without replacing real integration proof.

## Anti-Patterns

- Embed pricing, eligibility, permission, state-transition, or persistence decisions in controller branches.
- Trust subject, tenant, role, scope, ownership, or internal IDs from ordinary request fields.
- Return raw exceptions, persistence entities, internal IDs, or framework defaults bypassing the external contract.

## Stop Conditions

Escalate unclear API contracts or identity authority, transport-only authorization, unbounded payload work, or unknown streaming/multipart ownership. Also escalate error mappings that leak sensitive detail or consequential writes lacking domain and security ownership.

