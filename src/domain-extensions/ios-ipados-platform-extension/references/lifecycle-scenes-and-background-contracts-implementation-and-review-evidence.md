# Lifecycle, Scenes, and Background Implementation and Review Evidence

Load this Reference only when triggered and a current verifiable prior lifecycle and background
`decision-record` must be implemented or reviewed. Accept a current Brief decision, explicit requirement, accepted contract, or settled code and tests (never the change under review).

## Required Decision Input

Use the carried lifecycle matrix, state owner, restoration identity, task class and expiration/cancellation decision.
For background transfers, inherit the accepted session identifier, task, durable operation and account binding.
Stop if the decision or scope is missing, stale or inconsistent with the accepted prior source.

## Implementation and Review Evidence

- Persist only the minimum resumable work state and make repeated execution
  idempotent.
- Exercise scene creation, disconnection, process termination, multiple active
  scenes, stale restoration, task expiration, duplicate scheduling, and no run.
- For background transfers, simulate process loss and reconnect the
  `URLSession` by identifier. Reconcile pending tasks with durable operations
  before resubmitting work.
- Check duplicate event handling for a single recorded result.
- Delay persistence beyond the final delegate event. Verify the session completion
  handler runs once on the main thread after event delivery and persistence finish.
- Do not treat callback or simulator evidence as proof of exact launch time,
  duration, completion, or device behavior.

## Required Record

Return the tested lifecycle and failure matrix, OS/SDK/device scope, unavailable
evidence, proof limits, and residual risk.
