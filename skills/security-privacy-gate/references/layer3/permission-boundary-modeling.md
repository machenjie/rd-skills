<!-- Layer: foundation; source: src/foundation/capabilities/permission-boundary-modeling -->

# permission-boundary-modeling

## Decision Boundary

Own permission authority, scope, enforcement, collection, bulk, denial, delegation, and negative proof; exclude identity and credential lifecycle.

## High-Value Rules

- Resolve decision inputs from trusted identity, resource, relationship, policy, or lifecycle state.
- Enforce the decision before protected disclosure or effect on each in-scope path.
- Enforce permissions before collection outputs.
- Define explicit behavior for mixed tenant bulk actions.

## Anti-Patterns

- Do not infer permission from authentication, UI hiding, gateway scope, internal callers, or caller fields.

## Stop Conditions

- Stop on untrusted authority, unreachable enforcement, ambiguous scope, unsafe collection or bulk behavior, unbounded delegation, incompatible denial, or unowned paths.

