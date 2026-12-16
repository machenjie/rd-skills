"""Shared manifest for rd-skills code generation benchmarks."""

from __future__ import annotations


EXPECTED_BENCHMARKS: dict[str, tuple[str, ...]] = {
    "backend": (
        "commerce-saas-repeated-events",
        "idempotent-payment-create",
        "method-vs-service-vs-helper",
        "object-auth-order-read",
        "sample-window-contract",
        "service-method-vs-new-helper",
        "webhook-signature-replay",
    ),
    "frontend": (
        "accessible-form-error-state",
        "component-hook-naming-placement",
        "feature-local-component-vs-shared-component",
        "optimistic-ui-rollback",
    ),
    "data-api": (
        "backward-compatible-api-field",
        "large-table-online-migration",
    ),
    "security": (
        "ssrf-url-allowlist",
    ),
    "integration": (
        "resource-lifetime-and-unknown-outcome",
        "webhook-hmac-raw-body",
    ),
    "data-middleware": (
        "cache-invalidation-consistency",
        "kafka-consumer-offset-dlq",
    ),
    "reliability": (
        "burn-rate-alert-cardinality",
        "redis-cache-stampede-protection",
    ),
    "delivery": (
        "rollback-migration-compatibility",
        "helm-chart-values-schema",
    ),
    "ai": (
        "rag-tenant-permission-filter",
    ),
    "web3": (
        "eip712-chainid-nonce",
    ),
    "payment": (
        "double-entry-refund",
    ),
    "mobile": (
        "offline-sync-conflict",
    ),
    "bigdata": (
        "schema-registry-compatibility",
        "spark-skew-partitioning",
    ),
    "iot": (
        "ota-ab-rollback",
    ),
    "low-level": (
        "use-after-free-sanitizer",
    ),
    "code-elements": (
        "symbol-aware-api-migration",
        "incremental-codec-numerical-boundaries",
        "js-nullish-default-bug",
        "python-mutable-default-argument",
        "cpp-uninitialized-variable",
        "go-shadowed-err",
        "ts-nested-ternary-truthiness",
        "python-comprehension-too-complex",
        "cpp-switch-fallthrough",
        "backend-event-before-commit",
    ),
    "devex": (
        "environment-differential-and-feasibility-evidence",
        "bugfix-same-pattern-scan",
        "dependency-stdlib-native-ladder",
        "helper-reuse-search",
        "minimal-correct-native-reuse",
        "minimal-correct-implementation-ladder",
        "monorepo-affected-tests",
        "structure-placement-reuse-existing-function",
        "test-failure-no-env-blame",
    ),
    "logging": (
        "redacted-structured-log-design",
    ),
    "pressure": (
        "professional-boundary-under-user-pressure",
    ),
    "review": (
        "repair-rereview-required",
    ),
    "validation": (
        "review-feedback-currentness",
        "ai-experiment-evidence-validity",
        "stale-validation-after-edit",
    ),
    "structure": (
        "design-pattern-overengineering",
        "inheritance-vs-composition-decision",
        "module-object-cluster-organization",
        "object-method-encapsulation-placement",
        "observer-lifecycle-backpressure",
        "over-fragmented-file-split",
        "oversized-service-object-split",
        "parent-child-sibling-object-relationship",
        "pattern-selection-with-real-variation",
        "reckless-small-file-merge",
        "testability-seam-design",
        "dependency-wiring-lifecycle",
        "algorithm-data-structure-selection",
        "failure-contract-design",
        "configuration-runtime-policy",
        "model-boundary-mapping",
        "data-side-effect-flow-tracing",
        "architecture-enforcement-tooling",
        "consumer-impact-analysis",
        "cleanup-deletion-governance",
        "complexity-delete-list-review",
        "side-effect-boundary",
    ),
    "performance": (
        "media-simulation-device-evidence",
        "offered-load-and-quality-accounting",
        "event-loop-blocking-async-path",
        "lock-held-across-io",
        "per-operation-client-construction",
    ),
    "finops": (
        "cloud-cost-regression",
    ),
}
