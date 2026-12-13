<!-- Layer: foundation; source: src/foundation/capabilities/powershell-professional-usage -->

# powershell-professional-usage

## Decision Boundary

Own PowerShell semantics for the actual edition/host; leave adjacent concerns to their owners.

## High-Value Rules

- Define caller authority.
- Define target authority.
- Bind runtime, remoting, provider, convergence, cleanup, repeat-run, and recovery semantics to both authorities.
- Define remoting, provider, and administration behavior with cleanup and repeat-run safety.
- Preserve convergence and recovery evidence through the named Reference.

## Anti-Patterns

- Local success substituted for evidence of the powershell professional usage contract.

## Stop Conditions

- Stop on unresolved target/host/identity/remote/provider/secret/state/recovery.

