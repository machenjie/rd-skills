<!-- Layer: foundation; source: src/foundation/capabilities/failure-contract-design -->

# failure-contract-design

## Decision Boundary

Define typed failure meaning, boundary translation, partial/degraded ownership, authorized cause, and safe representation. Exclude retry mechanics and queue disposition.

## High-Value Rules

- Separate typed consumer meaning from authorized cause at each changed boundary.
- Own partial/degraded meaning and recovery.
- Load only the named Reference for active selection, closure, or proof.

## Anti-Patterns

- Local success substituted for evidence of the failure contract design contract.

## Stop Conditions

- Route retry identity/budgets and unknown outcomes to `idempotency-retry-design`; queue disposition to `message-queue-design`.
- Route effect recovery to `transaction-consistency` or `data-side-effect-flow-tracing`; operational diagnostics to `logging-error-handling`, `observability`, or `reliability-observability-gate`.
- Route public failure contracts to `error-code-design` and `data-api-contract-changer`; disclosures to `security-privacy-gate`.

