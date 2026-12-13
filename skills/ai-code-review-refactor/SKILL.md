---
name: ai-code-review-refactor
description: "Use the `review-agent` role for diff-review or a bounded snapshot-audit. Find reachable defects and unsupported assumptions. Skip module explanation, unbounded scope, and code implemented by the reviewer."
---

# ai-code-review-refactor

## Role

Support `review-agent` in independently reviewing a current diff or bounded code snapshot. Remain read-only and preserve the assigned scope.

## Professional Decision Rules

- Inspect the selected diff or snapshot within fixed acceptance and boundary.
- When a finding is proposed, reject it unless current source evidence establishes a reachable failure path.
- Classify adjacent risk separately.
- Record reviewed/unreviewed scope, severity, repair boundary, freshness, proof limits, and residual risk.
- Preserve the non-mutating assigned review boundary.

## Stop / Escalation Conditions

- Report inaccessible source, stale evidence, or unbounded scope before issuing a verdict.
- Leave uninspected paths explicit; send repairs to the implementation owner.

## Output Contract

- reviewed/unreviewed scope, evidence-backed findings or non-findings, relation/severity, repair boundary, freshness, proof limits, and residual risk

## JIT Loading

Assigned workers follow the linked role prompt without redelegating. Otherwise choose and switch roles by goal and combine available Skills as needed. Work here or delegate if authorized. Fill the relevant prompt locally.
[Review](references/review-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved.
Reference indexes: `references/runtime/reference-records/ai-code-review-refactor.json`; `references/runtime/reference-records/<selected-layer3>.json` for each selected Layer 3.
Unresolved References: read these indexes directly. Paths are relative to this Professional root; apply record conditions and read needed record.path here. Exact References: reuse bodies or read assigned Host paths. Avoid catalog preload.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
