# Skill Efficacy Benchmark Patterns

Dev/evaluation-only reference for `skill-efficacy-benchmark`. Load only for an explicit Skill/role prompt/routing/reference/evaluation change; never route it into ordinary product tasks or claim live efficacy from static repository evidence.

## Comparable Case Contract

| Element | Required decision |
| --- | --- |
| Claim and case | Name changed surface, bounded task, route risk, expected behavior delta, and defect/overhead consequence. |
| Baseline/treatment | Keep task, role, source-vs-dist boundary, fixtures, evidence availability, and metric definitions fixed. Record the unique Runtime build identity for each arm. Keep the role prompt fixed unless it is the treatment. In that case, isolate the change and bind each version to its arm outside the agent packet or withhold attribution. |
| Blind execution | Use opaque arms and neutral agent-visible identifiers. Keep the agent packet, evaluator-only oracle, observations, verifier-owned captures, and post-capture reveal in separate artifacts. Bind task, Host, Model, `agent_profile`, repository state, evidence boundary, evaluator, and expected-definition digest identically. Verify capture bytes, SHA-256, ordered treatment source, and provenance before a live claim. |
| Missing baseline or treatment | Comparison is incomplete, has no evidence class, and supports no efficacy claim. A complete structural comparison without live behavior is `structural_only` with verdict `not_enough_evidence`. |
| Routing/reference guard | Record selected and skipped role prompts/Skills/references with task-specific reasons plus trivial over-routing and hidden-risk under-routing cases. |
| Validation freshness | When the benchmark changes a body, reference, registry, role prompt, fixture, report, or Runtime build output, map that surface to a post-final-edit validator or residual owner. |
| Context cost | Record measured token/turn/elapsed values or `not_collected`; proxy tokens and turn counts are not live user experience. |

Use the Core-owned behavior metric set and directions. Evaluate routing with the selected path, role prompt, primary Skill, Layer 3 choices, Domain false positives and negatives, and fallback and boundary stability.

For Review, assess routing justification, independent judgment, required-specialist recall and false-negative rate. Verify that reported defects have reachable mechanisms and fresh validation. Track unnecessary repeat reviews and context cost. A score without a negative case or behavior difference is not
efficacy evidence. Preserve per-case outcomes: no aggregate improvement can
offset a NEW regression, and partial success is not demonstrated improvement.

Fixtures remain bounded, synthetic or repository-owned, redacted, and reproducible. Exclude raw user prompts outside approved fixtures, secrets, environment values, private URLs or identifiers, and personal archives. Also exclude unbounded source corpora, connector payloads without a boundary, and full command logs when status plus a bounded summary suffices.

## Proof Limits And Routes

Route fixtures and static validators prove the represented cases, not unrepresented ones. Small samples do not estimate population catch rate. Token proxies are not live usage. Reports and builds do not prove real-host startup, wall-clock performance, production accuracy, or installed user experience.

Reject score-only success, no negative control, all-references treatment, raw prompt corpora, static reports described as live improvement, and validation predating the final edit. Treat Skill authoring and routing changes as internal authoring-validation scope; release validation and context-boundary decisions remain outside this capability's authority. Benchmark implementation-first, source evidence, fresh validation, retry, and optional review behavior; use `scripts/eval-agent-lightweight.py` and `scripts/eval-pressure-behavior.py` as applicable.
