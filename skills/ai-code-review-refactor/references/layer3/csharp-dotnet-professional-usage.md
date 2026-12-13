<!-- Layer: foundation; source: src/foundation/capabilities/csharp-dotnet-professional-usage -->

# csharp-dotnet-professional-usage

## Decision Boundary

Own C#/.NET language and runtime semantics; exclude Windows policy and generic concerns.

## High-Value Rules

- Select `async-resource-and-iterator-contracts` for active async, cancellation, resource, iterator/LINQ, null/type, or DI decisions.
- Select `runtime-deployment-and-interop-contracts` for active trim/AOT, loading, native/COM, UI, RID, publish, or deployment decisions.
- Bind decisions to current compiler, runtime, target, host, caller, and owner evidence.

## Anti-Patterns

- Compilation substituted for runtime, ownership, ABI, or deployment evidence.

## Stop Conditions

- Stop on unknown controlling version or boundary.
- Route Windows policy and generic risks to their owners.

