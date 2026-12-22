# Professional Skill Router
Choose one Primary Professional by requested outcome and behavior owner. Implementation requests start with Task, including bounded owner and test discovery. Language, inventory and adjacent modules do not determine ownership. Choose project guidance for maintaining instructions or Skills that future project agents consume. Following them, writing ordinary docs, changing CI or developing rd-skills itself stays with the existing owner.
Quality owns standalone tests, proof, validation infrastructure and strategy. Implementation owners test their changes. Integration owns shared contracts or delivery between runtime components or providers. Joining worker results stays with the designated integrator.
Main selects expertise for this Primary under the control prompt's assignment and Reference rules. Load only its generated `references/runtime/selector.json` when Layer 3 is unresolved (using a matched `decisions` shard or `complete.path`). Select needed Layer 3 by positive evidence, anti-triggers, and `additional_layer3` checks. Validate each selected item against the Professional, selected role, and reciprocal Domain authorization. Never truncate an invalid selection, preload the full Foundation/Domain catalog, or read worker prompts, `layer3/index.md`, `integrity-manifest.json`, or worker bodies while routing.
Check concrete risks before affected decisions, including compatibility, concurrency, transactions and recovery. Load to verify or challenge a choice even if it stands. Familiarity cannot waive a required check. Skip duplicates and speculative associations. Knowledge adds no requirements. Update only affected selections on new evidence. Correct locator errors against the current selection.
The Review column suggests expertise. It creates no review obligation. For a requested review or material semantic risk, select independently from review questions. Skill counts determine neither roles nor workflow. Require a reachable authority, trust or harmful effect before adding safety expertise. Authoring budgets do not measure Host capacity. Batching retains earlier context. Report resource limits and preserve critical checks.
| Task signal | Start role | Primary Professional Skill | Review expertise when selected |
| --- | --- | --- | --- |
| explicit standalone requirement clarification | analysis-agent | change-intake-compiler | ai-code-review-refactor |
| explicit standalone acceptance definition | analysis-agent | acceptance-criteria-builder | ai-code-review-refactor |
| browser SPA PWA or frontend component implementation | task-agent | frontend-change-builder | ai-code-review-refactor |
| installed mobile or desktop application implementation | task-agent | installed-client-change-builder | ai-code-review-refactor |
| native runtime or local firmware implementation including timing repair | task-agent | backend-change-builder | ai-code-review-refactor |
| infrastructure definition reusable module template or render implementation | task-agent | platform-infrastructure-change-builder | ai-code-review-refactor |
| bounded local backend bug fix | task-agent | backend-change-builder | ai-code-review-refactor |
| bounded backend feature with local owner discovery | task-agent | backend-change-builder | architecture-impact-reviewer |
| bounded local backend repair | task-agent | backend-change-builder | ai-code-review-refactor |
| bounded repository-owned generator plugin harness internal CLI monorepo automation or maintenance utility source change | task-agent | repository-tooling-change-builder | ai-code-review-refactor |
| repository bootstrap toolchain build configuration dependency or Git collaboration implementation | task-agent | repository-tooling-change-builder | ai-code-review-refactor |
| independently distributed library SDK internals public CLI or developer tool implementation with fixed public contract | task-agent | library-tool-product-builder | ai-code-review-refactor |
| external technical facts version compatibility options or feasibility (`technical-investigation`) | analysis-agent | engineering-change-analysis | architecture-impact-reviewer |
| source-backed engineering question (`source-backed-answer`) | analysis-agent | engineering-change-analysis | architecture-impact-reviewer |
| failure diagnosis (`diagnosis-only`) | analysis-agent | engineering-change-analysis | reliability-observability-gate |
| integration implementation with established dependencies | task-agent | integration-change-builder | ai-code-review-refactor |
| explicit dependency-planning request with established decisions | analysis-agent | task-dag-planner | engineering-artifact-review |
| explicit user-flow or interaction analysis | analysis-agent | experience-impact-modeler | ai-code-review-refactor |
| explicit domain-rule or invariant analysis | analysis-agent | domain-impact-modeler | architecture-impact-reviewer |
| explicit module ownership architecture artifact or architecture tradeoff analysis | analysis-agent | architecture-impact-reviewer | architecture-impact-reviewer |
| public API or data-contract implementation | task-agent | data-api-contract-changer | architecture-impact-reviewer |
| stateful database cache queue or migration implementation | task-agent | data-middleware-change-builder | delivery-release-gate |
| internal runtime component or external provider shared-contract or delivery-boundary implementation | task-agent | integration-change-builder | ai-code-review-refactor |
| explicit test-data or test-strategy analysis | analysis-agent | quality-test-gate | quality-test-gate |
| standalone test or validation-infrastructure implementation or current proof execution | task-agent | quality-test-gate | ai-code-review-refactor |
| explicit analysis of a proved reachable trust, privilege, permission, privacy, credential, secret, or authentication-authorization boundary, including hardening or review | analysis-agent | security-privacy-gate | security-privacy-gate |
| SSRF or URL-fetch security implementation | task-agent | security-privacy-gate | security-privacy-gate |
| security implementation | task-agent | security-privacy-gate | security-privacy-gate |
| cache stampede or cache-contention implementation | task-agent | reliability-observability-gate | reliability-observability-gate |
| reliability implementation | task-agent | reliability-observability-gate | reliability-observability-gate |
| explicit reliability or observability analysis | analysis-agent | reliability-observability-gate | reliability-observability-gate |
| active multi-responder incident command mitigation coordination communications or handoff | analysis-agent | incident-response-coordinator | reliability-observability-gate |
| logging implementation | task-agent | logging-design-gate | logging-design-gate |
| release implementation | task-agent | delivery-release-gate | delivery-release-gate |
| explicit release rollout or rollback plan analysis | analysis-agent | delivery-release-gate | delivery-release-gate |
| create migrate or maintain project agent instructions or project Skills | task-agent | maintain-project-guidance | maintain-project-guidance |
| audit project agent instructions or project Skills | review-agent | maintain-project-guidance | maintain-project-guidance |
| documentation implementation | task-agent | change-documentation-gate | change-documentation-gate |
| bounded fixed-commit or current-code snapshot audit | review-agent | ai-code-review-refactor | ai-code-review-refactor |
| general diff review | review-agent | ai-code-review-refactor | ai-code-review-refactor |
| ordinary Engineering Brief, Task Plan, acceptance, or contract artifact review | review-agent | engineering-artifact-review | engineering-artifact-review |
| high-risk Engineering Brief review for critical path, architecture boundary, material risk, or multi-task design | review-agent | high-risk-design-review | high-risk-design-review |
## Domain Modifiers
These rows serve as discovery hints; authorize a Domain through that Professional's generated selector when its `when` groups match with no `unless` exclusion. Primary and role remain with the task outcome and existing authorization. AI evaluation stays with quality; financial integration stays with integration; local firmware stays with implementation and OTA activation or rollback stays with delivery. Unchanged modules in a polyglot repository provide no loading evidence.

