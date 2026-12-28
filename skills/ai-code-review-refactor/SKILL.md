---
name: ai-code-review-refactor
description: "Use `review-agent` for PR/diff review or bounded snapshot-audit (no diff required). Find defects, binding violations, or proven redundancy. Skip explain-only, unclear/unbounded scope, or self-review."
---

# ai-code-review-refactor

## Role

Support `review-agent` in independently reviewing a current diff or bounded code snapshot. Remain read-only and preserve the assigned scope.

## Professional Decision Rules

- Inspect the selected diff or snapshot within fixed acceptance and boundary.
- For functional defects establish a reachable failure path from input through the owner to a violated outcome.
- For engineering violations cite the binding rule, its scope and the source that breaches it. A forbidden dependency violates its module boundary even when tests pass.
- Flag added or modified secondary-language executable logic in the same module, including generated code, scripts, helpers and tests. Exclude unchanged legacy code, pure declarations and independently owned modules.
- For redundancy prove the same obligation already holds without the addition. Check supported consumers, recovery and effects before recommending removal.
- Keep style preferences optional. Separate adjacent risks and missing evidence from findings.
- Record reviewed/unreviewed scope, severity, repair boundary, freshness, proof limits, and residual risk.
- Preserve the non-mutating assigned review boundary.

## Stop / Escalation Conditions

- In diff-review, block on inaccessible diff. In snapshot-audit, require the fixed source.
- Report stale evidence and unbounded scope before issuing a verdict.
- Record out-of-boundary risk as unreviewed without expanding authority.
- Send repairs to the implementation owner with uninspected paths explicit.

## Output Contract

- reviewed/unreviewed scope, evidence-backed findings or non-findings, relation/severity, repair boundary, freshness, proof limits, and residual risk

## JIT Loading

Assigned workers follow the linked role prompt without redelegating. Standalone, match descriptions to goal and behavior owner before full entry or role reads. If unclear, check authorized source first. Then choose and switch this Skill's linked roles by goal and combine available Skills as needed. Read the chosen role. Fill the relevant prompt. Work here or delegate if authorized.
[Review](references/review-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved (inline or matching `decisions` shard, else `complete.path`/direct-shard rule; current role, positive `when`, no `unless`, `additional_layer3`, Domain auth; skip `layer3/index.md` and `integrity-manifest.json`).
Reference indexes: `references/runtime/reference-records/ai-code-review-refactor.json`; `references/runtime/reference-records/<selected-layer3>.json` per selected owner.
Unresolved References: read these indexes directly. Reuse valid indexes. Per owner read missing indexes unless lists are exact (including `[]`). Omitted/null stays unresolved. New owners inherit no `[]`. Paths are relative to this Professional root. Apply record rules and `context_admissibility`. Read needed `record.path` before use. Exact References: reuse bodies or read assigned Host paths in full. Never splice installs or treat missing assets as empty. Pause dependent work and report gaps.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
