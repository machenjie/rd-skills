# Microservice Splitting Benchmarks And Patterns
Use this reference when `microservice-splitting` needs deeper split-force calibration, extraction patterns, distributed-consistency choices, operability readiness, or anti-pattern review. Keep `SKILL.md` focused on selection, evidence, output, and gates.
## Benchmark Anchors
- **DDD / monolith-first:** align deployable boundaries with bounded context, language, aggregate, and a hard independence/scale/ownership/fault/compliance force; otherwise repair the modular monolith.
- **Team Topologies / DORA:** Treat independent code, deployment, and incident ownership plus reduced routine coordination as service-split evidence. Revisit an autonomy claim if normal releases or recovery must stay synchronized across the boundary. Defer production extraction while release requires lockstep deployment.
- **Strangler / branch by abstraction / consumer contracts:** phase behind routing or internal seams and prove mixed-version compatibility before traffic and releases move.
- **Outbox/inbox and Saga:** preserve event identity and the selected protocol's duplicate, failure, and recovery behavior.
- **Compensation and reconciliation:** require these mechanisms when the selected recovery protocol uses them.
- **SRE:** for an independently deployed runtime, derive ownership, service levels, alerts, dashboard/runbook, capacity, cost, and security artifacts from its actual failure modes and operating policy; omit untriggered artifacts with rationale.
## Split Force Calibration
| Force or readiness condition | Supporting evidence | Reject the claimed benefit or defer an unsafe split when |
| --- | --- | --- |
| Business capability | Separate bounded context, policy owner, and lifecycle language | The claimed business boundary lacks distinct rules or language |
| Team ownership as a split force | Accountable owners can release and recover each side independently | Shared release or recovery dependencies undermine the claimed autonomy. One team can operate both sides when capacity and coverage support it. |
| Deploy cadence | One side is blocked by another team's release or freeze window | A release dependency still forces both units to deploy in lockstep |
| Scaling or cost | Measured CPU/memory/IO/traffic divergence or cost isolation need | Scale claim lacks profile, capacity, or cost evidence |
| Fault isolation | When fault isolation is a split force, failure on one side has a defined contained or degraded outcome instead of uncontrolled propagation. | Dependency failure violates the accepted isolation, latency, or availability requirement |
| Compliance or data perimeter | Show how extraction enforces required separation or narrows the relevant residency, tenant or audit scope | The claimed reduction leaves the same data and systems in scope, or required protections fail |
| Contract stability | Public API/event schema is stable and versioned | Contract exposes persistence/domain internals or unknown consumers |
| Operational capacity | Accountable owners and capacity for operating artifacts required by service risks and platform policy exist | Another service would exceed team support capacity |

## Extraction Patterns
| Pattern | Fit | Required evidence |
| --- | --- | --- |
| In-process module boundary first | Split force is weak or data/contract readiness is low | Import rule, public facade, ownership map, and reassessment trigger |
| Strangler routing | Legacy capability can be routed by tenant, endpoint, feature, or workflow | Routing seam, parity checks, traffic switch, rollback trigger, retirement criteria |
| Branch by abstraction | When this pattern prepares a runtime split, decouple internal code before activating the split | Adapter seam, feature flag, old/new behavior parity, cleanup owner |
| Parallel run or shadow traffic | New service can compare outputs safely before serving users | Divergence metric, sample scope, cost owner, privacy boundary, stop condition |
| Expand-contract migration | Schema/API compatibility is required during split | Old/new schema support, backfill, dual-read/write decision, cleanup plan |
| Controlled full cutover | Stateless extraction fits an accepted stop-traffic window and needs no persistent-state migration | In-flight drain, compatibility tests, proven non-overlap, reversible traffic routing, recovery rehearsal, and retirement criteria |
| Merge or recombine | Independence never materialized or cost exceeds isolation value | Deployment coupling evidence, remaining split benefits, owner agreement, migration/rollback plan |

## Distributed Consistency Patterns
- Keep a workflow in-process when required atomicity or recovery cannot be established across the actual participants; missing compensation alone does not reject a supported atomic protocol.
- Choose Saga orchestration for one visible command owner, or choreography only with mature event ownership and observable replay/ordering.
- Use the accepted publication/consumption protocol.
- Select outbox and inbox/dedup where their durable coupling is required.
- Accepted eventual consistency names reconciliation cadence, repair owner, and alerts justified by the failure consequence or policy.
- Avoid two-phase commit as the default service-split answer unless the platform and failure model explicitly support it.

## Operability Readiness Pattern

Before production approval, inventory the risks introduced by the independently deployed boundary:
- name service/release/incident owners and verify deployment, rollback, and escalation paths;
- select SLI/SLO, alerts, dashboards/tracing/log correlation, runbook, capacity, and cost evidence from the accepted availability and recovery risks;
- add secrets/config, identity, network, TLS/certificate, platform, or rehearsal artifacts when the split creates or changes those boundaries;
- when a legacy path remains, name its retirement owner, trigger, and observable traffic evidence.

## Anti-Patterns To Reject

| Anti-pattern | Why it fails |
| --- | --- |
| Splitting because a folder is large | Size is not deploy, scale, ownership, fault-isolation, or compliance evidence |
| Unowned shared writes or direct access to another service's tables | Keeps release and data coupling while adding network and operational cost |
| New service lacks accountable production owners or a required runbook | Leaves incident responsibility or required recovery instructions unproven |
| Synchronous chain violates accepted latency, availability, or failure-isolation limits | Leaves latency or dependency failure outside the accepted budget |
| Full cutover without evidence for compatibility, in-flight handling, acceptance of any required interruption, or recovery | Uncontrolled overlap, unaccepted downtime, or unproved recovery can break consumers |
| Contract exposes ORM models | Future persistence refactors become breaking API changes |
| Strangler with no retirement trigger | Legacy and new service run forever |
| prior task evidence copied into an ADR without source confirmation | Stale assumptions can approve a split whose forces disappeared |
