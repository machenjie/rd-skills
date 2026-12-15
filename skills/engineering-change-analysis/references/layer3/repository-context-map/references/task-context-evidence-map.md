# Task Context Evidence Map

Use this map when ownership, conventions or source freshness could change the decision. For a local fix, the owning file, applicable rules and adjacent test may suffice.

## Current module facts

1. Apply current project and system constraints, then inspect the affected target's build manifest, toolchain, deployment, component registration and runtime configuration. Verify platform, enabled features, language version and error model.
2. Compare current business and interface contracts with tests, producer behavior and consumer expectations. Binding rules take precedence over local preferences and broken precedents.
3. Establish one implementation language per module from accepted policy and target ownership. In mixed legacy code leave secondary implementations unchanged. Resolve missing or conflicting language authority before editing.
4. Classify by execution. Declarative schemas, data and build metadata may coexist. A helper, test, embedded script or generated executable implementing logic in that target follows its language rule.
5. Verify a genuinely independent tool by its distinct responsibility, build or delivery boundary and public interaction. A new folder, subprocess or wrapper alone creates no exemption.

## Reuse and refresh

- Bind each decision-critical fact to a source, relevant content and dependent decisions. Reuse project artifacts and current context without creating a persistent index.
- Compare base, branch and HEAD revisions, staged and unstaged changes, renames, deletions, untracked files and effective build inputs outside version control.
- Compare critical contents or their fingerprints even if a dirty file retains the same status. Without reliable history, reread affected sources. Neither a timestamp nor a clean checkout proves effective configuration.
- Repeat bounded symbol, registration and consumer searches to catch new edges. When a scheduling period changes, revisit timing assumptions and dependent tests. Keep independently verified compiler facts unless their inputs changed.
- Recheck before edits, after interruptions and before handoff. Keep concurrent changes separate. If facts conflict, resolve the affected decision and rerun invalidated checks.
- Filter locally with build queries, symbol tools or scoped search to retain decision-relevant excerpts and expose material gaps.

## Context Fields

| Field | Required Evidence | Limit |
| --- | --- | --- |
| Graph freshness | Graph inputs, content identity, revision and refresh action. | Stale graph is a selector only. |
| Graph slice | Symbol, import, reference, test, ownership, and generated-artifact edges. | No whole-repository dump. |
| Exact locator | User/AI/Brief/Review/log/search-result path, symbol, or owner. | Direct-read-first selector; never owner proof by precision alone. |
| Source of truth | Editable source files, registries, or scripts that own behavior. | Generated or installed files are impact surfaces unless explicitly source-owned. |
| Inspected files | Target, siblings, parent module, tests, docs, configs, validators, build scripts. | Unread files stay unknown. |
| Searches run | Pattern, path/glob, result, and absence evidence. | Search results do not prove behavior without source reads. |
| Plan inputs | Reuse candidates, rejected locations, placement constraints, validators, docs. | Planning input is not closure evidence. |

## Coupling Rules

1. Repository context feeds `implementation-structure-design` for placement and reuse.
2. Graph/test edges feed `targeted-validation-selection` and `quality-test-gate`.
3. Generated artifact edges feed source-vs-dist and build/install validation.
4. Locate unknown local owners with bounded current-source read/search; stale graph evidence does not prevent this fallback.
5. Stop discovery when current source establishes the source of truth, candidate owner, and change surface; remaining impact, placement, and implementation decisions belong to their existing owners.
6. Deepen analysis only for a concrete unresolved question that can change implementation, such as competing owners or a contradicted shared invariant.
7. Keep small locator corrections and directly resolvable questions within implementation.
8. Task and Review consume their assigned expertise without rerouting or loading a catalog.
9. If new evidence invalidates an important decision, revisit only that decision and its affected consumers. An optional Brief may record that result for cross-agent use.
10. Limit current-source claims to current repository facts rather than Desired Behavior, Acceptance, Non-goals, or target architecture.
11. Accept multiple necessary enforcement points when current source establishes their roles.
12. Choose structural, textual, registry, config, generated, dynamic, or FFI evidence by artifact effectiveness without imposing a fixed structural priority.
13. When structural or LSP capability is unavailable, fall back to bounded read/search.
14. Use complete structural/symbol results as locators and confirm the relevant current source.
15. Bounded correction discovery closes after the corrected-source read.
