<!-- Layer: domain; source: src/domain-extensions/realtime-media-extension -->

# realtime-media-extension

## Decision Boundary

Focused Layer 3 Domain Skill: `analysis-agent` resolves rules; `task-agent` implements; `review-agent` checks evidence.

Apply timing, playback, and media-resource constraints to clients, media workers, and reusable media components.

## Professional Decision Rules

- Trace timestamp and timebase conversions across capture, processing, transport, and playback.
- Keep audio/video synchronization tied to the chosen clock and discontinuity policy.
- Bound buffering and define when stale frames are dropped rather than delivered late.
- Separate transport success from decodability, playback, seek, and content completeness.
- Assign track and device resources explicit stop, replacement, and reconnect behavior.
- Validate bitrate adaptation against quality, latency, loss, and queue evidence.
- Bound transcoding memory, work, temporary storage, and partial-output behavior.

## High-Value Gotchas

- A successful transcode exit can leave unreadable, truncated, or unseekable media.
- A reconnect can revive stale tracks or reset timestamps without an explicit discontinuity.

## Stop / Escalation Conditions

- Stop acceptance when timebase, synchronization authority, output completeness, or the latency/drop policy is unresolved.
- Report unavailable target playback or device evidence as a concrete proof limit.

