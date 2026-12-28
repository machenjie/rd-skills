# Change Impact Evidence Patterns

Use only for evidence closure under `SKILL.md` selection and output rules.

## Evidence Map

Record by impact.

- Local fix — pattern signature, paths searched, command output or report, matches, local or broad fix decision.
- Contract/consumer — old/new shapes, named consumers, compatibility class, generated client/fixture effects, migration/deprecation, unverified consumer risks.
- Data/state — mutations, migration/backfill path, version skew, rollback or forward fix evidence, release gate owner.
- Security/permissions — auth boundary, allowed/denied paths, audit/log expectations, sensitive data classification, security gate handoff.
- Docs/tests/release — affected tests, fixtures, docs, runbooks, changelog, CI/release artifacts, validator command, stale evidence status.

## Validation Map

```yaml
changed_surface_to_validation_map:
  surface: ""
  impact_level: direct | indirect | downstream | none_with_rationale | unknown
  evidence:
    scan_or_command: ""
    inspected_boundaries: []
    result: ""
  proves: []
  does_not_prove: []
  owner_or_next_gate: ""
  residual_risk: ""
```

## Closure Checks

Justify no impact with named evidence or rationale. Treat dependency graphs, reports and summaries as leads until current source and validators confirm them. Static scans cannot prove runtime traffic, production data, unknown consumer behavior or live rollback. Revalidate or downgrade after source, fixture, docs, generated artifact or report changes.
