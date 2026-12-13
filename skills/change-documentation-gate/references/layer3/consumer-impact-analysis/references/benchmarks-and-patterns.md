# Consumer Impact Strategy Comparison

Compare structure, meaning, validation, defaults, errors, timing and ordering for each option. Include persistence, rollback, generated output and retained data or messages. Present failing directions to the compatibility owner for the bridge decision.

- **Additive optional:** preserve semantics and unknown-field tolerance.
- **Bridge/alias:** accept old/new names with explicit mapping and precedence.
- **Expand/migrate/contract:** separate compatibility, migration, telemetry, and cleanup.
- **Version:** isolate breaking behavior; pair SemVer or Sunset signaling with migration guidance.
- **Upcaster/adapter:** version and deterministically map old events, data, or generated models.
- **Flag/opt-in:** retain the old default and an owned rollback.
- **Dual publish/write:** define duplicates, reconciliation, and removal.
- **Configuration bridge:** support old/new keys and defaults through rolling restart.
- **No-ship:** report the lack of a bounded compatible path and the decision needed from the release owner.

Exercise old-producer/new-consumer, new-producer/old-consumer, rollback readers after new writes, delayed consumers with retained/replayed messages, and generated clients against providers. Structural OpenAPI, AsyncAPI, Protobuf, or registry checks prove only their configured shape and reader/writer mode; separately prove semantics and rollout order.

Bound external, generated, mobile, partner, copied, package, dashboard, and dynamic consumers with inventory, compile/replay/telemetry evidence, and gaps. Return the option comparison, proof limits, and the accountable owner’s selected approach and rejected alternatives. Identify any decision still pending.
