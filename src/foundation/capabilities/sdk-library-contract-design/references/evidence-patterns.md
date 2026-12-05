# SDK Library Contract Evidence Patterns

Use this reference when SDK/library closure depends on validation freshness, generated-client reproducibility, consumer compatibility evidence, publication provenance, stale prior evidence, or proof limits. Keep it as an evidence map, not a second SDK release guide.

## SDK Change-To-Validation Map

| SDK claim | Minimum evidence | What it proves | What it does not prove |
| --- | --- | --- | --- |
| Public surface is compatible | Export paths, public API diff, type/signature snapshot, governing version policy, and reviewed compatibility rationale | The inspected surface meets the stated consumer promise under that policy | Unpublished consumers, dynamic reflection, or undocumented extension use are compatible |
| Generated client is reproducible | Source spec hash, generator name/version/digest, config file, regeneration command, generated diff review | The generated output matches the declared source and toolchain | Future generator releases or uncommitted local templates remain stable |
| Runtime and dependency floors hold | Package metadata diff, lockfile or dependency range review, runtime/package-manager matrix command | The inspected release installs on declared runtime floors | Every consumer OS, package mirror, or optional dependency path is covered |
| Examples match artifact | Packed/installed artifact path, example command, exit code, and docs version | The published package entry points support the documented flow | Source-only examples, old docs, or downstream custom setup remain compatible |
| Consumer compatibility is current | Fixture project list, old/new build output, contract/smoke test report, and final-edit freshness | Known fixture consumers still build or pass against the release candidate | Unknown external consumers or private integrations are safe |
| Publication integrity is verifiable | Artifact digest and source/build provenance, registry metadata, recovery owner, and signature or SBOM evidence required by the actual publication policy | The release artifact can be traced and recovered according to the named registry policy | Registry outage, future credential compromise, or consumer upgrade timing is solved |

## Evidence Quality Labels

- **Strong evidence**: current export/package/generated/docs/consumer paths inspected, command or artifact named, exit code or review result recorded, final-edit freshness stated, and proof limits named.
- **Weak evidence**: local compile only, maintainer memory, changelog-only review, unpinned generator output, source-tree example run, or stale downstream smoke report.
- **Missing evidence**: absent proof required by the selected claim, such as public API comparison, consumer compatibility, packed-artifact examples, or publication/recovery authority. Spec hashes and generated-diff review apply to generated surfaces; provenance, SBOM, and signing checks follow the actual artifact and release contract.
- **Invalid evidence** includes a compatibility claim contradicted by the public API diff or an example importing source internals. Generated output needs a pinned generator and validation after the final diff. Check signatures when release policy requires signing.

For registry publish, yanking, deprecation, signing-key use, package token use, or external downstream smoke operations:

- Require an owner.
- Require a dry-run or staging where available.
- Require a rollback/yank/hotfix path and a stop condition.
- Require secret redaction.

## Anti-Patterns

- Do not infer compatibility or adoption from a declaration diff or source-only fixture.
