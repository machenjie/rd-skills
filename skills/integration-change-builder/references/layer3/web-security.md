<!-- Layer: foundation; source: src/foundation/capabilities/web-security -->

# web-security

## Decision Boundary

Trace web sources to render, navigation, state-change, fetch, upload, cross-origin, cookie, embedding, or protected-action sinks. Own control-placement and bypass proof, not permission or credential policy.

## High-Value Rules

- Map the changed web source through trust transitions.
- Classify its effective web sink.
- Select the owning control or evidence Reference.
- While that decision is active, load only its named Reference.

## Anti-Patterns

- Reject generic sanitizer, UI signal, hostname, extension, identity, framework-default, or header claims without final-context and deployed-behavior evidence.

## Stop Conditions

- Escalate unknown reachability, missing request integrity/object authorization, or unbounded server-fetch destinations.
- Escalate ambiguous active content, broadened cross-origin credentials, or unverified deployed controls/bypasses.

