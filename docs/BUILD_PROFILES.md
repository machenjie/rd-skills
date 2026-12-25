# Runtime Build

rd-skills has one Runtime build. This filename is retained for link
compatibility; it does not define a selectable Profile dimension.

The source inventory is 1 Control, 27 Professional, 157 Foundation, and 20
Domain Skills: 205 total and 204 non-Control. The Runtime exposes 28 top-level
Skills: 1 Control and 27 Professional. Foundation and Domain Skills never enter
Host top-level discovery.

| Runtime surface | Count | Delivery |
| --- | ---: | --- |
| Control | 1 | top-level Skill |
| Professional | 27 | top-level Skill and Primary Route owner |
| Product Foundation | 148 | capability modifiers compiled behind Professional selectors |
| Domain | 20 | `modifier-only` Layer 3 items compiled behind Professional selectors |
| Authoring/internal Foundation | 9 | source and routing-validation inventory only |

The resulting Runtime delivery is 28/168/9
top-level/targeted/routing-only entries. The source Layer 3 catalog contains
177 entries. Nothing is deleted to reduce Host-visible Skill count: all 157
Foundation and 20 Domain sources remain governed and validated.

A direct request starts at a Professional Skill. The AI can combine visible
Skills according to the goal. The optional coordinator supplies the global
router for requests using `engineering-control-plane`.

```text
Direct       User or AI -> Professional Skill -> local role prompt
Coordinated  User or AI -> engineering-control-plane -> assigned Professional Skill
Both         Professional selector -> needed JIT Layer 3 -> required References
```

Primary Professional routing happens once per coordinated assignment. Workers
inherit the explicit route and scope without rerunning the global router.
Direct use relies on each Skill's local selector and role boundaries. Both
paths load only the necessary References and avoid catalog preloading.

## Compatibility Name And Manifests

Build output remains under `dist/**/recommended/`, and manifests retain
`profile: recommended` for compatibility with existing paths and installations.
That internal name is fixed. It is not an install, package, doctor, marketplace,
or runtime-discovery choice. New `full` or `dev` output is rejected, and a build
removes only preflighted retired output directories inside its managed roots.

The build manifest records the complete Foundation and Domain source inventory,
Foundation scopes, the 168 compiled candidates, 9 routing-only entries,
Professional ownership, and `compiled_layer3_format: ai-consumption-v1`.
Manifests also include an `authoritative_build_inputs` snapshot. That snapshot binds the complete `src/`
tree, `scripts/validation_utils.py`, `pyproject.toml`, and every producer script
named by Core, using normalized path, type, byte length, and content. Generated
outputs and caches are excluded. Packaging, installation, upgrade, and OpenAI
bundle validation recompute the same file-set digest and reject missing,
malformed, or stale input. Git HEAD and source-scoped clean/dirty/unavailable
state remain audit metadata rather than source-fingerprint inputs.

## Layer 3 Projection

Compiled companions are AI-consumption projections, not copies of authoring
roots. A Foundation projection keeps its complete decision boundary,
high-value rules, anti-patterns, stop conditions, and Targeted References. A
Domain projection keeps its decision boundary, professional rules, gotchas,
stop/escalation conditions, and Targeted References. Generic inputs,
checklists, and output scaffolding remain outside the compact projection.

The built Professional root carries the JIT entrypoint. A selected nested
Reference is opened only by its explicit logical path. Compiled references do
not change top-level Skill counts, and generated indexes are validation aids,
not catalogs to preload.

The Reference inventory contains 663 registry-indexed Markdown files and 664
physical Markdown files. Exactly 1 physical Reference is unindexed: the
Foundation authoring template Reference.

Retiring the development Runtime does not retire its proof obligations.
`scripts/validate-built-skill-reference-links.py` projects all 177 Foundation
and Domain sources once into a cleaned temporary directory outside the
repository and `dist/`. It checks source/registry agreement, compact projection
shape, selector ownership and reachability, nested files and links, symlink
containment, the 168 Runtime JIT entries, and the 9 non-Runtime authoring entries.

## Preserved Routing Semantics

Runtime consolidation does not change Primary, Layer 3, Domain positive/anti,
role-authorization, or Review routing. Ordinary Android and iOS/iPadOS work uses
the successor platform Domains; obsolete mobile identifiers remain unsupported
and are not redirected. Cross-platform framework work requires the
cross-platform Domain plus every concrete target-platform Domain established by
repository and release evidence.

Installed-client source and lifecycle work remains owned by
`installed-client-change-builder`; browser/PWA-only work remains frontend work.
Infrastructure source remains owned by
`platform-infrastructure-change-builder`; production apply, release, and
rollback remain delivery-gate decisions.

## Role Prompts And Skills CLI Distribution

The four source templates in `src/control-prompts/` produce 43 role prompt
files across the 28 published packages. The control Skill contains only
`references/main-control-agent.md` as a role prompt, alongside the global
router and other coordination resources. Main sends the role and the
target Professional SKILL.md. The worker loads the matching local prompt.

The build selects worker prompts from `role_support` in
`src/registry/professional-skills.yaml`. The 27 Professional packages include
42 worker templates in total, comprising 15 Analysis, 16 Task, and 11 Review
copies. They live in each package's own `references/` directory. These
files require no host-specific registration.
Tools, delegation, and isolation depend on the host.
See [Subagent model](SUBAGENT_MODEL.md).

The top-level `skills/` directory is the tracked distribution for
`npx skills add machenjie/rd-skills`. Generate the standard build first,
then synchronize only the 28 Skill directories from
`dist/universal/skills/recommended/`. Each package includes its own `SKILL.md`
and supporting files. Never populate this directory from `src/`.

```bash
python3 scripts/build.py
python3 scripts/sync-skills.py
python3 scripts/sync-skills.py --check
npx skills add . --list
```

Keep the generated changes with their source edits. The CLI listing should
show one Control and 27 Professional Skills. A source template, Foundation,
or Domain name in that list indicates a discovery regression.

## Growth Rule

Place new knowledge in this order:

1. an existing Targeted Reference;
2. an existing Foundation or Domain Skill;
3. an existing Professional Skill;
4. a new Professional Skill.

A framework, library, protocol, platform sub-capability, scenario, or gotcha is
not by itself a new top-level Skill. Add a Professional Skill only when the
capability has a stable, independent Primary Route and clear task ownership.
Use [Skill content governance](SKILL_CONTENT_GOVERNANCE.md#layer-rules) for the
cross-layer placement contract.

Build with `python3 scripts/build.py`. Generated manifests are the inventory
authority; do not hand-edit generated projections or fingerprints.
