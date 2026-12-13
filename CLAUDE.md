# Claude Code Instructions

Treat this repository as an rd-skills Skill-authoring project. Author, validate, build, package, install, upgrade, and uninstall standard Skills with portable role prompts. Build into `dist/` and sync the generated `skills/` packages with `python3 scripts/sync-skills.py`. Never install `src/` or source registries directly.

Do not ingest, index, summarize, map, package, or install personal technical archives. Do not create `src/toolbox` or `registry/toolbox.yaml`. Do not add executable interception, internal task-state machinery, private evidence storage, hidden Skill packaging, or another sandbox/workspace manager.

Use the role prompts in `src/control-prompts/`. Main coordinates, Analysis investigates read-only, Task implements and validates, and Review inspects without editing. When invoked, Main must launch authorized subagents, even for small changes. Send a logical role, Professional SKILL.md, goal, scope, evidence and expected checks. The recipient loads its local role prompt without further delegation. Main waits, requests corrections and summarizes evidence. If delegation is prohibited, unavailable or fails, report that limit before switching to direct use. Self-check cannot establish independent review. Each Professional Skill carries the prompts for its supported roles. For direct use, select and combine visible Skills according to the goal and resolve guidance locally. The optional control Skill carries only Main and its orchestration resources. Workers report any unavailable package or prompt. Preserve the route and scope of any explicit assignment. Load Foundation or Domain references only for concrete signals.

Validate every Skill-system change before handoff with the complete canonical command set in `AGENTS.md` and `docs/VALIDATION.md`. If a validator is replaced, update both files and CI in the same change.

Execution discipline:

1. No evidence, no completion.
2. No verified cause, no diagnosis.
3. Stop repeating a failed path after two attempts.
4. Scan for the same pattern before calling a local fix complete.
5. Explain reuse and placement before adding structure.
6. Hand off with scope, commands, results, unverified areas, and residual risk.
