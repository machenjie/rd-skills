# Design System Rules Checklist

- Select the applicable checks for an existing component, variant or token, accessibility requirement, responsive or dense layout, or new component proposal.
- Inspect current design-system source, docs, stories, tokens, tests, and closest alternatives.
- Record repository inspection, prior task evidence, or observable action sequence evidence only when current source confirms it.
- Identify existing components and patterns to reuse.
- Define allowed variants and the product state each represents.
- Define forbidden variants, invalid prop or state combinations, and rejected visual-preference overrides.
- Reject one-off visual variants without behavioral need.
- Define component composition and ownership boundaries.
- Match accessibility evidence to the affected contrast pair, label, keyboard path, focus change, announcement or target size.
- Define responsive behavior for dense, narrow, and wide contexts.
- Define content length, truncation, wrapping, and overflow rules.
- Justify new components with reuse and interaction evidence.
- Map every changed component, variant, token, state, breakpoint, and accessibility obligation to validation evidence or residual risk.
- Define review and test evidence for component consistency: Storybook, screenshots, axe, Lighthouse, keyboard path, screen reader, visual regression, or not-verified disclosure.
- Name handoff boundaries and evidence limits so design-system review is not over-claimed as implementation or full accessibility certification.
