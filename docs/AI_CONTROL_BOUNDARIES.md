# AI Control Boundaries

This document defines the authority, permission, evidence, and context boundaries
between the hookless concept and the detailed execution model.

## Control Authority

A direct request lets the AI coordinate visible Skills according to the
user's goal. Each Professional Skill supplies its own role prompts. If the
optional `main-control-agent` prompt coordinates the work, the assigned
workers inherit the chosen route and scope. Only Main uses the control Skill.
When permitted, Main launches a general-purpose subagent with the assigned
role and Professional SKILL.md. The recipient loads the matching local prompt.
Main coordinates and checks returned evidence. If delegation is prohibited,
unavailable or fails, report that limit and exit Main before direct work.
Task owns local discovery,
bounded writes, and fresh validation. Analysis resolves concrete questions
read-only. Review reports findings without repairs. A self-check in the
implementing session cannot satisfy an independent review request.

A user request authorizes only the bounded internal work needed for that request.
Material scope or behavior choices, destructive or production operations,
permission elevation, irreversible data change, and otherwise unknowable
requirements remain user decisions. Detailed role capabilities and handoffs are
canonical in the [Subagent model](SUBAGENT_MODEL.md).

## Permission and Host Enforcement

The host controls tools, permissions and isolation. The role prompts describe
how to use those capabilities. They grant no extra permissions and do not
create a sandbox. Analysis and Review must use only read-only observations
even when the host exposes a writable shell.

Task may expand normal repository discovery to locate owners, callers and
tests. Keep writes within the authorized scope after path and symlink
normalization. Destructive, production, privileged, sensitive external-data
and irreversible effects remain subject to authorization and host enforcement.

Only an actual tool, permission, sandbox or required-artifact failure proves an
execution blocker. Report the operation and observed output against the same real
task identity. Prior authorization remains effective across retries; after two
same-path failures another attempt needs a changed hypothesis, material or gap.

## Evidence Boundary

Current source, actual tool output and post-final-edit validation support
completion. Summaries, precise paths and hashes do not substitute for inspected
content or prove complete coverage. When independent Review is selected, provide
the actual current diff or artifact, source, validation and proof limits. Formal
handoffs are optional unless a real consumer or boundary requires them.

Build and package fingerprints protect source-to-dist freshness and real
cross-boundary provenance. Ordinary tasks need no signature, readiness record,
private evidence ledger or internal task-state database. The [Operating
model](OPERATING_MODEL.md) describes the evidence and completion behavior.

## Skill and Context Boundary

Each coordinated assignment receives one primary Professional Skill. Direct
requests can combine installed Skills. Each Skill selects concretely triggered
Layer 3 guidance within that Skill's role and scope. Independent Review
receives its own expertise only when selected. The Runtime never exposes Foundation or
Domain items as Host top-level Skills. It opens each capsule-named compiled item
directly behind the Professional selector and only the necessary Targeted
References. Workers do not preload catalogs, scan Layer 3 directories,
rerun global routing, or gain target-repository authority merely because a
host-native Skill loader is available.

Use the [Operating model](OPERATING_MODEL.md) for runtime delivery, coordination,
and evidence. Use the [Subagent model](SUBAGENT_MODEL.md) for the four roles,
context isolation, parallelism, completion, and review separation.
