---
name: security-privacy-gate
description: "`analysis-agent` role: analyze permissions, secrets, sensitive data, trust boundaries and injection; `task-agent`: implement controls; `review-agent`: assess evidence. Skip self-review or no security/privacy lifecycle impact."
---

# security-privacy-gate

## Role

- **Analysis mode (`analysis-agent`):** Trace paths.
- **Task mode (`task-agent`):** Apply controls.
- **Review mode (`review-agent`):** Judge proof.

## Professional Decision Rules

- Trace security authority to asset and sink.
- Trace personal-data use to accepted purpose, lifecycle obligations, and actual individual consequences, even without an attacker.
- Gate controls on current denial, containment, or privacy lifecycle evidence appropriate to the selected risk.
- Reject abuse without a privilege path or less-trusted writer.

## Stop / Escalation Conditions

- Stop on incomplete evidence for the selected security or privacy claim.

## Output Contract

- security-path or privacy-lifecycle model; control changes; security/privacy verdict.
- **Analysis mode (`analysis-agent`):** security-path or privacy-lifecycle model; control strategy; unknown risk.
- **Task mode (`task-agent`):** control changes; applicable denial or lifecycle evidence; unverified risk.
- **Review mode (`review-agent`):** security/privacy verdict; evidenced findings; residual risk.

## JIT Loading

Assigned workers follow the linked role prompt without redelegating. Standalone, match descriptions to goal and behavior owner before full entry or role reads. If unclear, check authorized source first. Then choose and switch this Skill's linked roles by goal and combine available Skills as needed. Read the chosen role. Fill the relevant prompt. Work here or delegate if authorized.
[Analysis](references/analysis-agent.md) [Task](references/task-agent.md) [Review](references/review-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved (inline or matching `decisions` shard, else `complete.path`/direct-shard rule; current role, positive `when`, no `unless`, `additional_layer3`, Domain auth). The rd-skills build verifies the Layer 3 index and integrity manifest.
Reference indexes: `references/runtime/reference-records/security-privacy-gate.json`; `references/runtime/reference-records/<selected-layer3>.json` per selected owner.
Unresolved References: read these indexes directly. Reuse valid indexes. Per owner read missing indexes unless lists are exact (including `[]`). Omitted/null stays unresolved. New owners inherit no `[]`. Paths are relative to this Professional root. Apply record rules and `context_admissibility`. Read needed `record.path` before use. Exact References: reuse bodies or read assigned Host paths in full. Never splice installs or treat missing assets as empty. Pause dependent work and report gaps.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
