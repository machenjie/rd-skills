<!-- Layer: foundation; source: src/foundation/capabilities/routing-navigation-design -->

# routing-navigation-design

## Decision Boundary

Define route identity, parameter and state semantics, navigation intent, guards, redirects, deep-link recovery, history behavior, and route-level evidence. Exclude authorization and page interaction design.

## High-Value Rules

- **Treat route identity as a consumer contract.** Define canonical path, parameters, query state, fragments, aliases, serialization, and compatibility for bookmarks, shared links, analytics, crawlers, and external launchers relevant to the task.
- **Separate reachability from permission.** Route guards may coordinate navigation, but protected actions and resources remain enforced at their authoritative service or policy boundary. Avoid leaking existence through divergent route behavior.
- **Preserve navigation intent through authentication and recovery.** Validate return targets, tenant and account context, stale state, and open-redirect boundaries before resuming an interrupted path.
- **Make redirects deliberate and bounded.** State source, destination, parameter preservation, loop prevention, history replacement or addition, compatibility window, and fallback when the destination is unavailable.
- **Model history and back behavior by user task.** Cover entry from internal navigation, direct link, refresh, external launcher, modal or nested flow, completion, cancellation, and expired state without assuming one stack shape.
- **Give asynchronous destinations honest states.** Distinguish resolving, denied, missing, stale, failed, redirected, pending, and completed outcomes; preserve uncertainty for operations whose server result is not known.
- **Prove canonicalization and recovery paths.** Exercise affected aliases, malformed and encoded parameters, tenant changes, deep links, refreshes, redirect chains, and back transitions with current router and platform evidence.

## Anti-Patterns

- Use a client guard as the authorization boundary or expose resource existence through route-specific denial behavior.
- Redirect broadly while dropping intent, query state, tenant context, or recovery information, or create loops between guards.
- Treat internal click navigation as proof for direct links, refresh, stale bookmarks, external launchers, and browser history.

## Stop Conditions

Escalate when canonical route ownership is unknown, return targets or deep links cross trust boundaries, or compatibility consumers are uninspected. Also escalate when history can repeat consequential actions, routing leaks authorization, or the current environment cannot exercise affected recovery paths.

