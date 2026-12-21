---
name: maintain-project-guidance
description: "Use `task-agent` to create, migrate or edit project or module agent instructions or local Skills. Use `review-agent` for read-only audits including AGENTS.md. Exclude coding, examples, CI and developing this Skill."
---

# Maintain Project Guidance

## Role

- **Task mode (`task-agent`):** Maintain authorized guidance.
- **Review mode (`review-agent`):** Audit effective rules read-only.

Work standalone. Preserve assigned routes. Ordinary work needs no Main, maintainer or history.

## When To Use

- Create, migrate or revise project or module agent instructions or local Skills.
- Review effective agent guidance for quality or stale rules.

## Do Not Use

- Following guidance during implementation.
- Documentation examples, CI tests or ordinary coding.
- Development of the maintenance package itself.

## Required Inputs

- Goal, exclusions, acceptance, protected behavior and known consumers.
- **Task mode (`task-agent`):** project sources and write scope.
- **Review mode (`review-agent`):** bounded guidance and current evidence.

## Professional Decision Rules

- Honor host-resolved invocations and route raw text by deliverable, excluding examples, CI, installers and guided coding.
- Bind restrictions to objects and phases: global write bans select Review, partial bans keep other writes, and roles grant none.
- Separate review scope, write authority and protections across project guidance and workflows, tracing upstream, module and consumer impact.
- Separate maintainer capabilities from target delivery across host configs, indexes, references, generators and consumers.
- Independently enumerate authorized candidates beyond indexed directories, including hidden entries.
- Reconcile by source and scope, deriving expected behavior from independent acceptance, decisions and failures even when empty.
- Test expectations via natural tasks, effective entries, applicable bodies, references and overrides. Names and links cannot establish behavior.
- Apply instruction and workflow decisions independently despite unchanged contracts: cover all judgments for creation, migration or full review, else follow impact.
- Reuse checks and workflows, keep shared navigation at root, localize module differences and respect one language per module.
- Distinguish facts, history, approvals, inferences and proposals with counterevidence. Existing retries, fallbacks and compatibility need policy evidence.
- Revalidate inputs before reuse, trace changed dependencies and close proven no-ops or harmless typos promptly.
- Check ownership, concurrent edits, handwritten sections and exact text before minimal source edits, then verify combined behavior and repeatability.
- Resume unfinished work by reconciling original and added obligations with final guidance, accounting for displaced objects and cancellations.

## High-Value Gotchas

- Forecasts cannot retire active contracts.

## Execution Checklist

- **Task mode:** Verify affected behavior.
- **Review mode:** Challenge near misses.

## Stop / Escalation Conditions

- Separate rule approval, this write and ongoing authority. Reading grants no execution rights.
- Exclude secrets from guidance and evidence.
- Pause only affected actions for ambiguity, missing prerequisites or conflicts. Keep originals and isolate unresolved candidates.
- Offer evidence, options, costs, recommendation and reversal conditions when paused, accepting deferral.
- Resolve undecided capability and owner Reference selections independently. Exact selections, including explicit empty lists, still need project checks.
- Report missing material before affected judgment, retaining locked selections and returning evidenced gaps without rerouting.
- Fill accessible gaps or assess supplied material only. Never infer full coverage from samples, counts, read logs or failed tools when closing a review.
- Require a supported disposition for every candidate or proven equivalent group, matching each critical obligation to effective content, enforced checks or an explicit gap.

## Output Contract

- **Task mode (`task-agent`):** material changes or justified preservation, evidence, affected checks and residual gaps.
- **Review mode (`review-agent`):** findings by scope, consequences, correction and proof limits.
- Summarize broad work with scope changes, checks, rationale and exceptions via independent goal reconciliation or self-check.
- Distinguish object coverage, verified behavior and pending fixes across reachability, observed reads, boundary choices and independent results.

## Targeted References

| Path | Type | Load when | Do not load when | Required by | Required output |
|---|---|---|---|---|---|
| [instruction decisions](references/instruction-decisions.md) | targeted | Create, migrate, substantively revise or review project instructions for quality, including ambiguity or duplication under an unchanged contract | No project instructions are in scope, a typo changes no behavior or current evidence settles every affected judgment | task-agent, review-agent | decision-record, residual-risk |
| [workflow decisions](references/workflow-decisions.md) | targeted | Create, migrate, substantively revise or review a local Skill or workflow for quality, including rationale or when to switch under an unchanged contract | No workflow is in scope, a typo changes no behavior or current evidence settles every affected judgment | task-agent, review-agent | selected-approach, validation-plan, proof-limit |
| [entry and evidence](references/entry-and-evidence.md) | evidence-pattern | Inventory, coverage, scope changes, entry choice, host delivery, cost or executor behavior need verification | Coverage and delivery are established with no selection, cost or evidence question remaining | task-agent, review-agent | evidence-record, proof-limit, residual-risk |
| [change and recovery](references/change-and-recovery.md) | targeted | Evidence reuse, impact, expiry, migration, write safety, repeatability or observed failures need investigation | No lifecycle or recovery issue remains after checking current evidence | task-agent, review-agent | decision-record, validation-plan, proof-limit |
