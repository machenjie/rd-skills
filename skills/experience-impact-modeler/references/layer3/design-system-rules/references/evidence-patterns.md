# Design System Evidence Patterns

Use this reference when design-system closure needs repository/prior evidence, execution output, validation freshness, or tool-permission boundaries. Visual, accessibility, responsive proof limits, and handoff readiness also apply. Keep it as an evidence map, not a second component tutorial.

## Design-System-To-Validation Map

| Design-system claim | Minimum evidence | What it proves | What it does not prove |
| --- | --- | --- | --- |
| Current design-system source is known | Component source, docs, stories, tokens, tests, and relevant registry/config entries inspected | The proposal targets the inspected current component and token surface | Uninspected packages, stale Storybook deployments, or downstream forks are safe |
| Existing component reuse is valid | Accepted component plus rejected closest alternatives, consumer list, and state/story evidence | A new primitive is not needed for the inspected interaction | Future surfaces or uninspected product variants will never need a new primitive |
| Variant or token choice is sanctioned | Axis/value decision, token source, invalid combinations, contrast evidence for affected color pairs, and owner when non-standard | The selected axis and token follow the design-system contract for inspected themes | Every browser, theme override, or future token rename is safe |
| Accessibility behavior is concrete | Identify the applicable WCAG success criterion. For a static contrast change, measure foreground/background pairs in affected themes. For interactions, exercise affected keys and focus, inspect exposed name, role, state or value, and check live announcements when content changes are announced. | The measurement or automated/manual check verifies the named property or behavior. | Untested interactions, screen-reader certification or specialist approval |
| Responsive behavior is bounded | Breakpoint map, overflow/truncation rule, touch-target check, and screenshot/story/manual artifact | The task remains represented across inspected viewport classes | Physical-device ergonomics, zoom behavior, or all locales are fully covered |
| New component decision is governed | Current semantic responsibility, consumers, maintenance boundary, owner, API, docs/stories/tests plan, and deprecation policy; apply a numeric threshold only when an explicit project policy requires it | Shared component creation or rejection has a reviewable governance basis | Future API stability is guaranteed without later review |
| current source, tests, or validation is fresh | Current-source confirmation of remembered components, stories, consumers, tokens, and tests | Prior context still matches the inspected source for this decision | Uninspected branches, old generated artifacts, or abandoned prototypes are current |
| Release or build evidence is aligned | Validator, build, install, Storybook, screenshot, accessibility, or report path with exit code when runnable | The authored change produced the cited local artifact or result | Actual production browser behavior, device behavior, or user impact is certified |

## Current Evidence And Freshness

- Treat repository inspection, prior task evidence, previous design reviews, generated UI, old screenshots, Storybook links, and prior validation reports as discovery inputs until current source confirms them.
- Prior "use this component", "variant is supported", "token exists", "accessible", or "responsive" claims stay unverified. Acceptance holds only when current component source, stories, tokens, tests, and validation artifacts still match them.
- Mark evidence stale after edits to component APIs, stories, tokens, theming, layout breakpoints, accessibility behavior, fixtures, validators, routing rules, build outputs, or installation outputs.
- Record inspected and skipped surfaces: components, consumers, stories, design tokens, theme files, tests, docs, generated artifacts, browser screenshots, accessibility reports, and release/build outputs.
- For each final design-system claim about an inspected changed surface, cite a current command, validator, screenshot, story, report, or review artifact. An unsupported claim remains not run with named residual risk.

- If browser, device, or screenshot verification, record viewport/device, artifact path, missing states, and whether interaction was manually exercised.
- If production analytics, session replay, customer screenshots, or support exports, require permission, redact tenant/user/secret-bearing values, and state retention limits.
- If design-token publish, package release, or deployed design-system update, require approval, version/rollback plan, changelog, and consumer impact record.
