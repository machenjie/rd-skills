---
name: high-risk-design-review
description: "Use `review-agent` for a high-risk Engineering Brief when a critical path, architecture boundary, material risk, or multiple downstream tasks need deeper design evidence. Skip ordinary artifacts."
---

# High-Risk Design Review

## Role

Support `review-agent` in assessing a high-risk Engineering Brief whose
decisions affect multiple downstream tasks. Reject phase-pipeline expansion.

## Professional Decision Rules

- Keep the selected high risk design review decision within its declared owner, inputs, stops, and output contract.
- Test the brief as connected problem/acceptance, owner/invariant, placement/contract/failure, and acceptance-to-validation decisions using current source evidence.
- Compare a plausible alternative at each critical boundary and require a decision only when it changes downstream work, material risk, recovery, or user-visible behavior.
- Reject dependency cycles, conflicting writes, unowned shared contracts, and rollback claims without an executable rollback or forward-repair path.
- Verify that the First Executable Slice is safe, verifiable, and reversible.

## Stop / Escalation Conditions

- Stop when source evidence, acceptance, an accountable owner, or a required user decision is missing.
- Stop when a material consequence lacks executable recovery. For an authorized irreversible transition, verify forward repair and its rollback limit.
- Escalate destructive, production, privileged, irreversible, security, privacy, or financial choices.

## Output Contract

- verdict and blocking design findings
- affected decisions and downstream impact
- First Executable Slice assessment
- validation, rollback, and residual-risk gaps

## JIT Loading

Assigned workers follow the linked role prompt without redelegating. Standalone, match descriptions to goal and behavior owner before full entry or role reads. If unclear, check authorized source first. Then choose and switch this Skill's linked roles by goal and combine available Skills as needed. Read the chosen role. Fill the relevant prompt. Work here or delegate if authorized.
[Review](references/review-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved (inline or matching `decisions` shard, else `complete.path`/direct-shard rule; current role, positive `when`, no `unless`, `additional_layer3`, Domain auth). The rd-skills build verifies the Layer 3 index and integrity manifest.
Reference indexes: `references/runtime/reference-records/high-risk-design-review.json`; `references/runtime/reference-records/<selected-layer3>.json` per selected owner.
Unresolved References: read these indexes directly. Reuse valid indexes. Per owner read missing indexes unless lists are exact (including `[]`). Omitted/null stays unresolved. New owners inherit no `[]`. Paths are relative to this Professional root. Apply record rules and `context_admissibility`. Read needed `record.path` before use. Exact References: reuse bodies or read assigned Host paths in full. Never splice installs or treat missing assets as empty. Pause dependent work and report gaps.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
