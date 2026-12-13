<!-- Layer: foundation; source: src/foundation/capabilities/kubernetes-gateway -->

# kubernetes-gateway

## Decision Boundary

Define Kubernetes desired and effective runtime boundaries for workload lifecycle, identity, traffic, capacity, rollout, and recovery. Exclude image construction, pipeline mechanics, and data migration.

## High-Value Rules

- Choose workload and controller semantics from identity, restart, storage, scheduling, concurrency, completion, and ownership needs. A familiar resource kind is not evidence that its lifecycle matches the process.
- Separate startup, readiness, liveness, termination, and traffic-drain outcomes. Probe the failure a restart or traffic decision can actually correct; dependency failure in liveness can create a restart storm.
- Derive requests, limits, scaling, disruption, placement, failure-domain behavior, and proof limits from current workload consequences.
- Bind service identity, workload identity, namespace, permissions, secret or configuration source, and network reachability to the changed trust boundary. Isolation choices come from current platform policy and reachable access rather than a universal manifest recipe.
- Define the traffic contract across service and gateway layers: listener, host/path/method, backend, TLS, authentication, timeout, retry, body, rate, source, tenant exposure, and external DNS/edge ownership that actually change.
- Define one release identity across rendered workload, image digest, configuration and secret versions, routes, policies, and target.
- Verify intended manifests separately from admitted and live state.
- Model mixed-version behavior, in-flight work, hooks, custom resources, persistent state, external routes, watch signals, stop conditions, and reversal or forward recovery. Live mutation requires explicit target and authority.

## Anti-Patterns

- Copying probes, resources, replica/disruption settings, identities, or network policy from another workload without consequence evidence.
- Treating a rendered manifest, package rollback, or controller success as proof of live traffic, capacity, secret rotation, data, or external-route recovery.
- Folding image provenance, pipeline enforcement, data migration, and final release approval into the cluster resource decision.
- Expanding public, tenant, namespace, or cloud-identity exposure without an explicit owner and reversal boundary.

## Stop Conditions

- Escalate when live target/authority, privilege, public exposure, stateful lifecycle, custom-resource compatibility, traffic ownership, or a coupled irreversible effect cannot be bounded before mutation.

