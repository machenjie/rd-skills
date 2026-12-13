<!-- Layer: domain; source: src/domain-extensions/graphics-compute-extension -->

# graphics-compute-extension

## Decision Boundary

Focused Layer 3 Domain Skill: `analysis-agent` resolves rules; `task-agent` implements; `review-agent` checks evidence.

Apply device execution, memory visibility, and rendering constraints to graphics and GPU computation.

## Professional Decision Rules

- Trace CPU and GPU ownership from allocation through final use and destruction.
- Distinguish command submission from execution completion and host-visible results.
- Match synchronization and memory visibility to actual producer/consumer dependencies.
- Validate layouts, strides, alignment, formats, and shader interfaces against the selected API.
- Bind shader/kernel content, asset data, compile options, and interface versions when artifact compatibility changes.
- Invalidate affected pipelines and caches on content or layout changes, including hot reload.
- Keep coordinate, color-space, depth, and numerical-error assumptions explicit.
- Recreate invalid resources through the device-loss recovery contract.
- Compare image or numerical correctness before accepting performance changes.

## High-Value Gotchas

- Validation success does not establish correct pixels, correct numbers, or sufficient synchronization on every target.
- A returned enqueue call does not prove the device completed the operation.

## Stop / Escalation Conditions

- Stop when resource lifetime, execution ordering, layout, or output-error authority is unresolved.
- Report unsupported devices and unavailable captures instead of inferring portability.

