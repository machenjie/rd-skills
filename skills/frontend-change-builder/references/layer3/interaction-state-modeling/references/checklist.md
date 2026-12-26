# Interaction State Modeling Checklist

Start with transitions reachable in the changed user task. For an immediately denied action, trace denial and safe recovery directly.

| When the user can encounter | Decision to verify |
| --- | --- |
| Asynchronous work | Distinguish loading, queueing and refresh where their signals or available actions differ. |
| Missing results | Separate an empty result from a filter match failure, missing resource, access denial or load error when their recovery differs. |
| Failure | Map the relevant validation, system, dependency or timeout signal to a recovery action. |
| Success or partial results | State whether the signal confirms acceptance, completion, durability or only part of the work. |
| Rejected optimistic update | Verify rollback restores authoritative data and allowed actions without losing newer edits. Check that stale success and forbidden actions remain unavailable. |
| Disabled or denied actions | Give an accessible explanation that preserves the disclosure boundary. |

For each selected state, test its entry signal, available actions and recovery. Include input preservation, retry, cancellation or navigation where the transition supports it.
