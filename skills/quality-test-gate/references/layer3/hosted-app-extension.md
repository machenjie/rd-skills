<!-- Layer: domain; source: src/domain-extensions/hosted-app-extension -->

# hosted-app-extension

## Decision Boundary

Focused Layer 3 Domain Skill: `analysis-agent` resolves rules; `task-agent` implements; `review-agent` checks evidence.

Apply host lifecycle, capability, execution-context, and upgrade constraints to an extension or hosted application.

## Professional Decision Rules

- Bind each capability to its declared permission and actual runtime grant.
- Validate message sender, destination, context, and payload before privileged effects.
- Place state according to host lifetime rather than assuming a persistent background process.
- Treat installation, activation, update, unload, uninstall, and permission revocation as separate transitions.
- Preserve migration and recovery behavior across supported host versions.
- Verify each host independently; browser, IDE, and mini-program evidence is not interchangeable.

## High-Value Gotchas

- A trusted extension package can receive messages derived from an untrusted page or workspace.
- Development tools can keep a process alive or expose APIs unavailable on the target device.

## Stop / Escalation Conditions

- Stop when the host target, execution context, permission grant, or migration authority cannot be established.
- Escalate a reachable message path that can invoke effects outside the granted host capability.

