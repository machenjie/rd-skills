<!-- Layer: domain; source: src/domain-extensions/bigdata-product-extension -->

# bigdata-product-extension

## Decision Boundary

Apply this focused Layer 3 Domain Skill to distributed pipeline decisions.
Provide `analysis-agent`, `task-agent`, and `review-agent` with
distributed-schema, replay, lineage, quality, privacy, and cost constraints for
affected pipelines and consumers.

## Professional Decision Rules

- Prove schema and active-consumer compatibility from the source-backed inventory; unknown consumers or semantic contracts block.
- Define event identity/order, checkpoint, retry, replay/backfill/correction, and live-writer coexistence so recovery cannot duplicate, omit, or overwrite authoritative data.
- Gate promotion on quality/classification invariants; assign failed-data recovery and preserve lineage/experiment correctness through named References.
- Bound partition/storage/state/memory/compute/cost from representative skew/workload evidence, including recoverable metadata/checkpoints.

## High-Value Gotchas

- Schema appearance, averages, or file presence can hide semantic incompatibility, skew, duplicate replay, late data, or classified-data leakage.

## Stop / Escalation Conditions

- Stop when consumer inventory, replay identity, data classification, or a production data invariant is unknown.
- Escalate irreversible backfills, regulated-data exposure, unbounded cost, and incompatible consumer transitions.