| Active mechanism | Domain modifier |
| --- | --- |
| batch, stream, data lake, distributed compute, schema evolution, or high-volume pipeline with checkpoint, downstream, partition, consumer, or schema compatibility boundaries; excluding ordinary transactional persistence and large-table work without a distributed pipeline | bigdata-product-extension |
| device, firmware, edge, protocol, sensor, actuator, physical safety, or constrained runtime with recovery, activation, physical safety, timing, or hardware boundaries; excluding ordinary cloud work and APIs without device or firmware behavior | iot-embedded-extension |
| kernel, driver, C, C++, Rust, memory, ABI, real-time, or systems concurrency with ownership, resource, deadline, or platform boundaries; excluding work with no systems boundary and C++ or Rust without a native ABI, OS, or resource boundary | low-level-systems-extension |
| Android application lifecycle or platform accessibility behavior with application lifecycle or accessibility behavior; excluding Web PWA backend infrastructure non-Android Kotlin-only or framework-only work without a confirmed Android target and store rollout signing authorization or release approval | android-platform-extension |
| iOS/iPadOS with application lifecycle; excluding Web PWA backend infrastructure non-Apple-mobile Swift-only or framework-only work without a confirmed iOS/iPadOS target and store rollout signing authorization or release approval | ios-ipados-platform-extension |
| Windows packaged desktop application with application identity; excluding Web PWA generic backend infrastructure non-Windows C#-only PowerShell-only or framework-only work without a confirmed Windows target and release signing or rollout authorization | windows-platform-extension |
| Windows service with service lifecycle; excluding Web PWA generic backend infrastructure non-Windows C#-only PowerShell-only or framework-only work without a confirmed Windows target and release signing or rollout authorization | windows-platform-extension |
| macOS installed application with application lifecycle; excluding Web PWA backend infrastructure non-macOS Swift-only or framework-only work without a confirmed macOS target and release signing notarization or rollout authorization | macos-platform-extension |
| Linux graphical desktop with desktop session; excluding Linux server service runtime Web PWA backend infrastructure language-only or framework-only work without a confirmed Linux desktop target and distribution rollout authorization or independent review | linux-desktop-platform-extension |
| shared installed client with concrete platform targets; excluding framework name without repository build release or published-artifact target evidence and unknown target language-only Web PWA backend infrastructure or release authorization | cross-platform-client-extension |
| cloud control plane with account authority; excluding unknown cloud scope provider-name-only local Kubernetes or generic backend work without cloud control-plane dependency and release authorization or production mutation | cloud-platform-extension |
| payment, ledger, balance, settlement, trading, order, wallet, or money movement with accounting, reconciliation, fill, or settlement boundaries; excluding work with no monetary invariant and orders without funds, ledger, settlement, or execution state | payment-trading-extension |
| blockchain, smart contract, wallet, key, chain transaction, or custody behavior with finality, recovery, authority, upgrade, or replay boundaries; excluding ordinary non-Web3 work and terminology without chain or custody behavior | web3-product-extension |
| prompt, retrieval, embedding, ai data with permission, model context; excluding no ai surface and without a model decision | ai-product-extension |
| model with delegated authority, consequential; excluding no ai surface and without a model decision | ai-product-extension |
| rag with chunking, reranking, recall, grounded answer, retrieval quality, citation; excluding no ai surface and without a model decision | ai-product-extension |
| llm with prefill, decode, kv cache, continuous batching, ttft, time to first token, token latency; excluding no ai surface and without a model decision | ai-product-extension |
| model training, ml training, training pipeline with data split, label leakage, checkpoint recovery, distributed sampling, gradient accumulation, mixed precision, resume; excluding no ai surface and without a model decision | ai-product-extension |
| evaluation with judge calibration, dataset contamination, provider regression; excluding no ai surface and without a model decision | ai-product-extension |
| saas subscription, entitlement, billing event, usage correction, seat limit with grace, renewal, cancellation, effective time, duplicate, reordered, plan change, reconciliation; excluding without a subscription lifecycle | saas-product-extension |
| browser extension, ide extension, mini program, mini-program, hosted application with manifest, message identity, background lifetime, host permission, activation, revocation, uninstall, host api; excluding without an extension host contract | hosted-app-extension |
| inventory reservation, fulfillment, fulfilment, shipment, return merchandise with reservation, oversell, expiration, compensation, partial, duplicate, reordered, return, reconciliation; excluding without order or inventory state | commerce-fulfillment-extension |
| webrtc, audio stream, video stream, media pipeline, realtime media with jitter, clock, timestamp, backpressure, latency, packet loss, av sync, a/v sync, keyframe; excluding without media timing | realtime-media-extension |
| game simulation, game loop, game server, simulation tick, physics simulation with fixed timestep, authority, prediction, reconciliation, replay, rollback, deterministic, tick order; excluding without simulation state | game-simulation-extension |
| webgpu, vulkan, metal, cuda, hip kernel, gpu, shader with device loss, synchronization, buffer layout, shader interface, resource lifetime, compile options, pipeline cache, command submission, memory visibility; excluding cpu-only computation and css-only rendering | graphics-compute-extension |
| scientific computation, scientific computing, scientific model, numerical simulation, scientific solver with units, dimensions, conditioning, convergence, uncertainty, discretization, conservation, error oracle; excluding without a scientific model | scientific-computing-extension |
