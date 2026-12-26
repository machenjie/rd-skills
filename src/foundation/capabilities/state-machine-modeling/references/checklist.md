# State Machine Modeling Checklist

- Identify object or workflow whose lifecycle is being modeled.
- For the modeled lifecycle, enumerate states and terminal outcomes found in current source and contracts. Record unknown, external, or deferred states instead of inventing them.
- Define allowed transitions with trigger, actor, and guard.
- Define illegal transitions and expected rejection behavior.
- Check stored records for forbidden state combinations independently of transition guards. Verify how readers handle invalid legacy records.
- Define side effects that occur after successful transition.
- Define emitted events and audit records.
- Define failure, timeout, retry, cancellation, and recovery transitions.
- Define concurrency and duplicate-transition handling.
- Confirm authoritative enforcement layer.
- Map transitions to unit, integration, or E2E tests.
