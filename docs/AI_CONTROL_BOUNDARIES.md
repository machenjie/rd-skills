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

## Coding in an evolving repository

Every Task entry uses the shared coding rules when it writes code. Start with
the owning target, affected contracts and nearby tests. Apply project policy,
then verify the module's actual build, runtime, conventions, error handling and
supported consumers. A small local change can stop there. Resolve a conflict
between a binding rule and a nearby example before copying the example.

Use one implementation language per module. A C++ target may coexist with a
separately owned Python tool. Do not extend a legacy Python helper in that C++
target or embed a new script in its tests. Identify modules by responsibility,
build and delivery evidence. Classify declarations, generated outputs and
embedded logic by what executes. Preserve unchanged legacy files and regenerate
derived outputs from their owning sources.

Recheck the relevant revision, worktree and key contents before editing and
before claiming completion. An already modified file can change again without
changing its Git status. Revisit affected facts, new consumers and dependent
tests. For example, a shorter scheduling period may invalidate timeout logic
while leaving a verified language standard unchanged. Reuse current facts and
keep other contributors' edits intact.

Where the Professional selector offers them, choose optional guidance by the
open question. These are candidates, with no automatic batch load.

| Decision | Foundation guidance |
| --- | --- |
| Which module and source own the change? | `repository-context-map` |
| Which consumers and checks depend on the known owner? | `repository-impact-inspection` |
| Does the change require a new behavior or permit removal? | `minimal-correct-implementation` |
| Which local error or resource convention applies? | `language-idiom-enforcement` |
| Could a default, expression or exit change observable effects? | `code-element-professionalism` |
| Where can a maintainer see the normal path, failures and cleanup? | `code-clarity-maintainability` |

For a v2-only contract that rejects retired fields, a successful v2 test misses
an accidental fallback. Test the rejection too. During a supported migration,
preserve and exercise both versions. Check the actual diff for test weakening,
unnecessary branches and removed obligations. Independent reviewers use
reachable failures for defects, binding rules and their breaches for policy
violations, and equivalent coverage for redundancy. Style remains optional.

Prompts guide behavior. A target project can enforce merge restrictions with
protected CI checks. Preventing writes requires Host controls over the relevant
write channels. rd-skills installs neither enforcement mechanism.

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
