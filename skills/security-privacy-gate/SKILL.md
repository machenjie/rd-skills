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

Read the matching role prompt first. Assigned workers follow the linked role prompt without redelegating. Without a coordinator, choose and switch this Skill's linked roles by goal and combine available Skills as needed. Fill the relevant prompt. Work here or delegate if authorized.
[Analysis](references/analysis-agent.md) [Task](references/task-agent.md) [Review](references/review-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved (inline `selector.json`, or sharded `decisions`: matching shard else `complete.path`/direct-shard rule; current role, positive `when`, no `unless`, `additional_layer3`, Domain auth; skip `layer3/index.md` and `integrity-manifest.json`).
Reference indexes: `references/runtime/reference-records/security-privacy-gate.json`; `references/runtime/reference-records/<selected-layer3>.json` for each selected Layer 3.
Unresolved References: read these indexes directly. Reuse valid loaded indexes; read only unresolved missing ones. Judge each owner separately (omitted/null unresolved; exact lists incl. `[]` skip only that owner; new owners inherit no old `[]`). Paths are relative to this Professional root; apply record rules and `context_admissibility`, reading needed `record.path` before first use. Exact References: reuse bodies or read assigned Host paths (visible full content). Never splice installs or treat missing assets as empty; pause dependent work and report.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
