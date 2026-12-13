<!-- Layer: domain; source: src/domain-extensions/iot-embedded-extension -->

# iot-embedded-extension

## Decision Boundary

Invoke this focused Layer 3 Domain Skill for device and field-operation
decisions. Give `analysis-agent`, `task-agent`, and `review-agent` device-timing,
update, identity, recovery, and physical-safety constraints for firmware and
field operations.

## Professional Decision Rules

Apply only checks for affected existing device mechanisms. A local sampling/timing repair does not require adding OTA, signing, physical safe states, fleet monitoring, or manufacturing controls.

- When field-update behavior changes, make updates recoverable through validated images, atomic activation, last-known-good boot, power-loss behavior, mixed-fleet compatibility, rollback, and offline recovery.
- At the device trust boundary, verify the origin and integrity of firmware and commands. Enforce anti-rollback checks for firmware.
- When authority changes, define how to rotate or revoke credentials and recover control if authority is lost.
- Derive timing bounds from current hardware, scheduling, and interference evidence.
- Treat observed maxima as corroboration, not proof of worst-case timing.
- When physical actuation or safety changes, derive safe states from current fleet and hazard evidence.
- Close triggered identity, endurance, protocol, connectivity, and resource risks through the checklist, with a named detection and field-recovery owner.

## High-Value Gotchas

- Power, connectivity, reset, wear, or reconnect behavior can defeat an otherwise valid update or safety mechanism.

## Stop / Escalation Conditions

- Stop when a triggered physical, update, timing, resource, identity, or command-authority risk lacks its governing evidence or recovery guarantee.
- Escalate possible injury, fleet bricking, credential lockout, irreversible actuation, or unsupported hardware assumptions.

