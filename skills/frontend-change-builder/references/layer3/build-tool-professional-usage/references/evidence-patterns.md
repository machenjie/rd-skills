# Build Tool Evidence Patterns

- Tool and target: command, target name, package/module, and config file.
- Graph evidence: declared inputs, outputs, dependencies, generated sources, and affected consumers.
- Generator evidence: source spec, generator version, generated output, and drift command.
- Record local or remote cache mode, action-key inputs and sources of nondeterminism.
- For a shared cache, identify authorized readers and writers and verify the publisher of reused outputs. Resolve doubts about cache integrity by comparing digests with an isolated, trusted, cache-bypassed build.
- Artifact evidence: path, checksum/digest, build command, source ref, and provenance/signing status when relevant.

## Tool Permission Boundary

Classify build commands as read-only analysis, generated-output write, cache write, artifact write, package download, or release publish. Before running one, check authorization for its actual destinations, including HOME, global caches, network resources, `dist/`, and source directories. Redirect writes to an allowed location or obtain specific authorization first.

## Handoff Shape

```
Build Tool Usage Record
- Build surface:
- Graph boundary:
- Generated policy:
- Cache contract:
- Artifact contract:
- Validation:
- Residual risk:
```

## Blocking Conditions

Block completion for generated outputs without authority, undeclared inputs, unexplained local/CI differences, or release artifacts without a path and digest. Stop execution before a write outside the authorized scope. If an unexpected write occurs, disclose the destination and effect and escalate to its owner.

## Anti-Patterns

- Rely on command order, undeclared files, local caches, host-installed tools, or mutable shared output for a green build.
- Hand-edit generated artifacts or accept broad regeneration churn without source-to-output explanation.
- Treat local command success as proof of hosted enforcement, cross-platform reproducibility, or deployed artifact identity.
