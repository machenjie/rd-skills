---
name: domain-impact-modeler
description: "Use `analysis-agent` for domain ownership, invariants, state transitions, and cross-context rules when rules change. Skip ordinary owner locating, presentation-only, or question-only work."
---

# domain-impact-modeler

## Role

Support `analysis-agent` in locating domain ownership, invariants, transitions,
and cross-context effects.

## Professional Decision Rules

- Locate the aggregate or module that owns the invariant; controllers, DTOs, and persistence records do not own business truth by default.
- State entities, value objects, identities, valid transitions, forbidden transitions, and decision authority.
- Protect monetary, permission, lifecycle, and cross-tenant invariants before choosing storage or API shape.
- Reuse existing domain language and reject duplicate models that split one invariant across owners.

## Stop / Escalation Conditions

- Stop implementation planning when aggregate owner, rule authority, event consumers, permission boundary, historical-data impact, or bounded-context relationship is unknown.
- Stop "single-context" closure when a term, event, table, permission, report, or integration crosses a context without owner and dependency-direction evidence.
- Stop event/schema changes when versioning, replay/upcaster risk, consumer migration, and rollback or dual-read/write plan are absent.
- Stop domain claims that rely on summaries or search adjacency as fact instead
  of current source, explicit owner evidence, or validation.

## Output Contract

- owning module
- domain invariants
- rejected locations

## JIT Loading

Read the matching role prompt first. Assigned workers follow the linked role prompt without redelegating. Without a coordinator, choose and switch this Skill's linked roles by goal and combine available Skills as needed. Fill the relevant prompt. Work here or delegate if authorized.
[Analysis](references/analysis-agent.md)
Layer 3 selector: `references/runtime/selector.json`.
Layer 3 selection: use the selector only when unresolved (inline `selector.json`, or sharded `decisions`: matching shard else `complete.path`/direct-shard rule; current role, positive `when`, no `unless`, `additional_layer3`, Domain auth; skip `layer3/index.md` and `integrity-manifest.json`).
Reference indexes: `references/runtime/reference-records/domain-impact-modeler.json`; `references/runtime/reference-records/<selected-layer3>.json` for each selected Layer 3.
Unresolved References: read these indexes directly. Reuse valid loaded indexes; read only unresolved missing ones. Judge each owner separately (omitted/null unresolved; exact lists incl. `[]` skip only that owner; new owners inherit no old `[]`). Paths are relative to this Professional root; apply record rules and `context_admissibility`, reading needed `record.path` before first use. Exact References: reuse bodies or read assigned Host paths (visible full content). Never splice installs or treat missing assets as empty; pause dependent work and report.

## Layer 3 Delivery

Foundation and Domain items are compiled at `references/layer3/<name>.md`.
