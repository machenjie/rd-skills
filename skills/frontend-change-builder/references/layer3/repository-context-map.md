<!-- Layer: foundation; source: src/foundation/capabilities/repository-context-map -->

# repository-context-map

## Decision Boundary

Discover minimum pre-plan context: source of truth, candidate owner, change surface, conventions, generated boundaries, and unknowns. Impact proof stays out of scope.

## High-Value Rules

- Follow applicable project rules for the affected module; verify ownership via build targets, deployment, and live behavior.
- Resolve each module's language, version, platform, and conventions separately rather than inferring from sibling modules.
- Preserve source identity and freshness for reused facts; recheck critical inputs when files, environment, or consumers change.
- Use bounded searches and direct reads until evidence confirms ownership; supplied paths prioritize reads but prove nothing alone.
- Refresh stale graphs or fall back explicitly to direct source reads when edges are missing or contradict source.
- Stop discovery once source confirms candidate owner and change surface, handing impact proof to `repository-impact-inspection`.
- Reserve `FACT` for observations verified against current sources. Label each unverified boundary `INFERENCE`, `ASSUMPTION`, or `OPEN QUESTION` and name the next investigation owner.
- Separate authoring sources from generated and installed artifacts by tracing the actual generator and build authority.

## Anti-Patterns

- Treating generated outputs as authoritative merely because they are affected, or treating this map as completion proof.
- Copying local practice before resolving live contract conflicts; old summaries locate files but cannot settle conflicts.

## Stop Conditions

- Return through Main to `architecture-impact-reviewer` if source, generator, or module dependency stays unknown or contradicted after bounded tracing.
- Escalate to `quality-test-gate` when code-to-test mapping is unclear or affected-test selection risks missing dependents.
- Return through Main to `security-privacy-gate` if source reveals an unresolved trust boundary, sensitive-data flow, or privacy risk.
- Return through Main to `delivery-release-gate` for unresolved release, exposure, migration, or rollback decisions; retain local build/install ownership otherwise.
- Block planning when the runtime source of truth cannot be located.
