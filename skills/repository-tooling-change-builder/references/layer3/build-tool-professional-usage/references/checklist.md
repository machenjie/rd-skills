# Build Tool Professional Usage Checklist

- Identify the authoritative build surface: tool, target/task, package/module, config file, CI target, and release artifact when relevant.
- Declare graph boundaries: inputs, outputs, direct dependencies, generated sources, toolchain, platform, environment variables, lockfiles, and package boundaries.
- Record generated artifact authority: source spec, generator version/config, output path, committed/ignored policy, and drift command.
- Compare local, CI, and release commands when a local build result is used as evidence.
- Review local and remote cache inputs, generated inputs, lockfiles, tools, platform, and time, path or environment dependencies. For shared caches, identify who can publish or read entries across trust domains and how consumers reject entries from unauthorized writers.
- Verify task selection covers affected targets, transitive consumers, and generated-output consumers. When the graph is unreliable, coverage claims require independent evidence or an authorized full-suite run. A full run leaves graph accuracy unproven. Comparing digests against an isolated, trusted, cache-bypassed rebuild checks cache integrity without selecting omitted tests.
- Classify validation commands as read-only analysis, generated-output write, cache write, artifact write, package download, release publish, or source/HOME/global-cache mutation.
- Record artifact reproducibility when output ships: command, path, checksum or digest, source ref, dependency lock, toolchain, provenance/signing status, and rebuild limit.
- Validate with the smallest command or artifact that can fail for the changed build boundary, then state what it proves and does not prove.
- Treat repository inspection, prior task evidence, old CI logs, and prior artifacts as selectors only until current source/config/build evidence confirms them.
