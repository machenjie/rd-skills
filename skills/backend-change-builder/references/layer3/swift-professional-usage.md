<!-- Layer: foundation; source: src/foundation/capabilities/swift-professional-usage -->

# swift-professional-usage

## Decision Boundary

Own Swift memory, concurrency, type, interop, SwiftUI, and module semantics; exclude Apple policy.

## High-Value Rules

- Select `value-memory-and-type-contracts` for active identity, ownership, ARC, copy, Optional, generic/existential, or error decisions.
- Select `concurrency-interop-and-ui-contracts` for active actor/Sendable, task/cancellation, continuation, Objective-C, SwiftUI, or package decisions.
- Bind decisions to current compiler/mode, target, modules, SDK, package, caller, and owner evidence.

## Anti-Patterns

- Compilation substituted for lifetime, isolation, imported-boundary, or package evidence.

## Stop Conditions

- Stop on unknown controlling version or boundary.
- Route Apple policy and generic risks to their owners.

