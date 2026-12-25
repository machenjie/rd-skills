# Page Component Decomposition Checklist

- Identify the page or screen owner and its orchestration responsibilities.
- List child components and the single primary responsibility of each.
- Assign state ownership and reset behavior to the nearest correct owner.
- Keep fetches, route context and side effects out of presentational primitives. A container may render its bound view while owning subscription setup, updates and cleanup.
- Confirm shared components have stable contracts and real reuse pressure.
- Check for giant components that mix workflow, data, validation, and rendering.
- Check for premature micro-components that add indirection without clarity.
- Define inputs, outputs, callbacks, and side effects for each component.
- Cover loading, empty, error, permission, disabled, and success states where relevant.
- Identify the component-level and flow-level tests that prove the decomposition works.
- Name validation obligations for each changed boundary: validator command or manual artifact/report, expected proof, and exit code or review status. Each boundary also records freshness after the final map edit and the not-run residual owner.
- State what the evidence proves and does not prove, especially when no live browser, Storybook, accessibility, or integration run was inspected.
