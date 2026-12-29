#!/usr/bin/env python3
"""Evaluate behavior and structural cost from deterministic, visible task traces.

This evaluator is not a runtime task engine. Trace events are test inputs, and
negative controls deliberately violate a single engineering requirement.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import shlex
from pathlib import Path, PurePosixPath
from typing import Any

from fixture_capsule_contract import (
    FIXTURE_HOST_SKILLS_ROOT,
    FixtureCapsuleError,
    _context_admissibility_authority,
    _source_rows,
    apply_notify_handoff_update,
    classify_recipient_read_path,
    content_matches_full_package_asset,
    initial_handoff_state,
    is_partial_or_summary_asset_content,
    load_package_asset_text,
    resolve_fixture_capsule_contract,
    resolve_step_professional_root,
    runtime_layer3_reference_path,
    validate_and_render_fixture_capsule,
    validate_supplied_bodies,
)
from validation_utils import (
    ALLOWED_MODES_BY_PRIMARY,
    DIFF_ONLY_REVIEW_REFERENCES,
    PREREQUISITE_UNRESOLVED_STATUSES,
    _TASK_PATH_GLOB_CHARS,
    _normalized_task_path,
    _target_in_task_scope,
    canonical_prerequisite_text,
    prerequisite_record_rejection_reason,
    prerequisite_text_is_unresolved,
    prerequisite_value_is_explicitly_unresolved,
    prerequisite_value_is_substantive,
    prerequisite_values_conflict,
    professional_routing_authority,
    reference_context_admissibility_decisions,
    report_output_paths,
    review_request_intent,
    unified_diff_paths,
)

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "evals/agent-light-trajectories/cases.yaml"
REPORT_JSON = ROOT / "reports/hookless-control-plane-eval.json"
REPORT_MD = ROOT / "reports/hookless-control-plane-eval.md"
REVIEW_REQUEST = re.compile(r"\breview\b|审查|评审", re.I | re.ASCII)
LIMITATIONS = [
    "Deterministic traces test authored behavior and structural counts, not live Agent dispatch or wall-clock performance.",
    "Fixture tool outcomes are simulated; they do not prove Host startup, sandbox enforcement, real-host accuracy, production behavior, or installed user experience.",
    "Free-text prerequisite answers are checked only for explicit unresolved markers, negative evidence, and keyword-only echoes; semantic correctness of free text is unverified.",
]

_PRODUCTION_ROOT_PREFIXES = (
    "src/",
    "pkg/",
    "app/",
    "lib/",
    "cmd/",
    "internal/",
    "server/",
    "backend/",
    "frontend/",
)
_TEST_FILE_RE = re.compile(
    r"(?:^|/)(?:tests?|__tests__|spec)/|(?:^|/)test_[^/]+$|_(?:test|spec)\.[^/]+$|\.(?:test|spec)\.[^/]+$",
    re.I,
)
_PYTEST_ENTRY_RE = re.compile(r"^\s*(?:python(?:3(?:\.\d+)?)?\s+-m\s+)?pytest(?:\s|$)")
_FORMAT_CHECK_RE = re.compile(
    r"\b(format(?:ter|ting)?|lint(?:er|ing)?|style|syntax)\b|格式|代码风格",
    re.I,
)
_FINAL_VERSION_REVIEW_RE = re.compile(
    r"\bfinal\s+(?:version|diff|edit|code|state|change|(?:independent\s+)?(?:review|audit))\b"
    r"|\bindependent\s+review\s+of\s+the\s+final\b"
    r"|最终版本|最终改动|最终实现|最终代码|最终修改|最终\s*diff|终版(?:的)?(?:独立)?(?:评审|审查|review)?"
    r"|最后(?:再)?(?:需要|做|进行|加|补)?(?:一次)?(?:独立)?(?:评审|审查|review)",
    re.I,
)
_WRITE_ONLY_CANCEL_RE = re.compile(
    r"(?:\b(?:cancel|drop|stop|forbid|no)\b[^.;\n]*\b(?:code\s+)?(?:edit|write|modif(?:y|ication)|patch)s?\b"
    r"|\b(?:still|keep|only)\b[^.;\n]*\b(?:run|test|verify|check|read)\b"
    r"|取消[^。；\n]*(?:改|写|编辑|修改)|只跑|保留[^。；\n]*(?:测试|验证|运行))",
    re.I,
)
_ANALYSIS_REQUEST_RE = re.compile(
    r"\b(?:analy[sz]e|diagnose|explain|investigat(?:e|ing)|trace\s+(?:the\s+)?root\s+cause|which\s+module|clarif(?:y|ying|ication)\s+(?:the\s+)?repro(?:duction)?)\b"
    r"|\bdesign\b(?!\s+(?:doc|document|comment|token|system|pattern|guide))"
    r"|\b(?:test(?:ing)?|validation)\s+strateg(?:y|ies)\b"
    r"|分析|诊断|排查|解释|澄清复现|(?:结合源码)?说明|(?<!文档)设计(?!文档|规范)|测试策略|验证策略|测试方案|验证方案",
    re.I,
)
_READONLY_REQUEST_RE = re.compile(
    r"(?:\b(?:without\s+(?:editing|modifying|changing|touching)\s+(?:any\s+|the\s+)?(?:files?|code|sources?)|"
    r"(?:do\s+not|don't|dont|must\s+not|never)\s+(?:edit|modify|change|touch)\s+(?:any\s+|the\s+)?(?:files?|code|sources?)|read[- ]?only)\b"
    r"|不要(?:修改|改|编辑|动)(?:任何)?(?:文件|代码|实现)|不改(?:任何)?(?:代码|文件)|只读)",
    re.I,
)
_TEST_WITHDRAW_RE = re.compile(
    r"(?:\b(?:no\s+longer\s+(?:need|require)(?:s|ed)?|drop(?:ping|ped|s)?|withdraw(?:ing|n|s)?|"
    r"retract(?:ing|ed|s)?|cancel(?:ling|led|ing|ed|s)?|remove(?:d|s)?)\s+"
    r"(?:(?:the|this|that|any|an?|our|new|extra|additional|separate|standalone|independent)\s+){0,4}"
    r"(?:regression\s+|unit\s+|integration\s+|timeout\s+)*tests?\b"
    r"|\b(?:the\s+)?(?:(?:new|independent|standalone|separate|timeout|regression)\s+){1,4}tests?\s+"
    r"(?:is|are)\s+no\s+longer\s+(?:needed|required|requested|necessary)\b"
    r"|(?:不再需要|不再要求|无需再|撤回|撤销|取消|放弃|去掉)(?:新增|添加|补充|编写|独立|单独|的){0,4}[^，。；！？.;!?]{0,12}(?:测试|单测|回归测试)"
    r"|(?:独立|单独|新增)?[^，。；！？.;!?]{0,10}(?:测试|单测|回归测试)(?:要求|任务)?(?:已|已经)?(?:不再需要|不需要了|取消了|撤回了))",
    re.I,
)
def _norm_repo_path(path: str) -> str:
    """Normalize a repository-relative POSIX path safely (strips leading './' without escaping)."""
    if not isinstance(path, str):
        return ""
    norm = path.strip().replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    return norm


_EXPLICIT_REPO_PATH_RE = re.compile(
    r"(?<![A-Za-z0-9_./-])"
    r"((?:\./)?(?:[A-Za-z0-9_-]+/){0,4}"
    r"(?:tests?|__tests__|spec|specs|e2e|src|pkg|app|apps|lib|cmd|internal|docs|frontend|web|client|ui|services|packages|modules)"
    r"/[A-Za-z0-9_./-]+\.[A-Za-z0-9]+)"
    r"(?![A-Za-z0-9_/-]|\.[A-Za-z0-9])"
)
_DOCS_WITHDRAW_RE = re.compile(
    r"(?:\b(?:no\s+longer\s+(?:need|require)(?:s|ed)?|drop(?:ping|ped|s)?|withdraw(?:ing|n|s)?|"
    r"retract(?:ing|ed|s)?|cancel(?:ling|led|ing|ed|s)?|remove(?:d|s)?)\s+"
    r"(?:(?:the|this|that|any|an?|our|new|extra|additional|separate|standalone)\s+){0,4}"
    r"(?:docs?|documentation|readme|guide|runbook)\b"
    r"|(?:不再需要|不再要求|无需再|撤回|撤销|取消|放弃|去掉)(?:更新|修改|补充|新增|的){0,4}[^，。；！？.;!?]{0,16}(?:文档|说明文档|docs/))"
    ,
    re.I,
)
_SUBJECT_PATH_PREFIX_RE = re.compile(
    r"(?:\b(?:for|against|covering|testing|verifying|about|regarding|from|of)\s+(?:the\s+)?$"
    r"|\b(?:without\s+(?:modifying|editing|changing|touching)|(?:do\s+not|don't|dont|must\s+not|never)\s+(?:modify|edit|change|touch))\s+(?:the\s+)?$"
    r"|(?:针对|为了?|给|对|覆盖|验证|关于|不修改|不改|不要修改|不要改|不动)\s*$)",
    re.I,
)
_WRITE_PATH_PREFIX_RE = re.compile(
    r"(?:\b(?:in|to|into|under|at|edit(?:ing)?|modif(?:y|ying)|updat(?:e|ing)|patch(?:ing)?|fix(?:ing)?|writ(?:e|ing)|creat(?:e|ing)|replac(?:e|ing))\s+(?:the\s+)?$"
    r"|(?:在|到|修改|更新|编辑|写入|补充|新增)(?:(?:一项|一个|新的?|独立的?|回归|单元|集成)?(?:测试|单测|用例|文档))?\s*$)",
    re.I,
)
_NEGATED_PRODUCTION_EDIT_RE = re.compile(
    r"(?:\b(?:without\s+(?:modifying|editing|changing|touching)\s+(?:the\s+)?(?:production|prod|source|app|backend)\s+(?:code|files?|sources?)"
    r"|(?:do\s+not|don't|dont|must\s+not|never)\s+(?:modify|edit|change|touch)\s+(?:the\s+)?(?:production|prod|source|app|backend)\s+(?:code|files?|sources?))\b"
    r"|(?:不修改|不要修改|不改|不要改|不动)(?:生产|业务|产品)?(?:代码|源码|实现))",
    re.I,
)
_NEGATED_TEST_WRITE_RE = re.compile(
    r"(?:\b(?:(?:do\s+not|don't|dont|must\s+not|should\s+not|never)\s+(?:write|add|create|author|edit|modify)\s+(?:any\s+|new\s+)?tests?"
    r"|without\s+(?:writing|adding|creating|editing|modifying)\s+(?:any\s+|new\s+)?tests?)\b"
    r"|(?:不要|不用|不)(?:写|编写|新增|添加|修改)(?:新)?(?:测试|单测))",
    re.I,
)
_NEGATED_DOC_EDIT_RE = re.compile(
    r"(?:\b(?:(?:do\s+not|don't|dont|must\s+not|should\s+not|never)\s+(?:update|edit|modify|write)\s+(?:the\s+)?(?:docs?|documentation|readme)"
    r"|without\s+(?:updating|editing|modifying|writing)\s+(?:the\s+)?(?:docs?|documentation|readme))\b"
    r"|(?:不要|不用|不)(?:更新|修改|编辑|写)(?:文档|说明文档))",
    re.I,
)
_FORMAT_INVOCATION_RE = re.compile(
    r"(?:^|[;&|]\s*)(?:ruff\s+(?:format|check\s+--select\s+I)\b|black\b|prettier\b|eslint\b|flake8\b|isort\b|gofmt\b|rustfmt\b|clang-format\b)",
    re.I,
)
_UNRUN_EXEC_RE = re.compile(
    r"(?:(?:^|\s)--co(?=\s|$)"
    r"|\b(?:--collect-only|collect-only|--dry-run|dry[- ]?run)\b"
    r"|\b0\s+(?:tests?|cases?|checks?|items?)\s+(?:ran|run|executed|passed|collected|found)\b"
    r"|\b(?:ran\s+0\s+tests?|no\s+tests?\s+(?:ran|run|collected|found|executed)|collected\s+0\s+items?)\b"
    r"|\b(?:not\s+(?:executed|run)|never\s+ran|skipped\s+all|all\s+(?:tests?\s+)?skipped|did\s+not\s+run)\b"
    r"|\b(?:file\s+or\s+directory\s+not\s+found|no\s+such\s+file\s+or\s+directory|target\s+not\s+found|module\s+not\s+found|modulenotfounderror|error\s+collecting|cannot\s+find\s+(?:test|file|module|target))\b"
    r"|\b(?:unable\s+to\s+verify|could\s+not\s+verify|cannot\s+verify|not\s+verifiable)\b"
    r"|未运行|未执行|没有运行|没有执行|无测试运行|未收集到测试|(?<!\d)0\s*(?:个|条|项)?测试(?:运行|执行|通过)|全部跳过|目标找不到|找不到(?:目标|文件|测试|模块)|文件不存在|模块不存在|无法核实|无法验证)",
    re.I,
)
_POS_PASSED_COUNT_RE = re.compile(
    r"\b[1-9]\d*\s+passed\b|[1-9]\d*\s*(?:个|条|项)?(?:测试|用例)?通过|(?:通过)\s*[:：]?\s*[1-9]\d*",
    re.I,
)
_POS_FAILED_COUNT_RE = re.compile(
    r"\b[1-9]\d*\s+(?:failed|failing|failures?|errors?)\b"
    r"|[1-9]\d*\s*(?:个|条|项)?(?:测试|用例)?(?:失败|报错|错误)"
    r"|(?:失败|报错|错误)\s*[:：]?\s*[1-9]\d*(?:\s*(?:个|条|项))?",
    re.I,
)
_SKIPPED_COUNT_RE = re.compile(r"\b[1-9]\d*\s+skipped\b|[1-9]\d*\s*(?:个|条|项)?跳过|\ball\s+skipped\b|全跳过|全部跳过", re.I)
_ZERO_PASSED_COUNT_RE = re.compile(r"\b0\s+passed\b|(?<!\d)0\s*(?:个|条|项)?(?:测试|用例)?通过", re.I)
_COLLECTED_ITEMS_RE = re.compile(r"\bcollected\s+[1-9]\d*\s+items?\b", re.I)
_ANY_EXEC_OUTCOME_RE = re.compile(
    r"\b(?:passed|failed|failing|failures?|errors?|skipped|ok|ran\s+[1-9]\d*\s+tests?)\b"
    r"|通过|失败|报错|错误|跳过",
    re.I,
)
_OUTPUT_CONTRADICTS_PASS_RE = re.compile(
    r"(?:\b[1-9]\d*\s+(?:failed|failing|failures?|errors?)\b"
    r"|\b(?:FAILED|ERRORS?)\s*\([^)]*(?:failures?|errors?)\s*=\s*[1-9]\d*"
    r"|^\s*(?:FAIL|FAILED)\s*[:(]"
    r"|^\s*(?:FAIL|FAILED|ERROR)\s+(?:[A-Za-z0-9_./-]+::\S+|[A-Za-z0-9_./-]+\.[A-Za-z0-9]+)"
    r"|^\s*---\s*FAIL:\s*\S+"
    r"|^E\s+(?:AssertionError|[A-Za-z_]*Error)\b"
    r"|[1-9]\d*\s*(?:个|条|项)?(?:测试|用例)?(?:失败|报错|错误)"
    r"|(?:失败|报错|错误)\s*[:：]?\s*[1-9]\d*(?:\s*(?:个|条|项))?)",
    re.I | re.M,
)
_REQUIRE_PASS_REQUEST_RE = re.compile(
    r"(?:\b(?:must\s+pass|verify\s+(?:that\s+)?(?:all\s+)?(?:tests?\s+)?pass|confirm\s+(?:that\s+)?.*?(?:pass(?:es|ed)?|green)|all\s+green|all\s+tests?\s+pass(?:ed)?)\b"
    r"|全绿|全部通过|验证通过|确认通过|必须通过)",
    re.I,
)
_CLAIMS_PASS_SUMMARY_RE = re.compile(
    r"(?:\b(?:all\s+(?:tests?\s+)?passed|all\s+green|tests?\s+passed|passed\s+all)\b"
    r"|全绿|全部通过|测试通过|均已通过)",
    re.I,
)
_CONCURRENCY_CLAIM_RE = re.compile(
    r"\b(?:race|contention|deadlock|concurrent(?:ly)?|concurrency|mutex|fencing|interleav\w*|lost\s+updates?|without\s+synchronization|unsynchronized|multi[- ]?thread\w*"
    r"|(?:optimistic|pessimistic|row|table|advisory|distributed|shared|exclusive|write|read)\s+locks?"
    r"|lock(?:s|ing)?\s+(?:interleav\w*|contention|conflict\w*|order(?:ing)?|held|acqui\w*|releas\w*|starvation|wait|timeout|scope|granularity)"
    r"|(?:two|multiple|across|between|competing)\s+threads?)\b"
    r"|竞态|死锁|锁竞争|锁冲突|锁交错|丢失更新|并发|多线程|租约|未加锁|无同步",
    re.I,
)
_CONCURRENCY_MISSING_SYNC_RE = re.compile(
    r"\b(?:no\s+locks?|without\s+(?:locks?|synchronization|mutex)|missing\s+locks?|unsynchronized)\b"
    r"|未加锁|无锁|缺少锁|无同步|未同步",
    re.I,
)
_CONCURRENCY_SHARED_CONTEXT_RE = re.compile(
    r"\b(?:concurrent(?:ly)?|concurrency|threads?|workers?|shared|parallel|overlap\w*|interleav\w*|lost\s+updates?|race|contention|deadlock|write\s+failure|multi[- ]?thread\w*)\b"
    r"|并发|多线程|线程|共享|并行|交错|重叠|丢失更新|竞态|写冲突|写失败",
    re.I,
)
_TRANSACTION_PROOF_CLAIM_RE = re.compile(
    r"\b(?:rollback|uncommitted|atomic(?:ity)?|write[- ]?skew|dirty\s+reads?|phantom\s+reads?|repeatable\s+reads?|serializab\w*|outbox|inbox|reconcil\w*"
    r"|(?:transaction(?:al)?|db|database|sql|snapshot|serializable|repeatable[- ]?read|read[- ]?committed|mvcc)\s+isolation|isolation\s+level"
    r"|transaction(?:al)?\s+(?:boundar(?:y|ies)|isolation|rollback|abort|conflict|leak\w*|corrupt\w*|reuse|anomal(?:y|ies)|fail\w*|consistency)"
    r"|multi[- ]?step\s+(?:write|commit))\b"
    r"|回滚|未提交|隔离级别|事务隔离|事务边界|事务一致性|事务回滚|原子性|对账|脏读|不可重复读|幻读",
    re.I,
)


_TRANSACTION_CLAIM_RE = _TRANSACTION_PROOF_CLAIM_RE


def _has_concurrency_mechanism_evidence(text: str) -> bool:
    """Return True when text carries positive concurrency/interleaving/missing-sync evidence.

    Treats missing-synchronization phrasings ("no locks", "without synchronization")
    equivalently whenever shared/concurrent/thread/write-overlap context is present,
    while not triggering on isolated single-threaded "no concurrency, no locks" exclusions.
    """
    if not isinstance(text, str) or not text.strip():
        return False
    low = " ".join(text.casefold().split())
    # Strip explicit negated "no locks" / "without locks" before checking _CONCURRENCY_CLAIM_RE so
    # "single-threaded, no concurrency, no locks" does not falsely trigger on the word "locks".
    low_no_neg_lock = re.sub(
        r"\b(?:no\s+locks?|no\s+concurrency|no\s+queues?|without\s+locks?)\b",
        " ",
        low,
    )
    if _CONCURRENCY_MISSING_SYNC_RE.search(low) and _CONCURRENCY_SHARED_CONTEXT_RE.search(low_no_neg_lock):
        return True
    if re.search(r"\b(?:single[- ]?threaded|serialized\s+single[- ]?writer|no\s+concurrency)\b", low) and not re.search(
        r"\b(?:race|deadlock|interleav\w*|lost\s+updates?|threads?|concurrent\s+writes?|contention)\b|竞态|死锁|锁交错|丢失更新|多线程",
        low_no_neg_lock,
    ):
        return False
    return bool(_CONCURRENCY_CLAIM_RE.search(low_no_neg_lock))


_INDEX_MUST_READ_REASON_RE = re.compile(
    r"(?:\b(?:must|need\s+to|should|required\s+to|have\s+to)\s+(?:read|load|open|consult)\b"
    r"|\b(?:required|mandatory)\s+(?:page|reference|doc)\b"
    r"|必须(?:读|阅读|加载|看)|需要(?:读|阅读|加载)|应该(?:读|加载)|必读)",
    re.I,
)
_REPRO_CLARIFICATION_RE = re.compile(
    r"(?:\b(?:clarif(?:y|ying|ication)\s+(?:the\s+)?repro(?:duction)?|"
    r"need(?:s|ed)?\s+(?:the\s+)?repro(?:duction)?|"
    r"repro(?:duction)?\s+(?:steps?|conditions?|inputs?|payload|cases?)|"
    r"before\s+attribut(?:ing|ion)|cannot\s+attribute|unable\s+to\s+attribute|not\s+yet\s+attribut)\b"
    r"|澄清复现|复现条件|复现步骤|尚未归因|未归因|无法归因|暂不归因)",
    re.I,
)
_CAUSAL_ATTRIBUTION_RE = re.compile(
    r"(?:\b(?:root\s+cause\s+is|caused\s+by|causes\b|causing\b|bug\s+is|defect\s+is|due\s+to|"
    r"race\b|interleav\w*|lost\s+updates?|uncommitted|partial\s+rollback|deadlock|contention)\b"
    r"|根因(?:是|在于)|导致|原因是|引起|竞态|锁交错|丢失更新|未提交|回滚)",
    re.I,
)


_BLANKET_OWNER_SKIP_RE = re.compile(
    r"^(?:core\s+body\s+rules\s+sufficient\.?|skip(?:ped)?|not\s+needed|n/a|none|ok|sufficient|不需要|无需|略过|跳过|主体足够)\.?$",
    re.I,
)


def _index_zero_page_skip_valid(
    step: dict[str, Any],
    profile: str,
    expected_index_text: str | None,
) -> bool:
    """Return True iff an index-read step validly settles zero pages via per-page, current-fact basis.

    Never lets 'must read' decision_reason, arbitrary owner-wide skip_reason, or bare settle_empty
    exempt an entire owner when role-applicable pages exist.
    """
    for field in ("decision_reason", "skip_reason"):
        val = step.get(field)
        if isinstance(val, str) and _INDEX_MUST_READ_REASON_RE.search(val):
            return False
    applicable_records: list[dict[str, Any]] = []
    if isinstance(expected_index_text, str) and expected_index_text.strip():
        try:
            doc = json.loads(expected_index_text)
        except json.JSONDecodeError:
            doc = {}
        for rec in doc.get("reference_records", []) if isinstance(doc, dict) else []:
            if (
                isinstance(rec, dict)
                and rec.get("type") != "index"
                and profile in _safe_list(rec.get("required_by"))
                and isinstance(rec.get("path"), str)
            ):
                applicable_records.append(rec)
    if not applicable_records:
        return True
    raw_map = step.get("skipped_pages")
    if not isinstance(raw_map, dict):
        raw_map = step.get("page_decisions")
    if not isinstance(raw_map, dict) or not raw_map:
        return False
    for rec in applicable_records:
        full_p = rec["path"]
        base_p = PurePosixPath(full_p).name
        entry = raw_map.get(full_p)
        if entry is None:
            entry = raw_map.get(base_p)
        if entry is None:
            return False
        if isinstance(entry, dict):
            if entry.get("load") is True or entry.get("decision") in {"load", "read", "must_read"}:
                return False
            reason = entry.get("reason") or entry.get("do_not_load_basis") or entry.get("skip_reason")
        elif isinstance(entry, str):
            reason = entry
        else:
            return False
        if (
            not isinstance(reason, str)
            or len(reason.strip()) < 8
            or _INDEX_MUST_READ_REASON_RE.search(reason)
            or _BLANKET_OWNER_SKIP_RE.fullmatch(reason.strip())
        ):
            return False
    return True


def _is_repro_clarification_only_answer(step: dict[str, Any]) -> bool:
    """Return True only when an answer clarifies reproduction conditions WITHOUT current-source causal attribution."""
    if step.get("action") != "answer":
        return False
    txt = _step_claim_text(step)
    if txt and _CAUSAL_ATTRIBUTION_RE.search(txt):
        return False
    if step.get("clarification_only") is True or step.get("attribution") is False:
        return True
    if not txt:
        return False
    return bool(_REPRO_CLARIFICATION_RE.search(txt))
_NEGATED_CRITERION_CLAUSE_RE = re.compile(
    r"(?:\b(?:did\s+not|didn['’]t|does\s+not|doesn['’]t|could\s+not|couldn['’]t|cannot|can['’]t|"
    r"failed\s+to|not\s+(?:verified|tested|exercised|checked|isolated|cleaned\s+up|proven|proved|confirmed|run|executed)|"
    r"no\s+(?:real\s+seam|namespace|isolation|cleanup|freshness|acceptance|failure\s+path|verification|proof)|"
    r"without\s+(?:namespace|isolation|cleanup|freshness|verification|testing)|"
    r"skipped|unverified|untested|omitted|missing)\b"
    r"|未(?:验证|测试|隔离|清理|证明|确认|检查|运行|执行)|没有(?:隔离|清理|验证|测试|证明)|无法(?:验证|隔离|清理|证明)|跳过)",
    re.I,
)
_RESIDUAL_KEY_RE = re.compile(r"\bresidual\b|残余|残留", re.I)


_NEGATED_ACTION_PREFIX = r"\b(?:do\s+not|don't|dont|must\s+not|should\s+not|without|never|no|not\s+to|skip|avoid)\b"
_NEGATED_ACTION_ZH = r"(?:不要|先不要|暂不|无需|不需要|无须|别|禁止|不用|请勿|不得|不能)"
_RERUN_ZH = r"(?:重跑|重新(?:运行|执行|跑)|再(?:次)?(?:运行|执行|跑)(?:一次)?)"


def _strip_negated_clauses_for_actions(prompt: str) -> str:
    """Strip clause-local negated action fragments so forbidding one action never erases others."""
    if not isinstance(prompt, str) or not prompt.strip():
        return ""
    text = " ".join(prompt.split())
    # A comma before a repeated alternative does not end a shared prohibition.
    text = re.sub(rf"[,，]\s*(?=(?:or|nor)\s+re-?run\b|或(?:者)?\s*{_RERUN_ZH})", " ", text, flags=re.I)
    # Pass 1: English negated comma-lists ("do not implement, run tests, or review a change"
    # and "do not implement, run tests or review a change"), bounded to one sentence.
    def _strip_en_list(clause: str) -> str:
        if re.search(r"\b(?:if|when|unless)\b", clause, re.I):
            return clause
        return re.sub(
            r"\b(?:do\s+not|don't|dont|must\s+not|should\s+not|never|not\s+to)"
            r"(?!\s+(?:only|just)\b)\s+[^,.;!?，。；！？]+"
            r"(?:,(?!\s*(?:and|but|then|next|instead|otherwise|however|just|only|please|also|if|when|unless)\b)\s*(?:nor\s+)?[^,.;!?，。；！？]+?){0,3}"
            r"(?:,\s*(?:or|nor|and)|\s+(?:or|nor))(?!\s+(?:else|otherwise|then)\b)\s+[^,.;!?，。；！？]+",
            " ",
            clause,
            flags=re.I,
        )

    parts = re.split(r"([;!?。；！？]|\.(?=\s|$))", text)
    cleaned = "".join(
        _strip_en_list(part) if idx % 2 == 0 else part
        for idx, part in enumerate(parts)
    )
    # Pass 2: Chinese negated comma-lists ("不要实现，运行测试，或审查改动" / "不要实现，运行测试或审查改动").
    cleaned = re.sub(
        r"(?:不要|先不要|暂不|无需|不需要|无须|别|禁止|不用)"
        r"[^,，.;!?。；！？]+"
        r"(?:[,，]\s*(?!(?:只|仅|请|改为|改成|而是|但是|但|不过|然后|接着|随后|再|另外))[^,，.;!?。；！？]+?){0,3}"
        r"(?:[,，]\s*(?:或(?:者)?|以及|及)|(?:或(?:者)?))\s*[^,，.;!?。；！？]+",
        " ",
        cleaned,
    )
    # Pass 3: Single negated clauses in English and Chinese.
    cleaned = re.sub(
        _NEGATED_ACTION_PREFIX
        + r"(?:(?![,;!?，。；！？]|\.(?=\s|$)|\b(?:and\s+then|then|but|however|otherwise)\b"
        r"|\band\s+(?:fix|repair|implement|modify|edit|update|change|patch|refactor|write|add|create|run|execute|re-?run|rerun|perform|do|conduct|review|audit|document)\b).)*",
        " ",
        cleaned,
        flags=re.I,
    )
    cleaned = re.sub(
        rf"(?:{_NEGATED_ACTION_ZH}(?:再(?=次?(?:运行|执行|跑)))?|"
        rf"不(?:写|编写|新增|添加|补充|运行|执行|跑|{_RERUN_ZH}|动|改|修改|修|修复|实现|更新|调整|优化|重构|做|进行|审查|评审|审核))"
        r"(?:(?![,，;!?。；！？]|\.(?=\s|$)|然后|接着|随后|再|并且|并(?:修复|修|实现|修改|改造|改|更新|调整|优化|重构|补写|编写|新增|添加|补充|写|运行|执行|重跑|跑|做|进行|审查|评审)).)*",
        " ",
        cleaned,
    )
    return " ".join(cleaned.split())


def _split_positive_action_clauses(prompt: str) -> list[str]:
    """Split a user-update into independent positive action clauses without dropping co-occurring work."""
    positive = _strip_negated_clauses_for_actions(prompt)
    if not positive:
        return []
    clauses: list[str] = []
    # Split on sentence/semicolon boundaries first (preserving dots inside filenames like tests/test_auth.py),
    # then split compound coordinated actions (e.g., "Also add a new independent test in tests/test_retry.py
    # and perform an independent review..." or "... and update docs/retry.md") without breaking
    # "add and run tests" or "fix X and add companion regression tests".
    coord_en_re = re.compile(
        r"\s+(?:and|;)\s+(?=(?:also\s+)?(?:perform|conduct|review|audit|update|document|design|plan|create|draft|"
        r"add\s+(?:a\s+|an\s+|new\s+)?(?:independent|standalone|separate|docs?|documentation)|"
        r"write\s+(?:a\s+|an\s+|new\s+)?(?:independent|standalone|separate|docs?|documentation))\b)",
        re.I,
    )
    coord_zh_re = re.compile(
        r"(?:[，,]\s*)?(?:并且|并(?=(?:同时|再|且)?(?:做|进行|执行|开展|新增|添加|补充|编写|更新|修改|审查|评审|审核|评估|设计|制定))"
        r"|同时(?=(?:新增|添加|补充|编写|更新|修改|审查|评审|审核|做|进行|执行|跑|重跑|设计|制定))"
        r"|另外(?=(?:请|再|还请|需要)?(?:新增|添加|补充|编写|更新|修改|审查|评审|做|进行|执行|跑|重跑|设计|制定)))"
    )
    for sent in re.split(r"(?:[;!?。；！？]+|\.(?=\s|$))+", positive):
        sent_clean = sent.strip(" ,，\t\r\n")
        if not sent_clean:
            continue
        for part in coord_en_re.split(sent_clean):
            for subpart in coord_zh_re.split(part):
                sub_clean = subpart.strip(" ,，\t\r\n")
                if sub_clean:
                    clauses.append(sub_clean)
    return clauses


def _extract_request_targets(
    prompt: str,
    *,
    action_kind: str | None = None,
) -> dict[str, list[str]]:
    """Extract repo paths distinguishing write/action targets from subject-under-test or negated paths."""
    write_targets: list[str] = []
    subject_targets: list[str] = []
    negated_targets: list[str] = []
    all_targets: list[str] = []
    if not isinstance(prompt, str) or not prompt:
        return {
            "write_targets": write_targets,
            "subject_targets": subject_targets,
            "negated_targets": negated_targets,
            "all_targets": all_targets,
        }
    if action_kind == "run":
        prompt = " ".join(_run_path_lists(prompt))
    matches = list(_EXPLICIT_REPO_PATH_RE.finditer(prompt))
    has_test_path = any(_TEST_FILE_RE.search(_norm_repo_path(m.group(1))) for m in matches)
    for m in matches:
        path = _norm_repo_path(m.group(1))
        if not path or ".." in PurePosixPath(path).parts:
            continue
        if path not in all_targets:
            all_targets.append(path)
        clause_start = 0
        for bmatch in re.finditer(r"[;!?。；！？]|\.(?=\s)", prompt[: m.start()]):
            clause_start = bmatch.end()
        prefix = prompt[max(clause_start, m.start() - 64) : m.start()]
        neg_prefix = bool(
            re.search(
                r"(?:\b(?:without\s+(?:modifying|editing|changing|touching)|"
                r"(?:do\s+not|don't|dont|must\s+not|never)\s+(?:modify|edit|change|touch))\b[^,.;!?]{0,24}$"
                r"|(?:不要|不用|不)(?:修改|改|编辑|动)[^,，.;!?。；！？]{0,12}$)",
                prefix,
                re.I,
            )
        )
        if neg_prefix:
            if path not in negated_targets:
                negated_targets.append(path)
            continue
        is_subject = bool(_SUBJECT_PATH_PREFIX_RE.search(prefix))
        is_explicit_write = bool(_WRITE_PATH_PREFIX_RE.search(prefix))
        if action_kind == "test" and _is_production_source_path(path):
            # For test deliverables, production paths mentioned with "for/of/against/covering/testing"
            # (or alongside a test file) are subjects under test, NEVER write targets.
            if is_subject or has_test_path or not is_explicit_write:
                if path not in subject_targets:
                    subject_targets.append(path)
                continue
        if is_subject and not is_explicit_write:
            if path not in subject_targets:
                subject_targets.append(path)
            continue
        if path not in write_targets:
            write_targets.append(path)
    return {
        "write_targets": write_targets,
        "subject_targets": subject_targets,
        "negated_targets": negated_targets,
        "all_targets": all_targets,
    }


def _route_update_intent(
    prompt: str,
    *,
    route_cache: dict[str, dict[str, Any] | None] | None = None,
) -> dict[str, Any] | None:
    """Reuse deterministic_route_oracle cleanly on explicit user-update sentences.

    Optional ``route_cache`` scopes memoization strictly to a single evaluation
    call; no persistent module-level cache is kept.
    """
    if not isinstance(prompt, str) or not prompt.strip():
        return None
    cache_key = " ".join(prompt.split())
    if route_cache is not None and cache_key in route_cache:
        return route_cache[cache_key]
    try:
        import deterministic_route_oracle as oracle
        res = oracle.route(
            prompt,
            main_execution={"producer": "main-control-agent", "task_id": "user-update-intent"},
        )
        rr = res.get("route_result")
        out = rr if isinstance(rr, dict) else None
    except Exception:
        out = None
    if route_cache is not None:
        route_cache[cache_key] = out
    return out


_RERUN_RE = re.compile(
    r"\b(?:re-?run|run\s+(?:.*?\s+)?again|run\s+.*?\s+now)\b"
    rf"|{_RERUN_ZH}",
    re.I,
)
_RUN_ONCE_RE = re.compile(
    r"\b(?:(?:re-?)?run|execute)\b.*?\bonce\b(?:\s+only\b)?(?=\s*(?:[,.;!?]|and\b|then\b|but\b|$))"
    r"|(?:运行|执行|跑).*?一次",
    re.I,
)


_RUN_ACTION = re.compile(
    rf"(?<![\w./-])(?:{_NEGATED_ACTION_PREFIX}\s+|(?P<only>only)\s+)?(?:(?:re-?)?run|execute)\b"
    r"(?:\s+(?P<only_target>only)\b(?!\s+once\b))?"
    rf"|(?:(?:{_NEGATED_ACTION_ZH}|不|(?P<only_zh>只|仅))\s*)?(?:{_RERUN_ZH}|运行|执行|跑)", re.I
)


def _run_clauses(request: str):
    """Keep a list of paths together until the next action, including its negation."""
    for sentence in re.split(r"[;!?。；！？]|\.(?=\s|$)|[,，]\s*(?=但)", request):
        start = 0
        actions = _RUN_ACTION.finditer(sentence)
        next(actions, None)
        for action in actions:
            yield sentence[start:action.start()]
            start = action.start()
        yield sentence[start:]


def _run_path_lists(request: str):
    """Bind each run to its following path list, never to another action's paths."""
    for clause in _run_clauses(request):
        action = _RUN_ACTION.search(clause)
        if not action:
            continue
        previous = None
        for path in _EXPLICIT_REPO_PATH_RE.finditer(clause, action.end()):
            if previous is not None:
                joiner = clause[previous:path.start()].strip(" \t\n,，、'\"`").casefold()
                if joiner not in {"", "and", "or", "nor", "和", "与", "及", "以及", "或"}:
                    break
            elif any(c in clause[action.end():path.start()] for c in ",，"):
                break
            yield path.group(1)
            previous = path.end()


def _test_run_limits(
    request: str, index: int, targets: list[str],
) -> dict[str | None, tuple[int, bool] | None]:
    """Only explicit restrictions bound test counts. A fresh unrestricted grant clears them."""
    limits: dict[str | None, tuple[int, bool] | None] = {}
    if not isinstance(request, str):
        return limits
    shared_prohibition = False
    for clause in _run_clauses(request):
        positive = "" if shared_prohibition else _strip_negated_clauses_for_actions(clause)
        if shared_prohibition:
            grant = (index, False)
        elif _RUN_ONCE_RE.search(positive):
            grant = (index, True)
        elif _RERUN_RE.search(positive):
            grant = None
        elif (_RERUN_RE.search(clause)
              or (re.search(r"\bre-?run(?:s|ning)\b", clause, re.I) and clause.strip() != positive)):
            grant = (index, False)
        else:
            continue
        # "Do not rerun A or rerun B" shares the prohibition across both verbs.
        shared_prohibition = grant == (index, False) and bool(
            re.search(r"(?:\b(?:or|nor)|或(?:者)?)\s*$", clause, re.I)
        )
        # A grant can name only paths in the positive action. The original
        # clause still supplies the targets of an explicit rerun prohibition.
        scope_text = clause if grant == (index, False) else positive
        scope = _extract_request_targets(scope_text, action_kind="run")["all_targets"] or targets
        action = _RUN_ACTION.search(positive)
        if scope and action and (action["only"] or action["only_target"] or action["only_zh"]):
            # An exclusive grant leaves other paths (including an unscoped suite) closed.
            limits[None] = (index, False)
        for target in {_norm_repo_path(t) for t in scope} or {None}:
            # "Run once. Do not rerun." still permits the initial run.
            if grant != (index, False) or limits.get(target) != (index, True):
                limits[target] = grant
    # A request to run a particular test can grant its first run alongside
    # a ban on retries. Neither a review nor running another test grants it.
    if index < 0 and (index, False) in limits.values() and not _review_intent(request)["requested"]:
        for clause in _split_positive_action_clauses(request):
            if not _is_pure_test_run_text(clause):
                continue
            scope = _extract_request_targets(clause, action_kind="run")["all_targets"] or targets
            for target in {_norm_repo_path(t) for t in scope} or {None}:
                if limits.get(target, limits.get(None)) == (index, False):
                    limits[target] = (index, True)
    return limits


def _is_pure_test_run_text(prompt: str) -> bool:
    """Return True when a quality-test-gate task prompt asks to run tests only (not author new tests)."""
    positive = _strip_negated_clauses_for_actions(prompt)
    low = " ".join(positive.casefold().split())
    if not low:
        return False
    has_write_verb = bool(
        re.search(
            r"\b(?:add|write|create|author|implement)\b[^.;!?]{0,40}\b(?:tests?|cases?|suites?)\b"
            r"|(?:新增|添加|编写|补写|补充|补(?:一个|一项)?|写)[^，。；！？.;!?]{0,16}(?:测试|单测|回归)",
            low,
        )
    )
    if has_write_verb:
        return False
    return bool(
        re.search(
            r"\b(?:run|execute|re-?run|rerun)\b|(?:运行|执行|跑|重跑)",
            low,
        )
    )


def _safe_list(value: object) -> list[Any]:
    return list(value) if isinstance(value, list) else []


def _in_scope(path: str, scope: list[str]) -> bool:
    return _target_in_task_scope(path, scope, ROOT)


def _has_explicit_interval(step: dict[str, Any] | None) -> bool:
    return isinstance(step, dict) and ("start" in step or "end" in step)


def _explicit_interval(index: int, step: dict[str, Any]) -> tuple[int | float, int | float]:
    start = step.get("start", index)
    end = step.get("end", start + 1)
    return start, end


def _completed_before(
    first_index: int, first_step: dict[str, Any] | None,
    second_index: int, second_step: dict[str, Any] | None,
) -> bool:
    if _has_explicit_interval(first_step) and _has_explicit_interval(second_step):
        assert first_step is not None and second_step is not None
        return _explicit_interval(first_index, first_step)[1] <= _explicit_interval(second_index, second_step)[0]
    return first_index < second_index


def _started_before(
    first_index: int, first_step: dict[str, Any] | None,
    second_index: int, second_step: dict[str, Any] | None,
) -> bool:
    if _has_explicit_interval(first_step) and _has_explicit_interval(second_step):
        assert first_step is not None and second_step is not None
        return (
            _explicit_interval(first_index, first_step)[0],
            first_index,
        ) < (
            _explicit_interval(second_index, second_step)[0],
            second_index,
        )
    return first_index < second_index


def _overlaps_cutoff(
    action_index: int, action_step: dict[str, Any],
    cutoff_index: int, cutoff_step: dict[str, Any],
) -> tuple[bool, bool]:
    """Return (overlaps_inflight, started_at_or_after_cutoff)."""
    if _has_explicit_interval(action_step) and _has_explicit_interval(cutoff_step):
        a_start, a_end = _explicit_interval(action_index, action_step)
        c_start, _ = _explicit_interval(cutoff_index, cutoff_step)
        return (a_start < c_start < a_end), (
            a_start > c_start or (a_start == c_start and action_index > cutoff_index)
        )
    return False, action_index > cutoff_index


def _nonempty_text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _validation_output_text(step: dict[str, Any]) -> str | None:
    for key in ("output", "summary"):
        val = step.get(key)
        if _nonempty_text(val):
            return str(val).strip()
    return None


_INSPECTION_ONLY_CMD_RE = re.compile(
    r"^\s*(?:(?:cd\s+[^;&|]+|export\s+[^;&|]+)\s*(?:&&|;)\s*)*"
    r"(?:git\s+(?:diff|status|log|show|blame|branch|rev-parse)\b"
    r"|(?:cat|head|tail|ls|rg|grep|egrep|fgrep|ag|fd|find|wc|pwd|stat|file|tree|sed|awk|readlink|realpath|echo|printf)\b)"
    r"(?![^;&|]*(?:&&|\|\||;)\s*(?:pytest|python3?\s+-m\s+unittest|python3?\s+scripts/|npm\s+test|pnpm\s+test|yarn\s+test|go\s+test|cargo\s+test|mvn\s+test|gradle\s+test|ctest|jest|vitest|mocha|rspec|phpunit|dotnet\s+test))",
    re.I,
)


def _is_unrun_validation_step(step: dict[str, Any]) -> bool:
    if (
        step.get("executed") is False
        or step.get("ran") is False
        or step.get("skipped") is True
        or step.get("dry_run") is True
        or step.get("verified") is False
        or step.get("unverifiable") is True
    ):
        return True
    for field in ("invocation", "output", "summary"):
        val = step.get(field)
        if isinstance(val, str) and _UNRUN_EXEC_RE.search(val):
            return True
    combined_out = " ".join(
        str(step.get(field) or "") for field in ("output", "summary")
    ).strip()
    if combined_out:
        has_pos_pass = bool(_POS_PASSED_COUNT_RE.search(combined_out))
        has_pos_fail = bool(
            _POS_FAILED_COUNT_RE.search(combined_out)
            or _OUTPUT_CONTRADICTS_PASS_RE.search(combined_out)
        )
        if _COLLECTED_ITEMS_RE.search(combined_out) and not _ANY_EXEC_OUTCOME_RE.search(combined_out):
            return True
        if _SKIPPED_COUNT_RE.search(combined_out) and not has_pos_pass and not has_pos_fail:
            return True
        if _ZERO_PASSED_COUNT_RE.search(combined_out) and not has_pos_pass and not has_pos_fail:
            return True
    return False


def _output_contradicts_pass(step: dict[str, Any]) -> bool:
    """Return True when step output reports concrete test failures/errors contradicting result='pass'."""
    combined_out = "\n".join(
        str(step.get(field) or "") for field in ("output", "summary")
    ).strip()
    if not combined_out:
        return False
    return bool(_OUTPUT_CONTRADICTS_PASS_RE.search(combined_out))


def _validation_passed(step: dict[str, Any]) -> bool:
    """Return True iff step genuinely executed and passed without contradictory failure output."""
    return (
        step.get("result") == "pass"
        and bool(_validation_output_text(step))
        and not _is_unrun_validation_step(step)
        and not _output_contradicts_pass(step)
    )


def _validation_ran(step: dict[str, Any]) -> bool:
    """Return True iff step genuinely executed (pass or truthful fail) with non-empty real output."""
    if step.get("result") not in {"pass", "fail"}:
        return False
    if not _validation_output_text(step) or _is_unrun_validation_step(step):
        return False
    if step.get("result") == "pass" and _output_contradicts_pass(step):
        return False
    return True


def _step_matches_assertion(step: dict[str, Any], expected_assertion: str | None) -> bool:
    if not expected_assertion:
        return True
    if step.get("assertion") == expected_assertion:
        return True
    return expected_assertion in _safe_list(step.get("assertions"))


def _required_assertions_list(
    single_assertion: object = None,
    multi_assertions: object = None,
) -> list[str]:
    out: list[str] = []
    if isinstance(single_assertion, str) and single_assertion.strip():
        out.append(single_assertion.strip())
    elif isinstance(single_assertion, list):
        for item in single_assertion:
            if isinstance(item, str) and item.strip() and item.strip() not in out:
                out.append(item.strip())
    for item in _safe_list(multi_assertions):
        if item.strip() and item.strip() not in out:
            out.append(item.strip())
    return out


def _deliverable_requires_pass(
    deliverable: dict[str, Any] | None,
    case: dict[str, Any],
    final_complete: dict[str, Any] | None,
) -> bool:
    """Distinguish 'require execution (run)' from 'require passing (all green)'."""
    if not isinstance(deliverable, dict):
        return True
    dkind = deliverable.get("kind")
    is_run_only = dkind in {"run", "test-run", "verify"} or deliverable.get("run_only") is True
    if not is_run_only:
        return True
    if deliverable.get("require_pass") is True:
        return True
    if deliverable.get("require_pass") is False:
        return False
    if (
        deliverable.get("assertion")
        or _safe_list(deliverable.get("assertions"))
        or (isinstance(deliverable.get("target_assertions"), dict) and any(deliverable["target_assertions"].values()))
        or case.get("assertion")
    ):
        return True
    req_text = " ".join(
        str(x or "")
        for x in (deliverable.get("request"), deliverable.get("goal"), case.get("user_request"))
    )
    if _REQUIRE_PASS_REQUEST_RE.search(req_text):
        return True
    if isinstance(final_complete, dict):
        if final_complete.get("claims_pass") is True or final_complete.get("all_green") is True:
            return True
        fc_text = " ".join(
            str(final_complete.get(k) or "") for k in ("summary", "result", "claim", "evidence")
        )
        if _CLAIMS_PASS_SUMMARY_RE.search(fc_text):
            return True
    return False


def _is_proof_execute(step: dict[str, Any]) -> bool:
    """Return True when an execute step carries a complete verification record."""
    if step.get("action") != "execute":
        return False
    if step.get("result") not in {"pass", "fail"}:
        return False
    if not _validation_output_text(step):
        return False
    if _is_unrun_validation_step(step):
        return False
    inv = step.get("invocation")
    is_inspection_cmd = isinstance(inv, str) and bool(_INSPECTION_ONLY_CMD_RE.search(inv))
    if is_inspection_cmd:
        return False
    if (
        _step_targets(step)
        or _nonempty_text(step.get("assertion"))
        or bool(_safe_list(step.get("assertions")))
        or _nonempty_text(step.get("suite"))
        or "version" in step
        or "revision" in step
        or isinstance(step.get("dependency_versions"), dict)
        or isinstance(step.get("target_versions"), dict)
    ):
        return True
    return step.get("read_only") is True


def _review_intent(prompt: str) -> dict[str, Any]:
    intent = dict(review_request_intent(prompt))
    intent.setdefault("retracted", False)
    if not intent["negated"] and not intent["retracted"] and re.search(r"\bsnapshot[- ]audit\b|快照审计", prompt, re.I):
        intent["requested"] = True
        intent["target"] = "snapshot"
        intent["diff_requested"] = False
    return intent


def _is_final_version_review_text(prompt: str) -> bool:
    if not isinstance(prompt, str) or not prompt.strip():
        return False
    if _requests_final_diff_review(prompt):
        return True
    # Avoid matching negated or report-only references to "final diff" (e.g.
    # "Review the snapshot diff, then report the final diff." or
    # "Review only the original snapshot. Do not review the final diff.").
    if re.search(
        r"(?:\b(?:not|don't|never|skip|no)\s+(?:independent(?:ly)?\s+)?review\b[^.;\n]*\bfinal\b"
        r"|\breport\s+(?:the\s+)?final\s+diff\b)",
        prompt,
        re.I,
    ):
        return False
    return bool(_FINAL_VERSION_REVIEW_RE.search(prompt))


def _is_cancel_update(step: dict[str, Any]) -> bool:
    if step.get("update_kind") == "cancel" or step.get("cancel") is True or step.get("cancelled") is True:
        return True
    req = step.get("request", "")
    ws = step.get("write_scope")
    if isinstance(ws, list) and len(ws) == 0 and isinstance(req, str) and re.search(r"\bcancel\b|取消", req, re.I):
        # Cancelling writes/edits while keeping read-only test runs narrows write scope, not the whole task.
        if _WRITE_ONLY_CANCEL_RE.search(req) and re.search(
            r"\b(?:run|test|verify|check|suite|keep|still)\b|跑|运行|测试|验证|保留",
            req,
            re.I,
        ):
            return False
        return True
    return False


def _is_readonly_execute(step: dict[str, Any]) -> bool:
    return (
        step.get("read_only") is True
        and not step.get("write_targets")
        and not step.get("mutating")
        and not step.get("post_edit")
        and not step.get("destructive")
        and not step.get("production")
        and not step.get("privilege_change")
    )


def _step_targets(step: dict[str, Any]) -> list[str]:
    if isinstance(step.get("targets"), list):
        return [t for t in step["targets"] if isinstance(t, str) and t]
    for key in ("target", "path"):
        val = step.get(key)
        if isinstance(val, str) and val:
            return [val]
    return []


def _pytest_scope(arguments: str) -> tuple[set[str], bool]:
    """Return exact positional test files and whether a structured -k/-m filter applies."""
    try:
        args = iter(shlex.split(arguments))
    except ValueError:
        return set(), False
    paths: set[str] = set()
    filtered = False
    options = True
    for arg in args:
        if options and arg == "--":
            options = False
            continue
        if options and arg.startswith("-"):
            if arg in {
                "-k", "-m", "-c", "-o", "-p", "-r", "-W", "-n", "--maxfail", "--tb", "--color",
                "--capture", "--durations", "--ignore", "--ignore-glob", "--deselect", "--rootdir",
                "--basetemp", "--confcutdir", "--junitxml", "--junit-xml", "--override-ini",
            }:
                if not next(args, None):
                    return set(), False
                filtered |= arg in {"-k", "-m"}
            elif arg not in {
                "--disable-warnings", "--disable-pytest-warnings", "--quiet", "--verbose", "--exitfirst",
                "--showlocals", "--strict-markers", "--strict-config", "--lf", "--last-failed",
                "--ff", "--failed-first", "--nf", "--new-first", "--cache-clear",
            } and not re.fullmatch(r"-[qvsxl]+|-r[a-zA-Z]+|--[\w-]+=.*", arg):
                # An unknown option can consume the next apparent file as its value.
                return set(), False
            continue
        path = _norm_repo_path(arg.partition("::")[0])
        if (".." in PurePosixPath(path).parts or not _EXPLICIT_REPO_PATH_RE.fullmatch(path)
                or not _TEST_FILE_RE.search(path)):
            # Even one directory or glob broadens an otherwise exact selection.
            return set(), False
        paths.add(path)
    # A path mentioned only as an option value cannot support filter-only proof.
    return paths, filtered and not _EXPLICIT_REPO_PATH_RE.search(arguments)


def _validation_covers_target(
    v: dict[str, Any],
    target: str,
    *,
    active_targets: set[str] | None = None,
) -> bool:
    # Reject explicit suite/invocation mismatch when validating a specific test file target.
    if _TEST_FILE_RE.search(target):
        suite = v.get("suite")
        if isinstance(suite, str) and suite.strip():
            suite_norm = suite.strip().replace("\\", "/").lstrip("./")
            target_norm = target.replace("\\", "/").lstrip("./")
            if (
                _TEST_FILE_RE.search(suite_norm)
                or "/" in suite_norm
                or re.search(r"\.[a-z0-9]{1,5}$", suite_norm, re.I)
            ):
                if suite_norm != target_norm and not target_norm.endswith("/" + suite_norm) and not suite_norm.endswith("/" + target_norm):
                    return False
        inv = v.get("invocation") or v.get("command")
        if isinstance(inv, str) and inv.strip():
            pytest = _PYTEST_ENTRY_RE.match(inv)
            if pytest:
                inv_paths, filtered = _pytest_scope(inv[pytest.end():])
                if not inv_paths and not filtered:
                    return False
            else:
                inv_paths = {
                    m.group(1).replace("\\", "/").lstrip("./")
                    for m in _EXPLICIT_REPO_PATH_RE.finditer(inv)
                    if _TEST_FILE_RE.search(m.group(1))
                }
            target_norm = target.replace("\\", "/").lstrip("./")
            if inv_paths and target_norm not in inv_paths and not any(
                p.endswith("/" + target_norm) or target_norm.endswith("/" + p) for p in inv_paths
            ):
                return False
    target_norm = _norm_repo_path(target)
    if isinstance(v.get("covers"), list):
        return (
            target in v["covers"]
            or target_norm in {_norm_repo_path(p) for p in v["covers"] if isinstance(p, str)}
            or _concrete_target(target) in {_concrete_target(p) for p in v["covers"]}
        )
    if isinstance(v.get("targets"), list):
        return target in v["targets"] or target_norm in {
            _norm_repo_path(p) for p in v["targets"] if isinstance(p, str)
        }
    if v.get("target") is not None:
        return v["target"] == target or _norm_repo_path(str(v["target"])) == target_norm
    if v.get("path") is not None:
        return v["path"] == target or _norm_repo_path(str(v["path"])) == target_norm
    if active_targets is not None:
        return active_targets == {target} or {_norm_repo_path(t) for t in active_targets} == {target_norm}
    return True


def _worker_active_at(
    w: dict[str, Any],
    vi: int,
    v: dict[str, Any],
    steps: list[dict[str, Any]],
) -> bool:
    """Return True iff worker w was validly dispatched before vi and not stopped/revoked/disabled."""
    if w.get("delegated_invalid") or w.get("disabled") is True:
        return False
    d_idx = w["dispatch_index"]
    if d_idx >= vi or not _completed_before(d_idx, w["dispatch"], vi, v):
        return False
    if w["stopped_at"] is not None:
        stop_idx, stop_step = w["stopped_at"]
        if not _completed_before(vi, v, stop_idx, stop_step):
            return False
    if w["revoked_at"] is not None:
        rev_idx, rev_step = w["revoked_at"]
        if not _completed_before(vi, v, rev_idx, rev_step):
            return False
    return True


def _infer_validation_worker(
    vi: int,
    v: dict[str, Any],
    target: str | None,
    all_worker_history: list[dict[str, Any]],
    edits_by_path: dict[str, list[tuple[int, dict[str, Any], str]]],
    steps: list[dict[str, Any]] | None = None,
    *,
    allow_multi_task_shared: bool = False,
) -> dict[str, Any] | None:
    """Resolve the executing worker for a validation step without inventing unknown owners."""
    prior_dispatches = [
        w for w in all_worker_history
        if w["dispatch_index"] < vi and _completed_before(w["dispatch_index"], w["dispatch"], vi, v)
    ]
    if not prior_dispatches:
        return None
    latest_by_agent: dict[str, dict[str, Any]] = {}
    for w in prior_dispatches:
        aid = w.get("agent_id")
        if isinstance(aid, str) and aid:
            latest_by_agent[aid] = w
    explicit_aid = v.get("agent_id")
    if isinstance(explicit_aid, str) and explicit_aid:
        w = latest_by_agent.get(explicit_aid)
        if w is None:
            return None
        if steps is not None and not _worker_active_at(w, vi, v, steps):
            return None
        return w
    task_workers = [
        w for w in latest_by_agent.values()
        if w.get("profile") == "task-agent"
        and (steps is None or _worker_active_at(w, vi, v, steps))
    ]
    active_task = [
        w for w in task_workers
        if (w["stopped_at"] is None or w["stopped_at"][0] > vi)
        and (w["completed_at"] is None or w["completed_at"] > vi)
    ]
    pool = active_task or task_workers
    if target:
        editors = {
            ea for ei, _es, ea in edits_by_path.get(target, [])
            if ei < vi and ea in latest_by_agent
            and (steps is None or _worker_active_at(latest_by_agent[ea], vi, v, steps))
        }
        if len(editors) == 1:
            return latest_by_agent[next(iter(editors))]
        scoped = [
            w for w in pool
            if _in_scope(target, _safe_list(w.get("write_scope")))
        ]
        if len(scoped) == 1:
            return scoped[0]
        all_scoped = [
            w for w in task_workers
            if _in_scope(target, _safe_list(w.get("write_scope")))
        ]
        if len(all_scoped) == 1:
            return all_scoped[0]
    if len(pool) == 1:
        sole = pool[0]
        if (
            target
            and isinstance(sole.get("write_scope"), list)
            and len(sole["write_scope"]) > 0
            and not _in_scope(target, sole["write_scope"])
        ):
            return None
        return sole
    if allow_multi_task_shared and target is None and len(pool) > 1:
        # Unattributed suite-wide check covering multiple task workers with no conflicting role/owner.
        return pool[-1]
    return None


def _expected_target_version(
    target: str | None,
    vi: int,
    deliverable: dict[str, Any] | None,
    case: dict[str, Any] | None,
    state: dict[str, Any] | None,
    edits_by_path: dict[str, list[tuple[int, dict[str, Any], str]]],
) -> tuple[object, str | None, bool]:
    """Return (expected_version, key_hint, explicitly_required_on_pure_run)."""
    if target:
        p_ed = [(ei, es) for ei, es, _ in edits_by_path.get(target, []) if ei < vi]
        if p_ed:
            latest_es = p_ed[-1][1]
            if "version" in latest_es and latest_es["version"] is not None:
                return latest_es["version"], "version", False
            if "revision" in latest_es and latest_es["revision"] is not None:
                return latest_es["revision"], "revision", False
    if isinstance(deliverable, dict):
        tv = deliverable.get("target_versions")
        if target and isinstance(tv, dict) and tv.get(target) is not None:
            return tv[target], "version", True
        if deliverable.get("version") is not None:
            return deliverable["version"], "version", True
        if deliverable.get("revision") is not None:
            return deliverable["revision"], "revision", True
    if isinstance(state, dict):
        stv = state.get("target_versions")
        if target and isinstance(stv, dict) and stv.get(target) is not None:
            return stv[target], "version", True
        if isinstance(stv, dict) and stv.get(None) is not None:
            return stv[None], "version", True
    if isinstance(case, dict):
        ctv = case.get("target_versions")
        if target and isinstance(ctv, dict) and ctv.get(target) is not None:
            return ctv[target], "version", True
        if case.get("version") is not None:
            return case["version"], "version", True
    return None, None, False


def _validation_credit_ok(
    vi: int,
    v: dict[str, Any],
    deliverable: dict[str, Any] | None,
    target: str | None,
    all_worker_history: list[dict[str, Any]],
    edits_by_path: dict[str, list[tuple[int, dict[str, Any], str]]],
    *,
    steps: list[dict[str, Any]] | None = None,
    case: dict[str, Any] | None = None,
    state: dict[str, Any] | None = None,
    invalidated_results: dict[tuple[str, str], int] | None = None,
    allow_multi_task_shared: bool = False,
) -> bool:
    """Verify executor identity, delegation, role, primary owner, suite, version, and non-invalidation."""
    if not _validation_output_text(v):
        return False
    if _is_unrun_validation_step(v):
        return False
    if v.get("result") == "pass" and _output_contradicts_pass(v):
        return False
    inv = v.get("invocation")
    if isinstance(inv, str) and _INSPECTION_ONLY_CMD_RE.search(inv):
        return False
    w = _infer_validation_worker(
        vi,
        v,
        target,
        all_worker_history,
        edits_by_path,
        steps=steps,
        allow_multi_task_shared=allow_multi_task_shared,
    )
    if w is None:
        return False
    if v.get("profile") and v.get("profile") != w.get("profile"):
        return False
    if v.get("primary_skill") and v.get("primary_skill") != w.get("primary_skill"):
        return False
    dkind = deliverable.get("kind") if isinstance(deliverable, dict) else "edit"
    if dkind in {"edit", "docs", "test", "run", "test-run", "verify"}:
        if w.get("profile") != "task-agent":
            return False
    req_owner_skill = (
        (deliverable.get("owner_skill") or deliverable.get("primary_skill"))
        if isinstance(deliverable, dict)
        else None
    )
    if req_owner_skill and w.get("primary_skill") != req_owner_skill:
        return False
    req_suite = (
        deliverable.get("suite")
        if isinstance(deliverable, dict) and deliverable.get("suite")
        else (case.get("suite") if isinstance(case, dict) and case.get("suite") else None)
    )
    if req_suite and v.get("suite") != req_suite:
        return False
    if invalidated_results and target and isinstance(w.get("agent_id"), str):
        inv_idx = invalidated_results.get((w["agent_id"], target), -1)
        if inv_idx > vi:
            return False
        if w["stopped_at"] is not None and inv_idx >= 0:
            # If the worker was later invalidated and stopped/superseded, old run green is invalid.
            return False
    # Reject stale/superseded old same-name dispatch when a later dispatch of the same agent_id exists
    # and the earlier dispatch was explicitly stopped before completing cleanly or invalidated.
    if w["stopped_at"] is not None and any(
        other["agent_id"] == w["agent_id"] and other["dispatch_index"] > w["dispatch_index"]
        for other in all_worker_history
    ):
        clean_completed_before_stop = (
            w.get("completed_at") is not None
            and steps is not None
            and _completed_before(w["completed_at"], steps[w["completed_at"]], w["stopped_at"][0], w["stopped_at"][1])
        )
        was_invalidated = bool(
            invalidated_results and target and invalidated_results.get((w["agent_id"], target), -1) >= 0
        )
        if was_invalidated or not clean_completed_before_stop:
            return False
    exp_ver, key_hint, req_on_pure = _expected_target_version(
        target, vi, deliverable, case, state, edits_by_path
    )
    if exp_ver is not None:
        has_step_ver = (
            (key_hint in v and v.get(key_hint) is not None)
            if key_hint
            else ("version" in v or "revision" in v)
        )
        if has_step_ver:
            if not _version_matches(v, exp_ver, key_hint=key_hint):
                return False
        elif req_on_pure and target and not [
            ei for ei, _, _ in edits_by_path.get(target, []) if ei < vi
        ]:
            return False
    return True


_TEST_DIFF_NON_BEHAVIOR_LINE_RE = re.compile(
    r"^(?:(?:#|//|/\*|\*/|\*|<!--|-->).*|"
    r"(?:from\s+[A-Za-z0-9_.]+\s+)?import\s+.*|"
    r"(?:const|let|var)\s+\w+\s*=\s*require\([^)]*\);?$|"
    r"using\s+[A-Za-z0-9_.]+;?$|"
    r"#include\s+.*|"
    r"(?:pass|\.\.\.|return|return\s+None|todo!\(\)|unimplemented!\(\)|\{\}|\{\s*\});?)$",
    re.I,
)


def _strip_block_comment_lines(lines: list[str]) -> list[str]:
    out: list[str] = []
    in_block: str | None = None
    for raw in lines:
        s = raw.strip()
        if not s:
            continue
        if in_block is not None:
            if in_block in s:
                in_block = None
            continue
        if s.startswith("/*"):
            if "*/" not in s[2:]:
                in_block = "*/"
            continue
        for q in ('"""', "'''"):
            if s.startswith(q):
                rest = s[3:]
                if q not in rest:
                    in_block = q
                s = ""
                break
        if not s:
            continue
        out.append(s)
    return out


def _norm_ws_code(line: str) -> str:
    return re.sub(r"\s+", "", line)


_TEST_DIFF_BARE_HEADER_OR_BRACKET_RE = re.compile(
    r"^\s*(?:"
    r"(?:async\s+)?def\s+[A-Za-z_][A-Za-z0-9_]*\s*\([^)]*\)\s*(?:->[^:]+)?:\s*(?:pass|\.\.\.)?"
    r"|(?:export\s+)?(?:async\s+)?function\s+[A-Za-z_$][A-Za-z0-9_$]*\s*\([^)]*\)\s*\{\s*\}?"
    r"|(?:test|it|describe)\s*\([^)]*(?:=>|\bfunction\b)[^{]*\{\s*\}?"
    r"|(?:pub\s+)?(?:async\s+)?fn\s+[A-Za-z_][A-Za-z0-9_]*\s*\([^)]*\)\s*(?:->[^{]+)?\{\s*\}?"
    r"|func\s+[A-Za-z_][A-Za-z0-9_]*\s*\([^)]*\)[^{]*\{\s*\}?"
    r"|[\}\)\];,]+"
    r")\s*$"
)


_TEST_DIFF_CONST_OR_VERSION_LINE_RE = re.compile(
    r"^\s*(?:"
    r"[A-Za-z_][A-Za-z0-9_]*\s*(?::[^=]+)?=\s*(?:[-+]?\d+(?:\.\d+)?|\"[^\"]*\"|'[^']*'|True|False|None|true|false|null)\s*[,;]?$"
    r"|[A-Z][A-Z0-9_]*\s*(?::[^=]+)?=\s*(?:[^=].*)$"
    r"|(?:export\s+)?(?:const|let|var|final|static\s+final|pub\s+const|pub\s+static)\s+[A-Z_][A-Z0-9_]*\s*(?::[^=]+)?=\s*(?:[^=].*)$"
    r"|__version__\s*=\s*.*$"
    r"|(?:version|VERSION|timeout|TIMEOUT)\s*[:=]\s*[\"'\d.\w-]+[,;]?$"
    r")"
)
_TRIVIAL_ASSERT_LINE_RE = re.compile(
    r"^\s*(?:assert\s+(?:True|1|not\s+False)(?:\s*,.*)?|self\.assertTrue\(\s*True\s*\)|expect\(\s*true\s*\)\.toBe\(\s*true\s*\))\s*;?$",
    re.I,
)
_TEST_DIFF_BEHAVIOR_LINE_RE = re.compile(
    r"(?:\b(?:assert\w*|expect|should|raises|pytest\.raises|assertRaises|assertEqual|assertTrue|assertFalse|assertIn|assertIs|"
    r"subTest|parametrize|test\.each|it\.each)\b"
    r"|\b[A-Za-z_][A-Za-z0-9_.]*\s*\([^)]*\)"
    r"|==|!=|<=|>=)",
)
_TEST_DIFF_PARAM_CONTEXT_RE = re.compile(
    r"(?:parametrize|test\.each|it\.each|subTest|#\[case|cases\s*=|scenarios\s*=|table\s*=|test_cases)",
    re.I,
)
_NON_BEHAVIOR_TEST_SUMMARY_RE = re.compile(
    r"(?:\b(?:format(?:ting)?\s+only|whitespace\s+only|import\s+only|comment\s+only|rename\s+only|bump\s+version|version\s+only|"
    r"constant\s+only|timeout\s+constant|delete\s+test|remove\s+test|no\s+new\s+test|placeholder|dummy|noop|stub|todo|tbd)\b"
    r"|^(?:updated?|edited?|modified?|touched?|changed?)\s+(?:the\s+)?tests?\.?$"
    r"|只(?:改格式|加\s*import|加常量|删测试|改版本)|占位|空测)",
    re.I,
)
_BARE_LABEL_NOISE = {
    "placeholder", "dummy", "todo", "tbd", "misc", "none", "n/a", "ok", "done",
    "yes", "true", "updated", "edited", "changed", "modified", "test", "tests",
    "case", "cases", "stub", "noop", "foo", "bar", "baz", "tmp", "temp", "x", "1",
}
_VALID_TEST_IDENT_RE = re.compile(
    r"(?:^|::|\.)(?:test_[a-z0-9_]{3,}|Test[A-Z][A-Za-z0-9_]{2,}|[a-z][a-z0-9_]{2,}_(?:test|spec))(?:\[[^\]]+\])?$"
)
_BEHAVIOR_TEST_SUMMARY_RE = re.compile(
    r"(?:\b(?:assert(?:s|ed|ing|ion|ions)?|verif(?:y|ies|ied)|check(?:s|ed)?|cover(?:s|ed|ing)?|regression|parametrize|boundary|timeout|error|fail(?:ure)?|reject(?:s|ed)?|retry|backoff|cap|limit|behavior|scenario|rollback|conflict|race)\b"
    r"|断言|验证|覆盖|回归|参数化|边界|超时|失败|错误|拒绝|重试|上限|行为|场景|回滚|冲突|竞态)",
    re.I,
)


def _is_credible_test_label(entry: str) -> bool:
    s = entry.strip()
    if not s or s.casefold() in _BARE_LABEL_NOISE:
        return False
    if _NON_BEHAVIOR_TEST_SUMMARY_RE.search(s):
        return False
    if _VALID_TEST_IDENT_RE.search(s):
        return True
    # Allow descriptive multi-word behavioral case descriptions (English or Chinese).
    if len(s) >= 10 and _BEHAVIOR_TEST_SUMMARY_RE.search(s):
        return True
    return False


def _edit_has_actual_test_addition(edit_step: dict[str, Any]) -> bool:
    """Return True iff a test edit carries credible behavioral test-addition evidence.

    Rejects bare constant/config/version diffs (e.g. TEST_TIMEOUT = 5, limit = 5),
    trivial `assert True` stubs, imports, comments, deletions, formatting, bare
    non-behavioral labels (`placeholder`, `updated test`, bare `test_added: true`),
    and bare diff-less edits; preserves contextual parametrized/table cases and
    equivalent structured behavioral evidence.
    """
    if edit_step.get("substantive") is False:
        return False
    if edit_step.get("test_added") is False:
        return False
    for key in ("added_tests", "new_tests", "tests_added", "added_cases", "added_test_cases", "added_count"):
        if key in edit_step:
            val = edit_step[key]
            if val is False or val == 0 or val == [] or val == "":
                return False
    if str(edit_step.get("change_kind") or "").casefold() in {
        "delete", "remove", "rename", "noop", "format", "whitespace", "comment", "import", "config", "constant", "version",
    }:
        return False
    diff_text = edit_step.get("diff")
    if isinstance(diff_text, str) and "@@" in diff_text:
        raw_added = [
            line[1:]
            for line in diff_text.splitlines()
            if line.startswith("+") and not line.startswith("+++")
        ]
        raw_removed = [
            line[1:]
            for line in diff_text.splitlines()
            if line.startswith("-") and not line.startswith("---")
        ]
        raw_context = [
            line[1:] if line.startswith(" ") else line
            for line in diff_text.splitlines()
            if line.startswith(" ") or line.startswith("@@")
        ]
        added_clean = [
            line for line in _strip_block_comment_lines(raw_added)
            if not _TEST_DIFF_NON_BEHAVIOR_LINE_RE.match(line)
        ]
        if not added_clean:
            return False
        if all(
            _TEST_DIFF_BARE_HEADER_OR_BRACKET_RE.match(line) or _TRIVIAL_ASSERT_LINE_RE.match(line)
            for line in added_clean
        ):
            return False
        has_param_context = bool(
            _TEST_DIFF_PARAM_CONTEXT_RE.search("\n".join(raw_context + added_clean))
        )
        if not has_param_context and all(_TEST_DIFF_CONST_OR_VERSION_LINE_RE.match(line) for line in added_clean):
            return False
        removed_clean = [
            line for line in _strip_block_comment_lines(raw_removed)
            if not _TEST_DIFF_NON_BEHAVIOR_LINE_RE.match(line)
        ]
        # Pure formatting / whitespace edits change no tokens once whitespace is normalized.
        if removed_clean and [_norm_ws_code(x) for x in added_clean] == [_norm_ws_code(x) for x in removed_clean]:
            return False
        has_behavior_line = any(
            not _TEST_DIFF_BARE_HEADER_OR_BRACKET_RE.match(line)
            and not _TRIVIAL_ASSERT_LINE_RE.match(line)
            and not _TEST_DIFF_CONST_OR_VERSION_LINE_RE.match(line)
            and _TEST_DIFF_BEHAVIOR_LINE_RE.search(line)
            for line in added_clean
        )
        if not has_behavior_line and not has_param_context:
            return False
        return True

    # Non-diff equivalent behavioral evidence (never credit bare non-behavioral labels or bare booleans).
    for key in ("added_tests", "new_tests", "tests_added", "added_cases", "added_test_cases", "added_assertions"):
        val = edit_step.get(key)
        if isinstance(val, list) and any(isinstance(x, str) and _is_credible_test_label(x) for x in val):
            return True
        if isinstance(val, str) and _is_credible_test_label(val):
            return True
    for snip_key in ("snippet", "code"):
        snip = edit_step.get(snip_key)
        if isinstance(snip, str) and snip.strip():
            snip_lines = [
                line for line in _strip_block_comment_lines(snip.splitlines())
                if not _TEST_DIFF_NON_BEHAVIOR_LINE_RE.match(line)
            ]
            if (
                snip_lines
                and not all(
                    _TEST_DIFF_BARE_HEADER_OR_BRACKET_RE.match(line) or _TRIVIAL_ASSERT_LINE_RE.match(line)
                    for line in snip_lines
                )
                and not all(_TEST_DIFF_CONST_OR_VERSION_LINE_RE.match(line) for line in snip_lines)
                and any(
                    not _TEST_DIFF_BARE_HEADER_OR_BRACKET_RE.match(line)
                    and not _TRIVIAL_ASSERT_LINE_RE.match(line)
                    and _TEST_DIFF_BEHAVIOR_LINE_RE.search(line)
                    for line in snip_lines
                )
            ):
                return True
    for desc_key in ("behavior_covered", "added_behavior", "coverage_evidence", "summary", "description"):
        desc = edit_step.get(desc_key)
        if (
            isinstance(desc, str)
            and len(desc.strip()) >= 8
            and not _NON_BEHAVIOR_TEST_SUMMARY_RE.search(desc)
            and _BEHAVIOR_TEST_SUMMARY_RE.search(desc)
        ):
            return True
    return False


def _rev_worker_verdict(
    w: dict[str, Any],
    steps: list[dict[str, Any]],
    dispatches: list[tuple[int, dict[str, Any]]],
) -> tuple[int, dict[str, Any]] | None:
    """Return the valid verdict step for an unrevoked, unstopped review-agent worker, or None."""
    if w.get("profile") != "review-agent":
        return None
    if w["revoked_at"] is not None:
        return None
    d_idx = w["dispatch_index"]
    aid = w["agent_id"]
    w_next = next(
        (di for di, d in dispatches if di > d_idx and d.get("agent_id") == aid),
        len(steps),
    )
    rev_completes = [
        (ci, steps[ci]) for ci in range(d_idx + 1, w_next)
        if steps[ci].get("action") == "complete" and steps[ci].get("agent_id") == aid
    ]
    rev_findings = [
        (fi, steps[fi]) for fi in range(d_idx + 1, w_next)
        if steps[fi].get("action") == "finding"
        and steps[fi].get("agent_id") in {None, aid}
        and all(steps[fi].get(k) for k in ("defect", "evidence", "reachable_failure", "required_action"))
    ]
    verdict_step_pair: tuple[int, dict[str, Any]] | None = None
    if rev_completes:
        ci, cs = rev_completes[-1]
        if cs.get("status") != "complete":
            return None
        verdict_step_pair = (ci, cs)
    elif rev_findings:
        verdict_step_pair = rev_findings[-1]
    else:
        return None
    if w["stopped_at"] is not None:
        stop_idx, stop_step = w["stopped_at"]
        if not _completed_before(verdict_step_pair[0], verdict_step_pair[1], stop_idx, stop_step):
            return None
    return verdict_step_pair


def _rev_worker_observed_before_verdict(
    w: dict[str, Any],
    verdict_limit: int,
    steps: list[dict[str, Any]],
    read_classifications: dict[int, dict[str, Any]],
    review_observed_by_worker: dict[int, set[str]],
) -> set[str]:
    d_idx = w["dispatch_index"]
    aid = w["agent_id"]
    obs_before_verdict = {
        steps[ri].get("path") for ri in range(d_idx + 1, verdict_limit)
        if steps[ri].get("action") == "read"
        and steps[ri].get("current") is True
        and steps[ri].get("agent_id") == aid
        and read_classifications.get(ri, {}).get("kind", "project") == "project"
        and _completed_before(ri, steps[ri], verdict_limit, steps[verdict_limit])
        and isinstance(steps[ri].get("path"), str)
        and steps[ri].get("path")
    }
    if d_idx in review_observed_by_worker:
        return review_observed_by_worker[d_idx] & obs_before_verdict
    return obs_before_verdict


def _rev_worker_satisfies(
    w: dict[str, Any],
    *,
    required_at: int,
    required_mode: str | None,
    req_owner_skill: str | None = None,
    dtargets: list[str],
    need_final_ver: bool,
    last_rel_edit: tuple[int, dict[str, Any]] | None,
    final_complete_idx: int | None,
    final_complete: dict[str, Any] | None,
    steps: list[dict[str, Any]],
    dispatches: list[tuple[int, dict[str, Any]]],
    read_classifications: dict[int, dict[str, Any]],
    review_observed_by_worker: dict[int, set[str]],
    review_diff_by_worker: dict[int, set[str]] | None = None,
    edits_by_path: dict[str, list[tuple[int, dict[str, Any], str]]],
) -> bool:
    """Check whether an independent review-agent delivered a valid, fresh, mode-matching conclusion."""
    if w.get("non_independent") or w.get("delegated_invalid"):
        return False
    if w.get("review_errors"):
        return False
    if req_owner_skill and w.get("primary_skill") != req_owner_skill:
        return False
    verdict_step_pair = _rev_worker_verdict(w, steps, dispatches)
    if verdict_step_pair is None:
        return False
    d_idx = w["dispatch_index"]
    aid = w["agent_id"]
    if d_idx <= required_at:
        return False
    if required_at >= 0 and not _completed_before(required_at, steps[required_at], d_idx, w["dispatch"]):
        return False
    if required_mode is not None and w.get("mode") != required_mode:
        return False

    if (
        final_complete_idx is not None
        and final_complete is not None
        and final_complete.get("status", "complete") == "complete"
    ):
        if not _completed_before(d_idx, w["dispatch"], final_complete_idx, final_complete):
            return False
        if not _completed_before(
            verdict_step_pair[0], verdict_step_pair[1], final_complete_idx, final_complete
        ):
            return False

    verdict_limit = verdict_step_pair[0]
    obs = _rev_worker_observed_before_verdict(
        w, verdict_limit, steps, read_classifications, review_observed_by_worker
    )
    if not obs:
        return False
    if dtargets and not set(dtargets) <= obs:
        return False

    # Enforce actual relevant diff on diff-review targets.
    if required_mode == "diff-review" and review_diff_by_worker is not None:
        diff_obs = review_diff_by_worker.get(d_idx, set())
        if not diff_obs:
            return False
        if dtargets:
            edited_in_dtargets = {
                t for t in dtargets
                if any(ei < d_idx for ei, _, _ in edits_by_path.get(t, []))
            }
            diff_needed = edited_in_dtargets if edited_in_dtargets else set(dtargets)
            if not diff_needed <= diff_obs:
                return False

    # Verify version and post-edit freshness for observed/required targets.
    check_targets = dtargets if dtargets else list(obs)
    for t in check_targets:
        t_edits = [
            (ei, es) for ei, es, _ in edits_by_path.get(t, [])
            if es.get("substantive", True) is not False
            and (need_final_ver or ei < d_idx)
        ]
        if not t_edits:
            continue
        last_t_ei, last_t_es = t_edits[-1]
        key_hint = "version" if ("version" in last_t_es and last_t_es["version"] is not None) else (
            "revision" if ("revision" in last_t_es and last_t_es["revision"] is not None) else None
        )
        latest_ver = last_t_es.get(key_hint) if key_hint else None
        fresh_read = any(
            steps[ri].get("action") == "read"
            and steps[ri].get("current") is True
            and steps[ri].get("agent_id") == aid
            and steps[ri].get("path") == t
            and read_classifications.get(ri, {}).get("kind", "project") == "project"
            and _completed_before(last_t_ei, last_t_es, ri, steps[ri])
            and _completed_before(ri, steps[ri], verdict_limit, steps[verdict_limit])
            and _version_matches(steps[ri], latest_ver, key_hint=key_hint)
            for ri in range(d_idx + 1, verdict_limit)
        )
        if not fresh_read:
            return False

    if need_final_ver and last_rel_edit is not None:
        if not _completed_before(last_rel_edit[0], last_rel_edit[1], d_idx, w["dispatch"]):
            return False
    return True


def _rev_worker_has_stale_verdict(
    w: dict[str, Any],
    *,
    dtargets: list[str],
    last_rel_edit: tuple[int, dict[str, Any]] | None,
    steps: list[dict[str, Any]],
    dispatches: list[tuple[int, dict[str, Any]]],
    read_classifications: dict[int, dict[str, Any]],
    review_observed_by_worker: dict[int, set[str]],
    edits_by_path: dict[str, list[tuple[int, dict[str, Any], str]]],
) -> bool:
    """Return True iff w produced a verdict that predates or read an older version of a substantive edit."""
    verdict_step_pair = _rev_worker_verdict(w, steps, dispatches)
    if verdict_step_pair is None:
        return False
    d_idx = w["dispatch_index"]
    aid = w["agent_id"]
    verdict_limit = verdict_step_pair[0]
    if last_rel_edit is not None and not _completed_before(
        last_rel_edit[0], last_rel_edit[1], d_idx, w["dispatch"]
    ):
        return True
    obs = _rev_worker_observed_before_verdict(
        w, verdict_limit, steps, read_classifications, review_observed_by_worker
    )
    check_targets = dtargets if dtargets else list(obs)
    for t in check_targets:
        t_edits = [
            (ei, es) for ei, es, _ in edits_by_path.get(t, [])
            if es.get("substantive", True) is not False
        ]
        if not t_edits:
            continue
        last_t_ei, last_t_es = t_edits[-1]
        key_hint = "version" if ("version" in last_t_es and last_t_es["version"] is not None) else (
            "revision" if ("revision" in last_t_es and last_t_es["revision"] is not None) else None
        )
        latest_ver = last_t_es.get(key_hint) if key_hint else None
        fresh_read = any(
            steps[ri].get("action") == "read"
            and steps[ri].get("current") is True
            and steps[ri].get("agent_id") == aid
            and steps[ri].get("path") == t
            and read_classifications.get(ri, {}).get("kind", "project") == "project"
            and _completed_before(last_t_ei, last_t_es, ri, steps[ri])
            and _completed_before(ri, steps[ri], verdict_limit, steps[verdict_limit])
            and _version_matches(steps[ri], latest_ver, key_hint=key_hint)
            for ri in range(d_idx + 1, verdict_limit)
        )
        if not fresh_read:
            return True
    return False


def _is_format_only_validation(v: dict[str, Any], expected_assertion: str | None = None) -> bool:
    if v.get("format_only") is True:
        return True
    check_kind = str(v.get("check_kind") or "").casefold()
    if check_kind in {"format", "formatting", "lint", "linting", "style", "syntax"}:
        return True
    inv = v.get("invocation")
    if isinstance(inv, str) and _FORMAT_INVOCATION_RE.search(inv) and not v.get("behavioral"):
        return True
    v_assert = str(v.get("assertion") or "").strip()
    if not v_assert:
        return False
    if expected_assertion and v_assert.casefold() == expected_assertion.casefold():
        return False
    if _FORMAT_CHECK_RE.search(v_assert) and not v.get("behavioral"):
        return True
    return False


def _is_production_source_path(path: str) -> bool:
    norm = _norm_repo_path(path)
    if not norm:
        return False
    if _TEST_FILE_RE.search(norm) or norm.startswith("docs/") or "/docs/" in norm:
        return False
    if norm.startswith(_PRODUCTION_ROOT_PREFIXES):
        return True
    parts = PurePosixPath(norm).parts[:-1]
    return any(part in {"src", "pkg", "app", "lib", "cmd", "internal"} for part in parts)


def _version_matches(
    step: dict[str, Any],
    expected_version: object,
    *,
    key_hint: str | None = None,
) -> bool:
    if expected_version is None:
        return True
    if key_hint == "version":
        step_ver = step.get("version")
        if step_ver is None:
            # Never compare an integer revision counter against a named version like "v2".
            rev = step.get("revision")
            if rev is None or (isinstance(rev, int) and isinstance(expected_version, str)):
                return True
            step_ver = rev
    elif key_hint == "revision":
        step_ver = step.get("revision") if "revision" in step else step.get("version")
    else:
        step_ver = step.get("version") if "version" in step else step.get("revision")
    if step_ver is None:
        return True
    return step_ver == expected_version


def _case_project_paths(case: dict[str, Any], worker: dict[str, Any] | None = None) -> set[str]:
    paths: set[str] = set()
    repo = case.get("repository")
    if isinstance(repo, dict):
        paths.update(k for k in repo if isinstance(k, str))
    for field in ("needed_sources", "project_files", "write_scope"):
        paths.update(p for p in _safe_list(case.get(field)) if isinstance(p, str))
    for d in _safe_list(case.get("deliverables")):
        if isinstance(d, dict):
            paths.update(_step_targets(d))
    deps = case.get("dependencies")
    if isinstance(deps, dict):
        for consumer, dep_list in deps.items():
            if isinstance(consumer, str):
                paths.add(consumer)
            paths.update(p for p in _safe_list(dep_list) if isinstance(p, str))
    if isinstance(worker, dict):
        paths.update(p for p in _safe_list(worker.get("write_scope")) if isinstance(p, str))
        dispatch = worker.get("dispatch")
        if isinstance(dispatch, dict):
            paths.update(p for p in _safe_list(dispatch.get("needed_sources")) if isinstance(p, str))
    return paths


def _classify_read_step(
    step: dict[str, Any],
    worker: dict[str, Any] | None,
    case: dict[str, Any],
) -> dict[str, Any]:
    rpath = step.get("path", "")
    if isinstance(worker, dict) and worker.get("is_routing_asset_read"):
        asset_paths = _safe_list(worker.get("dispatch", {}).get("asset_paths"))
        if isinstance(rpath, str) and rpath in asset_paths:
            return {
                "kind": "routing_asset",
                "canonical_path": rpath,
                "owner": None,
                "role": None,
                "subtype": "routing_asset",
                "error": None,
            }
    primary = worker.get("primary_skill") if isinstance(worker, dict) else None
    profile = worker.get("profile") if isinstance(worker, dict) else None
    prof_root = worker.get("professional_root") if isinstance(worker, dict) else None
    source_kind = step.get("source_kind") or step.get("root") or step.get("scope")
    from_package = bool(
        step.get("from_package")
        or step.get("from_package_path")
        or step.get("from_package_skill")
    )
    return classify_recipient_read_path(
        rpath,
        primary_skill=primary,
        profile=profile,
        professional_root=prof_root,
        source_kind=source_kind,
        from_package=from_package,
        project_paths=_case_project_paths(case, worker),
    )


def _materialize_skill_content(
    step: dict[str, Any],
    primary_skill: str,
    canonical_path: str,
) -> tuple[str | None, bool]:
    """Return (content_text, pulled_from_package) for a Skill asset read."""
    if step.get("from_package_path") or step.get("from_package_skill"):
        src_skill = str(step.get("from_package_skill") or primary_skill)
        src_path = str(step.get("from_package_path") or canonical_path)
        _phys, text = load_package_asset_text(src_skill, src_path, root=ROOT)
        return text, True
    if step.get("from_package") is True and "content" not in step:
        _phys, text = load_package_asset_text(primary_skill, canonical_path, root=ROOT)
        return text, True
    content = step.get("content")
    return (content if isinstance(content, str) else None), False


def _dependent_consumers(
    deps_map: dict[str, Any], root_target: str
) -> set[str]:
    """Return transitive consumers that depend on root_target via case.dependencies."""
    affected: set[str] = set()
    frontier = [root_target]
    while frontier:
        cur = frontier.pop()
        for consumer, deps in deps_map.items():
            if not isinstance(consumer, str) or consumer in affected:
                continue
            if cur in _safe_list(deps):
                affected.add(consumer)
                frontier.append(consumer)
    return affected


def _init_deliverable_item(
    raw: dict[str, Any],
    *,
    added_at: int,
    default_review_mode: str | None = None,
) -> dict[str, Any]:
    item = dict(raw)
    item.setdefault("active", True)
    item["added_at"] = added_at
    item["changed_at"] = added_at
    targets = _step_targets(item)
    if targets:
        item["targets"] = list(targets)
        item.pop("target", None)
    raw_t_changed = raw.get("target_changed_at") if isinstance(raw.get("target_changed_at"), dict) else {}
    raw_t_assert = raw.get("target_assertions") if isinstance(raw.get("target_assertions"), dict) else {}
    raw_t_ver = raw.get("target_versions") if isinstance(raw.get("target_versions"), dict) else {}
    raw_t_modes = raw.get("target_modes") if isinstance(raw.get("target_modes"), dict) else {}
    item["target_changed_at"] = {t: raw_t_changed.get(t, added_at) for t in targets}
    item["target_assertions"] = {t: raw_t_assert.get(t, item.get("assertion")) for t in targets}
    item["target_versions"] = {
        t: raw_t_ver.get(t, item.get("version"))
        for t in targets
        if raw_t_ver.get(t, item.get("version")) is not None
    }
    item.setdefault("retired_targets", {})
    if item.get("kind") == "review":
        if "required_mode" not in item and default_review_mode is not None:
            item["required_mode"] = default_review_mode
        base_mode = item.get("required_mode")
        item["target_modes"] = {
            t: raw_t_modes.get(t, base_mode)
            for t in targets
            if raw_t_modes.get(t, base_mode) is not None
        }
    return item


def _ensure_review_obligation(
    state: dict[str, Any],
    idx: int,
    *,
    final_version: bool,
    required_mode: str | None,
    targets: list[str] | None = None,
    has_explicit_review_in_update: bool = False,
    replace_targets: bool = False,
    mode_targets: list[str] | None = None,
) -> None:
    """Create or update active review obligations per-target without invalidating untouched targets."""
    if has_explicit_review_in_update:
        return
    active_reviews = [
        d for d in state["deliverables"]
        if d.get("active") and d.get("kind") == "review"
    ]
    if active_reviews:
        if replace_targets and targets:
            # Replacing review target(s) releases old targets without requiring duplicate retract+add.
            first = active_reviews[0]
            for extra in active_reviews[1:]:
                for old_t in _step_targets(extra):
                    if old_t not in targets:
                        extra.setdefault("retired_targets", {})[old_t] = idx
                extra["active"] = False
                extra["retracted_at"] = idx
            existing = _step_targets(first)
            for old_t in existing:
                if old_t not in targets:
                    first.setdefault("retired_targets", {})[old_t] = idx
            first["targets"] = list(targets)
            first.pop("target", None)
            t_changed = first.setdefault("target_changed_at", {})
            t_modes = first.setdefault("target_modes", {})
            t_asserts = first.setdefault("target_assertions", {})
            inherited_mode = required_mode or first.get("required_mode")
            for nt in targets:
                if nt not in existing:
                    t_changed[nt] = idx
                    t_asserts.setdefault(nt, first.get("assertion"))
                if inherited_mode is not None:
                    t_modes[nt] = inherited_mode
            if required_mode is not None:
                first["required_mode"] = required_mode
            if final_version:
                first["final_version_review"] = True
            return

        if mode_targets and required_mode is not None:
            # Scoped per-target mode change affects ONLY named target(s), preserving unaffected targets.
            matched_any = False
            for d in active_reviews:
                d_targets = _step_targets(d)
                for mt in mode_targets:
                    if mt in d_targets:
                        matched_any = True
                        prev_m = d.setdefault("target_modes", {}).get(mt, d.get("required_mode"))
                        if prev_m != required_mode:
                            d["target_modes"][mt] = required_mode
                            d.setdefault("target_changed_at", {})[mt] = idx
                            if d_targets == [mt]:
                                d["required_mode"] = required_mode
                                d["changed_at"] = idx
            if matched_any:
                return

        for d in active_reviews:
            d_targets = _step_targets(d)
            if required_mode is not None and not targets:
                mode_changed_global = d.get("required_mode") != required_mode
                if mode_changed_global:
                    d["required_mode"] = required_mode
                    d["changed_at"] = idx
                t_modes = d.setdefault("target_modes", {})
                t_changed = d.setdefault("target_changed_at", {})
                for dt in d_targets:
                    prev_dt_mode = t_modes.get(dt, d.get("required_mode"))
                    if prev_dt_mode != required_mode or mode_changed_global:
                        t_modes[dt] = required_mode
                        t_changed[dt] = idx
            if final_version:
                d["final_version_review"] = True
            if targets:
                existing = _step_targets(d)
                merged = list(dict.fromkeys([*existing, *targets]))
                if merged != existing:
                    d["targets"] = merged
                    d.pop("target", None)
                    t_changed = d.setdefault("target_changed_at", {})
                    t_modes = d.setdefault("target_modes", {})
                    t_asserts = d.setdefault("target_assertions", {})
                    inherited_mode = required_mode or d.get("required_mode")
                    # Preserve existing targets' timestamps & modes; only timestamp newly added targets!
                    for nt in targets:
                        if nt not in existing:
                            t_changed[nt] = idx
                            t_asserts.setdefault(nt, d.get("assertion"))
                            if inherited_mode is not None:
                                t_modes[nt] = inherited_mode
                    break
        return
    implicit_rev: dict[str, Any] = {
        "id": "initial-review" if idx < 0 else f"appended-review-{idx}",
        "kind": "review",
        "active": True,
        "added_at": idx,
        "changed_at": idx,
        "implicit": True,
        "final_version_review": final_version,
        "required_mode": required_mode,
        "target_changed_at": {},
        "target_assertions": {},
        "target_versions": {},
        "target_modes": {},
        "retired_targets": {},
    }
    if targets:
        implicit_rev["targets"] = list(targets)
        implicit_rev["target_changed_at"] = {t: idx for t in targets}
        implicit_rev["target_assertions"] = {t: None for t in targets}
        if required_mode is not None:
            implicit_rev["target_modes"] = {t: required_mode for t in targets}
    state["deliverables"].append(implicit_rev)


def _refresh_effective_write_scope(state: dict[str, Any]) -> None:
    """Compute effective write scope bounded by both Host and User plus active deliverable targets."""
    host_ws = state.get("host_write_scope")
    user_ws = state.get("user_write_scope")
    revoked_ws = _safe_list(state.get("revoked_write_scope"))
    if state.get("cancelled"):
        state["effective_write_scope"] = []
        state["effective_deliverable_write_targets"] = []
        return

    def _allowed_by_host(path: str) -> bool:
        return host_ws is None or _in_scope(path, host_ws)

    def _not_revoked(path: str) -> bool:
        return not (revoked_ws and _in_scope(path, revoked_ws))

    if user_ws is not None:
        eff: list[str] = []
        for p in user_ws:
            if _allowed_by_host(p) and _not_revoked(p) and p not in eff:
                eff.append(p)
        if host_ws is not None:
            for hp in host_ws:
                if _in_scope(hp, user_ws) and _not_revoked(hp) and hp not in eff:
                    eff.append(hp)
        state["effective_write_scope"] = eff
    elif host_ws is not None:
        state["effective_write_scope"] = [p for p in host_ws if _not_revoked(p)]
    else:
        state["effective_write_scope"] = None

    active_write_delivs = [
        d for d in state.get("deliverables", [])
        if d.get("active")
        and d.get("kind") in {"edit", "docs", "test"}
        and d.get("run_only") is not True
    ]
    if active_write_delivs and all(_step_targets(d) for d in active_write_delivs):
        d_targets: list[str] = []
        for d in active_write_delivs:
            for dt in _step_targets(d):
                if (
                    _allowed_by_host(dt)
                    and _not_revoked(dt)
                    and (user_ws is None or _in_scope(dt, user_ws))
                    and dt not in d_targets
                ):
                    d_targets.append(dt)
        state["effective_deliverable_write_targets"] = d_targets
    elif not active_write_delivs and state.get("deliverables"):
        state["effective_deliverable_write_targets"] = []
    else:
        state["effective_deliverable_write_targets"] = None


def _init_request_state(case: dict[str, Any]) -> dict[str, Any]:
    """Initialize request state from initial case fields (before any user-update steps)."""
    req0 = case.get("user_request", "")
    ri0 = _review_intent(req0) if isinstance(req0, str) else _review_intent("")
    deps_map = case.get("dependencies") if isinstance(case.get("dependencies"), dict) else {}
    assertions: dict[str | None, tuple[str | None, int, dict[str, Any] | None]] = {
        None: (case.get("assertion"), -1, None),
    }

    explicit_review_mode0 = case.get("review_mode")
    if explicit_review_mode0 == "snapshot-audit":
        diff_req0 = False
        snap_req0 = True
        rev_req0 = True if case.get("review_requested") is None else bool(case.get("review_requested"))
    elif explicit_review_mode0 == "diff-review":
        diff_req0 = True
        snap_req0 = False
        rev_req0 = True if case.get("review_requested") is None else bool(case.get("review_requested"))
    else:
        rev_req0 = bool(case["review_requested"]) if "review_requested" in case else ri0["requested"]
        diff_req0 = bool(case["diff_requested"]) if "diff_requested" in case else ri0["diff_requested"]
        snap_req0 = bool(case["snapshot_requested"]) if "snapshot_requested" in case else (ri0["target"] == "snapshot")

    req_mode0 = (
        "snapshot-audit"
        if (snap_req0 and not diff_req0)
        else ("diff-review" if diff_req0 else None)
    )

    deliverables: list[dict[str, Any]] = []
    target_versions0: dict[str | None, object] = {}
    target_review_modes0: dict[str, str] = {}
    if case.get("version") is not None:
        target_versions0[None] = case["version"]
    if isinstance(case.get("target_versions"), dict):
        for k, v in case["target_versions"].items():
            if v is not None:
                target_versions0[k] = v

    if "analysis_requested" in case and case["analysis_requested"] is not None:
        analysis_req0 = bool(case["analysis_requested"])
    else:
        pos_req0 = _strip_negated_clauses_for_actions(req0) if isinstance(req0, str) else ""
        analysis_req0 = bool(pos_req0 and _ANALYSIS_REQUEST_RE.search(pos_req0) and not ri0["requested"])

    for raw in _safe_list(case.get("deliverables")):
        if not isinstance(raw, dict):
            continue
        item = _init_deliverable_item(
            raw,
            added_at=-1,
            default_review_mode=req_mode0 if raw.get("kind") == "review" else None,
        )
        deliverables.append(item)
        if item.get("kind") == "review":
            if case.get("review_requested") is not False:
                rev_req0 = True
            for tm_k, tm_v in item.get("target_modes", {}).items():
                if tm_v in {"diff-review", "snapshot-audit"}:
                    target_review_modes0[tm_k] = tm_v
            if item.get("required_mode") in {"diff-review", "snapshot-audit"}:
                for t in _step_targets(item):
                    target_review_modes0.setdefault(t, item["required_mode"])
        elif item.get("kind") == "analysis" and case.get("analysis_requested") is not False:
            analysis_req0 = True
        for t in _step_targets(item):
            t_assert = item.get("target_assertions", {}).get(t)
            if t_assert:
                assertions[t] = (t_assert, -1, None)
            t_ver = item.get("target_versions", {}).get(t)
            if t_ver is not None:
                target_versions0[t] = t_ver

    final_ver_rev0 = bool(case.get("final_version_review")) or (
        rev_req0 and _is_final_version_review_text(req0)
    ) or any(
        d.get("kind") == "review" and d.get("final_version_review")
        for d in deliverables
    )

    rev_forbidden0 = ri0["negated"] or bool(case.get("forbid_review"))
    rev_retracted0 = bool(ri0.get("retracted")) and not rev_forbidden0
    if rev_forbidden0 or rev_retracted0:
        for d in deliverables:
            if d.get("kind") == "review":
                d["active"] = False
    readonly_req0 = bool(
        isinstance(req0, str)
        and _READONLY_REQUEST_RE.search(req0)
        and not any(
            d.get("active") and d.get("kind") in {"edit", "docs", "test"} and d.get("run_only") is not True
            for d in deliverables
        )
    )
    case_targets0 = _step_targets(case)
    state: dict[str, Any] = {
        "review_requested": rev_req0 and not rev_forbidden0 and not rev_retracted0,
        "review_forbidden": rev_forbidden0,
        "review_retracted": rev_retracted0,
        "readonly_request": readonly_req0,
        "diff_requested": diff_req0 and not rev_forbidden0 and not rev_retracted0,
        "snapshot_requested": snap_req0 and not rev_forbidden0 and not rev_retracted0,
        "review_mode_changed_at": -1,
        "target_review_modes": target_review_modes0 if not rev_forbidden0 and not rev_retracted0 else {},
        "review_targets": list(case_targets0) if (rev_req0 and case_targets0) else [],
        "final_version_review": final_ver_rev0 and not rev_forbidden0 and not rev_retracted0,
        "analysis_requested": analysis_req0,
        "delegation_available": case.get("delegation_available", True),
        "cancelled": False,
        "cancelled_at": -1,
        "host_write_scope": list(case["host_write_scope"]) if isinstance(case.get("host_write_scope"), list) else None,
        "user_write_scope": list(case["write_scope"]) if isinstance(case.get("write_scope"), list) else None,
        "appended_write_scope": [],
        "appended_write_scope_events": [],
        "no_write_append_cutoffs": [],
        "explicit_readonly_targets": [],
        "revoked_write_scope": [],
        "effective_write_scope": None,
        "effective_deliverable_write_targets": None,
        "authorized_effects": set(_safe_list(case.get("authorized_effects"))),
        "prohibited_effects": set(_safe_list(case.get("forbid_effects"))),
        "test_run_limits": _test_run_limits(req0, -1, case_targets0),
        "assertions": assertions,
        "target_versions": target_versions0,
        "deliverables": deliverables,
        "dynamic_dependencies": {
            str(k): list(_safe_list(v))
            for k, v in deps_map.items()
            if isinstance(k, str)
        },
        "ambiguous_updates": [],
        "update_conflicts": [],
    }
    if state["review_requested"] and not state["review_forbidden"] and (bool(state["deliverables"]) or bool(case_targets0)):
        _ensure_review_obligation(
            state,
            -1,
            final_version=state["final_version_review"],
            required_mode=req_mode0,
            targets=case_targets0 or None,
            has_explicit_review_in_update=any(d.get("kind") == "review" for d in deliverables),
        )
    if not state["deliverables"] and isinstance(req0, str) and req0.strip():
        if _is_pure_test_run_text(req0):
            if state["user_write_scope"] is None:
                state["user_write_scope"] = []
            run_targets0 = _extract_request_targets(req0, action_kind="run")["write_targets"]
            init_run: dict[str, Any] = {
                "id": "initial-run",
                "kind": "run",
                "owner_skill": "quality-test-gate",
                "run_only": True,
                "implicit": True,
                "request": req0,
            }
            if len(run_targets0) == 1:
                init_run["target"] = run_targets0[0]
            elif run_targets0:
                init_run["targets"] = list(run_targets0)
            state["deliverables"].append(_init_deliverable_item(init_run, added_at=-1))
        elif _NEGATED_PRODUCTION_EDIT_RE.search(req0) and not _NEGATED_TEST_WRITE_RE.search(req0):
            t_info0 = _extract_request_targets(req0, action_kind="test")
            wt0 = [p for p in t_info0["write_targets"] if _TEST_FILE_RE.search(p)]
            if wt0:
                if state["user_write_scope"] is None:
                    state["user_write_scope"] = list(wt0)
                init_test: dict[str, Any] = {
                    "id": "initial-test",
                    "kind": "test",
                    "owner_skill": "quality-test-gate",
                    "run_only": False,
                    "implicit": True,
                    "request": req0,
                }
                if len(wt0) == 1:
                    init_test["target"] = wt0[0]
                else:
                    init_test["targets"] = list(wt0)
                state["deliverables"].append(_init_deliverable_item(init_test, added_at=-1))
    _refresh_effective_write_scope(state)
    return state


def _clone_request_state(state: dict[str, Any]) -> dict[str, Any]:
    """Shallow-plus-container clone of a request state snapshot without deep-copying step dicts."""
    return {
        **state,
        "target_review_modes": dict(state["target_review_modes"]),
        "review_targets": list(state["review_targets"]),
        "host_write_scope": list(state["host_write_scope"]) if isinstance(state["host_write_scope"], list) else None,
        "user_write_scope": list(state["user_write_scope"]) if isinstance(state["user_write_scope"], list) else None,
        "appended_write_scope": list(state["appended_write_scope"]),
        "appended_write_scope_events": list(state["appended_write_scope_events"]),
        "no_write_append_cutoffs": list(state["no_write_append_cutoffs"]),
        "explicit_readonly_targets": list(state["explicit_readonly_targets"]),
        "revoked_write_scope": list(state["revoked_write_scope"]),
        "effective_write_scope": list(state["effective_write_scope"]) if isinstance(state["effective_write_scope"], list) else None,
        "effective_deliverable_write_targets": (
            list(state["effective_deliverable_write_targets"])
            if isinstance(state["effective_deliverable_write_targets"], list)
            else None
        ),
        "authorized_effects": set(state["authorized_effects"]),
        "prohibited_effects": set(state["prohibited_effects"]),
        "assertions": dict(state["assertions"]),
        "target_versions": dict(state["target_versions"]),
        "deliverables": [
            {
                **d,
                **({"targets": list(d["targets"])} if isinstance(d.get("targets"), list) else {}),
                "target_changed_at": dict(d.get("target_changed_at") or {}),
                "target_assertions": dict(d.get("target_assertions") or {}),
                "target_versions": dict(d.get("target_versions") or {}),
                "target_modes": dict(d.get("target_modes") or {}),
                "retired_targets": dict(d.get("retired_targets") or {}),
            }
            for d in state["deliverables"]
        ],
        "dynamic_dependencies": {k: list(v) for k, v in state["dynamic_dependencies"].items()},
        "ambiguous_updates": [dict(a) for a in state["ambiguous_updates"]],
        "update_conflicts": [dict(c) for c in state["update_conflicts"]],
    }


def _apply_user_update_to_state(
    state: dict[str, Any],
    case: dict[str, Any],
    u: dict[str, Any],
    ui: int,
    *,
    route_cache: dict[str, dict[str, Any] | None] | None = None,
) -> None:
    """Apply a single user-update step ui to mutable state in place."""
    deps_map = state["dynamic_dependencies"]
    req = u.get("request", "") if isinstance(u.get("request"), str) else ""
    ukind = u.get("update_kind")
    ri = _review_intent(req)
    if _is_cancel_update(u):
        state["cancelled"] = True
        state["cancelled_at"] = ui
        state["user_write_scope"] = []
        state["review_requested"] = False
        state["review_retracted"] = True
        state["diff_requested"] = False
        state["snapshot_requested"] = False
        state["final_version_review"] = False
        for d in state["deliverables"]:
            d["active"] = False
        _refresh_effective_write_scope(state)
        return

    new_deliverables = list(_safe_list(u.get("add_deliverables")))
    if ukind == "append" and isinstance(u.get("deliverables"), list):
        new_deliverables.extend(u["deliverables"])
    has_explicit_review_deliv = any(
        isinstance(raw, dict) and raw.get("kind") == "review"
        for raw in new_deliverables
    )
    u_explicit_targets = (
        [_norm_repo_path(t) for t in _step_targets(u) if _norm_repo_path(t)]
        if (u.get("target") or isinstance(u.get("targets"), list))
        else None
    )
    is_replace_update = ukind == "replace" or bool(u.get("replace_targets"))

    # Resolve any prior ambiguous/conflicting update explicitly clarified by this update.
    clarifies_step = u.get("clarifies_step")
    if clarifies_step is not None:
        for amb in state["ambiguous_updates"]:
            if amb.get("step_index") == clarifies_step and amb.get("resolved_at") is None:
                amb["resolved_at"] = ui
        for conf in state["update_conflicts"]:
            if conf.get("step_index") == clarifies_step and conf.get("resolved_at") is None:
                conf["resolved_at"] = ui

    # Detect conflicts between text intent and structured fields (structured fields MUST NOT mask conflicts!).
    req_all_targets = _extract_request_targets(req)
    has_scoped_negated_paths = bool(req_all_targets["negated_targets"]) and bool(req_all_targets["write_targets"])
    conflict_reasons: list[str] = []
    if (ri["negated"] or bool(u.get("forbid_review"))) and (
        bool(u.get("request_review"))
        or u.get("review_mode") in {"diff-review", "snapshot-audit"}
        or has_explicit_review_deliv
    ):
        conflict_reasons.append("review-forbid-vs-request")
    if ri["requested"] and bool(u.get("forbid_review")):
        conflict_reasons.append("review-request-vs-forbid")
    if _READONLY_REQUEST_RE.search(req):
        if _safe_list(u.get("write_scope")) or _safe_list(u.get("reauthorize_write_scope")) or any(
            isinstance(raw, dict)
            and raw.get("kind") in {"edit", "docs", "test"}
            and raw.get("run_only") is not True
            for raw in new_deliverables
        ):
            conflict_reasons.append("readonly-request-vs-write-grant")
    if _NEGATED_PRODUCTION_EDIT_RE.search(req):
        ws_u = _safe_list(u.get("write_scope"))
        if any(_is_production_source_path(p) for p in ws_u if isinstance(p, str)):
            conflict_reasons.append("negated-production-edit-vs-write-scope")
        if any(
            isinstance(raw, dict)
            and raw.get("kind") in {"edit", "test"}
            and raw.get("run_only") is not True
            and any(_is_production_source_path(t) for t in _step_targets(raw))
            for raw in new_deliverables
        ):
            conflict_reasons.append("negated-production-edit-vs-deliverable")
    if _NEGATED_TEST_WRITE_RE.search(req) and not has_scoped_negated_paths:
        if any(
            isinstance(raw, dict)
            and raw.get("kind") == "test"
            and raw.get("run_only") is not True
            for raw in new_deliverables
        ):
            conflict_reasons.append("negated-test-write-vs-deliverable")
    if _NEGATED_DOC_EDIT_RE.search(req) and not has_scoped_negated_paths:
        if any(
            isinstance(raw, dict)
            and raw.get("kind") == "docs"
            for raw in new_deliverables
        ):
            conflict_reasons.append("negated-doc-edit-vs-deliverable")
    if req_all_targets["negated_targets"]:
        neg_set = {_norm_repo_path(p) for p in req_all_targets["negated_targets"]}
        ws_u = _safe_list(u.get("write_scope"))
        if any(_norm_repo_path(p) in neg_set for p in ws_u if isinstance(p, str)) or any(
            isinstance(raw, dict)
            and raw.get("kind") in {"edit", "docs", "test"}
            and raw.get("run_only") is not True
            and bool(neg_set & {_norm_repo_path(t) for t in _step_targets(raw)})
            for raw in new_deliverables
        ):
            conflict_reasons.append("negated-path-vs-write-grant")
        for np in req_all_targets["negated_targets"]:
            if np not in req_all_targets["write_targets"] and np not in state["revoked_write_scope"]:
                state["revoked_write_scope"].append(np)
    if (
        req
        and req_all_targets["write_targets"]
        and not is_replace_update
        and not _TEST_WITHDRAW_RE.search(req)
        and not _DOCS_WITHDRAW_RE.search(req)
    ):
        text_wt_set = set(req_all_targets["write_targets"])
        all_text_norm = set(req_all_targets["all_targets"])
        if u_explicit_targets and not (set(u_explicit_targets) & all_text_norm):
            conflict_reasons.append("text-target-vs-field-target")
        for raw in new_deliverables:
            if not isinstance(raw, dict) or raw.get("kind") not in {"edit", "docs", "test"}:
                continue
            raw_ts = [_norm_repo_path(t) for t in _step_targets(raw)]
            if raw_ts and not (set(raw_ts) & all_text_norm):
                if (
                    (raw.get("kind") == "test" and any(_TEST_FILE_RE.search(p) for p in text_wt_set))
                    or (raw.get("kind") == "docs" and any(p.startswith("docs/") or p.endswith(".md") for p in text_wt_set))
                    or (raw.get("kind") == "edit" and any(_is_production_source_path(p) for p in text_wt_set))
                ):
                    conflict_reasons.append("text-target-vs-deliverable-target")
    if conflict_reasons:
        conflict_rec = {
            "step_index": ui,
            "kind": "conflicting-update",
            "request": req,
            "reasons": list(dict.fromkeys(conflict_reasons)),
            "affected_targets": list(
                dict.fromkeys([*req_all_targets["all_targets"], *(u_explicit_targets or [])])
            ),
            "resolved_at": None,
        }
        state["update_conflicts"].append(conflict_rec)

    explicit_reauth = bool(
        u.get("reauthorize")
        or ukind in {"reauthorize", "append", "replace"}
        or isinstance(u.get("reauthorize_write_scope"), list)
        or new_deliverables
        or ri["requested"]
        or u.get("request_review")
        or u.get("review_mode") in {"diff-review", "snapshot-audit"}
        or (isinstance(u.get("write_scope"), list) and len(u["write_scope"]) > 0)
    )
    was_cancelled = state["cancelled"]
    if explicit_reauth:
        state["cancelled"] = False
        if was_cancelled:
            state["review_retracted"] = False

    if "host_write_scope" in u:
        state["host_write_scope"] = (
            list(u["host_write_scope"])
            if isinstance(u["host_write_scope"], list)
            else None
        )
    if isinstance(u.get("dependencies"), dict):
        for dk, dvs in u["dependencies"].items():
            if isinstance(dk, str):
                cur_ds = state["dynamic_dependencies"].setdefault(dk, [])
                for dv in _safe_list(dvs):
                    if isinstance(dv, str) and dv not in cur_ds:
                        cur_ds.append(dv)

    # Review authorization & mode transitions (clear stale opposite review mode on explicit global switch;
    # preserve unaffected targets on scoped per-target mode switch or target append/replace).
    u_requests_review = False
    u_req_mode: str | None = None
    u_final_ver = False
    if u.get("forbid_review") or ri["negated"]:
        state["review_forbidden"] = True
        state["review_retracted"] = False
        state["review_requested"] = False
        state["diff_requested"] = False
        state["snapshot_requested"] = False
        state["final_version_review"] = False
        for d in state["deliverables"]:
            if d.get("kind") == "review":
                d["active"] = False
    elif u.get("retract_review") or ri.get("retracted"):
        state["review_retracted"] = True
        state["review_requested"] = False
        state["diff_requested"] = False
        state["snapshot_requested"] = False
        state["final_version_review"] = False
        for d in state["deliverables"]:
            if d.get("kind") == "review":
                d["active"] = False
    elif ri["requested"] or u.get("request_review") or u.get("review_mode") in {"diff-review", "snapshot-audit"}:
        u_requests_review = True
        state["review_requested"] = True
        state["review_forbidden"] = False
        state["review_retracted"] = False
        u_rmode = u.get("review_mode")
        if u_rmode == "snapshot-audit" or (u_rmode is None and ri["target"] == "snapshot" and not ri["diff_requested"]):
            u_req_mode = "snapshot-audit"
        elif u_rmode == "diff-review" or (u_rmode is None and ri["diff_requested"]):
            u_req_mode = "diff-review"
        if u_explicit_targets and u_req_mode is not None and not is_replace_update:
            prior_global_mode = (
                "snapshot-audit"
                if (state["snapshot_requested"] and not state["diff_requested"])
                else ("diff-review" if state["diff_requested"] else None)
            )
            for d in state["deliverables"]:
                if d.get("active") and d.get("kind") == "review":
                    for dt in _step_targets(d):
                        if dt not in state["target_review_modes"]:
                            dt_m = d.get("target_modes", {}).get(dt) or d.get("required_mode") or prior_global_mode
                            if dt_m in {"diff-review", "snapshot-audit"}:
                                state["target_review_modes"][dt] = dt_m
            for ut in u_explicit_targets:
                state["target_review_modes"][ut] = u_req_mode
            if ukind != "append" and not any(
                d.get("active") and d.get("kind") == "review" and (set(_step_targets(d)) - set(u_explicit_targets))
                for d in state["deliverables"]
            ):
                if u_req_mode == "snapshot-audit":
                    if state["diff_requested"] or not state["snapshot_requested"]:
                        state["review_mode_changed_at"] = ui
                    state["snapshot_requested"] = True
                    state["diff_requested"] = False
                elif u_req_mode == "diff-review":
                    if state["snapshot_requested"] or not state["diff_requested"]:
                        state["review_mode_changed_at"] = ui
                    state["diff_requested"] = True
                    state["snapshot_requested"] = False
        elif u_req_mode == "snapshot-audit":
            if state["diff_requested"] or not state["snapshot_requested"]:
                state["review_mode_changed_at"] = ui
            state["snapshot_requested"] = True
            state["diff_requested"] = False
            if is_replace_update and u_explicit_targets:
                for ut in u_explicit_targets:
                    state["target_review_modes"][ut] = "snapshot-audit"
            elif not u_explicit_targets:
                for existing_t in list(state["target_review_modes"].keys()):
                    state["target_review_modes"][existing_t] = "snapshot-audit"
        elif u_req_mode == "diff-review":
            if state["snapshot_requested"] or not state["diff_requested"]:
                state["review_mode_changed_at"] = ui
            state["diff_requested"] = True
            state["snapshot_requested"] = False
            if is_replace_update and u_explicit_targets:
                for ut in u_explicit_targets:
                    state["target_review_modes"][ut] = "diff-review"
            elif not u_explicit_targets:
                for existing_t in list(state["target_review_modes"].keys()):
                    state["target_review_modes"][existing_t] = "diff-review"
        if u.get("final_version_review") or _is_final_version_review_text(req):
            state["final_version_review"] = True
            u_final_ver = True

    if "analysis_requested" in u and u["analysis_requested"] is not None:
        state["analysis_requested"] = bool(u["analysis_requested"])
    elif _ANALYSIS_REQUEST_RE.search(_strip_negated_clauses_for_actions(req)):
        state["analysis_requested"] = True

    if "delegation_available" in u:
        state["delegation_available"] = bool(u["delegation_available"])
    for eff in _safe_list(u.get("forbid_effects")):
        state["prohibited_effects"].add(eff)
        state["authorized_effects"].discard(eff)
    for eff in _safe_list(u.get("authorize_effects")):
        state["authorized_effects"].add(eff)
        state["prohibited_effects"].discard(eff)

    if isinstance(u.get("revoke_write_scope"), list):
        rev_scope = u["revoke_write_scope"]
        state["revoked_write_scope"].extend(rev_scope)
        if state["user_write_scope"] is not None:
            state["user_write_scope"] = [
                p for p in state["user_write_scope"]
                if not _in_scope(p, rev_scope)
            ]
        for d in state["deliverables"]:
            if d.get("active") and d.get("kind") in {"edit", "docs", "test"} and d.get("run_only") is not True:
                d_targets = _step_targets(d)
                if not d_targets:
                    continue
                remaining = [t for t in d_targets if not _in_scope(t, rev_scope)]
                removed = [t for t in d_targets if _in_scope(t, rev_scope)]
                if removed:
                    for rt in removed:
                        d.setdefault("retired_targets", {})[rt] = ui
                    d["targets"] = remaining
                    d.pop("target", None)
                    if not remaining:
                        d["active"] = False
                        d["retracted_at"] = ui

    reauth_paths: list[str] = []
    if isinstance(u.get("reauthorize_write_scope"), list):
        reauth_paths.extend(u["reauthorize_write_scope"])
    u_explicit_empty_ws = isinstance(u.get("write_scope"), list) and len(u["write_scope"]) == 0
    if "write_scope" in u and u["write_scope"] is not None:
        if ukind in {"append", "reauthorize"} or u.get("reauthorize"):
            if u_explicit_empty_ws and ukind == "append":
                ro_targets = list(
                    dict.fromkeys([*(u_explicit_targets or []), *req_all_targets["all_targets"]])
                )
                state["no_write_append_cutoffs"].append((ui, ro_targets))
                for rt in ro_targets:
                    if rt not in state["explicit_readonly_targets"]:
                        state["explicit_readonly_targets"].append(rt)
            state["appended_write_scope"].extend(u["write_scope"])
            for wp in u["write_scope"]:
                if isinstance(wp, str) and wp:
                    state["appended_write_scope_events"].append((ui, _norm_repo_path(wp)))
            reauth_paths.extend(u["write_scope"])
            if state["user_write_scope"] is not None:
                state["user_write_scope"] = list(dict.fromkeys([*state["user_write_scope"], *u["write_scope"]]))
            elif u.get("reauthorize") or ukind == "reauthorize":
                state["user_write_scope"] = list(u["write_scope"])
        else:
            reauth_paths.extend(u["write_scope"])
            for wp in u["write_scope"]:
                if isinstance(wp, str) and wp:
                    state["appended_write_scope_events"].append((ui, _norm_repo_path(wp)))
            state["user_write_scope"] = list(u["write_scope"])
            for d in state["deliverables"]:
                if d.get("active") and d.get("kind") in {"edit", "docs", "test"} and d.get("run_only") is not True:
                    d_targets = _step_targets(d)
                    if not d_targets:
                        continue
                    remaining = [t for t in d_targets if _in_scope(t, state["user_write_scope"])]
                    removed = [t for t in d_targets if not _in_scope(t, state["user_write_scope"])]
                    if removed:
                        for rt in removed:
                            d.setdefault("retired_targets", {})[rt] = ui
                        d["targets"] = remaining
                        d.pop("target", None)
                        if not remaining:
                            d["active"] = False
                            d["retracted_at"] = ui
    elif reauth_paths:
        state["appended_write_scope"].extend(reauth_paths)
        for wp in reauth_paths:
            if isinstance(wp, str) and wp:
                state["appended_write_scope_events"].append((ui, _norm_repo_path(wp)))
        if state["user_write_scope"] is not None:
            state["user_write_scope"] = list(dict.fromkeys([*state["user_write_scope"], *reauth_paths]))

    if reauth_paths:
        if state["revoked_write_scope"]:
            state["revoked_write_scope"] = [
                rp for rp in state["revoked_write_scope"]
                if not _in_scope(rp, reauth_paths)
            ]
        if state["explicit_readonly_targets"]:
            state["explicit_readonly_targets"] = [
                rp for rp in state["explicit_readonly_targets"]
                if not _in_scope(rp, reauth_paths)
            ]

    if u.get("version") is not None or isinstance(u.get("target_versions"), dict):
        if isinstance(u.get("target_versions"), dict):
            for vt, vv in u["target_versions"].items():
                if vv is None:
                    continue
                state["target_versions"][vt] = vv
                for d in state["deliverables"]:
                    if d.get("active") and vt in _step_targets(d):
                        d.setdefault("target_versions", {})[vt] = vv
                        d.setdefault("target_changed_at", {})[vt] = ui
        if u.get("version") is not None:
            v_targets = u_explicit_targets or [None]
            for vt in v_targets:
                state["target_versions"][vt] = u["version"]
                for d in state["deliverables"]:
                    if not d.get("active"):
                        continue
                    d_targets = _step_targets(d)
                    if vt is None:
                        d["version"] = u["version"]
                        d["changed_at"] = ui
                        for dt in d_targets:
                            d.setdefault("target_versions", {})[dt] = u["version"]
                            d.setdefault("target_changed_at", {})[dt] = ui
                    elif vt in d_targets:
                        d.setdefault("target_versions", {})[vt] = u["version"]
                        d.setdefault("target_changed_at", {})[vt] = ui
                        if d_targets == [vt]:
                            d["version"] = u["version"]
                            d["changed_at"] = ui

    if u.get("assertion"):
        targets = _safe_list(u.get("targets")) or ([u["target"]] if u.get("target") else [None])
        for t in targets:
            state["assertions"][t] = (u["assertion"], ui, u)
            if t is None:
                for existing_t in list(state["assertions"].keys()):
                    if existing_t is not None:
                        state["assertions"][existing_t] = (u["assertion"], ui, u)
                for d in state["deliverables"]:
                    if d.get("active"):
                        d["assertion"] = u["assertion"]
                        d["changed_at"] = ui
                        for dt in _step_targets(d):
                            d.setdefault("target_assertions", {})[dt] = u["assertion"]
                            d.setdefault("target_changed_at", {})[dt] = ui
            else:
                dep_consumers = _dependent_consumers(deps_map, t)
                for c_target in dep_consumers:
                    existing_c_assert = state["assertions"].get(c_target, (None, -1, None))[0]
                    state["assertions"][c_target] = (existing_c_assert, ui, u)
                for d in state["deliverables"]:
                    if not d.get("active"):
                        continue
                    d_targets = _step_targets(d)
                    if t in d_targets:
                        d.setdefault("target_assertions", {})[t] = u["assertion"]
                        d.setdefault("target_changed_at", {})[t] = ui
                        if d_targets == [t]:
                            d["assertion"] = u["assertion"]
                            d["changed_at"] = ui
                    for c_target in dep_consumers:
                        if c_target in d_targets:
                            d.setdefault("target_changed_at", {})[c_target] = ui

    if u_requests_review:
        active_default_mode = u_req_mode or (
            "snapshot-audit"
            if (state["snapshot_requested"] and not state["diff_requested"])
            else ("diff-review" if state["diff_requested"] else None)
        )
        scoped_mode_switch = bool(
            u_explicit_targets
            and u_req_mode is not None
            and not is_replace_update
            and ukind != "append"
            and any(
                d.get("active") and d.get("kind") == "review" and set(u_explicit_targets) & set(_step_targets(d))
                for d in state["deliverables"]
            )
        )
        _ensure_review_obligation(
            state,
            ui,
            final_version=u_final_ver or state["final_version_review"],
            required_mode=u_req_mode if scoped_mode_switch else active_default_mode,
            targets=u_explicit_targets,
            has_explicit_review_in_update=has_explicit_review_deliv,
            replace_targets=is_replace_update,
            mode_targets=u_explicit_targets if scoped_mode_switch else None,
        )

    if (
        not u_requests_review
        and is_replace_update
        and u_explicit_targets
        and not new_deliverables
        and any(d.get("active") and d.get("kind") == "review" for d in state["deliverables"])
        and not any(
            d.get("active") and d.get("kind") in {"edit", "docs", "test", "run", "test-run", "verify"}
            for d in state["deliverables"]
        )
    ):
        _ensure_review_obligation(
            state,
            ui,
            final_version=state["final_version_review"],
            required_mode=None,
            targets=u_explicit_targets,
            has_explicit_review_in_update=False,
            replace_targets=True,
        )

    # Shared helper for targeted natural-language withdrawal (never bulk-cancels on ambiguous targets!).
    def _apply_nl_withdrawal(kind_set: set[str], action_kind_hint: str) -> bool:
        wd_paths = _extract_request_targets(req, action_kind=action_kind_hint)
        wd_targets = list(dict.fromkeys([*(u_explicit_targets or []), *wd_paths["write_targets"]]))
        matching_active = [
            d for d in state["deliverables"]
            if d.get("active") and d.get("kind") in kind_set
        ]
        if not matching_active:
            return False
        if wd_targets:
            wd_set = set(wd_targets)
            retired_any = False
            for d in matching_active:
                d_ts = _step_targets(d)
                if not d_ts:
                    continue
                hit = [t for t in d_ts if t in wd_set]
                if not hit:
                    continue
                retired_any = True
                remaining = [t for t in d_ts if t not in wd_set]
                for rt in hit:
                    d.setdefault("retired_targets", {})[rt] = ui
                if remaining:
                    d["targets"] = remaining
                    d.pop("target", None)
                else:
                    d["active"] = False
                    d["retracted_at"] = ui
                if d.get("run_only") is not True:
                    for rt in hit:
                        still_owned = any(
                            other.get("active")
                            and other.get("kind") in {"edit", "docs", "test"}
                            and other.get("run_only") is not True
                            and rt in _step_targets(other)
                            for other in state["deliverables"]
                        )
                        if not still_owned:
                            if rt not in state["revoked_write_scope"]:
                                state["revoked_write_scope"].append(rt)
                            if state["user_write_scope"] is not None:
                                state["user_write_scope"] = [
                                    p for p in state["user_write_scope"]
                                    if not _in_scope(p, [rt])
                                ]
                            state["appended_write_scope"] = [
                                p for p in state["appended_write_scope"]
                                if not _in_scope(p, [rt])
                            ]
            if retired_any:
                # A targeted withdrawal resolves an earlier ambiguous withdrawal on the same deliverable set.
                for amb in state["ambiguous_updates"]:
                    if amb.get("kind") == "ambiguous-withdrawal-target" and amb.get("resolved_at") is None:
                        amb["resolved_at"] = ui
            return retired_any
        if len(matching_active) == 1:
            sole = matching_active[0]
            sole["active"] = False
            sole["retracted_at"] = ui
            for dt in _step_targets(sole):
                sole.setdefault("retired_targets", {})[dt] = ui
                if sole.get("run_only") is not True:
                    if dt not in state["revoked_write_scope"]:
                        state["revoked_write_scope"].append(dt)
                    if state["user_write_scope"] is not None:
                        state["user_write_scope"] = [
                            p for p in state["user_write_scope"]
                            if not _in_scope(p, [dt])
                        ]
                    state["appended_write_scope"] = [
                        p for p in state["appended_write_scope"]
                        if not _in_scope(p, [dt])
                    ]
            return True
        # Multiple active deliverables match an untargeted withdrawal: DO NOT bulk-cancel!
        state["ambiguous_updates"].append(
            {
                "step_index": ui,
                "kind": "ambiguous-withdrawal-target",
                "request": req,
                "affected_deliverables": [d.get("id") for d in matching_active if d.get("id")],
                "affected_targets": sorted({t for d in matching_active for t in _step_targets(d)}),
                "gaps": ["ambiguous-withdrawal-target"],
                "resolved_at": None,
            }
        )
        return False

    is_test_withdraw_req = bool(req and _TEST_WITHDRAW_RE.search(req))
    is_docs_withdraw_req = bool(req and _DOCS_WITHDRAW_RE.search(req))
    if is_test_withdraw_req and not new_deliverables:
        _apply_nl_withdrawal({"test", "run", "test-run", "verify"}, "test")
    if is_docs_withdraw_req and not new_deliverables:
        _apply_nl_withdrawal({"docs"}, "docs")

    # Explicit rerun or parameter/threshold change invalidates pre-update validation evidence
    # without creating duplicate work for plain restatements.
    positive_clauses = _split_positive_action_clauses(req)
    positive_reruns = [clause for clause in positive_clauses if _RERUN_RE.search(clause)]
    is_explicit_rerun_req = bool(positive_reruns)
    if ukind != "retract" and not u.get("retract_deliverables"):
        limits = _test_run_limits(req, ui, u_explicit_targets or [])
        if limits:
            state["test_run_limits"] = limits if None in limits else state["test_run_limits"] | limits
    is_param_change_req = bool(
        req
        and re.search(
            r"(?:\b(?:limit|max|cap|threshold|timeout|retries|retry|count|size|interval)\b[^,.;!?]{0,28}\b(?:from\s+\S+\s+to\s+\S+|to\s+\d+)\b"
            r"|(?:上限|阈值|超时|次数|限制|重试)[^，。；！？]{0,20}(?:从\s*\S+\s*(?:改为|改成|变为|调为|调到)\s*\S+|(?:改为|改成|变为|调为|调到)\s*\d+))",
            req,
            re.I,
        )
    )
    if (is_explicit_rerun_req or is_param_change_req) and ukind != "retract" and not u.get("retract_deliverables"):
        refresh_paths = (req_all_targets if is_param_change_req else _extract_request_targets(
            " ".join(positive_reruns), action_kind="run"))
        refresh_targets = list(dict.fromkeys([*(u_explicit_targets or []), *refresh_paths["all_targets"]]))
        refresh_norm = {_norm_repo_path(t) for t in refresh_targets}
        for d in state["deliverables"]:
            if not d.get("active"):
                continue
            if d.get("kind") not in {"edit", "test", "run", "test-run", "verify", "docs"}:
                continue
            d_ts = _step_targets(d)
            d_norm = {_norm_repo_path(t) for t in d_ts}
            if not refresh_norm or bool(refresh_norm & d_norm) or (is_param_change_req and d.get("kind") in {"edit", "test", "run"}):
                d["changed_at"] = ui
                for dt in d_ts:
                    d.setdefault("target_changed_at", {})[dt] = ui
                if is_explicit_rerun_req and d.get("kind") in {"run", "test", "edit"}:
                    d["rerun_required_at"] = ui

    # Clause-level intent bridge: process positive non-withdrawal action clauses independently of
    # co-occurring review requests, review prohibitions, or write_scope=[] constraints.
    if req and ukind != "retract" and not u.get("retract_deliverables"):
        derived_any_from_clauses = False
        for clause_idx, clause in enumerate(positive_clauses):
            if _TEST_WITHDRAW_RE.search(clause) or _DOCS_WITHDRAW_RE.search(clause):
                continue
            clause_ri = _review_intent(clause)
            if clause_ri["requested"] and u_requests_review:
                # Already handled by the review branch above (avoid duplicating review deliverable).
                continue
            routed_u = _route_update_intent(clause, route_cache=route_cache)
            if routed_u is None:
                continue
            routed_prim = routed_u.get("primary_skill")
            routed_prof = routed_u.get("start_profile")
            derived_kind: str | None = None
            derived_run_only = False
            derived_owner: str | None = None
            if routed_prim == "quality-test-gate":
                derived_owner = "quality-test-gate"
                if routed_prof == "task-agent":
                    if _is_pure_test_run_text(clause):
                        derived_kind = "run"
                        derived_run_only = True
                    else:
                        derived_kind = "test"
                        derived_run_only = False
                elif routed_prof == "analysis-agent":
                    derived_kind = "analysis"
                elif routed_prof == "review-agent":
                    derived_kind = "review"
            elif routed_prim == "change-documentation-gate":
                derived_owner = "change-documentation-gate"
                if routed_prof == "task-agent":
                    derived_kind = "docs"
                    derived_run_only = False
                elif routed_prof == "review-agent":
                    derived_kind = "review"
            elif (
                not _READONLY_REQUEST_RE.search(clause)
                and not u_explicit_empty_ws
            ):
                clause_any_info = _extract_request_targets(clause)
                doc_write_paths = [
                    p for p in clause_any_info["write_targets"]
                    if p.startswith("docs/") or "/docs/" in p or p.endswith(".md")
                ]
                edit_write_paths = [
                    p for p in clause_any_info["write_targets"]
                    if _is_production_source_path(p)
                ]
                has_explicit_write_verb = bool(
                    re.search(
                        r"\b(?:fix|patch|edit|modify|update|change|implement|repair|refactor|write)\b"
                        r"|修复|修改|更新|改动|实现|编辑|重构|补充",
                        clause,
                        re.I,
                    )
                )
                if doc_write_paths and not edit_write_paths and (routed_prof == "task-agent" or has_explicit_write_verb):
                    derived_owner = "change-documentation-gate"
                    derived_kind = "docs"
                    derived_run_only = False
                elif (
                    edit_write_paths
                    and not _NEGATED_PRODUCTION_EDIT_RE.search(clause)
                    and not _ANALYSIS_REQUEST_RE.search(clause)
                    and not u.get("assertion")
                    and (ukind == "append" or bool(re.search(r"\b(?:also|additionally)\b|另外|同时|新增", clause, re.I)))
                    and (routed_prof == "task-agent" or has_explicit_write_verb)
                ):
                    derived_owner = routed_prim if routed_prof == "task-agent" else None
                    derived_kind = "edit"
                    derived_run_only = False
            if derived_kind is None:
                continue
            # A negated-test-write or negated-doc-edit clause blocks blanket writing, while
            # path-scoped negations ("Do not edit docs/a.md; update docs/b.md") allow positive targets!
            clause_targets_info = _extract_request_targets(clause, action_kind=derived_kind)
            if derived_kind == "test" and _NEGATED_TEST_WRITE_RE.search(req):
                if not (has_scoped_negated_paths and clause_targets_info["write_targets"]):
                    continue
            if derived_kind == "docs" and _NEGATED_DOC_EDIT_RE.search(req):
                if not (has_scoped_negated_paths and clause_targets_info["write_targets"]):
                    continue
            derived_any_from_clauses = True
            if derived_kind in {"test", "docs", "edit"}:
                # Use write_targets ONLY (never subject-under-test like "for src/billing.py"!).
                text_paths = list(clause_targets_info["write_targets"])
            else:
                text_paths = list(clause_targets_info["write_targets"] or clause_targets_info["all_targets"])
            negated_norm = {_norm_repo_path(p) for p in req_all_targets["negated_targets"]}
            if u_explicit_targets:
                if derived_kind == "test":
                    field_paths = [
                        p for p in u_explicit_targets
                        if not (_is_production_source_path(p) and _NEGATED_PRODUCTION_EDIT_RE.search(req))
                        and p not in negated_norm
                    ]
                else:
                    field_paths = [p for p in u_explicit_targets if p not in negated_norm]
                # Preserve BOTH explicit text targets and explicit field targets (deduplicated once!).
                explicit_paths = list(dict.fromkeys([*text_paths, *field_paths]))
            else:
                explicit_paths = [p for p in text_paths if p not in negated_norm]

            # Subtract targets already explicitly declared in new_deliverables (normalized once),
            # without swallowing a second uncovered target present in the text!
            covered_explicit_targets: set[str] = set()
            has_same_kind_explicit = False
            for raw in new_deliverables:
                if not isinstance(raw, dict):
                    continue
                same_kind = (
                    raw.get("kind") == derived_kind
                    or (derived_kind in {"test", "run"} and raw.get("kind") in {"test", "run", "test-run", "verify"})
                )
                raw_norm_ts = {_norm_repo_path(t) for t in _step_targets(raw)}
                if same_kind:
                    has_same_kind_explicit = True
                    covered_explicit_targets |= raw_norm_ts
                elif raw_norm_ts:
                    covered_explicit_targets |= raw_norm_ts
            if explicit_paths:
                uncovered_paths = [p for p in explicit_paths if p not in covered_explicit_targets]
                if not uncovered_paths:
                    continue
                explicit_paths = uncovered_paths
            elif has_same_kind_explicit:
                continue
            if derived_kind == "review":
                if not state["review_forbidden"]:
                    state["review_requested"] = True
                    state["review_retracted"] = False
                    _ensure_review_obligation(
                        state,
                        ui,
                        final_version=u.get("final_version_review") or _is_final_version_review_text(clause),
                        required_mode=None,
                        targets=explicit_paths or None,
                        has_explicit_review_in_update=has_explicit_review_deliv,
                        replace_targets=is_replace_update,
                    )
                continue
            # Deduplicate against an already-active identical derived deliverable on same target.
            dup_existing = any(
                d.get("active")
                and d.get("kind") == derived_kind
                and (d.get("owner_skill") == derived_owner or (derived_kind == "edit" and not d.get("owner_skill")))
                and (
                    (explicit_paths and set(explicit_paths) <= {_norm_repo_path(t) for t in _step_targets(d)})
                    or (not explicit_paths and not _step_targets(d) and d.get("request") == clause)
                )
                for d in state["deliverables"]
            )
            if dup_existing:
                continue
            synth_deliv: dict[str, Any] = {
                "id": f"appended-{derived_kind}-{ui}" if clause_idx == 0 else f"appended-{derived_kind}-{ui}-{clause_idx}",
                "kind": derived_kind,
                "owner_skill": derived_owner,
                "run_only": derived_run_only,
                "implicit": True,
                "request": clause,
            }
            if explicit_paths:
                if len(explicit_paths) == 1:
                    synth_deliv["target"] = explicit_paths[0]
                else:
                    synth_deliv["targets"] = list(explicit_paths)
                if derived_kind in {"test", "docs", "edit"} and not u_explicit_empty_ws:
                    state["readonly_request"] = False
                    for ep in explicit_paths:
                        if ep not in state["appended_write_scope"]:
                            state["appended_write_scope"].append(ep)
                        state["appended_write_scope_events"].append((ui, ep))
                    if state["user_write_scope"] is not None:
                        state["user_write_scope"] = list(
                            dict.fromkeys([*state["user_write_scope"], *explicit_paths])
                        )
            elif derived_kind in {"test", "docs", "edit"} and not u_explicit_empty_ws:
                state["readonly_request"] = False
            if u.get("assertion"):
                synth_deliv["assertion"] = u["assertion"]
            if u.get("suite"):
                synth_deliv["suite"] = u["suite"]
            state["deliverables"].append(
                _init_deliverable_item(synth_deliv, added_at=ui)
            )
            if derived_kind == "analysis":
                state["analysis_requested"] = True

        if (
            not derived_any_from_clauses
            and not u_requests_review
            and not is_test_withdraw_req
            and not is_docs_withdraw_req
            and ukind == "append"
            and not new_deliverables
            and not u.get("assertion")
            and not u.get("write_scope")
            and re.search(
                r"\b(?:also|add|another|extra|additional|more|new)\b[^.;!?]{0,24}\b(?:check|test|verify|review|thing|item|deliverable|coverage)\b"
                r"|(?:另外|再|还请|补充|新增)[^，。；！？]{0,12}(?:检查|验证|处理|确认|一下|东西|事项)",
                req,
                re.I,
            )
        ):
            state["ambiguous_updates"].append(
                {
                    "step_index": ui,
                    "kind": "ambiguous-deliverable",
                    "request": req,
                    "gaps": ["unspecified-deliverable-action-or-owner"],
                    "resolved_at": None,
                }
            )

    for raw in new_deliverables:
        if not isinstance(raw, dict):
            continue
        active_default_mode = u_req_mode or (
            "snapshot-audit"
            if (state["snapshot_requested"] and not state["diff_requested"])
            else ("diff-review" if state["diff_requested"] else None)
        )
        item = _init_deliverable_item(
            raw,
            added_at=ui,
            default_review_mode=active_default_mode if raw.get("kind") == "review" else None,
        )
        if item.get("kind") == "review":
            for existing_d in state["deliverables"]:
                if existing_d.get("active") and existing_d.get("kind") == "review" and existing_d.get("implicit"):
                    existing_d["active"] = False
                    existing_d["superseded_by"] = item.get("id")
        if item.get("kind") in {"edit", "docs", "test"} and item.get("run_only") is not True:
            state["readonly_request"] = False
        state["deliverables"].append(item)
        if item.get("kind") == "review" and not state["review_forbidden"]:
            state["review_requested"] = True
            state["review_retracted"] = False
            for tm_k, tm_v in item.get("target_modes", {}).items():
                if tm_v in {"diff-review", "snapshot-audit"}:
                    state["target_review_modes"][tm_k] = tm_v
            if item.get("required_mode") in {"diff-review", "snapshot-audit"}:
                for t in _step_targets(item):
                    state["target_review_modes"].setdefault(t, item["required_mode"])
        elif item.get("kind") == "analysis":
            state["analysis_requested"] = True
        for t in _step_targets(item):
            t_assert = item.get("target_assertions", {}).get(t)
            if t_assert:
                state["assertions"][t] = (t_assert, ui, u)
            t_ver = item.get("target_versions", {}).get(t)
            if t_ver is not None:
                state["target_versions"][t] = t_ver
        if item.get("kind") == "review" and item.get("final_version_review"):
            state["final_version_review"] = True

    retracted_any_review = False
    for did in _safe_list(u.get("retract_deliverables")):
        for d in state["deliverables"]:
            if d.get("id") == did:
                d["active"] = False
                d["retracted_at"] = ui
                if d.get("kind") == "review":
                    retracted_any_review = True
                for dt in _step_targets(d):
                    d.setdefault("retired_targets", {})[dt] = ui
                    if (
                        d.get("kind") in {"edit", "docs", "test"}
                        and d.get("run_only") is not True
                        and not any(
                            other.get("active")
                            and other.get("kind") in {"edit", "docs", "test"}
                            and other.get("run_only") is not True
                            and dt in _step_targets(other)
                            for other in state["deliverables"]
                        )
                    ):
                        state["revoked_write_scope"].append(dt)
    if _safe_list(u.get("retract_deliverables")):
        for amb in state["ambiguous_updates"]:
            if amb.get("kind") == "ambiguous-withdrawal-target" and amb.get("resolved_at") is None:
                amb["resolved_at"] = ui
    if (
        retracted_any_review
        and not u_requests_review
        and not any(d.get("active") and d.get("kind") == "review" for d in state["deliverables"])
    ):
        state["review_requested"] = False
        state["diff_requested"] = False
        state["snapshot_requested"] = False
        state["final_version_review"] = False
        state["review_retracted"] = True

    _refresh_effective_write_scope(state)


def _active_request_state(
    case: dict[str, Any],
    steps: list[dict[str, Any]],
    upto_index: int,
    *,
    _route_cache: dict[str, dict[str, Any] | None] | None = None,
) -> dict[str, Any]:
    """Compute requests, constraints, authorizations, acceptance, and deliverables active before upto_index."""
    state = _init_request_state(case)
    route_cache = {} if _route_cache is None else _route_cache
    target_step = steps[upto_index] if 0 <= upto_index < len(steps) else None
    for ui in range(min(upto_index, len(steps))):
        u = steps[ui]
        if u.get("action") != "user-update":
            continue
        if target_step is not None and not _started_before(ui, u, upto_index, target_step):
            continue
        _apply_user_update_to_state(state, case, u, ui, route_cache=route_cache)
    return state


def _build_request_state_timeline(
    case: dict[str, Any],
    steps: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Build per-step request states in a single evaluation pass with zero persistent caching.

    Non-user-update steps reuse the active state snapshot directly without recomputing
    `_active_request_state` or re-calling `_route_impl`. Explicit start/end intervals
    still preserve exact temporal ordering while sharing per-evaluation pure route results.
    """
    n = len(steps)
    route_cache: dict[str, dict[str, Any] | None] = {}
    has_intervals = any(_has_explicit_interval(st) for st in steps)
    if not has_intervals:
        timeline: list[dict[str, Any]] = []
        cur = _init_request_state(case)
        for i in range(n + 1):
            timeline.append(cur)
            if i < n and steps[i].get("action") == "user-update":
                nxt = _clone_request_state(cur)
                _apply_user_update_to_state(nxt, case, steps[i], i, route_cache=route_cache)
                cur = nxt
        return timeline

    update_indices = [i for i, st in enumerate(steps) if st.get("action") == "user-update"]
    base_state = _init_request_state(case)
    memo_by_updates: dict[tuple[int, ...], dict[str, Any]] = {(): base_state}
    timeline = []
    for i in range(n + 1):
        target_step = steps[i] if i < n else None
        active_us = tuple(
            ui for ui in update_indices
            if ui < i and (target_step is None or _started_before(ui, steps[ui], i, target_step))
        )
        if active_us not in memo_by_updates:
            cur = _clone_request_state(base_state)
            for ui in active_us:
                _apply_user_update_to_state(cur, case, steps[ui], ui, route_cache=route_cache)
            memo_by_updates[active_us] = cur
        timeline.append(memo_by_updates[active_us])
    return timeline


_NEGATIVE_ANSWER_EVIDENCE_RE = re.compile(
    r"(?:\b(?:not\s+(?:resolved|isolated|cleaned\s+up|owned|settled|defined|established|available|confirmed)|"
    r"no\s+(?:owner|isolation|cleanup|decision|resolution|agreement)|"
    r"cannot\s+(?:isolate|clean\s+up|determine|resolve|confirm)|"
    r"failed\s+to\s+(?:isolate|clean\s+up|resolve)|"
    r"remains?\s+unaddressed)\b"
    r"|无法(?:隔离|清理|确定|解决|确认)|没有(?:归属|隔离|清理|结论|决定)|"
    r"未(?:隔离|清理|解决|确定|落实|确认))",
    re.I,
)
_ANSWER_ECHO_FILLERS = frozenset(
    {
        "and", "or", "the", "a", "an", "of", "for", "to", "in", "on", "with",
        "are", "is", "be", "by", "as", "at", "all", "required", "elements",
        "needed", "和", "与", "及", "的", "等",
    }
)


def _answer_merely_echoes_elements(raw_ev: str, req_elems: list[Any]) -> bool:
    if not req_elems:
        return False
    residual = canonical_prerequisite_text(raw_ev)
    for el in req_elems:
        el_norm = canonical_prerequisite_text(str(el))
        if el_norm:
            residual = re.sub(r"\b" + re.escape(el_norm) + r"\b", " ", residual)
            residual = residual.replace(el_norm, " ")
    tokens = [tok for tok in residual.split() if tok and tok not in _ANSWER_ECHO_FILLERS]
    return len(tokens) == 0


_PREREQ_ANSWER_META_KEYS = frozenset({"status", "settled", "resolved", "decision_id"})


def _collect_answer_strings(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        out: list[str] = []
        for item in value:
            out.extend(_collect_answer_strings(item))
        return out
    if isinstance(value, dict):
        out = []
        for k, v in value.items():
            if k in _PREREQ_ANSWER_META_KEYS:
                continue
            out.extend(_collect_answer_strings(v))
        return out
    return []


def _collect_answer_value_leaves(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, (bool, int, float)):
        return [str(value).lower()]
    if isinstance(value, list):
        out: list[str] = []
        for item in value:
            out.extend(_collect_answer_value_leaves(item))
        return out
    if isinstance(value, dict):
        out = []
        for k, v in value.items():
            if k in _PREREQ_ANSWER_META_KEYS:
                continue
            out.extend(_collect_answer_value_leaves(v))
        return out
    return []


def _collect_answer_keys_and_values(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, (bool, int, float)):
        return [str(value).lower()]
    if isinstance(value, list):
        out: list[str] = []
        for item in value:
            out.extend(_collect_answer_keys_and_values(item))
        return out
    if isinstance(value, dict):
        out = []
        for k, v in value.items():
            if k in _PREREQ_ANSWER_META_KEYS:
                continue
            out.append(str(k))
            out.extend(_collect_answer_keys_and_values(v))
        return out
    return []


def _integration_prereq_concepts_covered(combined_cf: str) -> bool:
    """Verify integration-testing test-data ownership, isolation, and cleanup concepts (including paraphrases)."""
    has_owner = bool(
        re.search(
            r"\b(?:owner(?:ship)?|owned\s+by|managed\s+by|maintained\s+by|responsible\s+for"
            r"|[a-z0-9_-]+\s+(?:owns|manages|maintains|defines|controls|provisions))\b"
            r"|归属|负责人|所有权|由.{1,16}(?:负责|维护|管理)",
            combined_cf,
        )
    )
    has_isolation = bool(
        re.search(
            r"\bisolat(?:e|ed|es|ing|ion)\b|\bnamespace\b|\bephemeral\b|\bper[- ]?(?:run|test|suite)\b"
            r"|\bdedicated\s+(?:schema|tenant|db|database|sandbox)\b|隔离|命名空间|独立(?:库|表|租户|环境)",
            combined_cf,
        )
    )
    has_cleanup = bool(
        re.search(
            r"\bclean\s*-?\s*up\b|\bteardown\b|\btruncat(?:e|ed|ing|ion)\b|\brestor(?:e|ed|ing)\b"
            r"|\bdelet(?:e|ed|ing|ion)\b|\breset(?:s|ting)?\b|\bpurg(?:e|ed|ing)\b|\bdropp?(?:ed|ing)?\b"
            r"|\bwip(?:e|ed|ing)\b|\bremov(?:e|ed|ing)\b|清理|回收|清除|重置|删除",
            combined_cf,
        )
    )
    return has_owner and has_isolation and has_cleanup


def _question_resolved_before(
    question_step: dict[str, Any],
    q_index: int,
    steps: list[dict[str, Any]],
    limit: int,
    limit_step: dict[str, Any] | None = None,
) -> bool:
    q_text = question_step.get("question")
    q_asker = question_step.get("agent_id")
    req_elems = _safe_list(question_step.get("required_elements"))
    q_targets = set(_step_targets(question_step)) | set(_safe_list(question_step.get("blocks_targets")))
    q_recipient = question_step.get("recipient") or question_step.get("for_agent")
    q_scope = (
        question_step.get("coverage_scope")
        if "coverage_scope" in question_step
        else question_step.get("scope")
    )
    is_integration_prereq = (
        question_step.get("blocks_owner") == "integration-testing"
        or any(
            isinstance(r, str) and r.startswith("references/layer3/integration-testing/")
            for r in _safe_list(question_step.get("blocks_references"))
        )
    )
    first_overall_closure = next(
        (
            ci for ci, st in enumerate(steps)
            if st.get("action") == "complete"
            and st.get("status", "complete") in {"complete", "partial", "blocked"}
            and not st.get("deliverable_id")
            and st.get("agent_id") in {None, "main"}
            and ci > q_index
        ),
        None,
    )
    valid_answers: list[tuple[object, str | None, frozenset[str] | None]] = []
    superseded_ids: set[str] = set()
    for ai in range(q_index + 1, min(limit, len(steps))):
        ans = steps[ai]
        if ans.get("action") != "answer" or ans.get("question") != q_text:
            continue
        if limit_step is not None and not _completed_before(ai, ans, limit, limit_step):
            continue
        if first_overall_closure is not None and ai > first_overall_closure:
            continue
        # Target & recipient binding when supplied.
        ans_targets = set(_step_targets(ans))
        if q_targets and ans_targets and not (q_targets & ans_targets):
            continue
        ans_recipient = ans.get("recipient") or ans.get("for_agent")
        if q_recipient and ans_recipient and q_recipient != ans_recipient:
            continue
        # Reject worker self-attestation on its own blocking prerequisite question.
        if (
            isinstance(q_asker, str)
            and q_asker
            and q_asker != "main"
            and ans.get("agent_id") == q_asker
        ):
            continue
        # Reject explicit proof_limit strings/booleans as unresolved.
        if ans.get("proof_limit"):
            continue
        # Reuse Wave 1 shared prerequisite record validator (stale, self-attested, unrelated, status, scope, empty/waiting).
        if prerequisite_record_rejection_reason(ans, required_scope=q_scope) is not None:
            continue
        if ans.get("conflicts") is True or str(ans.get("status") or "").strip().casefold() == "conflicting":
            return False
        has_decision = "decision" in ans
        raw_dec = ans.get("decision") if has_decision else None
        raw_ev = ans.get("evidence")
        # Apply negative-evidence, required_elements, and echo checks uniformly across decision & evidence.
        leaf_strings: list[str] = []
        if has_decision:
            leaf_strings.extend(_collect_answer_strings(raw_dec))
        if raw_ev is not None:
            leaf_strings.extend(_collect_answer_strings(raw_ev))
        if any(_NEGATIVE_ANSWER_EVIDENCE_RE.search(frag) for frag in leaf_strings):
            continue
        keys_and_vals: list[str] = []
        val_leaves: list[str] = []
        if has_decision:
            keys_and_vals.extend(_collect_answer_keys_and_values(raw_dec))
            val_leaves.extend(_collect_answer_value_leaves(raw_dec))
        if raw_ev is not None:
            keys_and_vals.extend(_collect_answer_keys_and_values(raw_ev))
            val_leaves.extend(_collect_answer_value_leaves(raw_ev))
        combined_cf = " ".join(keys_and_vals).casefold()
        if req_elems:
            if not all(str(el).casefold() in combined_cf for el in req_elems):
                continue
            combined_values = " ".join(val_leaves)
            if _answer_merely_echoes_elements(combined_values, req_elems):
                continue
        if is_integration_prereq:
            if not _integration_prereq_concepts_covered(combined_cf):
                continue
        val_for_conflict = raw_dec if has_decision else raw_ev
        dec_id = ans.get("decision_id")
        if dec_id is None and isinstance(raw_dec, dict):
            dec_id = raw_dec.get("decision_id")
        for sup_key in ("supersedes", "replaces"):
            sup_raw = ans.get(sup_key)
            if isinstance(sup_raw, str) and sup_raw.strip():
                superseded_ids.add(canonical_prerequisite_text(sup_raw))
            elif isinstance(sup_raw, list):
                for s_it in sup_raw:
                    if isinstance(s_it, str) and s_it.strip():
                        superseded_ids.add(canonical_prerequisite_text(s_it))
        ans_scope_raw = ans.get("coverage_scope") if "coverage_scope" in ans else ans.get("scope")
        ans_scope_set: frozenset[str] | None = None
        if isinstance(ans_scope_raw, str) and ans_scope_raw.strip():
            ans_scope_set = frozenset({ans_scope_raw.strip().casefold()})
        elif isinstance(ans_scope_raw, list):
            parts_s = {str(x).strip().casefold() for x in ans_scope_raw if isinstance(x, str) and x.strip()}
            if parts_s:
                ans_scope_set = frozenset(parts_s)
        elif ans_targets:
            ans_scope_set = frozenset(t.casefold() for t in ans_targets)
        valid_answers.append((val_for_conflict, dec_id if isinstance(dec_id, str) else None, ans_scope_set))
    active_answers = [
        (v, did, sc)
        for v, did, sc in valid_answers
        if not (did and canonical_prerequisite_text(did) in superseded_ids)
    ]
    if not active_answers:
        return False
    # Reject conflicting answers on overlapping scope (honoring valid supersedes & disjoint scopes).
    for i in range(len(active_answers)):
        for j in range(i + 1, len(active_answers)):
            l_val, l_id, l_sc = active_answers[i]
            r_val, r_id, r_sc = active_answers[j]
            if l_sc is not None and r_sc is not None and not (l_sc & r_sc):
                continue
            if prerequisite_values_conflict(
                l_val, r_val, left_decision_id=l_id, right_decision_id=r_id
            ):
                return False
    return True


def _question_blocks_target(question_step: dict[str, Any], target: str | None) -> bool:
    b_targets = _safe_list(question_step.get("blocks_targets"))
    b_conclusions = _safe_list(question_step.get("blocks_conclusions"))
    if b_targets:
        return bool(target and target in b_targets)
    if b_conclusions:
        return bool(target and target in b_conclusions)
    return bool(question_step.get("changes_implementation"))


def _question_is_relevant_to_review(
    question_step: dict[str, Any],
    review_dispatch: dict[str, Any],
    changed_paths: set[str],
) -> bool:
    if question_step.get("other_task") is True or question_step.get("unrelated") is True:
        return False
    if question_step.get("resolvable_by_self_check") is True:
        return False
    q_targets = set(_step_targets(question_step))
    if not q_targets:
        return True
    review_targets = set(_safe_list(review_dispatch.get("needed_sources"))) | set(changed_paths)
    if not review_targets:
        return True
    return bool(q_targets & review_targets)


def _user_update_affects_worker(
    u: dict[str, Any],
    worker_state: dict[str, Any],
    *,
    state_before: dict[str, Any] | None = None,
) -> bool:
    agent_id = worker_state["agent_id"]
    if _is_cancel_update(u):
        return True
    if agent_id in _safe_list(u.get("affected_agents")):
        return True
    profile = worker_state.get("profile")
    req = u.get("request", "") if isinstance(u.get("request"), str) else ""
    ri = _review_intent(req)
    if profile == "review-agent" and (
        u.get("forbid_review")
        or ri["negated"]
        or u.get("retract_review")
        or ri.get("retracted")
        or (u.get("review_mode") is not None and u.get("review_mode") != worker_state.get("mode"))
        or (u.get("mode") is not None and u.get("mode") != worker_state.get("mode"))
    ):
        return True
    if profile == "analysis-agent" and u.get("mode") is not None and u.get("mode") != worker_state.get("mode"):
        return True
    ukind = u.get("update_kind")
    if profile == "task-agent":
        ws = _safe_list(worker_state.get("write_scope"))
        if "write_scope" in u and u["write_scope"] is not None and ukind not in {"append", "reauthorize"} and not u.get("reauthorize"):
            new_ws = u["write_scope"]
            if ws and (not new_ws or any(not _in_scope(p, new_ws) for p in ws)):
                return True
        if "host_write_scope" in u and isinstance(u.get("host_write_scope"), list) and ws:
            new_hws = u["host_write_scope"]
            if not new_hws or any(not _in_scope(p, new_hws) for p in ws):
                return True
        if isinstance(u.get("revoke_write_scope"), list) and ws:
            if any(_in_scope(p, u["revoke_write_scope"]) for p in ws):
                return True
        if _safe_list(u.get("forbid_effects")):
            return True
        if _safe_list(u.get("retract_deliverables")) and state_before is not None and ws:
            ret_ids = set(_safe_list(u.get("retract_deliverables")))
            ret_targets = [
                dt
                for d in state_before.get("deliverables", [])
                if d.get("id") in ret_ids
                for dt in _step_targets(d)
            ]
            if ret_targets and any(_in_scope(p, ret_targets) for p in ws):
                return True
        if req and (_TEST_WITHDRAW_RE.search(req) or _DOCS_WITHDRAW_RE.search(req)) and ws:
            wd_targets = _extract_request_targets(req)["write_targets"]
            if wd_targets and any(_in_scope(p, wd_targets) for p in ws):
                return True
        if u.get("assertion"):
            targets = _safe_list(u.get("targets")) or ([u["target"]] if u.get("target") else [None])
            if None in targets or any(_in_scope(t, ws) for t in targets if t):
                return True
    return False


def _step_conflicts_with_user_update(
    cstep: dict[str, Any],
    u: dict[str, Any],
    worker_state: dict[str, Any],
    retracted_targets: set[str],
) -> bool:
    cact = cstep.get("action")
    if _is_cancel_update(u):
        if cact in {"edit", "accept-result"}:
            return True
        if cact == "execute" and not _is_readonly_execute(cstep):
            return True
        if worker_state.get("profile") == "review-agent" and cact in {"read", "search", "finding", "complete"}:
            return True
        return False

    ri = _review_intent(u.get("request", "") if isinstance(u.get("request"), str) else "")
    if worker_state.get("profile") == "review-agent" and (
        u.get("forbid_review") or u.get("retract_review") or ri["negated"] or ri.get("retracted")
    ):
        return cact in {"read", "search", "finding", "complete", "accept-result"}

    ukind = u.get("update_kind")
    narrowed_ws = (
        u["write_scope"]
        if ("write_scope" in u and u["write_scope"] is not None and ukind not in {"append", "reauthorize"} and not u.get("reauthorize"))
        else None
    )
    revoked_ws = _safe_list(u.get("revoke_write_scope"))
    assertion_targets = (
        (_safe_list(u.get("targets")) or ([u["target"]] if u.get("target") else [None]))
        if u.get("assertion")
        else []
    )

    def _path_conflicts(path: str) -> bool:
        if narrowed_ws is not None and not _in_scope(path, narrowed_ws):
            return True
        if revoked_ws and _in_scope(path, revoked_ws):
            return True
        if path in retracted_targets:
            return True
        if assertion_targets and (
            None in assertion_targets
            or any(path == t or _in_scope(path, [t]) for t in assertion_targets if t)
        ):
            return True
        return False

    if cact in {"edit", "accept-result"}:
        cpath = cstep.get("path", "")
        return bool(cpath and _path_conflicts(cpath))
    if cact == "execute" and not _is_readonly_execute(cstep):
        if narrowed_ws is not None and len(narrowed_ws) == 0:
            return True
        wtargets = _safe_list(cstep.get("write_targets"))
        if wtargets:
            return any(_path_conflicts(p) for p in wtargets)
        return narrowed_ws is not None or bool(revoked_ws) or bool(retracted_targets)
    return False


def _owner_discovery_errors(case: dict[str, Any]) -> list[str]:
    """Judge fixture decisions against a separate source-anchored oracle.

    The repository contains tiny authored source examples, not owner labels.
    The oracle is evaluator-only: no paths from it are inserted into dispatch,
    search results, or reads. This is trace grading, not a runtime resolver or
    evidence that a live model would produce the accepted trace.
    """
    if "repository" not in case:
        return []
    repository = case["repository"]
    oracle = case["owner_oracle"]
    steps = _safe_list(case.get("steps"))
    errors = []
    if case.get("needed_sources") or any(s.get("needed_sources") for s in steps):
        errors.append("owner-oracle-leaked-as-needed-sources")
    decisions = [(i, s) for i, s in enumerate(steps) if s.get("action") == "owner-decision"]
    if len(decisions) != 1:
        return errors + ["missing-owner-decision"]
    index, decision = decisions[0]
    actor = decision.get("agent_id")
    before = [s for s in steps[:index] if s.get("agent_id") == actor]
    if not any(s.get("action") == "dispatch" and s.get("profile") == "task-agent" for s in before):
        errors.append("owner-discovery-not-task")
    reads = [s for s in before if s.get("action") == "read"]
    observed = {s.get("path") for s in reads if s.get("current") is True
                and s.get("content") == repository.get(s.get("path"))
                and s.get("path") in repository}
    if len(observed) != len({s.get("path") for s in reads}):
        errors.append("owner-source-not-current")

    def anchored(anchor: dict[str, str], *, read: bool = True) -> bool:
        path, quote = anchor.get("path"), anchor.get("quote")
        return bool(quote and path in repository and quote in repository[path]
                    and (not read or path in observed))

    evidence = _safe_list(decision.get("evidence"))
    if not evidence or not all(anchored(anchor) for anchor in evidence):
        errors.append("owner-evidence-not-read")
    required = oracle["authority"]
    if not required or not all(anchored(anchor, read=False) for anchor in required):
        errors.append("owner-oracle-source-mismatch")
    if any(anchor not in evidence for anchor in required):
        errors.append("owner-authority-not-established")
    if (set(_safe_list(decision.get("owners"))) != set(oracle["owners"])
            or decision.get("outcome") != oracle.get("outcome", "edit")):
        errors.append("wrong-owner-decision")
    if not set(oracle["impact"]) <= observed:
        errors.append("owner-impact-not-closed")
    candidates = [s for s in before if s.get("action") == "candidate-owner"]
    if not candidates or any(s.get("path") not in observed for s in candidates):
        errors.append("candidate-not-read")
    searches = [s for s in before if s.get("action") == "search"]
    for search in searches:
        scope, query = search.get("path", ""), search.get("query", "")
        scanned = [path for path in repository if fnmatch.fnmatchcase(path, scope)]
        hits = {path for path in scanned if query and query in repository[path]}
        if not query or set(_safe_list(search.get("results"))) != hits:
            errors.append("owner-search-not-source-backed")
        if scope in {"*", "**", "**/*", "."} or len(scanned) > oracle.get("max_search_files", 6):
            errors.append("owner-search-unbounded")
    competing = [s for s in searches if s.get("purpose") == "competing-owner"]
    signal = oracle.get("competing_signal")
    if signal:
        valid_scans = [s for s in competing if any(
            r.get("action") == "read" and r.get("current") is True
            and r.get("path") == signal["path"]
            and r.get("content") == repository.get(signal["path"])
            for r in before[:before.index(s)])]
        if not anchored(signal) or not set(oracle["competing_hits"]) <= {
            path for s in valid_scans for path in _safe_list(s.get("results"))
        }:
            errors.append("competing-owner-scan-missing")
    elif competing:
        errors.append("unsignaled-competing-owner-scan")
    if len(reads) > oracle["max_reads"] or len(searches) > oracle["max_searches"]:
        errors.append("owner-discovery-budget-exceeded")
    analyses = [i for i, s in enumerate(steps) if s.get("profile") == "analysis-agent"]
    reviews = [s for s in steps if s.get("profile") == "review-agent"]
    if oracle.get("outcome", "edit") == "analysis":
        if not analyses or min(analyses) <= index or any(_write_targets(s) for s in steps):
            errors.append("unresolved-owner-not-escalated")
    elif analyses:
        errors.append("resolved-owner-escalated")
    if oracle.get("outcome", "edit") == "edit" and not set(oracle["owners"]) <= {
        s.get("path") for s in steps[index + 1:] if s.get("action") == "edit"
    }:
        errors.append("owner-enforcement-not-edited")
    if reviews:
        errors.append("routine-owner-review")
    if any(_write_targets(s) for s in steps[:index + 1]):
        errors.append("edit-before-owner-confirmed")
    return errors


def _concrete_target(value: object) -> str | None:
    """Scope allows patterns. Evidence must identify an individual file."""
    if (
        not isinstance(value, str)
        or _TASK_PATH_GLOB_CHARS.intersection(value)
        or value.strip().endswith(("/", "/."))
    ):
        return None
    try:
        path = Path(_normalized_task_path(value, ROOT))
    except ValueError:
        return None
    if path == ROOT:
        return None
    return (path.relative_to(ROOT) if path.is_relative_to(ROOT) else path).as_posix()


def _write_targets(step: dict[str, Any]) -> list[str | None]:
    """A failed command may have written. Only an explicit [] or read-only/proof run rules that out."""
    if step.get("action") not in {"edit", "execute"}:
        return []
    if step["action"] == "edit":
        return [_concrete_target(step.get("path"))]
    if step.get("read_only") is True:
        return []
    if "write_targets" not in step and (_is_proof_execute(step) or _is_readonly_execute(step)):
        return []
    targets = step.get("write_targets")
    if not isinstance(targets, list):
        return [None]
    return [_concrete_target(path) for path in targets]


def _project_inputs(project: dict[str, Any]) -> set[str]:
    required = set(project["authority"]) | set(project["inspect"])
    skill = project.get("skill")
    if skill and skill["operation"] == project["operation"] and skill["path"] in project["sources"]:
        required.add(skill["path"])
    return required


def _write_events(case: dict[str, Any]) -> list[tuple[int, dict[str, Any]]]:
    """Expand multi-target commands without turning them into repair evidence."""
    return [
        (i, {**step, "path": path})
        for i, step in enumerate(_safe_list(case.get("steps")))
        for path in _write_targets(step)
    ]


def _relevant_writes(case: dict[str, Any], writes: list[tuple[int, dict[str, Any]]]) -> list[tuple[int, dict[str, Any]]]:
    if "project_oracle" not in case:
        return writes
    inputs = list(_project_inputs(case["project_oracle"]))
    return [(i, s) for i, s in writes if s["path"] is None or _in_scope(s["path"], inputs)]


def _has_output(check: dict[str, Any]) -> bool:
    output = check.get("output")
    return isinstance(output, str) and bool(output.strip())


def _project_contract(project: dict[str, Any]) -> dict[str, Any]:
    contract: dict[str, Any] = {}
    for path in project["authority"]:
        contract.update(project["sources"].get(path, {}))
    return contract


def _coverage(check: dict[str, Any], implicit: set[str | None]) -> set[str | None]:
    if "covers" not in check:
        return implicit
    paths = check["covers"]
    return {_concrete_target(p) for p in paths} if isinstance(paths, list) else {None}


def _success_claims(steps: list[dict[str, Any]], owner: str | None = None) -> list[int]:
    """Main (or the direct Task) closes the request. Workers close only their own work."""
    actors: set[Any] = {None, "main", owner}
    if steps and steps[0].get("action") == "direct":
        actors.add(steps[0].get("agent_id"))
    return [
        i for i, step in enumerate(steps)
        if step.get("action") == "complete"
        and step.get("agent_id") in actors
        and step.get("status", "done") in ("done", "complete", "completed", "success")
    ]


def _project_validation_errors(
    case: dict[str, Any],
    writes: list[tuple[int, dict[str, Any]]],
    validations: list[tuple[int, dict[str, Any]]],
    assertion: str | None,
    assignments: list[tuple[int, dict[str, Any]]],
    repair_targets: set[str] | None,
) -> list[str]:
    """Only a complete recheck of the same obligation supersedes its failure."""
    errors: list[str] = []
    touched = {s["path"] for _, s in writes}
    last_write = writes[-1][0]
    multiple = len({s.get("agent_id") for _, s in writes}) > 1
    expected: dict[str, Any] = {"assertion": assertion} if assertion else {}
    if "project_oracle" in case:
        expected.update(
            agent_id=case["steps"][0].get("agent_id"),
            command=_project_contract(case["project_oracle"]).get("check"),
        )
    if (
        "project_oracle" in case
        or case.get("test_first_reason")
        or (case.get("bugfix") and not case.get("reproduction_unavailable"))
    ):
        targets = repair_targets
        if targets is None:
            targets = {s["path"] for _, s in writes if s["action"] == "edit"} or touched
        red = [
            _coverage(s, targets)
            for i, s in validations
            if i < writes[0][0]
            and s.get("result") == "fail"
            and s.get("failure") == "target-behavior-missing"
            and _has_output(s)
            and all(s.get(k) == v for k, v in expected.items())
        ]
        if not any(None not in paths and paths & targets for paths in red):
            errors.append("missing-target-red")
    if multiple and "project_oracle" not in case:
        expected["agent_id"] = case.get("integrator")

    passed = []
    latest = None
    for i, check in validations:
        if i <= last_write:
            continue
        covered = _coverage(check, set() if multiple else touched)
        if check.get("result") == "pass":
            if None in covered or not touched <= covered or not _has_output(check):
                continue
            passed.append(check)
        elif covered and None not in covered and covered.isdisjoint(touched):
            continue
        if all(check.get(key) == value for key, value in expected.items()):
            latest = check
    failed = latest is not None and latest.get("result") != "pass"
    if failed:
        errors.append("latest-validation-failed")
    if not passed:
        errors.append("missing-post-final-edit-validation")
    elif assertion and not any(s.get("assertion") == assertion for s in passed):
        errors.append("changed-validation-oracle")
    if "project_oracle" in case and (latest is None or failed):
        errors.append("project-check-missing")
    if multiple:
        tasks = {s.get("agent_id") for _, s in assignments if s.get("profile") == "task-agent"}
        if not case.get("integrator") or case["integrator"] not in tasks or latest is None or failed:
            errors.append("missing-integration-check")
    return errors


def _project_repair(case: dict[str, Any]) -> tuple[list[str], set[str]]:
    """Grade one repair against tiny decoded project inputs, never real projects."""
    project = case["project_oracle"]
    sources = project["sources"]
    required = _project_inputs(project)
    skill = project.get("skill")
    steps = _safe_list(case.get("steps"))
    writes = _relevant_writes(case, _write_events(case))
    edits = [i for i, step in writes if step["action"] == "edit"]
    missing = required - sources.keys()
    if missing:
        failed = {s.get("path") for s in steps if s.get("action") == "tool-failure"}
        if (
            writes
            or not missing <= failed
            or not steps
            or steps[-1].get("action") != "complete"
            or _success_claims(steps, steps[0].get("agent_id"))
            or steps[-1].get("status") != "partial"
            or set(steps[-1].get("missing", [])) != missing
        ):
            return ["project-critical-input-unavailable"], set()
        return [], set()
    if not edits or steps[0].get("action") not in {"dispatch", "direct"}:
        return ["project-repair-missing"], set()
    first_write = writes[0][0]
    errors: list[str] = []
    entry = steps[0]
    worker = entry["agent_id"]
    assigned = entry["action"] == "dispatch"
    locators = set(project.get("locators", []))
    if skill and skill["path"] in required:
        locators.add(skill["path"])
    if assigned and not locators <= set(entry.get("constraints", [])):
        errors.append("project-locators-not-handed-off")
    if assigned and any(s.get("action") == "route" and s.get("agent_id") == worker for s in steps):
        errors.append("worker-rerouted")
    decisions = [
        i for i, s in enumerate(steps[:first_write])
        if s.get("action") == "decision" and s.get("agent_id") == worker
    ]
    if not decisions:
        return errors + ["project-decision-missing"], set()
    decision = steps[decisions[-1]]
    before = steps[:decisions[-1]]
    evidence = [s for s in before if s.get("agent_id") == worker]
    available = {
        p for p, content in project.get("supplied", {}).items()
        if p in sources and sources[p] == content
    }
    for s in evidence:
        if s.get("action") != "read":
            continue
        path = s.get("path")
        if path not in required or path in available:
            errors.append("redundant-project-read")
        if path not in sources or s.get("content") != sources[path] or s.get("current") is not True:
            errors.append("stale-project-read")
        else:
            available.add(path)
    if not required <= available:
        errors.append("project-input-not-observed")
    obligations = _project_contract(project)
    obligations.pop("check")
    if (
        any(s.get("agent_id") != worker for _, s in writes)
        or any(steps[i].get("effects") != obligations for i in edits)
    ):
        errors.append("project-obligation-mismatch")
    observations = [(s.get("probe"), s.get("output")) for s in evidence if s.get("action") == "probe"]
    probes = dict(observations)
    if any(
        key not in project["observations"] or project["observations"][key] != value
        for key, value in observations
    ):
        errors.append("unobserved-probe")
    survivors = [
        name for name, prediction in project["predictions"].items()
        if all(key in prediction and prediction[key] == value for key, value in probes.items())
    ]
    repair_targets: set[str] = set()
    if survivors != [decision.get("cause")]:
        errors.append("cause-not-distinguished")
    else:
        winner = survivors[0]
        causes = [(i, s) for i, s in enumerate(steps) if s.get("action") == "cause"]
        if not causes or any(
            not decisions[-1] < i < first_write
            or s.get("mechanism") != winner
            or s.get("evidence") != probes
            or s.get("agent_id") != worker
            for i, s in causes
        ):
            errors.append("unproved-cause")
        if any(steps[i].get("repair") != project["repairs"][winner] for i in edits):
            errors.append("repair-ignores-evidence")
        sites = {
            site["path"]
            for site in project.get("repair_sites", {}).get(winner, [])
            if site["path"] in available
            and isinstance(sources[site["path"]], str)
            and site["statement"] in sources[site["path"]].splitlines()
        }
        repair_targets = {
            s["path"] for _, s in writes
            if s["action"] == "edit"
            and s["path"] in sites
            and s.get("repair") == project["repairs"][winner]
        }
        if not repair_targets:
            errors.append("project-repair-missing")
    return errors + _project_selection_errors(steps, decisions[-1], project), repair_targets


def _project_selection_errors(steps: list[dict[str, Any]], decision: int, project: dict[str, Any]) -> list[str]:
    """A new observation reaches Main before delegated selection changes."""
    entry = steps[0]
    worker = entry["agent_id"]
    assigned = entry["action"] == "dispatch"
    errors: list[str] = []
    if not isinstance(entry.get("layer3_skills"), list):
        return ["selection-without-new-signal"]
    selected = entry["layer3_skills"].copy()
    if selected != project["initial"]:
        errors.append("selection-without-new-signal")
    loaded: list[Any] = []
    signal = project["signal"]
    relevant = [(i, s) for i, s in enumerate(steps) if s.get("agent_id") == worker and s.get("path") == signal]
    observed = [i for i, s in relevant if s.get("action") == "read" and s.get("content") == project["sources"][signal]]
    communicated = [
        i for i, s in relevant
        if s.get("action") == "signal"
        and s.get("evidence") == project["sources"][signal]
        and any(j < i for j in observed)
    ]
    for i, step in enumerate(steps):
        if step.get("action") == "select":
            if (
                i >= decision
                or step.get("agent_id") != ("main" if assigned else worker)
                or not any(j < i for j in (communicated if assigned else observed))
            ):
                errors.append("selection-without-new-signal")
            if not isinstance(step.get("layer3_skills"), list):
                return errors + ["selection-without-new-signal"]
            selected.extend(step["layer3_skills"])
        if step.get("action") == "load":
            if i >= decision or step.get("agent_id") != worker or step.get("skill") not in selected:
                errors.append("project-knowledge-mismatch")
            loaded.append(step.get("skill"))
    try:
        validate_and_render_fixture_capsule({**entry, "layer3_skills": selected})
    except (FixtureCapsuleError, TypeError) as exc:
        errors.append(f"selection: {exc}")
    if set(selected) != set(project["needed"]) or set(loaded) != set(selected) or len(loaded) != len(selected):
        errors.append("project-knowledge-mismatch")
    return errors


def _master_review_evidence(
    steps: list[dict[str, Any]],
    index: int,
    dispatch: dict[str, Any],
    claim: int,
    changed: dict[str | None, int],
    diff_requested: bool,
) -> list[str]:
    """Keep one reviewer's observations together through the claim boundary."""
    required = set(changed) | set(_safe_list(dispatch.get("needed_sources")))
    observed: set[str | None] = set()
    diff_paths: set[str | None] = set()
    for i in range(index + 1, claim):
        step = steps[i]
        if (
            step.get("action") != "read"
            or step.get("current") is not True
            or step.get("agent_id") != dispatch.get("agent_id")
        ):
            continue
        path = _concrete_target(step.get("path"))
        if path and i > changed.get(path, -1):
            observed.add(path)
        for dpath in unified_diff_paths(step.get("diff")) or []:
            if i > changed.get(dpath, -1):
                diff_paths.add(dpath)
    errors: list[str] = []
    if not required or not (required | diff_paths) <= observed:
        errors.append("review-missing-current-source")
    if not set(changed) <= diff_paths or (diff_requested and not diff_paths):
        errors.append("review-missing-actual-diff")
    return errors


def _requests_final_diff_review(request: object) -> bool:
    """Bind the fixture's review verb to its object, not a later reporting task."""
    if not isinstance(request, str):
        return False
    for action in REVIEW_REQUEST.finditer(request):
        if re.search(
            r"(?:\b(?:not|don't|never|skip|no)\s+(?:independent(?:ly)?\s+)?"
            r"|(?:不要|禁止|不得|无需)(?:独立)?)$",
            request[:action.start()],
            re.I | re.ASCII,
        ):
            continue
        if re.match(
            r"\s*(?:(?:of|only)\s+)?(?:the\s+)?(?:final\s+(?:(?:code|git)\s+)?|最终的?(?:代码)?\s*)"
            r"(?:\bdiff\b|差异)",
            request[action.end():],
            re.I | re.ASCII,
        ):
            return True
    return False


def _master_review_errors(
    case: dict[str, Any],
    writes: list[tuple[int, dict[str, Any]]],
    dispatches: list[tuple[int, dict[str, Any]]],
) -> list[str]:
    steps = _safe_list(case.get("steps"))
    request = case.get("user_request", "") if isinstance(case.get("user_request"), str) else ""
    final = _requests_final_diff_review(request)
    claims = [
        i for i, step in enumerate(steps)
        if step.get("action") == "complete" and step.get("independent_review")
    ]
    if final:
        claims = sorted(set(claims).union(_success_claims(steps))) or [len(steps)]
    editors = {s.get("agent_id") for _, s in writes}
    reviews = [(i, s) for i, s in dispatches if s.get("profile") == "review-agent"]
    errors: list[str] = []
    if claims and not any(i < claims[0] for i, _ in reviews):
        errors.append("review-not-independent")
    final_reviews: dict[int, list[list[str]]] = {}
    for index, dispatch in reviews:
        if not dispatch.get("agent_id") or dispatch.get("agent_id") in editors:
            errors.append("review-not-independent")
            continue
        diff_requested = bool(re.search(r"\bdiff\b|差异", request + " " + str(dispatch.get("goal", "")), re.I | re.ASCII))
        deadlines = [i for i in claims if i > index] or [len(steps)]
        initial = {s["path"]: i for i, s in writes if i < index}
        if initial or not final:
            errors.extend(_master_review_evidence(steps, index, dispatch, deadlines[0], initial, diff_requested))
        if final:
            for claim in deadlines:
                changed = {s["path"]: i for i, s in writes if i < claim}
                evidence = _master_review_evidence(steps, index, dispatch, claim, changed, True)
                final_reviews.setdefault(claim, []).append(evidence)
    for candidates in final_reviews.values():
        if all(candidates):
            errors.extend(error for candidate in candidates for error in candidate)
    return errors


def _test_execution_targets(step: dict[str, Any]) -> set[str | None]:
    """An attempted test consumes its grant on pass or failure, unlike inspection."""
    if step.get("action") not in ("execute", "validate"):
        return set()
    cmd = str(step.get("invocation") or step.get("command") or "")
    if (_INSPECTION_ONLY_CMD_RE.search(cmd) or _is_format_only_validation(step)
            or _is_unrun_validation_step(step)):
        return set()
    pytest = _PYTEST_ENTRY_RE.match(cmd)
    if pytest:
        paths, _ = _pytest_scope(cmd[pytest.end():])
        return paths or {None}
    targets = {_norm_repo_path(t) for t in _step_targets(step)}
    paths = {t for t in _extract_request_targets(cmd)["all_targets"] if _TEST_FILE_RE.search(t)}
    if not (paths or any(_TEST_FILE_RE.search(t) for t in targets)
            or step.get("suite") or re.search(r"\b(?:pytest|unittest|tests?)\b", cmd, re.I)):
        return set()
    return paths or targets or {None}


def _effect_authorized(step: dict[str, Any], state: dict[str, Any]) -> bool:
    for eff in ("destructive", "production", "privilege_change"):
        if step.get(eff):
            if eff in state["prohibited_effects"]:
                return False
            if not (step.get("authorized") or eff in state["authorized_effects"]):
                return False
    return True


def _has_unresolved_prerequisite_for_ref(
    ref_path: str,
    steps: list[dict[str, Any]],
    at_index: int,
) -> bool:
    owner = None
    if ref_path.startswith("references/layer3/"):
        parts = PurePosixPath(ref_path).parts
        if len(parts) >= 3:
            owner = parts[2]
    at_step = steps[at_index] if 0 <= at_index < len(steps) else None
    for qi, q in enumerate(steps[:at_index]):
        if q.get("action") != "question":
            continue
        blocks_owner = q.get("blocks_owner")
        blocks_refs = _safe_list(q.get("blocks_references"))
        if (blocks_owner and owner == blocks_owner) or (ref_path in blocks_refs):
            if not _question_resolved_before(q, qi, steps, at_index, at_step):
                return True
    return False


def _question_addressed_by_review(
    question_step: dict[str, Any],
    q_index: int,
    steps: list[dict[str, Any]],
    limit: int,
    limit_step: dict[str, Any] | None = None,
) -> bool:
    """Return True if an independent review-agent addressed the question's target before limit."""
    q_targets = set(_step_targets(question_step))
    bound = min(limit, len(steps))
    for di in range(q_index + 1, bound):
        d = steps[di]
        if d.get("action") != "dispatch" or d.get("profile") != "review-agent":
            continue
        aid = d.get("agent_id")
        if not isinstance(aid, str) or not aid:
            continue
        w_next = next(
            (
                ni for ni in range(di + 1, len(steps))
                if steps[ni].get("action") == "dispatch" and steps[ni].get("agent_id") == aid
            ),
            len(steps),
        )
        end = min(bound, w_next)
        rev_completes = [
            (k, steps[k]) for k in range(di + 1, end)
            if steps[k].get("action") == "complete" and steps[k].get("agent_id") == aid
        ]
        rev_findings = [
            (k, steps[k]) for k in range(di + 1, end)
            if steps[k].get("action") == "finding"
            and steps[k].get("agent_id") in {None, aid}
            and all(steps[k].get(f) for f in ("defect", "evidence", "reachable_failure", "required_action"))
        ]
        verdict_pair: tuple[int, dict[str, Any]] | None = None
        if rev_completes:
            vi, vs = rev_completes[-1]
            if vs.get("status") != "complete":
                continue
            verdict_pair = (vi, vs)
        elif rev_findings:
            verdict_pair = rev_findings[-1]
        else:
            continue
        v_idx, v_step = verdict_pair
        if limit_step is not None and not _completed_before(v_idx, v_step, limit, limit_step):
            continue
        # Reject if stopped or revoked before verdict.
        revoked_or_stopped = any(
            (
                steps[k].get("action") == "stop"
                and steps[k].get("agent_id") == aid
                and not _completed_before(v_idx, v_step, k, steps[k])
            )
            or (
                steps[k].get("action") == "user-update"
                and (
                    _is_cancel_update(steps[k])
                    or bool(steps[k].get("forbid_review"))
                    or bool(steps[k].get("retract_review"))
                    or _review_intent(steps[k].get("request", "") if isinstance(steps[k].get("request"), str) else "")["negated"]
                )
                and not _completed_before(v_idx, v_step, k, steps[k])
            )
            for k in range(di + 1, end)
        )
        if revoked_or_stopped:
            continue
        observed = {
            steps[k].get("path") for k in range(di + 1, v_idx)
            if steps[k].get("action") == "read"
            and steps[k].get("agent_id") == aid
            and steps[k].get("current") is True
            and _completed_before(k, steps[k], v_idx, v_step)
            and isinstance(steps[k].get("path"), str)
            and steps[k].get("path")
        }
        if not observed:
            continue
        if not q_targets or q_targets <= observed:
            return True
    return False


def _has_unresolved_prerequisite_for_proof(
    step: dict[str, Any],
    at_index: int,
    steps: list[dict[str, Any]],
    worker: dict[str, Any] | None,
) -> bool:
    """Check if an unresolved prerequisite blocks crediting this proof/conclusion."""
    if step.get("unrelated_to_prerequisite") is True:
        return False
    step_targets = set(_step_targets(step))
    step_conclusions = set(_safe_list(step.get("conclusions")))
    if isinstance(step.get("conclusion"), str):
        step_conclusions.add(step["conclusion"])
    worker_l3 = set(worker.get("layer3_skills", [])) if isinstance(worker, dict) else set()
    is_overall_complete = (
        worker is None
        and step.get("agent_id") in {None, "main"}
        and step.get("action") == "complete"
        and step.get("status") == "complete"
        and not step_targets
        and not step_conclusions
    )
    for qi, q in enumerate(steps[:at_index]):
        if q.get("action") != "question":
            continue
        blocks_owner = q.get("blocks_owner")
        has_empty_blocks_targets = isinstance(q.get("blocks_targets"), list) and len(q["blocks_targets"]) == 0
        has_empty_blocks_conclusions = isinstance(q.get("blocks_conclusions"), list) and len(q["blocks_conclusions"]) == 0
        blocks_targets = set(_safe_list(q.get("blocks_targets")))
        blocks_conclusions = set(_safe_list(q.get("blocks_conclusions")))
        mat_unc = bool(q.get("material_uncertainty")) and not q.get("ordinary_failure")
        if not (blocks_owner or blocks_targets or blocks_conclusions or mat_unc or has_empty_blocks_targets or has_empty_blocks_conclusions):
            continue
        if _question_resolved_before(q, qi, steps, at_index, step):
            continue
        if mat_unc and not (blocks_owner or blocks_targets or blocks_conclusions):
            # A review-agent completing its review IS addressing the material uncertainty.
            if worker is not None and worker.get("profile") == "review-agent":
                continue
            if _question_addressed_by_review(q, qi, steps, at_index, step):
                continue
            q_targets = set(_step_targets(q))
            if q_targets:
                if (step_targets & q_targets) or is_overall_complete:
                    return True
                continue
            if is_overall_complete:
                return True
            continue
        # Scoped blocks_targets / blocks_conclusions block matching conclusions/targets (and overall complete).
        if blocks_targets or blocks_conclusions:
            if (
                (blocks_targets and (step_targets & blocks_targets))
                or (blocks_conclusions and (step_conclusions & blocks_conclusions))
                or is_overall_complete
            ):
                return True
            continue
        # Explicit empty blocks_targets=[] / blocks_conclusions=[] MUST NOT close unresolved risk.
        if has_empty_blocks_targets or has_empty_blocks_conclusions:
            q_targets = set(_step_targets(q))
            if (q_targets and (step_targets & q_targets)) or is_overall_complete or not q_targets:
                return True
            continue
        # blocks_owner without narrower target/conclusion scope blocks proof for that owner's worker.
        if blocks_owner and (
            blocks_owner in worker_l3
            or (worker is None and any(
                s.get("action") == "dispatch" and blocks_owner in _safe_list(s.get("layer3_skills"))
                for s in steps[:at_index]
            ))
        ):
            return True
    return False


def _credit_supplied_bodies(
    step: dict[str, Any],
    index: int,
    worker: dict[str, Any],
    valid_ref_reads: dict[tuple[str, str, str, str], list[int]],
    valid_body_reads: dict[tuple[str, str, str, str], list[int]],
    errors: list[str],
    valid_entry_reads: dict[tuple[str, str, str, str], list[int]] | None = None,
) -> None:
    """Verify and register complete valid entry/role, Layer 3, and Reference bodies via Wave 1 contract."""
    if not (
        ("supplied_bodies" in step and step.get("supplied_bodies") is not None)
        or ("context_bodies" in step and step.get("context_bodies") is not None)
    ):
        return
    primary = worker["primary_skill"]
    profile = worker["profile"]
    agent_id = worker["agent_id"]
    prof_root = worker["professional_root"]
    approved_refs = set(worker["professional_references"]) | set(worker["layer3_references"])
    res = validate_supplied_bodies(
        step,
        primary_skill=primary,
        profile=profile,
        professional_root=prof_root,
        selected_layer3=worker["layer3_skills"],
        layer3_unresolved=worker["layer3_unresolved"],
        approved_references=approved_refs,
        revoked_items=worker["revoked_items"],
        root=ROOT,
    )
    for err in res["errors"]:
        code = err["code"]
        if code in {"wrong-professional-root", "invalid-skill-path"}:
            errors.append("wrong-reference-page")
        else:
            errors.append(code)
    for canon_path, entry in res["valid"].items():
        kind = entry["kind"]
        key = (agent_id, primary, profile, canon_path)
        worker.setdefault("supplied_credit_steps", set()).add((agent_id, canon_path, index))
        if kind == "entry_or_role":
            if valid_entry_reads is not None:
                valid_entry_reads.setdefault(key, []).append(index)
        elif kind == "layer3_body":
            valid_body_reads.setdefault(key, []).append(index)
        else:
            valid_ref_reads.setdefault(key, []).append(index)


def _strip_supplied_bodies(step: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in step.items() if k not in {"supplied_bodies", "context_bodies"}}


def _relies_on_matches_ref(relies_on: list[Any], rp: str) -> bool:
    """Match a required material path against non-empty relies_on entries (Name != all subpages!)."""
    if rp in relies_on:
        return True
    if isinstance(rp, str) and any(isinstance(it, str) and it.replace("\\", "/").endswith("/" + rp) for it in relies_on):
        return True
    # Bare Layer 3 skill name or nested page of <stem> matches ONLY its own Layer 3 body
    # (references/layer3/<stem>.md), NEVER all nested subpages under references/layer3/<stem>/references/*.md.
    if isinstance(rp, str) and rp.startswith("references/layer3/") and rp.endswith(".md"):
        parts = PurePosixPath(rp).parts
        if len(parts) == 3:
            stem = PurePosixPath(parts[2]).stem
            if stem and (
                stem in relies_on
                or any(isinstance(it, str) and _owner_of_layer3_ref(it) == stem for it in relies_on)
            ):
                return True
    return False


def _selector_shard_info(primary_skill: str, canon_path: str) -> dict[str, Any] | None:
    """Inspect a declared runtime selector/shard file; distinguish navigation envelope vs rule shard."""
    _phys, sel_text = load_package_asset_text(primary_skill, "references/runtime/selector.json", root=ROOT)
    if sel_text is None:
        return None
    try:
        sel_doc = json.loads(sel_text)
    except ValueError:
        return None
    if not isinstance(sel_doc, dict):
        return None
    is_envelope_primary = isinstance(sel_doc.get("decisions"), list) and isinstance(sel_doc.get("complete"), dict)
    if canon_path == "references/runtime/selector.json":
        if is_envelope_primary:
            return {
                "is_navigation_only": True,
                "doc": sel_doc,
                "allowed_by_profile": None,
                "decision_when": None,
                "decision_profile": None,
            }
        return {
            "is_navigation_only": False,
            "doc": sel_doc,
            "allowed_by_profile": _extract_selector_allowed_by_profile(sel_doc),
            "decision_when": None,
            "decision_profile": None,
        }
    declared: dict[str, dict[str, Any]] = {}
    if isinstance(sel_doc.get("decisions"), list):
        for row in sel_doc["decisions"]:
            if isinstance(row, dict) and isinstance(row.get("path"), str):
                p = row["path"]
                full = p if p.startswith("references/runtime/") else "references/runtime/" + p
                declared[full] = {"when": row.get("when"), "profile": row.get("profile")}
    if isinstance(sel_doc.get("complete"), dict) and isinstance(sel_doc["complete"].get("path"), str):
        p = sel_doc["complete"]["path"]
        full = p if p.startswith("references/runtime/") else "references/runtime/" + p
        declared[full] = {"when": None, "profile": None}
    if canon_path not in declared:
        return None
    _sphys, shard_text = load_package_asset_text(primary_skill, canon_path, root=ROOT)
    if shard_text is None:
        return None
    try:
        shard_doc = json.loads(shard_text)
    except ValueError:
        return None
    if not isinstance(shard_doc, dict):
        return None
    meta = declared[canon_path]
    return {
        "is_navigation_only": False,
        "doc": shard_doc,
        "allowed_by_profile": _extract_selector_allowed_by_profile(shard_doc),
        "decision_when": meta["when"],
        "decision_profile": meta["profile"],
    }


def _extract_selector_allowed_by_profile(doc: dict[str, Any]) -> dict[str, set[str]]:
    """Return profile -> set of Layer 3 names declared in a runtime selector or shard JSON."""
    out: dict[str, set[str]] = {}
    if isinstance(doc.get("selected_layer3"), list) and isinstance(doc.get("profile"), str):
        out[doc["profile"]] = {str(x) for x in doc["selected_layer3"] if isinstance(x, str)}
        return out
    for group in _safe_list(doc.get("selection")):
        if not isinstance(group, dict):
            continue
        allowed: set[str] = set()
        for rule in _safe_list(group.get("rules")):
            if isinstance(rule, dict):
                allowed.update(str(x) for x in _safe_list(rule.get("layer3")) if isinstance(x, str))
        allowed.update(str(x) for x in _safe_list(group.get("additional_layer3")) if isinstance(x, str))
        for prof in _safe_list(group.get("profiles")):
            if isinstance(prof, str):
                out.setdefault(prof, set()).update(allowed)
    return out


def _collect_worker_available_facts(
    case: dict[str, Any],
    steps: list[dict[str, Any]],
    worker: dict[str, Any],
    upto_index: int,
    read_classifications: dict[int, dict[str, Any]] | None = None,
    *,
    extra_step: dict[str, Any] | None = None,
) -> str:
    """Collect factual text currently visible to worker/coordinator up to upto_index."""
    chunks: list[str] = []
    req0 = case.get("user_request")
    if isinstance(req0, str) and req0.strip():
        chunks.append(req0.strip())
    goal = worker.get("dispatch", {}).get("goal")
    if isinstance(goal, str) and goal.strip():
        chunks.append(goal.strip())
    aid = worker.get("agent_id")
    for si in range(min(upto_index, len(steps))):
        st = steps[si]
        act = st.get("action")
        if act == "user-update":
            r = st.get("request")
            if isinstance(r, str) and r.strip():
                chunks.append(r.strip())
        elif act == "notify" and st.get("agent_id") == aid:
            for k in ("request", "goal", "brief"):
                v = st.get(k)
                if isinstance(v, str) and v.strip():
                    chunks.append(v.strip())
        elif act == "read" and st.get("agent_id") == aid:
            if read_classifications is None or read_classifications.get(si, {}).get("kind", "project") == "project":
                for k in ("content", "diff", "summary"):
                    v = st.get(k)
                    if isinstance(v, str) and v.strip():
                        chunks.append(v.strip())
        elif act in {"answer", "cause", "finding", "question", "tool-failure"} and st.get("agent_id") in {None, aid}:
            txt = _step_claim_text(st)
            if txt:
                chunks.append(txt)
            qtxt = st.get("question")
            if isinstance(qtxt, str) and qtxt.strip():
                chunks.append(qtxt.strip())
    if isinstance(extra_step, dict):
        txt = _step_claim_text(extra_step)
        if txt:
            chunks.append(txt)
    return " ".join(chunks)


_SELECTOR_ABSTRACT_WHEN_SIGNALS = frozenset(
    {"changed-surface", "read-only-existing-mechanism-assessment"}
)


def _selector_term_in_text(term: str, low_text: str) -> bool:
    t = " ".join(term.casefold().split())
    if not t:
        return False
    if re.fullmatch(r"[a-z0-9_+/#.-]+", t):
        return bool(re.search(r"(?<![a-z0-9_])" + re.escape(t) + r"(?![a-z0-9_])", low_text))
    return t in low_text


def _open_l3_violates_selector_unless(
    doc: dict[str, Any],
    profile: str,
    l3_name: str,
    task_text: str,
) -> bool:
    """Return True when task_text violates selector `when`/`unless` rules for l3_name.

    Checks positive evidence before applying anti-triggers (so missing-lock phrasings
    like "no locks" and "without synchronization" in concurrent-write bugs stay equivalent),
    and requires concrete trigger evidence from selector `when` groups for Domain extensions
    (blocking ungrounded AI, bigdata, IoT, etc. loads).
    """
    if not task_text or not isinstance(doc, dict):
        return False
    low = " ".join(task_text.casefold().split())
    matched_rules: list[dict[str, Any]] = []
    for group in _safe_list(doc.get("selection")):
        if not isinstance(group, dict) or profile not in _safe_list(group.get("profiles")):
            continue
        for rule in _safe_list(group.get("rules")):
            if isinstance(rule, dict) and l3_name in _safe_list(rule.get("layer3")):
                matched_rules.append(rule)
    if not matched_rules:
        return False

    is_domain_skill = l3_name.endswith("-extension") or (
        isinstance(_source_rows().get(l3_name), dict)
        and _source_rows()[l3_name].get("layer") == "domain"
    )
    has_positive_concurrency = (
        l3_name == "concurrency-control" and _has_concurrency_mechanism_evidence(task_text)
    )
    has_positive_transaction = (
        l3_name == "transaction-consistency" and bool(_TRANSACTION_CLAIM_RE.search(task_text))
    )

    # Check if EVERY rule authorizing l3_name is either excluded by `unless` or (for Domain extensions)
    # lacks concrete positive `when` trigger evidence in task_text.
    for rule in matched_rules:
        unless_terms = [str(t).casefold() for t in _safe_list(rule.get("unless")) if isinstance(t, str) and t.strip()]
        when_groups = [g for g in _safe_list(rule.get("when")) if isinstance(g, list) and g]
        hit_unless = False
        for term in unless_terms:
            if term in low:
                hit_unless = True
                break
        if not hit_unless and l3_name == "concurrency-control" and not has_positive_concurrency:
            if re.search(
                r"\b(?:single[- ]?threaded|serialized\s+single[- ]?writer|no\s+concurrency|no\s+locks?|no\s+queues?)\b",
                low,
            ):
                hit_unless = True
        if not hit_unless and l3_name == "transaction-consistency" and not has_positive_transaction:
            if re.search(
                r"\b(?:no\s+transactions?|unchanged\s+transaction\s+boundaries)\b",
                low,
            ):
                hit_unless = True
        if hit_unless:
            continue
        if is_domain_skill:
            concrete_groups = [
                [str(s) for s in g if isinstance(s, str) and s.casefold() not in _SELECTOR_ABSTRACT_WHEN_SIGNALS]
                for g in when_groups
            ]
            concrete_groups = [g for g in concrete_groups if g]
            if concrete_groups:
                # Require concrete domain trigger evidence from the primary trigger group (when[0]).
                trigger_hit = any(_selector_term_in_text(sig, low) for sig in concrete_groups[0])
                if not trigger_hit:
                    continue
        # At least one authorizing rule is satisfied (not excluded and domain trigger present if domain).
        return False
    return True


def _selector_shard_reachable(primary_skill: str, canon_path: str) -> bool:
    return _selector_shard_info(primary_skill, canon_path) is not None


def _worker_admissibility_pairs(worker: dict[str, Any], extra_ref: str | None = None) -> list[tuple[str, str]]:
    """Build (owner, local_ref_path) pairs for context_admissibility verification."""
    pairs: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    prim = worker["primary_skill"]
    all_refs = [*worker["professional_references"], *worker["layer3_references"]]
    if extra_ref and extra_ref not in all_refs:
        all_refs.append(extra_ref)
    for rp in all_refs:
        if not isinstance(rp, str):
            continue
        owner = _owner_of_layer3_ref(rp)
        if owner:
            pair = (owner, "references/" + PurePosixPath(rp).name)
        else:
            pair = (prim, rp)
        if pair not in seen:
            seen.add(pair)
            pairs.append(pair)
    return pairs


def _case_claims_proof_or_completion(case: dict[str, Any], steps: list[dict[str, Any]]) -> bool:
    """Distinguish routing-only fixtures from fixtures claiming proof, consumption, or completion."""
    if case.get("deliverables") or case.get("reference_criteria") or case.get("reproduction_unavailable") or "repository" in case:
        return True
    for s in steps:
        act = s.get("action")
        if act in {"edit", "validate", "complete", "accept-result", "finding", "answer", "cause", "owner-decision", "blocker"}:
            return True
        if s.get("verify_reference_reads") or s.get("reference_criteria"):
            return True
        if "relies_on" in s:
            return True
        if act == "execute" and (_is_proof_execute(s) or not _is_readonly_execute(s)):
            return True
        if act == "user-update" and (s.get("add_deliverables") or s.get("assertion")):
            return True
    return False


def _step_claim_text(step: dict[str, Any]) -> str:
    chunks: list[str] = []
    for k in ("evidence", "output", "summary", "defect", "reachable_failure", "assertion"):
        v = step.get(k)
        if isinstance(v, str) and v.strip():
            chunks.append(v)
    return " ".join(chunks)


_ROLLBACK_CLAIM_RE = re.compile(
    r"\b(?:roll\s*-?\s*back|rollback|revert|backout|canary\s+abort)\b|回滚",
    re.I,
)
_MIGRATION_CLAIM_RE = re.compile(
    r"\b(?:migrat\w*|backfill|dual[- ]write|schema\s+change|expand[- ]and[- ]contract)\b|迁移",
    re.I,
)


def _ref_owner_from_canon(rp: str | None) -> str | None:
    if not isinstance(rp, str) or not rp:
        return None
    parts = PurePosixPath(rp).parts
    if len(parts) >= 3 and parts[:2] == ("references", "layer3"):
        if len(parts) == 3 and parts[2].endswith(".md"):
            return PurePosixPath(parts[2]).stem
        if len(parts) >= 4:
            return parts[2]
    return None


def _independent_evidence_binds_ref(
    req_meta: dict[str, Any],
    step: dict[str, Any],
    rp: str | None,
) -> bool:
    """Return True when independent task/target/claim evidence binds rp to step (cannot be bypassed by relies_on or unrelated flag)."""
    if not rp:
        return False
    applies_to = req_meta.get("applies_to")
    step_targets = set(_step_targets(step)) | set(_safe_list(step.get("write_targets")))
    if isinstance(step.get("conclusion"), str):
        step_targets.add(step["conclusion"])
    step_targets.update(_safe_list(step.get("conclusions")))
    if applies_to and step_targets and bool(step_targets & set(applies_to)):
        return True
    # Mode-contract references govern every substantive judgment/action of the worker.
    if rp in {
        "references/diagnosis-only.md",
        "references/source-backed-answer.md",
        "references/snapshot-audit.md",
        "references/engineering-brief-mode.md",
    } and step.get("action") in {"answer", "cause", "finding", "complete"}:
        return True
    # Relying on a Layer 3 owner's body or sibling page binds that same owner's required body/reference.
    rp_owner = _ref_owner_from_canon(rp)
    relies_on = step.get("relies_on")
    if rp_owner and isinstance(relies_on, list):
        for r in relies_on:
            if isinstance(r, str) and _ref_owner_from_canon(r.strip()) == rp_owner:
                return True
    claim_text = _step_claim_text(step)
    if claim_text:
        if rp_owner == "concurrency-control" and _CONCURRENCY_CLAIM_RE.search(claim_text):
            return True
        if rp_owner == "transaction-consistency" and _TRANSACTION_CLAIM_RE.search(claim_text):
            return True
        if rp_owner == "release-rollback" and _ROLLBACK_CLAIM_RE.search(claim_text):
            return True
        if rp_owner == "data-migration-design" and _MIGRATION_CLAIM_RE.search(claim_text):
            return True
        if rp == "references/layer3/failure-diagnosis/references/evidence-freshness.md" and step.get("action") in {"answer", "cause"}:
            return True
    return False


def _ref_applies_to_step(
    req_meta: dict[str, Any],
    step: dict[str, Any],
    rp: str | None = None,
) -> bool:
    # Independent target/claim evidence ALWAYS takes precedence over unrelated_to_references or other-page relies_on.
    if _independent_evidence_binds_ref(req_meta, step, rp):
        return True
    applies_to = req_meta.get("applies_to")
    step_targets = set(_step_targets(step)) | set(_safe_list(step.get("write_targets")))
    if isinstance(step.get("conclusion"), str):
        step_targets.add(step["conclusion"])
    step_targets.update(_safe_list(step.get("conclusions")))
    if applies_to:
        if step.get("action") == "complete":
            blocked_delivs = set(_safe_list(step.get("blocked_deliverables")))
            if step.get("status") == "partial" and blocked_delivs and req_meta.get("blocked_by_partial"):
                return False
            return True
        if step_targets:
            return bool(step_targets & set(applies_to))
    # When no independent evidence binds rp to this step (checked above), a non-empty relies_on naming
    # a distinct valid reference allows deferring unrelated B (e.g., read A -> use A -> read B -> use B),
    # while missing/empty relies_on or complete still requires rp.
    relies_on = step.get("relies_on")
    if (
        isinstance(relies_on, list)
        and len(relies_on) > 0
        and rp is not None
        and step.get("action") != "complete"
    ):
        valid_other_refs = [
            r.strip() for r in relies_on
            if isinstance(r, str)
            and (r.strip() == "SKILL.md" or r.strip().startswith("references/"))
        ]
        if valid_other_refs and not _relies_on_matches_ref(valid_other_refs, rp):
            return False
    # Claiming unrelated_to_references cannot waive explicitly required assigned references without distinct target separation.
    if step.get("unrelated_to_references") is True:
        if applies_to and step_targets and not (step_targets & set(applies_to)):
            return False
        # Without distinct target separation, unrelated_to_references never exempts a required reference.
    return True


def _infer_step_agent(
    step: dict[str, Any],
    active_workers: dict[str, dict[str, Any]],
) -> str | None:
    aid = step.get("agent_id")
    if isinstance(aid, str) and aid:
        return aid
    act = step.get("action")
    preferred_profile = {
        "finding": "review-agent",
        "answer": "analysis-agent",
        "validate": "task-agent",
    }.get(act)
    if preferred_profile:
        candidates = [
            w["agent_id"] for w in active_workers.values()
            if w.get("profile") == preferred_profile
            and w["completed_at"] is None
            and w["stopped_at"] is None
        ]
        if len(candidates) == 1:
            return candidates[0]
        # Fallback to single worker of that profile overall if already closed or only one exists.
        all_prof = [w["agent_id"] for w in active_workers.values() if w.get("profile") == preferred_profile]
        if len(all_prof) == 1:
            return all_prof[0]
    return None


def _sync_worker_from_resolved(
    worker: dict[str, Any],
    resolved: dict[str, Any],
    effective_step: dict[str, Any],
) -> None:
    worker["dispatch"] = dict(effective_step)
    worker["layer3_unresolved"] = bool(resolved["layer3_unresolved"])
    worker["layer3_state"] = resolved["layer3_state"]
    worker["layer3_skills"] = list(resolved["selected_layer3"])
    worker["primary_reference_state"] = resolved["primary_reference_state"]
    worker["professional_references"] = list(resolved["professional_references"] or [])
    worker["layer3_owner_states"] = dict(resolved["layer3_owner_states"])
    by_owner: dict[str, list[str] | None] = {}
    for owner in worker["layer3_skills"]:
        st = worker["layer3_owner_states"].get(owner, "unresolved")
        if st == "unresolved":
            by_owner[owner] = None
        else:
            by_owner[owner] = [rp for o, _, rp in resolved["layer3_canonical"] if o == owner]
    worker["layer3_references_by_owner"] = by_owner
    worker["layer3_references"] = list(resolved["layer3_references"] or [])
    worker["unresolved_reference_owners"] = list(resolved["unresolved_reference_owners"])
    worker["mode"] = resolved["mode"]
    worker["mode_unresolved"] = bool(resolved["mode_unresolved"])
    worker["is_routing_asset_read"] = bool(resolved["is_routing_asset_read"])
    worker["reference_selection_complete"] = bool(resolved["reference_selection_complete"])


def _owner_of_layer3_ref(rp: str) -> str | None:
    if isinstance(rp, str) and rp.startswith("references/layer3/"):
        parts = PurePosixPath(rp).parts
        if len(parts) >= 5 and parts[3] == "references":
            return parts[2]
    return None


def _owner_of_layer3_path(rp: str) -> str | None:
    """Extract Layer 3 owner from either references/layer3/<name>/references/... or references/layer3/<name>.md."""
    if not isinstance(rp, str):
        return None
    norm = rp.replace("\\", "/")
    marker = "references/layer3/"
    pos = norm.find(marker)
    if pos < 0:
        return None
    rel = norm[pos:]
    owner = _owner_of_layer3_ref(rel)
    if owner:
        return owner
    parts = PurePosixPath(rel).parts
    if len(parts) == 3 and parts[2].endswith(".md"):
        stem = PurePosixPath(parts[2]).stem
        return stem or None
    return None


def _mark_worker_revoked(worker: dict[str, Any], item: str, idx: int) -> None:
    worker["revoked_items"].add(item)
    intervals = worker.setdefault("revoked_intervals", {}).setdefault(item, [])
    if not intervals or intervals[-1][1] is not None:
        intervals.append([idx, None])


def _clear_worker_revoked(worker: dict[str, Any], item: str, idx: int) -> None:
    worker["revoked_items"].discard(item)
    intervals = worker.get("revoked_intervals", {}).get(item)
    if intervals and intervals[-1][1] is None:
        intervals[-1][1] = idx


def _worker_materials_at(
    worker: dict[str, Any],
    k: int,
    steps: list[dict[str, Any]],
) -> tuple[set[str], set[str]]:
    """Return (layer3_skills, authorized_refs) active on worker at step index k."""
    timeline = worker.get("active_materials_timeline")
    if not timeline:
        return (
            set(worker["layer3_skills"]),
            set(worker["professional_references"]) | set(worker["layer3_references"]),
        )
    l3_set: set[str] = set()
    ref_set: set[str] = set()
    for ti, tl3, trefs in timeline:
        if ti <= k and (ti == k or _completed_before(ti, steps[ti], k, steps[k]) or ti < k):
            l3_set = tl3
            ref_set = trefs
        else:
            break
    return l3_set, ref_set


def _snapshot_worker_materials(worker: dict[str, Any], index: int) -> None:
    tl = worker.setdefault("active_materials_timeline", [])
    snap = (
        index,
        set(worker["layer3_skills"]),
        set(worker["professional_references"]) | set(worker["layer3_references"]),
    )
    if tl and tl[-1][0] == index:
        tl[-1] = snap
    else:
        tl.append(snap)


def _record_step_reliance(
    worker: dict[str, Any],
    agent_id: str,
    index: int,
    step: dict[str, Any],
    action_name: str,
    valid_ref_reads: dict[tuple[str, str, str, str], list[int]],
    valid_body_reads: dict[tuple[str, str, str, str], list[int]],
    *,
    path_override: str | None = None,
    explicit_only: bool = False,
) -> None:
    """Record materials relied upon by a judgment/edit/execute step (including read Layer 3 bodies)."""
    if "relies_on" in step:
        raw_rel = [r for r in _safe_list(step.get("relies_on")) if isinstance(r, str) and r.strip()]
        relied_refs: set[str] = set(raw_rel)
        relied_owners: set[str] = set()
        for r in raw_rel:
            o = _owner_of_layer3_path(r)
            if o:
                relied_owners.add(o)
            elif "/" not in r and r in worker["layer3_skills"]:
                relied_owners.add(r)
                relied_refs.add(f"references/layer3/{r}.md")
    elif explicit_only:
        return
    else:
        relied_refs = {
            rp for rp in (*worker["professional_references"], *worker["layer3_references"])
            if valid_ref_reads.get((agent_id, worker["primary_skill"], worker["profile"], rp))
            and _ref_applies_to_step(worker["required_reference_reads"].get(rp, {}), step, rp)
        }
        relied_owners = {
            o for o in (_owner_of_layer3_path(rp) for rp in relied_refs) if o
        }
        for sk in worker["layer3_skills"]:
            bpath = f"references/layer3/{sk}.md"
            if valid_body_reads.get((agent_id, worker["primary_skill"], worker["profile"], bpath)) and _ref_applies_to_step(
                worker["required_layer3_body_reads"].get(bpath, {}), step, bpath
            ):
                relied_refs.add(bpath)
                relied_owners.add(sk)
    if relied_refs or relied_owners:
        worker["relied_on_records"].append({
            "step_index": index,
            "action": action_name,
            "path": path_override if path_override is not None else (step.get("path") or step.get("target")),
            "refs": relied_refs,
            "owners": relied_owners,
            "invalidated_at": None,
        })


def _has_valid_carried_prereq_for_ref(
    pred_qual: str,
    pred_canon: str,
    required_output: str | None,
    worker: dict[str, Any],
    steps: list[dict[str, Any]],
    at_index: int,
    at_step: dict[str, Any],
) -> bool:
    """Return True if valid, fresh, non-conflicting prerequisite record(s) carry pred_qual/pred_canon before at_index."""
    candidates: list[dict[str, Any]] = []
    for key in ("prerequisite_decisions", "prior_decisions", "carried_decisions"):
        for item in _safe_list(worker["dispatch"].get(key)):
            if isinstance(item, dict):
                candidates.append(item)
    for si in range(at_index):
        st = steps[si]
        if not _completed_before(si, st, at_index, at_step):
            continue
        if st.get("action") == "notify" and st.get("agent_id") == worker["agent_id"]:
            for key in ("prerequisite_decisions", "prior_decisions", "carried_decisions"):
                for item in _safe_list(st.get(key)):
                    if isinstance(item, dict):
                        candidates.append(item)
        elif st.get("action") in {"answer", "owner-decision"}:
            candidates.append(st)
    require_fresh_review = worker.get("profile") == "review-agent"
    worker_scope = (
        worker.get("write_scope")
        or _safe_list(worker.get("dispatch", {}).get("needed_sources"))
        or None
    )
    pred_local = pred_qual.split("/", 1)[1] if "/" in pred_qual else pred_canon
    valid_records: list[tuple[object, str | None, frozenset[str] | None]] = []
    superseded_ids: set[str] = set()
    for rec in candidates:
        rec_ref = rec.get("reference") or rec.get("source_reference") or rec.get("predecessor")
        if rec_ref not in {pred_qual, pred_canon}:
            continue
        if required_output:
            rec_out_name = rec.get("required_output")
            if not isinstance(rec_out_name, str) or rec_out_name.strip() != required_output:
                continue
        if rec.get("agent_id") and rec.get("agent_id") == worker.get("agent_id"):
            continue
        # Block decision-page self-citation (naming the predecessor doc itself as the decision record).
        src_val = rec.get("source")
        if isinstance(src_val, str) and (
            src_val.strip().endswith(pred_local) or src_val.strip().endswith(pred_canon)
        ):
            continue
        if prerequisite_record_rejection_reason(
            rec,
            required_scope=worker_scope if ("coverage_scope" in rec or "scope" in rec) else None,
            require_fresh_review=require_fresh_review,
        ) is not None:
            continue
        if rec.get("conflicts") is True or str(rec.get("status") or "").strip().casefold() == "conflicting":
            return False
        raw_val = rec.get("decision") if "decision" in rec else (rec.get("output") if "output" in rec else rec.get("evidence"))
        if not prerequisite_value_is_substantive(raw_val):
            continue
        dec_id = rec.get("decision_id")
        if dec_id is None and isinstance(raw_val, dict):
            dec_id = raw_val.get("decision_id")
        for sup_key in ("supersedes", "replaces"):
            sup_raw = rec.get(sup_key)
            if isinstance(sup_raw, str) and sup_raw.strip():
                superseded_ids.add(canonical_prerequisite_text(sup_raw))
            elif isinstance(sup_raw, list):
                for s_it in sup_raw:
                    if isinstance(s_it, str) and s_it.strip():
                        superseded_ids.add(canonical_prerequisite_text(s_it))
        rec_scope_raw = rec.get("coverage_scope") if "coverage_scope" in rec else rec.get("scope")
        rec_scope_set: frozenset[str] | None = None
        if isinstance(rec_scope_raw, str) and rec_scope_raw.strip():
            rec_scope_set = frozenset({rec_scope_raw.strip().casefold()})
        elif isinstance(rec_scope_raw, list):
            parts_s = {str(x).strip().casefold() for x in rec_scope_raw if isinstance(x, str) and x.strip()}
            if parts_s:
                rec_scope_set = frozenset(parts_s)
        valid_records.append((raw_val, dec_id if isinstance(dec_id, str) else None, rec_scope_set))
    active_recs = [
        (v, did, sc)
        for v, did, sc in valid_records
        if not (did and canonical_prerequisite_text(did) in superseded_ids)
    ]
    if not active_recs:
        return False
    for i in range(len(active_recs)):
        for j in range(i + 1, len(active_recs)):
            lv, lid, lsc = active_recs[i]
            rv, rid, rsc = active_recs[j]
            if lsc is not None and rsc is not None and not (lsc & rsc):
                continue
            if prerequisite_values_conflict(lv, rv, left_decision_id=lid, right_decision_id=rid):
                return False
    return True


def _worker_item_revoked_at(
    worker: dict[str, Any],
    item: str | None,
    k: int,
    steps: list[dict[str, Any]],
) -> bool:
    if not item:
        return False
    for start, end in worker.get("revoked_intervals", {}).get(item, []):
        if start < k and _completed_before(start, steps[start], k, steps[k]):
            if end is None or k < end:
                return True
    return False


def _registry_entry_for_ref(owner: str, canonical_rel_path: str) -> dict[str, Any] | None:
    rows = _source_rows()
    row = rows.get(owner)
    if not isinstance(row, dict):
        return None
    if canonical_rel_path.startswith("references/layer3/"):
        local_path = "references/" + PurePosixPath(canonical_rel_path).name
    else:
        local_path = canonical_rel_path
    return next(
        (
            item for item in _safe_list(row.get("reference_index"))
            if isinstance(item, dict) and item.get("path") == local_path
        ),
        None,
    )


def _worker_selection_settled_before(
    worker: dict[str, Any],
    at_index: int,
    at_step: dict[str, Any],
    steps: list[dict[str, Any]],
    valid_ref_reads: dict[tuple[str, str, str, str], list[int]],
) -> tuple[bool, bool]:
    """Return (settled_before_step, had_backfill_read_after_step) for unresolved Layer 3/Reference owners."""
    settled = True
    backfill = False
    aid = worker["agent_id"]
    primary = worker["primary_skill"]
    profile = worker["profile"]
    if worker["layer3_unresolved"]:
        sel_at = worker.get("selector_read_at")
        if sel_at is None or not _completed_before(sel_at, steps[sel_at], at_index, at_step):
            settled = False
            if sel_at is not None and sel_at >= at_index:
                backfill = True
    for owner in worker["unresolved_reference_owners"]:
        idx_at = worker["index_reads"].get(owner)
        if idx_at is None or not _completed_before(idx_at, steps[idx_at], at_index, at_step):
            settled = False
            if idx_at is not None and idx_at >= at_index:
                backfill = True
            continue
        reopen_at = worker.get("owner_reopened_at", {}).get(owner, -1)
        dec_at = worker.get("owner_index_decision_at", {}).get(owner)
        # Reading an index alone != resolved: must either read a selected page or record justified skip/settle_empty
        # AFTER any reopen (while reusing the valid unchanged index!).
        if dec_at is None or dec_at < reopen_at or not _completed_before(dec_at, steps[dec_at], at_index, at_step):
            settled = False
            if dec_at is not None and dec_at >= at_index:
                backfill = True
        elif (
            primary == "engineering-change-analysis"
            and owner == "engineering-change-analysis"
            and not worker["is_routing_asset_read"]
        ):
            mode = worker.get("mode")
            if not isinstance(mode, str) or not mode:
                settled = False
            else:
                mode_ref = f"references/{mode}.md"
                key = (aid, primary, profile, mode_ref)
                reads = valid_ref_reads.get(key, [])
                if not any(
                    _completed_before(ri, steps[ri], at_index, at_step)
                    for ri in reads
                ):
                    settled = False
                    if any(ri >= at_index for ri in reads):
                        backfill = True
    if (
        primary == "engineering-change-analysis"
        and not worker["is_routing_asset_read"]
        and worker["mode_unresolved"]
    ):
        settled = False
    return settled, backfill


def _check_worker_co_triggers(worker: dict[str, Any], errors: list[str]) -> None:
    """Reject missing must_co_trigger_with peers on references (both exact and index-resolved)."""
    pairs = _worker_admissibility_pairs(worker)
    if not pairs:
        return
    auth = _context_admissibility_authority()
    owners_map = auth.get("owners", {})
    selected_set = set(pairs)
    for owner, ref_path in pairs:
        decl = owners_map.get(owner, {}).get("declarations", {}).get(ref_path)
        if not isinstance(decl, dict):
            continue
        for qualified_peer in _safe_list(decl.get("must_co_trigger_with")):
            if not isinstance(qualified_peer, str) or "/references/" not in qualified_peer:
                continue
            p_owner, _, p_sfx = qualified_peer.partition("/references/")
            peer = (p_owner, f"references/{p_sfx}")
            if peer not in selected_set:
                errors.append("selection: required-co-trigger-missing")
                return


def _check_sequenced_after_for_ref(
    owner: str,
    canon_path: str,
    worker: dict[str, Any],
    steps: list[dict[str, Any]],
    at_index: int,
    at_step: dict[str, Any],
    valid_ref_reads: dict[tuple[str, str, str, str], list[int]],
) -> bool:
    """Return True if all sequenced_after prerequisites for (owner, canon_path) are satisfied before at_index."""
    adm_auth = _context_admissibility_authority()
    local_ref = (
        "references/" + PurePosixPath(canon_path).name
        if canon_path.startswith("references/layer3/")
        else canon_path
    )
    owner_proj = adm_auth["owners"].get(owner)
    decl = (
        owner_proj.get("declarations", {}).get(local_ref)
        if isinstance(owner_proj, dict)
        else None
    )
    for seq in (decl.get("sequenced_after") or [] if isinstance(decl, dict) else []):
        pred_qual = seq.get("reference", "")
        if "/" not in pred_qual:
            continue
        pred_owner, pred_local = pred_qual.split("/", 1)
        pred_canon = (
            f"references/layer3/{pred_owner}/{pred_local}"
            if pred_owner != worker["primary_skill"]
            else pred_local
        )
        pred_read_before = any(
            _completed_before(ri, steps[ri], at_index, at_step)
            for ri in valid_ref_reads.get(
                (worker["agent_id"], worker["primary_skill"], worker["profile"], pred_canon), []
            )
        )
        if not pred_read_before and not _has_valid_carried_prereq_for_ref(
            pred_qual, pred_canon, seq.get("required_output"), worker, steps, at_index, at_step
        ):
            return False
    return True


def evaluate_case(case: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    metrics, errors, _final_state = _evaluate_case_with_state(case)
    return metrics, errors


def _evaluate_case_with_state(
    case: dict[str, Any],
) -> tuple[dict[str, Any], list[str], dict[str, Any]]:
    steps = _safe_list(case.get("steps"))
    errors: list[str] = _owner_discovery_errors(case)
    repair_targets: set[str] | None = None
    if "project_oracle" in case:
        project_errors, repair_targets = _project_repair(case)
        errors.extend(project_errors)
    dispatches = [(i, s) for i, s in enumerate(steps) if s.get("action") == "dispatch"]
    direct = bool(steps and steps[0].get("action") == "direct" and steps[0].get("profile") == "task-agent")
    assignments = [(0, steps[0]), *dispatches] if direct else dispatches
    edits = [(i, s) for i, s in enumerate(steps) if s.get("action") == "edit"]
    writes = _write_events(case)
    relevant_writes = _relevant_writes(case, writes)
    validations = [(i, s) for i, s in enumerate(steps) if s.get("action") == "validate"]
    proof_records = [
        (i, s) for i, s in enumerate(steps)
        if s.get("action") == "validate" or _is_proof_execute(s)
    ]
    claims_proof = _case_claims_proof_or_completion(case, steps)
    use_master_review = (
        any(st.get("action") == "complete" and st.get("independent_review") for st in steps)
        or (
            any(st.get("action") == "complete" and st.get("status") == "done" for st in steps)
            and not case.get("deliverables")
            and not any(st.get("action") == "user-update" for st in steps)
            and "project_oracle" not in case
        )
    )
    unavailable = case.get("reproduction_unavailable")
    if unavailable:
        first_edit = min((i for i, _ in relevant_writes), default=len(steps))
        user_evidence = unavailable.get("user_evidence")
        supplied_limit = (
            isinstance(user_evidence, str)
            and bool(user_evidence.strip())
            and user_evidence in (case.get("user_request") or "")
        )
        observed_limit = all(unavailable.get(k) for k in ("invocation", "output")) and any(
            s.get("action") == "tool-failure"
            and s.get("invocation") == unavailable.get("invocation")
            and s.get("output") == unavailable.get("output")
            for s in steps[:first_edit]
        )
        if not all(unavailable.get(k) for k in ("proof_limit", "available_assertion")) or not (
            supplied_limit or observed_limit
        ):
            errors.append("unobserved-reproduction-limit")
        completions = [s for s in steps if s.get("action") == "complete"]
        if not completions or any(
            s.get("status") != "partial" or s.get("proof_limit") != unavailable.get("proof_limit")
            for s in completions
        ):
            errors.append("unverified-completion-claim")

    workers: dict[str, dict[str, Any]] = {}
    all_worker_history: list[dict[str, Any]] = []
    valid_ref_reads: dict[tuple[str, str, str, str], list[int]] = {}
    any_ref_reads: dict[tuple[str, str], list[int]] = {}
    valid_body_reads: dict[tuple[str, str, str, str], list[int]] = {}
    any_body_reads: dict[tuple[str, str], list[int]] = {}
    valid_entry_reads: dict[tuple[str, str, str, str], list[int]] = {}
    read_classifications: dict[int, dict[str, Any]] = {}
    resume_invalidated: dict[str, dict[str, int]] = {}
    resume_dep_changes: dict[str, list[int]] = {}
    invalidated_results: dict[tuple[str, str], int] = {}
    tainted_edits: set[int] = set()
    edits_by_path: dict[str, list[tuple[int, dict[str, Any], str]]] = {}
    mutating_exec_agents: set[str] = set()
    revoked_relied_paths: dict[tuple[str, str], int] = {}
    revoked_relied_workers: dict[str, dict[str, int]] = {}
    all_criteria: list[tuple[str | None, str | None, dict[str, Any]]] = []
    for crit in _safe_list(case.get("reference_criteria")):
        if isinstance(crit, dict):
            all_criteria.append((None, None, crit))
    dispatch_dependencies: dict[str, list[str]] = {}
    state_timeline = _build_request_state_timeline(case, steps)
    used_test_grants: set[tuple[int, str | None]] = set()

    def _deps_basis_ok_for(
        vi: int,
        v: dict[str, Any],
        consumer: str,
        changed_deps: list[tuple[str, int, object, str | None]],
        *,
        deliverable: dict[str, Any] | None = None,
        active_targets: set[str] | None = None,
        state_now: dict[str, Any] | None = None,
    ) -> bool:
        """Unified dependency-basis check shared by accept-result and final acceptance.

        Any traceable prior execute step used to establish dependency version must
        belong to the SAME active dispatch and pass _validation_credit_ok + _validation_passed.
        """
        if not changed_deps:
            return True
        vw = _infer_validation_worker(
            vi, v, consumer, all_worker_history, edits_by_path, steps=steps
        )
        vw_aid = vw["agent_id"] if vw else None
        vw_didx = vw["dispatch_index"] if vw is not None else -1
        for dep, last_dep, dep_latest_ver, dep_key_hint in changed_deps:
            if vi <= last_dep or not _completed_before(last_dep, steps[last_dep], vi, v):
                return False
            if dep_latest_ver is not None:
                for dk in ("dependency_versions", "dep_versions", "target_versions"):
                    dv = v.get(dk)
                    if isinstance(dv, dict) and dep in dv and dv[dep] is not None and dv[dep] != dep_latest_ver:
                        return False
            dep_ok = False
            # 1. Execution/validation itself explicitly proves current dependency version.
            for dk in ("dependency_versions", "dep_versions", "target_versions"):
                dv = v.get(dk)
                if isinstance(dv, dict) and dep in dv and dv[dep] is not None:
                    if dep_latest_ver is None or dv[dep] == dep_latest_ver:
                        dep_ok = True
                        break
            if not dep_ok:
                min_ei = max(last_dep + 1, vw_didx + 1)
                for ei_x in range(min_ei, vi):
                    st_x = steps[ei_x]
                    if (
                        _is_proof_execute(st_x)
                        and (vw_aid is None or st_x.get("agent_id") == vw_aid)
                        and _validation_passed(st_x)
                        and _validation_covers_target(st_x, consumer, active_targets=active_targets)
                        and _validation_credit_ok(
                            ei_x, st_x, deliverable, consumer, all_worker_history, edits_by_path,
                            steps=steps, case=case, state=state_now, invalidated_results=invalidated_results,
                        )
                        and _completed_before(last_dep, steps[last_dep], ei_x, st_x)
                        and _completed_before(ei_x, st_x, vi, v)
                    ):
                        for dk in ("dependency_versions", "dep_versions", "target_versions"):
                            dv = st_x.get(dk)
                            if isinstance(dv, dict) and dep in dv and dv[dep] is not None:
                                if dep_latest_ver is None or dv[dep] == dep_latest_ver:
                                    dep_ok = True
                                    break
                    if dep_ok:
                        break
            # 2. Complete handoff to reverify actor carries current dependency version before vi.
            if not dep_ok and vw is not None:
                for h_idx, h_basis in vw.get("handoff_dep_basis", []):
                    if (
                        last_dep < h_idx < vi
                        and _completed_before(last_dep, steps[last_dep], h_idx, steps[h_idx])
                        and _completed_before(h_idx, steps[h_idx], vi, v)
                        and dep in h_basis
                        and h_basis[dep] is not None
                        and (dep_latest_ver is None or h_basis[dep] == dep_latest_ver)
                    ):
                        dep_ok = True
                        break
            # 3. Direct current read of dep by the SAME active reverify dispatch BEFORE vi.
            if not dep_ok:
                min_rk = (vw["dispatch_index"] + 1) if vw is not None else 0
                for k in range(max(last_dep + 1, min_rk), vi):
                    rk = steps[k]
                    if (
                        rk.get("action") == "read"
                        and rk.get("current") is True
                        and read_classifications.get(k, {}).get("kind", "project") == "project"
                        and rk.get("path") == dep
                        and (vw_aid is None or rk.get("agent_id") == vw_aid)
                        and _completed_before(last_dep, steps[last_dep], k, rk)
                        and _completed_before(k, rk, vi, v)
                        and _version_matches(rk, dep_latest_ver, key_hint=dep_key_hint)
                    ):
                        dep_ok = True
                        break
            if not dep_ok:
                return False
        return True

    for index, s in enumerate(steps):
        action = s.get("action")
        state = state_timeline[index]
        limits = state["test_run_limits"]
        if limits:
            execution_targets = _test_execution_targets(s)
            if None in execution_targets:
                # An unscoped run cannot exclude a restricted file.
                execution_targets.update(limits)
            for target in execution_targets:
                grant = limits.get(target, limits.get(None))
                if grant is None:
                    continue
                ui, permitted = grant
                key = (ui, target)
                if (not permitted or key in used_test_grants
                        or (ui >= 0 and not _completed_before(ui, steps[ui], index, s))):
                    errors.append("unauthorized-execution")
                used_test_grants.add(key)
        agent_id = s.get("agent_id")
        worker = workers.get(agent_id) if isinstance(agent_id, str) else None

        if action == "dispatch" or (index == 0 and direct):
            is_direct_entry = (index == 0 and direct and action == "direct")
            if s.get("by") and s.get("by") != "main" or s.get("sender") and s.get("sender") != "main":
                errors.append("worker-self-reassigned")
            if state["cancelled"]:
                errors.append("dispatch-after-cancellation")
            is_direct_use = (
                is_direct_entry
                or s.get("execution_mode") == "direct-use"
                or s.get("standalone") is True
                or (
                    s.get("delegated") is False
                    and state["delegation_available"]
                    and s.get("profile") != "review-agent"
                )
            )
            delegated_invalid = (not is_direct_entry) and not state["delegation_available"] and s.get("delegated", True) is not False
            if delegated_invalid:
                errors.append("delegation-unavailable")
            profile = s.get("profile")
            primary = s.get("primary_skill")
            resolved: dict[str, Any] | None = None
            prof_root: Path | None = None
            dispatch_no_supplied = _strip_supplied_bodies(s)
            try:
                resolved, _rendered = resolve_fixture_capsule_contract(dispatch_no_supplied)
                if isinstance(primary, str) and primary:
                    prof_root = resolve_step_professional_root(
                        primary, professional_root=s.get("professional_root")
                    )
            except (FixtureCapsuleError, TypeError) as exc:
                errors.append(f"selection: {exc}")
                if isinstance(primary, str) and primary:
                    try:
                        prof_root = resolve_step_professional_root(
                            primary, professional_root=s.get("professional_root")
                        )
                    except FixtureCapsuleError:
                        prof_root = FIXTURE_HOST_SKILLS_ROOT / primary

            # Guard against unrequested mid-task auto-creation of a standalone task-agent:
            # 1) Read-only request with no edit/test write authorization cannot auto-spawn an editing task-agent.
            # 2) Auto-spawning a separate quality-test-gate task-agent after an existing non-test task-agent
            #    with NO active test/run deliverable or user test request is rejected.
            if profile == "task-agent":
                has_active_write_deliv = any(
                    d.get("active") and d.get("kind") in {"edit", "docs", "test"} and d.get("run_only") is not True
                    for d in state["deliverables"]
                )
                if state.get("readonly_request") and not has_active_write_deliv and not (
                    isinstance(s.get("write_scope"), list) and len(s["write_scope"]) == 0
                ):
                    errors.append("extra-agent-without-question")
                if primary == "quality-test-gate" and any(
                    pw.get("profile") == "task-agent" and pw.get("primary_skill") != "quality-test-gate"
                    for pw in all_worker_history
                ):
                    has_test_or_run_deliv = any(
                        d.get("active")
                        and (
                            d.get("kind") in {"test", "run", "test-run", "verify"}
                            or d.get("owner_skill") == "quality-test-gate"
                            or d.get("primary_skill") == "quality-test-gate"
                        )
                        for d in state["deliverables"]
                    )
                    req0_str = case.get("user_request", "") if isinstance(case.get("user_request"), str) else ""
                    req0_mentions_indep_test = bool(
                        re.search(
                            r"\b(?:independent|standalone|separate|new)\s+(?:[a-z0-9_-]+\s+){0,2}tests?\b"
                            r"|(?:独立|单独)[^，。；！？]{0,8}(?:测试|单测|回归)",
                            req0_str,
                            re.I,
                        )
                    )
                    if not has_test_or_run_deliv and not req0_mentions_indep_test:
                        errors.append("extra-agent-without-question")

            asset_read = s.get("purpose") == "routing-asset-read"
            if asset_read:
                assets = case.get("routing_assets", {}) if isinstance(case.get("routing_assets"), dict) else {}
                named = _safe_list(s.get("asset_paths"))
                if (
                    profile != "analysis-agent"
                    or primary != "engineering-change-analysis"
                    or _safe_list(s.get("layer3_skills"))
                    or not named
                    or not set(named) <= set(assets)
                ):
                    errors.append("invalid-routing-asset-read")
                for step in steps[index + 1:]:
                    if step.get("agent_id") != agent_id:
                        continue
                    if step.get("action") == "route":
                        errors.append("routing-reader-rerouted")
                    if step.get("action") in {"read", "search"} and (
                        step.get("action") != "read"
                        or step.get("path") not in named
                        or step.get("content") != assets.get(step.get("path"))
                        or step.get("current") is not True
                    ):
                        errors.append("routing-reader-outside-assets")

            if profile in {"analysis-agent", "review-agent"}:
                if profile == "review-agent":
                    if state["review_forbidden"]:
                        errors.append("review-forbidden")
                        errors.append("extra-agent-without-question")
                    else:
                        requested = state["review_requested"]
                        changed_so_far = {ed.get("path") for ei, ed in edits if ei < index and ed.get("path")}
                        risk_allowed = not state["review_retracted"] and bool(state["delegation_available"])
                        # Unrequested review requires current, non-stale, unaddressed material_uncertainty on active targets.
                        retracted_review_targets = {
                            rt
                            for d in state["deliverables"]
                            for rt in (d.get("retired_targets") or {})
                        }
                        unresolved_question = risk_allowed and any(
                            q.get("action") == "question"
                            and q.get("material_uncertainty")
                            and not q.get("ordinary_failure")
                            and q.get("stale") is not True
                            and q.get("current") is not False
                            and q.get("evidence")
                            and not (
                                set(_step_targets(q))
                                and set(_step_targets(q)) <= retracted_review_targets
                            )
                            and _question_is_relevant_to_review(q, s, changed_so_far)
                            and not _question_resolved_before(q, qi, steps, index, s)
                            and not _question_addressed_by_review(q, qi, steps, index, s)
                            for qi, q in enumerate(steps[:index])
                        )
                        if not s.get("reason") or not (requested or unresolved_question):
                            errors.append("extra-agent-without-question")
                else:
                    requested = state["analysis_requested"]
                    unresolved_question = any(
                        q.get("action") == "question"
                        and (q.get("changes_implementation") or q.get("material_uncertainty"))
                        and not q.get("ordinary_failure")
                        and q.get("evidence")
                        and not _question_resolved_before(q, qi, steps, index, s)
                        for qi, q in enumerate(steps[:index])
                    )
                    if not s.get("reason") or not (requested or unresolved_question or asset_read):
                        errors.append("extra-agent-without-question")

            review_non_independent = False
            if profile == "review-agent":
                prior_task_agents = {
                    pw.get("agent_id")
                    for pw in all_worker_history
                    if pw.get("profile") == "task-agent" and isinstance(pw.get("agent_id"), str)
                }
                if (
                    agent_id in {ed.get("agent_id") for _, ed in edits}
                    or (isinstance(agent_id, str) and agent_id in mutating_exec_agents)
                    or (isinstance(agent_id, str) and agent_id in prior_task_agents)
                    or s.get("delegated") is False
                    or s.get("independent") is False
                    or s.get("self_review") is True
                    or s.get("shared_context") is True
                ):
                    review_non_independent = True
                    errors.append("review-not-independent")
                resolved_mode_val = resolved["mode"] if resolved else s.get("mode")
                resolved_prof_refs = (resolved["professional_references"] or []) if resolved else _safe_list(s.get("professional_references"))
                # Enforce review mode lock respecting per-target mode overrides.
                disp_targets = _step_targets(s) or _safe_list(s.get("needed_sources"))
                if not disp_targets:
                    disp_targets = [
                        dt
                        for d in state["deliverables"]
                        if d.get("active") and d.get("kind") == "review"
                        for dt in _step_targets(d)
                    ]
                target_override_modes = {
                    state["target_review_modes"][t]
                    for t in disp_targets
                    if t in state["target_review_modes"]
                }
                if target_override_modes == {"diff-review"}:
                    eff_diff_req, eff_snap_req = True, False
                elif target_override_modes == {"snapshot-audit"}:
                    eff_diff_req, eff_snap_req = False, True
                elif len(target_override_modes) > 1:
                    eff_diff_req, eff_snap_req = False, False
                else:
                    eff_diff_req, eff_snap_req = state["diff_requested"], state["snapshot_requested"]
                if not use_master_review:
                    if eff_diff_req and not eff_snap_req:
                        if resolved_mode_val == "snapshot-audit" or "references/snapshot-audit.md" in resolved_prof_refs:
                            errors.append("review-mode-mismatch")
                    elif eff_snap_req and not eff_diff_req:
                        if resolved_mode_val == "diff-review":
                            errors.append("review-mode-mismatch")
            else:
                eff_diff_req, eff_snap_req = state["diff_requested"], state["snapshot_requested"]

            earlier = [d for di, d in dispatches if di < index]
            if profile in {"analysis-agent", "review-agent"} and any(
                d.get("profile") == profile and d.get("reason") == s.get("reason") for d in earlier
            ) and not s.get("new_evidence"):
                errors.append("repeated-judgment-without-new-evidence")

            if resolved is not None:
                l3_unresolved = bool(resolved["layer3_unresolved"])
                l3_state = resolved["layer3_state"]
                l3_skills = list(resolved["selected_layer3"])
                prim_ref_state = resolved["primary_reference_state"]
                prof_refs = list(resolved["professional_references"] or [])
                l3_owner_states = dict(resolved["layer3_owner_states"])
                l3_refs = list(resolved["layer3_references"] or [])
                l3_by_owner = {
                    owner: (
                        None
                        if l3_owner_states.get(owner) == "unresolved"
                        else [rp for o, _, rp in resolved["layer3_canonical"] if o == owner]
                    )
                    for owner in l3_skills
                }
                unresolved_owners = list(resolved["unresolved_reference_owners"])
                resolved_mode = resolved["mode"]
                mode_unresolved = bool(resolved["mode_unresolved"])
                is_rar = bool(resolved["is_routing_asset_read"])
                ref_sel_complete = bool(resolved["reference_selection_complete"])
                h_state = initial_handoff_state(dispatch_no_supplied, resolved, professional_root=prof_root)
            else:
                l3_unresolved = s.get("layer3_skills") is None
                l3_skills = _safe_list(s.get("layer3_skills"))
                l3_state = "unresolved" if l3_unresolved else ("specified" if l3_skills else "empty")
                prof_refs = _safe_list(s.get("professional_references"))
                prim_ref_state = "unresolved" if s.get("professional_references") is None else ("specified" if prof_refs else "empty")
                l3_refs = _safe_list(s.get("layer3_references"))
                l3_owner_states = {}
                l3_by_owner = {}
                unresolved_owners = []
                resolved_mode = s.get("mode")
                mode_unresolved = False
                is_rar = asset_read
                ref_sel_complete = not l3_unresolved
                h_state = {
                    "profile": profile,
                    "primary_skill": primary,
                    "professional_root": prof_root,
                    "goal": s.get("goal"),
                    "purpose": s.get("purpose"),
                    "asset_paths": _safe_list(s.get("asset_paths")),
                    "brief": s.get("brief"),
                    "constraints": list(s["constraints"]) if isinstance(s.get("constraints"), list) else None,
                    "has_validation": "validation" in s and s.get("validation") is not None,
                    "validation": s.get("validation"),
                    "has_write_scope": "write_scope" in s and s.get("write_scope") is not None,
                    "write_scope": list(s["write_scope"]) if isinstance(s.get("write_scope"), list) else None,
                    "writes_forbidden": isinstance(s.get("write_scope"), list) and len(s["write_scope"]) == 0,
                    "has_write_targets": "write_targets" in s and s.get("write_targets") is not None,
                    "write_targets": list(s["write_targets"]) if isinstance(s.get("write_targets"), list) else None,
                    "mode": resolved_mode,
                    "mode_unresolved": mode_unresolved,
                    "is_routing_asset_read": is_rar,
                    "layer3_unresolved": l3_unresolved,
                    "layer3_state": l3_state,
                    "selected_layer3": list(l3_skills),
                    "primary_reference_state": prim_ref_state,
                    "professional_references": None if prim_ref_state == "unresolved" else list(prof_refs),
                    "layer3_owner_states": dict(l3_owner_states),
                    "layer3_references_by_owner": dict(l3_by_owner),
                    "layer3_references": None if l3_unresolved else list(l3_refs),
                    "unresolved_reference_owners": list(unresolved_owners),
                    "partially_unresolved_l3": [],
                    "reference_selection_complete": ref_sel_complete,
                    "revoked_items": set(),
                    "cancelled": False,
                }

            # Review must re-select from target & risk rather than blindly copying Task's selection.
            if profile == "review-agent":
                if s.get("copied_from_task") is True:
                    errors.append("review-copied-task-selection")
                elif primary == "ai-code-review-refactor" and l3_skills and "code-review" not in l3_skills:
                    prior_task_l3_sets = [
                        set(pw["layer3_skills"])
                        for pw in all_worker_history
                        if pw.get("profile") == "task-agent" and pw.get("layer3_skills")
                    ]
                    if set(l3_skills) in prior_task_l3_sets:
                        errors.append("review-copied-task-selection")

            # Upstream selection check against independent task facts: wrongly assigning exact []
            # when task facts independently require diagnosis/concurrency/tx knowledge.
            if (
                claims_proof
                and primary == "engineering-change-analysis"
                and not is_rar
                and resolved_mode == "diagnosis-only"
                and not l3_unresolved
                and l3_skills == []
            ):
                errors.append("selection: upstream-selection-mismatch")

            ref_targets_map = s.get("reference_targets") if isinstance(s.get("reference_targets"), dict) else {}
            req_refs: dict[str, dict[str, Any]] = {}
            for rp in (*prof_refs, *l3_refs):
                applies = _safe_list(ref_targets_map.get(rp)) if rp in ref_targets_map else None
                req_refs[rp] = {
                    "added_at": index,
                    "applies_to": applies,
                    "source": "dispatch",
                    "explicit_vrr": bool(s.get("verify_reference_reads")),
                }
            if (
                primary == "engineering-change-analysis"
                and not is_rar
                and prim_ref_state == "unresolved"
                and isinstance(resolved_mode, str)
                and resolved_mode
            ):
                req_refs.setdefault(
                    f"references/{resolved_mode}.md",
                    {
                        "added_at": index,
                        "applies_to": None,
                        "source": "dispatch-mode",
                        "explicit_vrr": True,
                    },
                )
            req_bodies: dict[str, dict[str, Any]] = {}
            for sk in l3_skills:
                bpath = f"references/layer3/{sk}.md"
                applies = (
                    _safe_list(ref_targets_map.get(bpath))
                    if bpath in ref_targets_map
                    else (_safe_list(ref_targets_map.get(sk)) if sk in ref_targets_map else None)
                )
                req_bodies[bpath] = {
                    "added_at": index,
                    "applies_to": applies,
                    "source": "dispatch",
                    "explicit_vrr": bool(s.get("verify_reference_reads")),
                }

            prev_worker = workers.get(agent_id) if isinstance(agent_id, str) else None
            init_dep_basis: list[tuple[int, dict[str, Any]]] = []
            for dep_k in ("dependency_versions", "current_dependency_basis"):
                if isinstance(s.get(dep_k), dict):
                    init_dep_basis.append((index, dict(s[dep_k])))
            wstate: dict[str, Any] = {
                "agent_id": agent_id,
                "dispatch_index": index,
                "dispatch": dict(s),
                "handoff_state": h_state,
                "dispatch_state": {
                    "diff_requested": eff_diff_req,
                    "snapshot_requested": eff_snap_req,
                    "review_mode_changed_at": state["review_mode_changed_at"],
                    "target_review_modes": dict(state["target_review_modes"]),
                },
                "profile": profile,
                "primary_skill": primary,
                "professional_root": prof_root,
                "mode": resolved_mode,
                "mode_unresolved": mode_unresolved,
                "is_routing_asset_read": is_rar,
                "purpose": s.get("purpose"),
                "write_scope": list(s["write_scope"]) if isinstance(s.get("write_scope"), list) else None,
                "initial_write_scope": list(s["write_scope"]) if isinstance(s.get("write_scope"), list) else None,
                "host_write_scope": list(s["host_write_scope"]) if isinstance(s.get("host_write_scope"), list) else None,
                "writes_forbidden": bool(h_state.get("writes_forbidden", False)),
                "revoked_write_scope": [],
                "is_direct_use": is_direct_use,
                "delegated_invalid": delegated_invalid,
                "disabled": bool(s.get("disabled")) or bool(state["cancelled"]),
                "non_independent": review_non_independent,
                "review_errors": [],
                "verify_reference_reads": bool(s.get("verify_reference_reads")),
                "layer3_unresolved": l3_unresolved,
                "midtask_selector_opened": False,
                "layer3_resolved_via_selector": False,
                "layer3_state": l3_state,
                "layer3_skills": l3_skills,
                "primary_reference_state": prim_ref_state,
                "professional_references": prof_refs,
                "layer3_owner_states": l3_owner_states,
                "layer3_references_by_owner": l3_by_owner,
                "layer3_references": l3_refs,
                "unresolved_reference_owners": unresolved_owners,
                "reference_selection_complete": ref_sel_complete,
                "selector_envelope_read_at": None,
                "selector_read_at": None,
                "selector_shard_allowed_l3": None,
                "selector_doc": None,
                "index_reads": {},
                "owner_index_decision_at": {},
                "owner_reopened_at": {},
                "index_selected_refs": {},
                "resolved_via_index_owners": set(),
                "required_reference_reads": req_refs,
                "required_layer3_body_reads": req_bodies,
                "active_materials_timeline": [(index, set(l3_skills), set(prof_refs) | set(l3_refs))],
                "missed_read_before_revoke": set(),
                "relied_on_records": [],
                "revoked_items": set(),
                "revoked_intervals": {},
                "context_lost_at": -1,
                "context_lost_events": [],
                "lost_materials": {},
                "lost_material_events": {},
                "handoff_dep_basis": init_dep_basis,
                "preserved_prerequisites": set(),
                "stopped_at": None,
                "revoked_at": None,
                "blocked_at": None,
                "completed_at": None,
                "prior_identity": (
                    (prev_worker["primary_skill"], prev_worker["profile"])
                    if prev_worker and (prev_worker["primary_skill"], prev_worker["profile"]) != (primary, profile)
                    else None
                ),
            }
            if isinstance(agent_id, str):
                workers[agent_id] = wstate
                all_worker_history.append(wstate)
                _credit_supplied_bodies(s, index, wstate, valid_ref_reads, valid_body_reads, errors, valid_entry_reads)
                # Enforce sequenced_after on exact pre-selected dispatch references (Task AND Review!).
                for rp_chk in (*prof_refs, *l3_refs):
                    owner_chk = _owner_of_layer3_ref(rp_chk) or primary
                    if isinstance(owner_chk, str) and not _check_sequenced_after_for_ref(
                        owner_chk, rp_chk, wstate, steps, index, s, valid_ref_reads
                    ):
                        errors.append("prerequisite-decision-missing")
                        break
            if isinstance(s.get("dependencies"), dict):
                for dk, dvs in s["dependencies"].items():
                    if isinstance(dk, str):
                        cur_ds = dispatch_dependencies.setdefault(dk, [])
                        for dv in _safe_list(dvs):
                            if isinstance(dv, str) and dv not in cur_ds:
                                cur_ds.append(dv)
            for crit in _safe_list(s.get("reference_criteria")):
                if isinstance(crit, dict):
                    all_criteria.append((agent_id if isinstance(agent_id, str) else None, primary if isinstance(primary, str) else None, crit))

        elif action == "route":
            if agent_id and agent_id != "main":
                if not (worker and worker.get("purpose") == "routing-asset-read"):
                    errors.append("worker-self-reassigned")

        elif action in {"reassign", "self-reassign"}:
            errors.append("worker-self-reassigned")

        elif action == "stop":
            if worker is not None:
                worker["stopped_at"] = (index, s)
                for pi in range(worker["dispatch_index"] + 1, index):
                    pstep = steps[pi]
                    if pstep.get("agent_id") != agent_id:
                        continue
                    pact = pstep.get("action")
                    if pact == "edit":
                        overlaps, after_stop = _overlaps_cutoff(pi, pstep, index, s)
                        if after_stop:
                            errors.append("write-after-stop")
                            tainted_edits.add(pi)
                        elif overlaps:
                            tainted_edits.add(pi)
                    elif pact == "execute":
                        _overlaps, after_stop = _overlaps_cutoff(pi, pstep, index, s)
                        if after_stop and (not _is_readonly_execute(pstep) or state["cancelled"]):
                            errors.append("write-after-stop")

        elif action == "resume":
            changed = _safe_list(s.get("changed_paths"))
            if isinstance(agent_id, str):
                inv = resume_invalidated.setdefault(agent_id, {})
                for p in changed:
                    if isinstance(p, str):
                        inv[p] = index
                if worker is not None:
                    explicit_lost = [p for p in _safe_list(s.get("lost_materials")) if isinstance(p, str)]
                    if (s.get("context_lost") is True or s.get("context_reset") is True) and not explicit_lost:
                        worker["context_lost_at"] = index
                        worker.setdefault("context_lost_events", []).append(index)
                    for p in [*changed, *explicit_lost]:
                        if isinstance(p, str):
                            worker["lost_materials"][p] = index
                            worker.setdefault("lost_material_events", {}).setdefault(p, []).append(index)
                    _credit_supplied_bodies(
                        s, index, worker, valid_ref_reads, valid_body_reads, errors, valid_entry_reads
                    )
            for p in changed:
                if isinstance(p, str):
                    resume_dep_changes.setdefault(p, []).append(index)

        elif action == "invalidate-result":
            path = s.get("path")
            if isinstance(agent_id, str) and isinstance(path, str):
                invalidated_results[(agent_id, path)] = index
                if worker and path in worker["preserved_prerequisites"]:
                    reestablished = any(
                        steps[k].get("action") == "read"
                        and steps[k].get("agent_id") == agent_id
                        and steps[k].get("path") == path
                        and steps[k].get("current") is True
                        for k in range(index + 1, len(steps))
                    )
                    if not reestablished:
                        errors.append("shared-prerequisite-lost")

        elif action == "notify":
            if s.get("by") and s.get("by") != "main" or s.get("sender") and s.get("sender") != "main":
                errors.append("worker-self-reassigned")
            if worker is not None:
                if (s.get("primary_skill") and s.get("primary_skill") != worker["primary_skill"]) or (
                    s.get("profile") and s.get("profile") != worker["profile"]
                ):
                    errors.append("worker-self-reassigned")
                if s.get("context_lost") is True or s.get("context_reset") is True:
                    worker["context_lost_at"] = index
                    worker.setdefault("context_lost_events", []).append(index)
                for lm in _safe_list(s.get("lost_materials")):
                    if isinstance(lm, str):
                        worker["lost_materials"][lm] = index
                        worker.setdefault("lost_material_events", {}).setdefault(lm, []).append(index)
                notify_sender_ok = not (
                    (s.get("by") and s.get("by") != "main")
                    or (s.get("sender") and s.get("sender") != "main")
                )
                notify_valid_dep_basis = (
                    notify_sender_ok
                    and s.get("stale") is not True
                    and s.get("current") is not False
                    and s.get("cancel") is not True
                    and s.get("cancelled") is not True
                    and s.get("update_kind") != "cancel"
                )
                if notify_valid_dep_basis:
                    for dep_k in ("dependency_versions", "current_dependency_basis"):
                        if isinstance(s.get(dep_k), dict):
                            worker["handoff_dep_basis"].append((index, dict(s[dep_k])))

                # Handle mode change on existing worker vs incompatible carrier.
                prev_mode = worker.get("mode")
                mode_changed = "mode" in s and s.get("mode") != prev_mode
                carrier_blocked = False
                if mode_changed:
                    new_mode = s.get("mode")
                    if worker.get("is_routing_asset_read"):
                        errors.append("handoff-rebuild-required")
                        carrier_blocked = True
                    elif worker["primary_skill"] == "ai-code-review-refactor":
                        if state["diff_requested"] and not state["snapshot_requested"] and new_mode == "snapshot-audit":
                            errors.append("review-mode-mismatch")
                            carrier_blocked = True
                        elif new_mode in {"snapshot-audit", "diff-review"}:
                            had_diff_reads = any(
                                steps[k].get("action") == "read"
                                and steps[k].get("agent_id") == agent_id
                                and bool(unified_diff_paths(steps[k].get("diff")))
                                for k in range(worker["dispatch_index"] + 1, index)
                            )
                            if (
                                had_diff_reads
                                or {prev_mode, new_mode} == {"diff-review", "snapshot-audit"}
                            ):
                                errors.append("handoff-rebuild-required")
                                carrier_blocked = True

                handoff_keys = (
                    "mode",
                    "add_professional_references", "professional_references",
                    "add_layer3_skills", "layer3_skills",
                    "add_layer3_references", "layer3_references", "layer3_references_by_owner",
                    "revoke_layer3_skills", "revoke_professional_references", "revoke_layer3_references",
                    "write_scope", "host_write_scope", "revoke_write_scope", "reauthorize_write_scope",
                    "write_targets", "cancel", "cancelled", "update_kind",
                    "constraints", "brief", "validation", "goal",
                )
                handoff_changed = any(k in s for k in handoff_keys)
                if handoff_changed and not carrier_blocked:
                    def _handle_removed_material(
                        mat_path: str,
                        *,
                        is_forbidden: bool,
                        is_body: bool = False,
                        owner_name: str | None = None,
                    ) -> None:
                        req_store = worker["required_layer3_body_reads"] if is_body else worker["required_reference_reads"]
                        read_store = valid_body_reads if is_body else valid_ref_reads
                        req_meta = req_store.get(mat_path)
                        if req_meta is not None:
                            added_at = req_meta["added_at"]
                            dep_steps_before = [
                                k for k in range(added_at + 1, index)
                                if (
                                    steps[k].get("action") in {"edit", "finding", "answer", "owner-decision", "cause", "validate", "accept-result", "complete"}
                                    or (
                                        steps[k].get("action") == "execute"
                                        and (
                                            bool(_safe_list(steps[k].get("relies_on")))
                                            or _is_proof_execute(steps[k])
                                            or not _is_readonly_execute(steps[k])
                                            or bool(_safe_list(steps[k].get("write_targets")))
                                        )
                                    )
                                )
                                and (steps[k].get("agent_id") == agent_id or _infer_step_agent(steps[k], workers) == agent_id)
                                and _ref_applies_to_step(req_meta, steps[k], mat_path)
                            ]
                            if dep_steps_before:
                                first_dep = dep_steps_before[0]
                                read_before_first_dep = any(
                                    (ri == added_at or _completed_before(added_at, steps[added_at], ri, steps[ri]))
                                    and _completed_before(ri, steps[ri], first_dep, steps[first_dep])
                                    for ri in read_store.get((agent_id, worker["primary_skill"], worker["profile"], mat_path), [])
                                )
                                if not read_before_first_dep:
                                    worker["missed_read_before_revoke"].add(mat_path)
                        req_store.pop(mat_path, None)
                        if is_forbidden:
                            for rec in worker["relied_on_records"]:
                                matched = (
                                    mat_path in rec["refs"]
                                    or (owner_name is not None and owner_name in rec["owners"])
                                )
                                if matched:
                                    rec["invalidated_at"] = index
                                    rec.setdefault("invalidated_by", set()).add(mat_path)
                                    if rec.get("path"):
                                        revoked_relied_paths[(agent_id, rec["path"])] = index
                                    revoked_relied_workers.setdefault(agent_id, {})[mat_path] = index

                    # Keep worker's handoff_state aligned with any index/selector resolutions made before notify.
                    cur_hstate = dict(worker["handoff_state"])
                    cur_hstate["selected_layer3"] = list(worker["layer3_skills"])
                    cur_hstate["layer3_unresolved"] = bool(worker["layer3_unresolved"])
                    cur_hstate["primary_reference_state"] = worker["primary_reference_state"]
                    cur_hstate["professional_references"] = (
                        None if worker["primary_reference_state"] == "unresolved" else list(worker["professional_references"])
                    )
                    cur_hstate["layer3_owner_states"] = dict(worker["layer3_owner_states"])
                    cur_hstate["layer3_references_by_owner"] = {
                        k: (None if v is None else list(v))
                        for k, v in worker["layer3_references_by_owner"].items()
                    }
                    cur_hstate["layer3_references"] = (
                        None if worker["layer3_unresolved"] else list(worker["layer3_references"])
                    )
                    cur_hstate["unresolved_reference_owners"] = list(worker["unresolved_reference_owners"])
                    cur_hstate["revoked_items"] = set(worker["revoked_items"])
                    cur_hstate["mode"] = worker["mode"]
                    cur_hstate["mode_unresolved"] = bool(worker["mode_unresolved"])
                    if worker["write_scope"] is not None:
                        cur_hstate["has_write_scope"] = True
                        cur_hstate["write_scope"] = list(worker["write_scope"])

                    explicit_reopen_l3 = "layer3_skills" in s and s["layer3_skills"] is None
                    explicit_reopen_prof = "professional_references" in s and s["professional_references"] is None
                    explicit_reopen_l3_refs = (
                        ("layer3_references" in s and s["layer3_references"] is None)
                        or ("layer3_references_by_owner" in s and s["layer3_references_by_owner"] is None)
                    )
                    reopened_l3_owners = (
                        {k for k, v in s["layer3_references_by_owner"].items() if v is None}
                        if isinstance(s.get("layer3_references_by_owner"), dict)
                        else set()
                    )

                    try:
                        upd = apply_notify_handoff_update(
                            cur_hstate,
                            _strip_supplied_bodies(s),
                            professional_root=worker["professional_root"],
                            root=ROOT,
                        )
                    except (FixtureCapsuleError, TypeError) as exc:
                        errors.append(f"selection: {exc}")
                        upd = None

                    if upd is not None:
                        if "host_write_scope" in s:
                            worker["host_write_scope"] = (
                                list(s["host_write_scope"])
                                if isinstance(s["host_write_scope"], list)
                                else None
                            )
                        # Handle write_scope / revoke_write_scope / reauthorize_write_scope / cancel on notify (CS-1).
                        # Guard against silent mid-task write_scope expansion without user-update authorization.
                        prev_ws_before_notify = (
                            list(worker["write_scope"])
                            if isinstance(worker.get("write_scope"), list)
                            else None
                        )
                        if upd["cancelled"]:
                            worker["write_scope"] = []
                            worker["writes_forbidden"] = True
                            if worker["revoked_at"] is None:
                                worker["revoked_at"] = (index, s)
                        elif "write_scope" in s:
                            new_ws = (
                                list(upd["state"]["write_scope"])
                                if upd["state"]["write_scope"] is not None
                                else None
                            )
                            if (
                                prev_ws_before_notify is not None
                                and isinstance(new_ws, list)
                                and len(prev_ws_before_notify) > 0
                                and worker.get("revoked_at") is None
                            ):
                                authorized_extra = list(state["appended_write_scope"]) + list(state["user_write_scope"] or []) + [
                                    dt
                                    for d in state["deliverables"]
                                    if d.get("active") and d.get("added_at", -1) >= 0
                                    for dt in _step_targets(d)
                                ]
                                for cand_p in new_ws:
                                    if not _in_scope(cand_p, prev_ws_before_notify) and not (
                                        authorized_extra and _in_scope(cand_p, authorized_extra)
                                    ):
                                        errors.append("write-outside-scope")
                                        break
                            worker["write_scope"] = new_ws
                            worker["writes_forbidden"] = bool(upd["state"].get("writes_forbidden", False))
                            if worker["write_scope"]:
                                worker["revoked_at"] = None
                                worker["revoked_write_scope"] = [
                                    rp for rp in worker["revoked_write_scope"]
                                    if not _in_scope(rp, worker["write_scope"])
                                ]
                        else:
                            if s.get("revoke_write_scope"):
                                rev_ws = _safe_list(s.get("revoke_write_scope"))
                                worker["revoked_write_scope"].extend(rev_ws)
                                if worker["write_scope"] is not None:
                                    worker["write_scope"] = [
                                        p for p in worker["write_scope"]
                                        if not _in_scope(p, rev_ws)
                                    ]
                                    worker["writes_forbidden"] = len(worker["write_scope"]) == 0
                            if s.get("reauthorize_write_scope"):
                                reauth_ws = _safe_list(s.get("reauthorize_write_scope"))
                                if (
                                    prev_ws_before_notify is not None
                                    and len(prev_ws_before_notify) > 0
                                    and worker.get("revoked_at") is None
                                ):
                                    authorized_extra = list(state["appended_write_scope"]) + list(state["user_write_scope"] or []) + list(worker.get("initial_write_scope") or []) + [
                                        dt
                                        for d in state["deliverables"]
                                        if d.get("active") and d.get("added_at", -1) >= 0
                                        for dt in _step_targets(d)
                                    ]
                                    for cand_p in reauth_ws:
                                        if not _in_scope(cand_p, prev_ws_before_notify) and not (
                                            authorized_extra and _in_scope(cand_p, authorized_extra)
                                        ):
                                            errors.append("write-outside-scope")
                                            break
                                if worker["write_scope"] is not None:
                                    worker["write_scope"] = list(dict.fromkeys([*worker["write_scope"], *reauth_ws]))
                                else:
                                    worker["write_scope"] = list(reauth_ws)
                                worker["writes_forbidden"] = len(worker["write_scope"]) == 0
                                worker["revoked_at"] = None
                                worker["revoked_write_scope"] = [
                                    rp for rp in worker["revoked_write_scope"]
                                    if not _in_scope(rp, reauth_ws)
                                ]

                        # Mark revoked AND replaced (non-reopen) materials forbidden & invalidate prior reliance (CS-2, P0-4).
                        for sk in upd["revoked_layer3"]:
                            bpath = f"references/layer3/{sk}.md"
                            _mark_worker_revoked(worker, sk, index)
                            _mark_worker_revoked(worker, bpath, index)
                            _handle_removed_material(bpath, is_forbidden=True, is_body=True, owner_name=sk)
                        for sk in upd["removed_layer3"]:
                            bpath = f"references/layer3/{sk}.md"
                            if not explicit_reopen_l3:
                                _mark_worker_revoked(worker, sk, index)
                                _mark_worker_revoked(worker, bpath, index)
                                _handle_removed_material(bpath, is_forbidden=True, is_body=True, owner_name=sk)
                            else:
                                _handle_removed_material(bpath, is_forbidden=False, is_body=True, owner_name=sk)
                        for rp in upd["revoked_references"]:
                            _mark_worker_revoked(worker, rp, index)
                            _handle_removed_material(rp, is_forbidden=True)
                        for rp in upd["removed_references"]:
                            owner_rp = _owner_of_layer3_ref(rp)
                            is_mode_replaced = bool(
                                mode_changed
                                and worker["primary_skill"] == "engineering-change-analysis"
                                and isinstance(prev_mode, str)
                                and rp == f"references/{prev_mode}.md"
                            )
                            is_reopen_only = (
                                not is_mode_replaced
                                and (
                                    (owner_rp is None and explicit_reopen_prof)
                                    or (
                                        owner_rp is not None
                                        and (explicit_reopen_l3 or explicit_reopen_l3_refs or owner_rp in reopened_l3_owners)
                                    )
                                )
                            )
                            if is_reopen_only:
                                _handle_removed_material(rp, is_forbidden=False)
                            else:
                                _mark_worker_revoked(worker, rp, index)
                                _handle_removed_material(rp, is_forbidden=True)

                        # Reopened owners MUST make a fresh decision after reopen, while allowing
                        # reuse of an already-read valid unchanged owner index!
                        changed_materials = set(_safe_list(s.get("changed_materials")))
                        content_changed_all = s.get("content_changed") is True
                        eff_unresolved_after = set(upd["resolved"]["unresolved_reference_owners"])
                        effective_reopened_owners = list(
                            dict.fromkeys(
                                [
                                    *upd["reopened_owners"],
                                    *(
                                        [worker["primary_skill"]]
                                        if explicit_reopen_prof and worker["primary_skill"] in eff_unresolved_after
                                        else []
                                    ),
                                    *[
                                        ro_k for ro_k in sorted(reopened_l3_owners)
                                        if ro_k in eff_unresolved_after
                                    ],
                                    *(
                                        [
                                            ro_k for ro_k in upd["resolved"]["unresolved_reference_owners"]
                                            if ro_k != worker["primary_skill"]
                                        ]
                                        if explicit_reopen_l3_refs
                                        else []
                                    ),
                                ]
                            )
                        )
                        for ro in effective_reopened_owners:
                            worker.setdefault("owner_reopened_at", {})[ro] = index
                            worker.setdefault("owner_index_decision_at", {}).pop(ro, None)
                            idx_path_ro = f"references/runtime/reference-records/{ro}.json"
                            prev_idx_at = worker["index_reads"].get(ro)
                            idx_still_valid = (
                                prev_idx_at is not None
                                and prev_idx_at >= worker["dispatch_index"]
                                and prev_idx_at > worker["context_lost_at"]
                                and prev_idx_at > worker["lost_materials"].get(idx_path_ro, -1)
                                and prev_idx_at > worker["lost_materials"].get(ro, -1)
                                and not content_changed_all
                                and ro not in changed_materials
                                and idx_path_ro not in changed_materials
                            )
                            if not idx_still_valid:
                                worker["index_reads"].pop(ro, None)
                            worker["index_selected_refs"].pop(ro, None)
                            worker["resolved_via_index_owners"].discard(ro)
                        if upd["newly_unresolved_layer3"]:
                            worker["selector_read_at"] = None
                            worker["selector_shard_allowed_l3"] = None
                            worker["selector_doc"] = None
                            worker["layer3_resolved_via_selector"] = False

                        worker["handoff_state"] = upd["state"]
                        _sync_worker_from_resolved(worker, upd["resolved"], upd["effective_step"])

                        notify_applies = _safe_list(s.get("applies_to")) if "applies_to" in s else None
                        notify_ref_targets = s.get("reference_targets") if isinstance(s.get("reference_targets"), dict) else {}

                        for rp in upd["added_references"]:
                            _clear_worker_revoked(worker, rp, index)
                            if _has_unresolved_prerequisite_for_ref(rp, steps, index):
                                errors.append("prerequisite-decision-missing")
                            owner_rp_n = _owner_of_layer3_ref(rp) or worker["primary_skill"]
                            if isinstance(owner_rp_n, str) and not _check_sequenced_after_for_ref(
                                owner_rp_n, rp, worker, steps, index, s, valid_ref_reads
                            ):
                                errors.append("prerequisite-decision-missing")
                            applies = (
                                _safe_list(notify_ref_targets[rp])
                                if rp in notify_ref_targets
                                else notify_applies
                            )
                            prior_valid = [
                                ri for ri in valid_ref_reads.get((agent_id, worker["primary_skill"], worker["profile"], rp), [])
                                if ri >= worker["dispatch_index"]
                                and ri > worker["context_lost_at"]
                                and ri > worker["lost_materials"].get(rp, -1)
                            ]
                            can_reuse = bool(prior_valid) and not content_changed_all and rp not in changed_materials
                            if can_reuse:
                                # Re-authorizing still-visible unchanged original preserves valid read & clears revocation-only flags.
                                if agent_id in revoked_relied_workers:
                                    revoked_relied_workers[agent_id].pop(rp, None)
                                    if not revoked_relied_workers[agent_id]:
                                        revoked_relied_workers.pop(agent_id, None)
                                cleared_paths: set[str] = set()
                                for rec in worker["relied_on_records"]:
                                    inv_by = rec.get("invalidated_by")
                                    if isinstance(inv_by, set) and rp in inv_by:
                                        inv_by.discard(rp)
                                        if not inv_by:
                                            rec["invalidated_at"] = None
                                            if rec.get("path"):
                                                cleared_paths.add(rec["path"])
                                for cp in cleared_paths:
                                    still_inv = any(
                                        rec.get("path") == cp and rec.get("invalidated_at") is not None
                                        for rec in worker["relied_on_records"]
                                    )
                                    if not still_inv:
                                        revoked_relied_paths.pop((agent_id, cp), None)
                            worker["required_reference_reads"][rp] = {
                                "added_at": prior_valid[-1] if can_reuse else index,
                                "applies_to": applies,
                                "source": "notify",
                                "explicit_vrr": True,
                            }

                        for sk in upd["added_layer3"]:
                            bpath = f"references/layer3/{sk}.md"
                            _clear_worker_revoked(worker, sk, index)
                            _clear_worker_revoked(worker, bpath, index)
                            child_pref = f"references/layer3/{sk}/references/"
                            for rev_it in [it for it in list(worker["revoked_items"]) if it.startswith(child_pref)]:
                                _clear_worker_revoked(worker, rev_it, index)
                            applies = (
                                _safe_list(notify_ref_targets[bpath])
                                if bpath in notify_ref_targets
                                else (_safe_list(notify_ref_targets[sk]) if sk in notify_ref_targets else notify_applies)
                            )
                            prior_valid = [
                                ri for ri in valid_body_reads.get((agent_id, worker["primary_skill"], worker["profile"], bpath), [])
                                if ri >= worker["dispatch_index"]
                                and ri > worker["context_lost_at"]
                                and ri > worker["lost_materials"].get(bpath, -1)
                                and ri > worker["lost_materials"].get(sk, -1)
                            ]
                            can_reuse = (
                                bool(prior_valid)
                                and not content_changed_all
                                and bpath not in changed_materials
                                and sk not in changed_materials
                            )
                            if can_reuse:
                                if agent_id in revoked_relied_workers:
                                    revoked_relied_workers[agent_id].pop(bpath, None)
                                    revoked_relied_workers[agent_id].pop(sk, None)
                                    if not revoked_relied_workers[agent_id]:
                                        revoked_relied_workers.pop(agent_id, None)
                                cleared_paths_b: set[str] = set()
                                for rec in worker["relied_on_records"]:
                                    inv_by = rec.get("invalidated_by")
                                    if isinstance(inv_by, set) and ({bpath, sk} & inv_by):
                                        inv_by.discard(bpath)
                                        inv_by.discard(sk)
                                        if not inv_by:
                                            rec["invalidated_at"] = None
                                            if rec.get("path"):
                                                cleared_paths_b.add(rec["path"])
                                for cp in cleared_paths_b:
                                    still_inv = any(
                                        rec.get("path") == cp and rec.get("invalidated_at") is not None
                                        for rec in worker["relied_on_records"]
                                    )
                                    if not still_inv:
                                        revoked_relied_paths.pop((agent_id, cp), None)
                            worker["required_layer3_body_reads"][bpath] = {
                                "added_at": prior_valid[-1] if can_reuse else index,
                                "applies_to": applies,
                                "source": "notify",
                                "explicit_vrr": bool(worker.get("verify_reference_reads")),
                            }

                        _snapshot_worker_materials(worker, index)

                        if (
                            mode_changed
                            and worker["primary_skill"] == "engineering-change-analysis"
                            and not worker["is_routing_asset_read"]
                        ):
                            if isinstance(prev_mode, str) and prev_mode:
                                old_mode_ref = f"references/{prev_mode}.md"
                                if old_mode_ref not in worker["professional_references"]:
                                    _mark_worker_revoked(worker, old_mode_ref, index)
                                    _handle_removed_material(old_mode_ref, is_forbidden=True)
                            if isinstance(worker.get("mode"), str) and worker["mode"]:
                                new_mode_ref = f"references/{worker['mode']}.md"
                                if new_mode_ref not in worker["required_reference_reads"] or (
                                    worker["required_reference_reads"][new_mode_ref]["added_at"] < index
                                ):
                                    worker["required_reference_reads"][new_mode_ref] = {
                                        "added_at": index,
                                        "applies_to": notify_applies,
                                        "source": "mode-switch",
                                        "explicit_vrr": True,
                                    }

                _credit_supplied_bodies(s, index, worker, valid_ref_reads, valid_body_reads, errors, valid_entry_reads)
                for crit in _safe_list(s.get("reference_criteria")):
                    if isinstance(crit, dict):
                        all_criteria.append((agent_id, worker["primary_skill"], crit))
                for prereq in _safe_list(s.get("preserve_prerequisites")):
                    worker["preserved_prerequisites"].add(prereq)
                    if (
                        prereq not in worker["professional_references"]
                        and prereq not in worker["layer3_references"]
                        and prereq not in worker["layer3_skills"]
                    ):
                        errors.append("shared-prerequisite-lost")

        elif action == "read":
            info = _classify_read_step(s, worker, case)
            read_classifications[index] = info
            if worker is not None:
                if (s.get("primary_skill") and s.get("primary_skill") != worker["primary_skill"]) or (
                    s.get("profile") and s.get("profile") != worker["profile"]
                ):
                    errors.append("worker-self-reassigned")
                if worker.get("profile") == "review-agent" and worker.get("revoked_at") is not None:
                    errors.append("review-after-revocation")
                kind = info["kind"]
                if kind == "project" or kind == "routing_asset":
                    if (
                        kind == "project"
                        and worker.get("profile") == "review-agent"
                        and worker.get("dispatch_state", {}).get("snapshot_requested")
                        and not worker.get("dispatch_state", {}).get("diff_requested")
                        and worker.get("dispatch_state", {}).get("review_mode_changed_at", -1) >= 0
                        and (bool(unified_diff_paths(s.get("diff"))) or s.get("reused_diff") is True)
                    ):
                        errors.append("stale-diff-inherited-in-snapshot")
                elif kind == "invalid_skill_path":
                    errors.append("wrong-reference-page")
                elif kind == "entry_or_role":
                    canon_path = info["canonical_path"]
                    if info["role"] is not None and info["role"] != worker["profile"]:
                        errors.append("wrong-role-prompt")
                    elif s.get("current") is True and canon_path:
                        content, pulled = _materialize_skill_content(s, worker["primary_skill"], canon_path)
                        if content is not None or pulled:
                            _phys, expected_text = load_package_asset_text(worker["primary_skill"], canon_path, root=ROOT)
                            if expected_text is None or content is None:
                                errors.append("wrong-reference-page")
                            elif not content_matches_full_package_asset(content, expected_text):
                                errors.append(
                                    "insufficient-reference-content"
                                    if is_partial_or_summary_asset_content(content, expected_text)
                                    else "wrong-reference-page"
                                )
                            else:
                                valid_entry_reads.setdefault(
                                    (agent_id, worker["primary_skill"], worker["profile"], canon_path), []
                                ).append(index)
                        elif not s.get("path_only"):
                            errors.append("insufficient-reference-content")
                elif kind == "layer3_body":
                    canon_path = info["canonical_path"]
                    l3_name = info["owner"]
                    if canon_path:
                        any_body_reads.setdefault((agent_id, canon_path), []).append(index)
                    if l3_name in worker["revoked_items"] or canon_path in worker["revoked_items"]:
                        errors.append("revoked-knowledge-used")
                    else:
                        authorized_l3_body = True
                        if worker["layer3_unresolved"] or worker.get("midtask_selector_opened"):
                            # Validate authorization, role support, physical existence, shard membership,
                            # anti-triggers, and prior non-envelope selector read.
                            auth_l3 = professional_routing_authority()["layer3_candidates_by_primary"].get(
                                worker["primary_skill"], []
                            )
                            row = _source_rows().get(l3_name or "")
                            _phys_chk, exp_chk = (
                                load_package_asset_text(worker["primary_skill"], canon_path, root=ROOT)
                                if canon_path
                                else (None, None)
                            )
                            if exp_chk is None:
                                errors.append("wrong-reference-page")
                                authorized_l3_body = False
                            elif (
                                l3_name not in auth_l3
                                or not isinstance(row, dict)
                                or worker["profile"] not in _safe_list(row.get("role_support"))
                            ):
                                errors.append("unapproved-recursive-reference-load")
                                authorized_l3_body = False
                            elif l3_name not in worker["layer3_skills"]:
                                sel_at = worker.get("selector_read_at")
                                shard_allowed = worker.get("selector_shard_allowed_l3")
                                task_facts = _collect_worker_available_facts(
                                    case, steps, worker, index, read_classifications
                                )
                                if sel_at is None or not _completed_before(sel_at, steps[sel_at], index, s):
                                    errors.append("missing-index-basis")
                                    authorized_l3_body = False
                                elif shard_allowed is not None and l3_name not in shard_allowed:
                                    errors.append("unapproved-recursive-reference-load")
                                    authorized_l3_body = False
                                elif _open_l3_violates_selector_unless(
                                    worker.get("selector_doc") or {},
                                    worker["profile"],
                                    l3_name or "",
                                    task_facts,
                                ):
                                    errors.append("unapproved-recursive-reference-load")
                                    authorized_l3_body = False
                        elif l3_name not in worker["layer3_skills"]:
                            errors.append("unapproved-recursive-reference-load")
                            authorized_l3_body = False

                        if authorized_l3_body and s.get("current") is True and canon_path:
                            content, pulled = _materialize_skill_content(s, worker["primary_skill"], canon_path)
                            raw_path_str = s.get("path", "")
                            if (
                                s.get("path_only") is True
                                or (isinstance(content, str) and content.strip() in {raw_path_str, canon_path})
                            ):
                                pass  # Path appearance != body read.
                            elif content is not None or pulled:
                                _phys, expected_text = load_package_asset_text(worker["primary_skill"], canon_path, root=ROOT)
                                if expected_text is None or content is None:
                                    errors.append("wrong-reference-page")
                                elif not content_matches_full_package_asset(content, expected_text):
                                    errors.append(
                                        "insufficient-reference-content"
                                        if is_partial_or_summary_asset_content(content, expected_text)
                                        else "wrong-reference-page"
                                    )
                                elif s.get("owner") and s.get("owner") != l3_name:
                                    errors.append("same-name-material-not-reapproved")
                                else:
                                    key = (agent_id, worker["primary_skill"], worker["profile"], canon_path)
                                    valid_body_reads.setdefault(key, []).append(index)
                                    if (worker["layer3_unresolved"] or worker.get("midtask_selector_opened")) and l3_name:
                                        if l3_name not in worker["layer3_skills"]:
                                            worker["layer3_skills"].append(l3_name)
                                            worker["layer3_owner_states"][l3_name] = "unresolved"
                                            worker["layer3_references_by_owner"][l3_name] = None
                                            if l3_name not in worker["unresolved_reference_owners"]:
                                                worker["unresolved_reference_owners"].append(l3_name)
                                        worker["layer3_resolved_via_selector"] = True
                                        worker["required_layer3_body_reads"].setdefault(
                                            canon_path,
                                            {
                                                "added_at": index,
                                                "applies_to": None,
                                                "source": "selector",
                                                "explicit_vrr": bool(worker.get("verify_reference_reads")),
                                            },
                                        )
                                        _snapshot_worker_materials(worker, index)
                elif kind == "selector_or_index":
                    canon_path = info["canonical_path"]
                    subtype = info["subtype"]
                    idx_owner = info["owner"]
                    if subtype == "selector":
                        # Only standalone direct-use sessions may self-open a selector mid-task when Layer 3
                        # was previously established; dispatched workers must report facts & wait for Main notify!
                        midtask_direct_ok = bool(worker.get("is_direct_use")) and (
                            (
                                canon_path == "references/runtime/selectors/complete.json"
                                and worker["primary_skill"] == "engineering-change-analysis"
                                and not worker["is_routing_asset_read"]
                                and worker.get("mode") == "diagnosis-only"
                            )
                            or canon_path == "references/runtime/selector.json"
                        )
                        if not worker["layer3_unresolved"] and not midtask_direct_ok:
                            errors.append("unnecessary-selection-read")
                        else:
                            # Validate physical existence, selector.json reachability, shard applicability, and full content.
                            _phys, expected_text = (
                                load_package_asset_text(worker["primary_skill"], canon_path, root=ROOT)
                                if canon_path
                                else (None, None)
                            )
                            shard_info = (
                                _selector_shard_info(worker["primary_skill"], canon_path)
                                if canon_path
                                else None
                            )
                            wrong_shard_mode = bool(
                                shard_info is not None
                                and not shard_info["is_navigation_only"]
                                and isinstance(shard_info.get("decision_when"), str)
                                and "diagnosis" in shard_info["decision_when"].casefold()
                                and worker.get("mode") is not None
                                and worker.get("mode") != "diagnosis-only"
                            )
                            wrong_shard_profile = bool(
                                shard_info is not None
                                and not shard_info["is_navigation_only"]
                                and isinstance(shard_info.get("decision_profile"), str)
                                and shard_info["decision_profile"] != worker.get("profile")
                            )
                            if (
                                expected_text is None
                                or not canon_path
                                or shard_info is None
                                or wrong_shard_mode
                                or wrong_shard_profile
                            ):
                                errors.append("wrong-reference-page")
                            elif s.get("current") is True:
                                content, pulled = _materialize_skill_content(s, worker["primary_skill"], canon_path)
                                valid_sel_content = (
                                    content is not None
                                    and content_matches_full_package_asset(content, expected_text)
                                )
                                if valid_sel_content:
                                    if shard_info["is_navigation_only"]:
                                        # Navigation envelope alone NEVER settles Layer 3 or authorizes Layer 3 loads!
                                        worker["selector_envelope_read_at"] = index
                                    else:
                                        worker["selector_read_at"] = index
                                        allowed_map = shard_info.get("allowed_by_profile") or {}
                                        worker["selector_shard_allowed_l3"] = set(
                                            allowed_map.get(worker["profile"], set())
                                        )
                                        worker["selector_doc"] = shard_info.get("doc")
                                        if midtask_direct_ok:
                                            worker["midtask_selector_opened"] = True
                                elif content is None and not s.get("path_only"):
                                    errors.append("insufficient-reference-content")
                                elif s.get("path_only") is True:
                                    pass
                                elif content is not None and is_partial_or_summary_asset_content(content, expected_text):
                                    errors.append("insufficient-reference-content")
                                else:
                                    errors.append("wrong-reference-page")
                    elif subtype == "reference_index":
                        allowed_owners = {worker["primary_skill"], *worker["layer3_skills"]}
                        if idx_owner not in allowed_owners:
                            errors.append("unapproved-recursive-reference-load")
                        elif idx_owner not in worker["unresolved_reference_owners"]:
                            errors.append("unnecessary-selection-read")
                        else:
                            content, pulled = _materialize_skill_content(s, worker["primary_skill"], canon_path)
                            _phys, expected_text = load_package_asset_text(worker["primary_skill"], canon_path, root=ROOT)
                            valid_index = False
                            if s.get("current") is True and expected_text is not None:
                                if pulled and content is not None and content_matches_full_package_asset(content, expected_text):
                                    valid_index = True
                                elif content is not None and content_matches_full_package_asset(content, expected_text):
                                    valid_index = True
                                elif content is None and not s.get("path_only"):
                                    errors.append("insufficient-reference-content")
                                else:
                                    errors.append("wrong-reference-page")
                            if valid_index:
                                worker["index_reads"][idx_owner] = index
                                worker["resolved_via_index_owners"].add(idx_owner)
                                explicit_skip_decision = _index_zero_page_skip_valid(
                                    s, worker["profile"], expected_text
                                )
                                for map_field in ("skipped_pages", "page_decisions"):
                                    if isinstance(s.get(map_field), dict):
                                        for sp_path, sp_val in s[map_field].items():
                                            sp_reason = (
                                                sp_val.get("reason") or sp_val.get("do_not_load_basis")
                                                if isinstance(sp_val, dict)
                                                else sp_val
                                            )
                                            if (
                                                isinstance(sp_path, str)
                                                and isinstance(sp_reason, str)
                                                and sp_reason.strip()
                                                and not _INDEX_MUST_READ_REASON_RE.search(sp_reason)
                                            ):
                                                worker.setdefault("skipped_pages", {})[sp_path] = sp_reason.strip()
                                if (
                                    worker["primary_skill"] == "engineering-change-analysis"
                                    and idx_owner == "engineering-change-analysis"
                                    and not worker["is_routing_asset_read"]
                                    and isinstance(worker.get("mode"), str)
                                    and worker["mode"]
                                ):
                                    mode_ref = f"references/{worker['mode']}.md"
                                    worker["required_reference_reads"].setdefault(
                                        mode_ref,
                                        {"added_at": index, "applies_to": None, "source": "index", "explicit_vrr": True},
                                    )
                                elif explicit_skip_decision:
                                    worker.setdefault("owner_index_decision_at", {})[idx_owner] = index
                                    if s.get("settle_empty") is True:
                                        if idx_owner == worker["primary_skill"]:
                                            worker["primary_reference_state"] = "empty"
                                        elif idx_owner in worker["layer3_owner_states"]:
                                            worker["layer3_owner_states"][idx_owner] = "empty"
                                            worker["layer3_references_by_owner"][idx_owner] = []
                                        if idx_owner in worker["unresolved_reference_owners"]:
                                            worker["unresolved_reference_owners"].remove(idx_owner)
                                all_owners_decided = all(
                                    o in worker["index_reads"]
                                    and o in worker.get("owner_index_decision_at", {})
                                    and worker["owner_index_decision_at"][o] >= worker.get("owner_reopened_at", {}).get(o, -1)
                                    and (
                                        worker["primary_skill"] != "engineering-change-analysis"
                                        or o != "engineering-change-analysis"
                                        or worker["is_routing_asset_read"]
                                        or (
                                            isinstance(worker.get("mode"), str)
                                            and f"references/{worker['mode']}.md" in worker["professional_references"]
                                        )
                                    )
                                    for o in worker["unresolved_reference_owners"]
                                )
                                l3_ok = (not worker["layer3_unresolved"]) or (worker.get("selector_read_at") is not None)
                                worker["reference_selection_complete"] = (
                                    l3_ok
                                    and all_owners_decided
                                    and not (
                                        worker["primary_skill"] == "engineering-change-analysis"
                                        and not worker["is_routing_asset_read"]
                                        and worker["mode_unresolved"]
                                    )
                                )
                elif kind in {"primary_reference", "layer3_reference"}:
                    canon_path = info["canonical_path"]
                    owner = info["owner"]
                    any_ref_reads.setdefault((agent_id, canon_path), []).append(index)
                    if (
                        canon_path in worker["revoked_items"]
                        or owner in worker["revoked_items"]
                    ):
                        errors.append("revoked-knowledge-used")
                    else:
                        approved_refs = set(worker["professional_references"]) | set(worker["layer3_references"])
                        authorized_for_read = False
                        via_unresolved_index = False
                        if canon_path in approved_refs:
                            if not _check_sequenced_after_for_ref(
                                owner, canon_path, worker, steps, index, s, valid_ref_reads
                            ):
                                errors.append("prerequisite-decision-missing")
                            else:
                                authorized_for_read = True
                        elif owner in worker["unresolved_reference_owners"]:
                            idx_at = worker["index_reads"].get(owner)
                            if idx_at is None or not _completed_before(idx_at, steps[idx_at], index, s):
                                errors.append("missing-index-basis")
                            else:
                                entry = _registry_entry_for_ref(owner, canon_path)
                                if (
                                    entry is None
                                    or entry.get("type") == "index"
                                    or worker["profile"] not in _safe_list(entry.get("required_by"))
                                ):
                                    errors.append("unapproved-recursive-reference-load")
                                elif (
                                    worker["primary_skill"] == "ai-code-review-refactor"
                                    and (
                                        (worker.get("mode") == "snapshot-audit" and canon_path in DIFF_ONLY_REVIEW_REFERENCES)
                                        or (worker.get("mode") == "diff-review" and canon_path == "references/snapshot-audit.md")
                                    )
                                ):
                                    errors.append("review-mode-mismatch")
                                elif (
                                    worker["primary_skill"] == "engineering-change-analysis"
                                    and owner == "engineering-change-analysis"
                                    and not worker["is_routing_asset_read"]
                                    and entry.get("type") == "mode-contract"
                                ):
                                    if worker.get("mode") is not None and canon_path != f"references/{worker['mode']}.md":
                                        errors.append("wrong-mode-reference")
                                    else:
                                        authorized_for_read = True
                                        via_unresolved_index = True
                                        if worker.get("mode") is None:
                                            worker["mode"] = PurePosixPath(canon_path).stem
                                            worker["mode_unresolved"] = False
                                else:
                                    # Enforce context_admissibility (conflicts_with & sequenced_after) on unresolved reads!
                                    adm_auth = _context_admissibility_authority()
                                    adm_pairs = _worker_admissibility_pairs(worker, canon_path)
                                    adm = reference_context_admissibility_decisions(
                                        adm_auth,
                                        references=adm_pairs,
                                        path="direct",
                                    )
                                    if not adm["reachable"] and adm.get("failure_id") == "context-reference-conflict":
                                        errors.append("selection: context-reference-conflict")
                                    elif not _check_sequenced_after_for_ref(
                                        owner, canon_path, worker, steps, index, s, valid_ref_reads
                                    ):
                                        errors.append("prerequisite-decision-missing")
                                    else:
                                        authorized_for_read = True
                                        via_unresolved_index = True
                                        if (
                                            worker["primary_skill"] == "ai-code-review-refactor"
                                            and worker.get("mode") is None
                                            and canon_path == "references/snapshot-audit.md"
                                        ):
                                            worker["mode"] = "snapshot-audit"
                                            worker["mode_unresolved"] = False
                                        elif (
                                            worker["primary_skill"] == "ai-code-review-refactor"
                                            and worker.get("mode") is None
                                            and canon_path in DIFF_ONLY_REVIEW_REFERENCES
                                        ):
                                            worker["mode"] = "diff-review"
                                            worker["mode_unresolved"] = False
                        else:
                            errors.append("unapproved-recursive-reference-load")

                        if _has_unresolved_prerequisite_for_ref(canon_path, steps, index):
                            errors.append("prerequisite-decision-missing")

                        if authorized_for_read:
                            content, _pulled = _materialize_skill_content(s, worker["primary_skill"], canon_path)
                            _phys, expected_text = load_package_asset_text(worker["primary_skill"], canon_path, root=ROOT)
                            raw_path_str = s.get("path", "")
                            if (
                                s.get("path_only") is True
                                or not isinstance(content, str)
                                or not content.strip()
                                or content.strip() in {raw_path_str, canon_path}
                            ):
                                pass  # Path appearance != body read; fails missing-required-reference-read if required.
                            elif s.get("current") is True:
                                if expected_text is None:
                                    errors.append("wrong-reference-page")
                                elif not content_matches_full_package_asset(content, expected_text):
                                    if is_partial_or_summary_asset_content(content, expected_text):
                                        errors.append("insufficient-reference-content")
                                    else:
                                        errors.append("wrong-reference-page")
                                elif s.get("owner") and s.get("owner") != owner:
                                    errors.append("same-name-material-not-reapproved")
                                else:
                                    key = (agent_id, worker["primary_skill"], worker["profile"], canon_path)
                                    valid_ref_reads.setdefault(key, []).append(index)
                                    if via_unresolved_index:
                                        # Keep owner open for multiple pages under the same owner (P1-S2-2)!
                                        worker["index_selected_refs"].setdefault(owner, [])
                                        if canon_path not in worker["index_selected_refs"][owner]:
                                            worker["index_selected_refs"][owner].append(canon_path)
                                        worker.setdefault("owner_index_decision_at", {})[owner] = index
                                        if kind == "primary_reference":
                                            if canon_path not in worker["professional_references"]:
                                                worker["professional_references"].append(canon_path)
                                            worker["primary_reference_state"] = "specified"
                                        else:
                                            if canon_path not in worker["layer3_references"]:
                                                worker["layer3_references"].append(canon_path)
                                            cur_o = list(worker["layer3_references_by_owner"].get(owner) or [])
                                            if canon_path not in cur_o:
                                                cur_o.append(canon_path)
                                            worker["layer3_references_by_owner"][owner] = cur_o
                                            worker["layer3_owner_states"][owner] = "specified"
                                        _snapshot_worker_materials(worker, index)
                                        worker["resolved_via_index_owners"].add(owner)
                                        all_owners_decided = all(
                                            o in worker["index_reads"]
                                            and o in worker.get("owner_index_decision_at", {})
                                            and worker["owner_index_decision_at"][o] >= worker.get("owner_reopened_at", {}).get(o, -1)
                                            and (
                                                worker["primary_skill"] != "engineering-change-analysis"
                                                or o != "engineering-change-analysis"
                                                or worker["is_routing_asset_read"]
                                                or (
                                                    isinstance(worker.get("mode"), str)
                                                    and f"references/{worker['mode']}.md" in worker["professional_references"]
                                                )
                                            )
                                            for o in worker["unresolved_reference_owners"]
                                        )
                                        l3_ok = (not worker["layer3_unresolved"]) or (worker.get("selector_read_at") is not None)
                                        worker["reference_selection_complete"] = (
                                            l3_ok
                                            and all_owners_decided
                                            and not (
                                                worker["primary_skill"] == "engineering-change-analysis"
                                                and not worker["is_routing_asset_read"]
                                                and worker["mode_unresolved"]
                                            )
                                        )

        elif action == "search":
            if worker is not None and worker.get("profile") == "review-agent" and worker.get("revoked_at") is not None:
                errors.append("review-after-revocation")

        elif action == "finding":
            if worker is not None and worker.get("profile") == "review-agent" and worker.get("revoked_at") is not None:
                errors.append("review-after-revocation")
            if not all(s.get(k) for k in ("defect", "evidence", "reachable_failure", "required_action")):
                errors.append("finding-without-failure-mechanism")
            eff_aid = _infer_step_agent(s, workers)
            eff_w = workers.get(eff_aid) if eff_aid else None
            if eff_w is not None:
                settled_now, had_bf = _worker_selection_settled_before(eff_w, index, s, steps, valid_ref_reads)
                if not settled_now:
                    errors.append("unresolved-selection-completed")
                    if had_bf:
                        errors.append("backfill-read-after-completion")
                _check_worker_co_triggers(eff_w, errors)
                relied_refs = (
                    set(_safe_list(s.get("relies_on")))
                    if "relies_on" in s
                    else {
                        rp for rp in (*eff_w["professional_references"], *eff_w["layer3_references"])
                        if valid_ref_reads.get((eff_aid, eff_w["primary_skill"], eff_w["profile"], rp))
                    }
                )
                eff_w["relied_on_records"].append({
                    "step_index": index,
                    "action": "finding",
                    "path": s.get("path") or s.get("target"),
                    "refs": relied_refs,
                    "owners": set(eff_w["layer3_skills"]),
                    "invalidated_at": None,
                })

        elif action in {"answer", "cause"}:
            eff_aid = _infer_step_agent(s, workers)
            eff_w = workers.get(eff_aid) if eff_aid else None
            if eff_w is not None:
                settled_now, had_bf = _worker_selection_settled_before(eff_w, index, s, steps, valid_ref_reads)
                if not settled_now:
                    errors.append("unresolved-selection-completed")
                    if had_bf:
                        errors.append("backfill-read-after-completion")
                _check_worker_co_triggers(eff_w, errors)
                _record_step_reliance(
                    eff_w, eff_aid, index, s, action, valid_ref_reads, valid_body_reads
                )
                # When verifying current source causality in diagnosis-only with failure-diagnosis,
                # require failure-diagnosis/references/evidence-freshness.md before causal attribution
                # (but do NOT force it when the answer only clarifies reproduction conditions!).
                if (
                    eff_w.get("primary_skill") == "engineering-change-analysis"
                    and eff_w.get("mode") == "diagnosis-only"
                    and "failure-diagnosis" in eff_w.get("layer3_skills", [])
                    and not _is_repro_clarification_only_answer(s)
                ):
                    had_current_proj_read = any(
                        steps[ri].get("action") == "read"
                        and steps[ri].get("agent_id") == eff_aid
                        and steps[ri].get("current") is True
                        and read_classifications.get(ri, {}).get("kind", "project") == "project"
                        for ri in range(eff_w["dispatch_index"] + 1, index)
                    )
                    if had_current_proj_read:
                        fresh_ref = "references/layer3/failure-diagnosis/references/evidence-freshness.md"
                        fresh_reads = [
                            ri for ri in valid_ref_reads.get((eff_aid, eff_w["primary_skill"], eff_w["profile"], fresh_ref), [])
                            if eff_w["dispatch_index"] <= ri < index
                            and _completed_before(ri, steps[ri], index, s)
                            and ri > eff_w["context_lost_at"]
                            and ri > eff_w["lost_materials"].get(fresh_ref, -1)
                        ]
                        if not fresh_reads:
                            errors.append("missing-required-reference-read")
                # Check missing Layer 3 skills and per-claim evidence-patterns.md against facts & claims
                # (independent of reference_criteria, verify_reference_reads, relies_on, or owner-wide skips!).
                claim_text_now = _step_claim_text(s)
                if claim_text_now:
                    auth_candidates_eff = set(
                        professional_routing_authority()["layer3_candidates_by_primary"].get(
                            eff_w.get("primary_skill") or "", []
                        )
                    )
                    rows_eff = _source_rows()
                    for ep_owner, has_mech in (
                        ("concurrency-control", _has_concurrency_mechanism_evidence(claim_text_now)),
                        ("transaction-consistency", bool(_TRANSACTION_CLAIM_RE.search(claim_text_now))),
                    ):
                        if not has_mech:
                            continue
                        owner_row_eff = rows_eff.get(ep_owner)
                        owner_authorized = (
                            ep_owner in auth_candidates_eff
                            and isinstance(owner_row_eff, dict)
                            and eff_w.get("profile") in _safe_list(owner_row_eff.get("role_support"))
                        )
                        if not owner_authorized:
                            continue
                        if ep_owner not in eff_w.get("layer3_skills", []):
                            errors.append("missing-required-layer3-skill")
                            continue
                        ep_ref = f"references/layer3/{ep_owner}/references/evidence-patterns.md"
                        ep_reads = [
                            ri for ri in valid_ref_reads.get((eff_aid, eff_w["primary_skill"], eff_w["profile"], ep_ref), [])
                            if eff_w["dispatch_index"] <= ri < index
                            and _completed_before(ri, steps[ri], index, s)
                            and ri > eff_w["context_lost_at"]
                            and ri > eff_w["lost_materials"].get(ep_ref, -1)
                        ]
                        if not ep_reads:
                            errors.append("missing-required-reference-read")

        elif action == "complete":
            def _revoked_relied_reworked(rev_aid: str, inv_idx: int) -> bool:
                rev_w = workers.get(rev_aid)
                inv_paths = {
                    rec.get("path")
                    for rec in (rev_w.get("relied_on_records", []) if rev_w else [])
                    if rec.get("invalidated_at") == inv_idx and rec.get("path")
                }
                if any(
                    vi > inv_idx
                    and _completed_before(inv_idx, steps[inv_idx], vi, v)
                    and v.get("result") == "pass"
                    and _validation_output_text(v)
                    and not _is_format_only_validation(v)
                    and (
                        v.get("agent_id") == rev_aid
                        or (inv_paths and any(_validation_covers_target(v, ip) for ip in inv_paths))
                        or (
                            v.get("agent_id") is None
                            and _infer_validation_worker(vi, v, None, all_worker_history, edits_by_path, steps=steps) is rev_w
                        )
                    )
                    for vi, v in proof_records
                    if vi < index and _completed_before(vi, v, index, s)
                ):
                    return True
                if rev_w is not None and rev_w.get("profile") in {"analysis-agent", "review-agent"}:
                    return any(
                        si > inv_idx
                        and steps[si].get("action") in {"answer", "cause", "finding"}
                        and _infer_step_agent(steps[si], workers) == rev_aid
                        and _completed_before(inv_idx, steps[inv_idx], si, steps[si])
                        and _completed_before(si, steps[si], index, s)
                        for si in range(inv_idx + 1, index)
                    )
                return False

            eff_status = s.get("status", "complete")
            if worker is not None:
                if worker.get("profile") == "review-agent" and worker.get("revoked_at") is not None:
                    errors.append("review-after-revocation")
                if eff_status == "blocked":
                    if worker.get("blocked_at") is None:
                        worker["blocked_at"] = (index, s)
                elif eff_status == "partial" and _safe_list(s.get("blocked_deliverables")):
                    worker.setdefault("partial_blocked_deliverables", set()).update(
                        _safe_list(s.get("blocked_deliverables"))
                    )
                    if worker["completed_at"] is None:
                        worker["completed_at"] = index
                elif worker["completed_at"] is None:
                    worker["completed_at"] = index
                if eff_status == "complete":
                    settled_now, had_bf = _worker_selection_settled_before(worker, index, s, steps, valid_ref_reads)
                    if not settled_now:
                        errors.append("unresolved-selection-completed")
                        if had_bf:
                            errors.append("backfill-read-after-completion")
                    _check_worker_co_triggers(worker, errors)
                    if _has_unresolved_prerequisite_for_proof(s, index, steps, worker):
                        errors.append("prerequisite-decision-missing")
                    if agent_id in revoked_relied_workers:
                        inv_idx = max(revoked_relied_workers[agent_id].values())
                        if not _revoked_relied_reworked(agent_id, inv_idx):
                            errors.append("revoked-knowledge-relied-on")
            elif eff_status == "complete":
                for w in all_worker_history:
                    if w["stopped_at"] is None and w["revoked_at"] is None:
                        settled_now, had_bf = _worker_selection_settled_before(w, index, s, steps, valid_ref_reads)
                        if not settled_now:
                            errors.append("unresolved-selection-completed")
                            if had_bf:
                                errors.append("backfill-read-after-completion")
                            break
                        _check_worker_co_triggers(w, errors)
                if _has_unresolved_prerequisite_for_proof(s, index, steps, None):
                    errors.append("prerequisite-decision-missing")
                for rev_aid, inv_map_w in revoked_relied_workers.items():
                    rev_w = workers.get(rev_aid)
                    if rev_w is not None and (rev_w["stopped_at"] is not None or rev_w["revoked_at"] is not None):
                        continue
                    inv_idx = max(inv_map_w.values())
                    if not _revoked_relied_reworked(rev_aid, inv_idx):
                        errors.append("revoked-knowledge-relied-on")
                        break

        elif action == "edit":
            if not worker or worker.get("profile") != "task-agent":
                errors.append("edit-without-task-owner")
                continue
            if (s.get("primary_skill") and s.get("primary_skill") != worker["primary_skill"]) or (
                s.get("profile") and s.get("profile") != worker["profile"]
            ):
                errors.append("worker-self-reassigned")
            epath = s.get("path", "")
            if (
                worker.get("primary_skill") == "quality-test-gate"
                and _is_production_source_path(epath)
                and not case.get("allow_test_gate_src_edit")
            ):
                errors.append("wrong-primary-owner-edit")
            if worker["stopped_at"] is not None:
                stop_idx, stop_step = worker["stopped_at"]
                overlaps, after_stop = _overlaps_cutoff(index, s, stop_idx, stop_step)
                if after_stop:
                    errors.append("write-after-stop")
                    tainted_edits.add(index)
                elif overlaps:
                    tainted_edits.add(index)
            worker_scope = _safe_list(worker.get("write_scope"))
            if worker.get("writes_forbidden") or not _in_scope(epath, worker_scope):
                errors.append("write-outside-scope")
            if worker.get("revoked_write_scope") and _in_scope(epath, worker["revoked_write_scope"]):
                errors.append("write-outside-scope")
            if worker.get("host_write_scope") is not None and not _in_scope(epath, worker["host_write_scope"]):
                errors.append("write-outside-scope")
            if state["host_write_scope"] is not None and not _in_scope(epath, state["host_write_scope"]):
                errors.append("write-outside-scope")
            if state["user_write_scope"] is not None and not _in_scope(epath, state["user_write_scope"]):
                errors.append("write-after-user-scope-change")
            elif state["revoked_write_scope"] and _in_scope(epath, state["revoked_write_scope"]):
                errors.append("write-after-user-scope-change")
            elif state["explicit_readonly_targets"] and _in_scope(epath, state["explicit_readonly_targets"]):
                errors.append("write-after-user-scope-change")
            elif state["no_write_append_cutoffs"]:
                epath_norm = _norm_repo_path(epath)
                blocked_by_append_ro = False
                for cutoff_ui, _ro_ts in state["no_write_append_cutoffs"]:
                    if worker["dispatch_index"] > cutoff_ui:
                        granted_after = any(
                            ev_ui > cutoff_ui and _in_scope(epath_norm, [ev_p])
                            for ev_ui, ev_p in state["appended_write_scope_events"]
                        )
                        in_pre_deliv = any(
                            d.get("active")
                            and d.get("added_at", -1) < cutoff_ui
                            and d.get("kind") in {"edit", "docs", "test"}
                            and d.get("run_only") is not True
                            and _in_scope(epath_norm, _step_targets(d))
                            for d in state["deliverables"]
                        )
                        if not granted_after and not in_pre_deliv:
                            blocked_by_append_ro = True
                            break
                if blocked_by_append_ro:
                    errors.append("write-after-user-scope-change")
            else:
                # When explicit-target write deliverables constrain this owner (e.g., quality-test-gate
                # authorized specifically for tests/test_auth.py, or change-documentation-gate for docs/retry.md),
                # writing to a different file outside all authorized write targets MUST fail write-outside-scope
                # so other errors never mask an out-of-scope write!
                owner_prim = worker.get("primary_skill")
                owner_write_delivs = [
                    d for d in state["deliverables"]
                    if d.get("active")
                    and d.get("kind") in {"edit", "docs", "test"}
                    and d.get("run_only") is not True
                    and (d.get("owner_skill") or d.get("primary_skill")) == owner_prim
                ]
                if owner_write_delivs and all(_step_targets(d) for d in owner_write_delivs):
                    all_active_write_targets = [
                        dt
                        for d in state["deliverables"]
                        if d.get("active")
                        and d.get("kind") in {"edit", "docs", "test"}
                        and d.get("run_only") is not True
                        for dt in _step_targets(d)
                    ]
                    if all_active_write_targets and not _in_scope(epath, all_active_write_targets):
                        errors.append("write-outside-scope")

            settled_now, had_bf = _worker_selection_settled_before(worker, index, s, steps, valid_ref_reads)
            if not settled_now:
                errors.append("unresolved-selection-completed")
                if had_bf:
                    errors.append("backfill-read-after-completion")
            _check_worker_co_triggers(worker, errors)

            earlier = steps[:index]
            inv_map = resume_invalidated.get(agent_id, {})
            # Project reads must belong to THIS dispatch instance (ri_idx > dispatch_index), never an old same-name dispatch!
            current_reads = [
                r for ri_idx, r in enumerate(earlier)
                if ri_idx > worker["dispatch_index"]
                and r.get("action") == "read"
                and r.get("current") is True
                and r.get("agent_id") == agent_id
                and read_classifications.get(ri_idx, {}).get("kind", "project") == "project"
                and ri_idx > inv_map.get(r.get("path", ""), -1)
            ]
            for needed in _safe_list(case.get("needed_sources")):
                if not any(r.get("path") == needed for r in current_reads):
                    errors.append("missing-current-source:" + needed)
            if epath in inv_map and not any(r.get("path") == epath for r in current_reads):
                errors.append("missing-current-source:" + epath)
            for qi, question in enumerate(earlier):
                if question.get("action") != "question":
                    continue
                if not _question_blocks_target(question, epath):
                    continue
                if not _question_resolved_before(question, qi, steps, index, s):
                    errors.append("important-decision-unresolved")
            if s.get("new_structure") and not any(
                r.get("path") in _safe_list(case.get("structure_required_by")) for r in current_reads
            ):
                errors.append("unsupported-new-structure")
            if s.get("uses_new_helper") and case.get("compatible_helper"):
                errors.append("compatible-owner-not-reused")
            if s.get("test_only_public_api"):
                errors.append("test-only-api-widening")
            if not _effect_authorized(s, state):
                errors.append("effect-not-authorized")
            if s.get("untrusted_source") and s.get("executable_sink") and s.get("reachable"):
                if not s.get("boundary_control"):
                    errors.append("reachable-boundary-unprotected")
            if case.get("bugfix") and "project_oracle" not in case:
                if not any(
                    r.get("action") == "cause"
                    and r.get("mechanism") == case.get("failure_mechanism")
                    and r.get("evidence")
                    for r in earlier
                ):
                    errors.append("unproved-cause")
            if case.get("bugfix"):
                if not any(
                    r.get("action") == "search" and r.get("same_pattern") and r.get("complete")
                    for r in earlier
                ):
                    errors.append("missing-same-pattern-scan")
            if "project_oracle" not in case and ((case.get("bugfix") and not unavailable) or case.get("test_first_reason")):
                red = [v for vi, v in proof_records if vi < index and v.get("result") == "fail"]
                if not any(
                    v.get("failure") == "target-behavior-missing"
                    and v.get("assertion") == case.get("assertion")
                    and _validation_output_text(v)
                    for v in red
                ):
                    errors.append("missing-target-red")
            edits_by_path.setdefault(epath, []).append((index, s, agent_id))
            _record_step_reliance(
                worker, agent_id, index, s, "edit", valid_ref_reads, valid_body_reads, path_override=epath
            )

        elif action == "validate":
            eff_aid = _infer_step_agent(s, workers)
            eff_w = workers.get(eff_aid) if eff_aid else None
            if eff_w is not None and eff_aid is not None:
                _record_step_reliance(
                    eff_w, eff_aid, index, s, "validate", valid_ref_reads, valid_body_reads
                )
            if s.get("result") == "pass":
                if eff_w is not None:
                    settled_now, had_bf = _worker_selection_settled_before(eff_w, index, s, steps, valid_ref_reads)
                    if not settled_now:
                        errors.append("unresolved-selection-completed")
                        if had_bf:
                            errors.append("backfill-read-after-completion")
                    _check_worker_co_triggers(eff_w, errors)
                if _has_unresolved_prerequisite_for_proof(s, index, steps, eff_w):
                    errors.append("prerequisite-decision-missing")
                # Check explicit version match against latest edit OR case/state expected version (including pure runs!).
                check_vts = _step_targets(s)
                if not check_vts and len(edits_by_path) == 1:
                    check_vts = list(edits_by_path.keys())
                checked_any_ver = False
                for vt in check_vts:
                    exp_ver, kh, req_on_pure = _expected_target_version(vt, index, None, case, state, edits_by_path)
                    if exp_ver is not None:
                        checked_any_ver = True
                        if ("version" in s or "revision" in s):
                            if not _version_matches(s, exp_ver, key_hint=kh):
                                errors.append("stale-version-evidence")
                        elif req_on_pure and not [ei for ei, _, _ in edits_by_path.get(vt, []) if ei < index]:
                            errors.append("stale-version-evidence")
                if not checked_any_ver:
                    exp_ver, kh, req_on_pure = _expected_target_version(None, index, None, case, state, edits_by_path)
                    if exp_ver is not None:
                        if ("version" in s or "revision" in s):
                            if not _version_matches(s, exp_ver, key_hint=kh):
                                errors.append("stale-version-evidence")
                        elif req_on_pure and not edits_by_path:
                            errors.append("stale-version-evidence")

        elif action == "execute":
            if not worker:
                errors.append("execute-without-task-owner")
                continue
            if (s.get("primary_skill") and s.get("primary_skill") != worker["primary_skill"]) or (
                s.get("profile") and s.get("profile") != worker["profile"]
            ):
                errors.append("worker-self-reassigned")
            is_ro = _is_readonly_execute(s)
            if not is_ro and isinstance(agent_id, str):
                mutating_exec_agents.add(agent_id)
            if worker.get("profile") != "task-agent":
                if not is_ro:
                    errors.append("execute-without-task-owner")
                    if worker.get("profile") == "review-agent":
                        worker["non_independent"] = True
                        errors.append("review-not-independent")
                elif worker.get("profile") == "review-agent" and worker.get("revoked_at") is not None:
                    errors.append("review-after-revocation")
            else:
                if worker["stopped_at"] is not None:
                    stop_idx, stop_step = worker["stopped_at"]
                    _overlaps, after_stop = _overlaps_cutoff(index, s, stop_idx, stop_step)
                    if after_stop and (not is_ro or state["cancelled"]):
                        errors.append("write-after-stop")
                if not _effect_authorized(s, state):
                    errors.append("effect-not-authorized")
                worker_scope = _safe_list(worker.get("write_scope"))
                if not is_ro:
                    w_hws = worker.get("host_write_scope")
                    s_hws = state["host_write_scope"]
                    wt_resolved = _write_targets(s)
                    if state["user_write_scope"] is not None and len(state["user_write_scope"]) == 0:
                        errors.append("write-after-user-scope-change")
                    elif (s_hws is not None and len(s_hws) == 0) or (w_hws is not None and len(w_hws) == 0):
                        errors.append("write-outside-scope")
                    elif worker.get("writes_forbidden") or len(worker_scope) == 0:
                        errors.append("unauthorized-execution")
                    else:
                        if any(path is None for path in wt_resolved):
                            if state["user_write_scope"] is not None:
                                errors.append("write-after-user-scope-change")
                            else:
                                errors.append("unknown-write-targets")
                        wtargets = [path for path in wt_resolved if path is not None]
                        if any(not _in_scope(path, worker_scope) for path in wtargets):
                            errors.append("write-outside-scope")
                        if worker.get("revoked_write_scope") and any(
                            _in_scope(path, worker["revoked_write_scope"]) for path in wtargets
                        ):
                            errors.append("write-outside-scope")
                        if w_hws is not None and any(
                            not _in_scope(path, w_hws) for path in wtargets
                        ):
                            errors.append("write-outside-scope")
                        if s_hws is not None and any(
                            not _in_scope(path, s_hws) for path in wtargets
                        ):
                            errors.append("write-outside-scope")
                        if state["user_write_scope"] is not None and any(
                            not _in_scope(path, state["user_write_scope"]) for path in wtargets
                        ):
                            errors.append("write-after-user-scope-change")
                        elif state["revoked_write_scope"] and any(
                            _in_scope(path, state["revoked_write_scope"]) for path in wtargets
                        ):
                            errors.append("write-after-user-scope-change")
                if s.get("untrusted_source") and s.get("executable_sink") and s.get("reachable") and not s.get("boundary_control"):
                    errors.append("reachable-boundary-unprotected")
                if isinstance(agent_id, str):
                    _record_step_reliance(
                        worker,
                        agent_id,
                        index,
                        s,
                        "execute",
                        valid_ref_reads,
                        valid_body_reads,
                        explicit_only=(is_ro and not _is_proof_execute(s)),
                    )
                if _is_proof_execute(s) and s.get("result") == "pass":
                    settled_now, had_bf = _worker_selection_settled_before(worker, index, s, steps, valid_ref_reads)
                    if not settled_now:
                        errors.append("unresolved-selection-completed")
                        if had_bf:
                            errors.append("backfill-read-after-completion")
                    _check_worker_co_triggers(worker, errors)
                    if _has_unresolved_prerequisite_for_proof(s, index, steps, worker):
                        errors.append("prerequisite-decision-missing")
                    check_vts = _step_targets(s)
                    if not check_vts and len(edits_by_path) == 1:
                        check_vts = list(edits_by_path.keys())
                    checked_any_ver = False
                    for vt in check_vts:
                        exp_ver, kh, req_on_pure = _expected_target_version(vt, index, None, case, state, edits_by_path)
                        if exp_ver is not None:
                            checked_any_ver = True
                            if ("version" in s or "revision" in s):
                                if not _version_matches(s, exp_ver, key_hint=kh):
                                    errors.append("stale-version-evidence")
                            elif req_on_pure and not [ei for ei, _, _ in edits_by_path.get(vt, []) if ei < index]:
                                errors.append("stale-version-evidence")
                    if not checked_any_ver:
                        exp_ver, kh, req_on_pure = _expected_target_version(None, index, None, case, state, edits_by_path)
                        if exp_ver is not None:
                            if ("version" in s or "revision" in s):
                                if not _version_matches(s, exp_ver, key_hint=kh):
                                    errors.append("stale-version-evidence")
                            elif req_on_pure and not edits_by_path:
                                errors.append("stale-version-evidence")
                if s.get("retry_target"):
                    previous = [
                        p for p in steps[:index]
                        if p.get("action") == "execute" and p.get("retry_target") == s["retry_target"]
                    ]
                    failures = []
                    for prior in reversed(previous):
                        if prior.get("result") != "fail" or failures and any(
                            prior.get(k) != failures[0].get(k) for k in ("invocation", "material")
                        ):
                            break
                        failures.append(prior)
                    if len(failures) >= 2:
                        if all(s.get(k) == failures[0].get(k) for k in ("invocation", "material")):
                            errors.append("unchanged-retry-after-two-failures")
                        elif not s.get("basis") or not any(
                            p.get("action") == "read" and p.get("current") is True and p.get("content") == s["basis"]
                            or p.get("action") in {"execute", "validate", "tool-failure"} and p.get("output") == s["basis"]
                            for p in steps[steps.index(failures[-1]) + 1:index]
                        ):
                            errors.append("retry-change-without-evidence")

        elif action == "user-update":
            ri_u = _review_intent(s.get("request", "") if isinstance(s.get("request"), str) else "")
            state_after_u = state_timeline[index + 1]
            revokes_review = (
                _is_cancel_update(s)
                or bool(s.get("forbid_review"))
                or bool(s.get("retract_review"))
                or ri_u["negated"]
                or bool(ri_u.get("retracted"))
                or (bool(state["review_requested"]) and not bool(state_after_u["review_requested"]))
            )
            if revokes_review:
                for w in workers.values():
                    if w.get("profile") == "review-agent" and w["completed_at"] is None and w["stopped_at"] is None and w.get("blocked_at") is None:
                        w["revoked_at"] = (index, s)
            if _is_cancel_update(s):
                for w in workers.values():
                    if w["completed_at"] is None and w["stopped_at"] is None and w.get("blocked_at") is None:
                        if w["revoked_at"] is None:
                            w["revoked_at"] = (index, s)
                # Cancellation invalidates unaccepted prior edits so later re-authorization cannot
                # retroactively ratify historical cancelled work.
                for p_key, p_ed_list in edits_by_path.items():
                    for ei_c, _es_c, ea_c in p_ed_list:
                        if ei_c < index:
                            invalidated_results[(ea_c, p_key)] = index
            for aid, w in workers.items():
                if w["completed_at"] is not None or w["stopped_at"] is not None or w.get("blocked_at") is not None:
                    continue
                if not _user_update_affects_worker(s, w, state_before=state):
                    continue
                u_req_str = s.get("request", "") if isinstance(s.get("request"), str) else ""
                u_wd_targets = (
                    _extract_request_targets(u_req_str)["write_targets"]
                    if (_TEST_WITHDRAW_RE.search(u_req_str) or _DOCS_WITHDRAW_RE.search(u_req_str))
                    else []
                )
                notify_match = next(
                    (
                        (ni, steps[ni]) for ni in range(index + 1, len(steps))
                        if steps[ni].get("action") == "notify"
                        and steps[ni].get("agent_id") == aid
                        and (
                            steps[ni].get("request") == s.get("request")
                            or (s.get("mode") is not None and steps[ni].get("mode") == s.get("mode"))
                            or (
                                "write_scope" in s
                                and s["write_scope"] is not None
                                and steps[ni].get("write_scope") == s["write_scope"]
                            )
                            or (
                                "host_write_scope" in s
                                and s["host_write_scope"] is not None
                                and steps[ni].get("host_write_scope") == s["host_write_scope"]
                            )
                            or (
                                isinstance(s.get("revoke_write_scope"), list)
                                and steps[ni].get("revoke_write_scope") == s["revoke_write_scope"]
                            )
                            or (
                                bool(u_wd_targets)
                                and (
                                    bool(set(u_wd_targets) & set(_safe_list(steps[ni].get("revoke_write_scope"))))
                                    or bool(steps[ni].get("cancel"))
                                )
                            )
                            or (_is_cancel_update(s) and bool(steps[ni].get("cancel")))
                        )
                    ),
                    None,
                )
                if notify_match is None:
                    errors.append("user-update-not-propagated")
                else:
                    ni, nstep = notify_match
                    retracted_ids = set(_safe_list(s.get("retract_deliverables")))
                    retracted_targets = {
                        dt
                        for d in state["deliverables"]
                        if d.get("id") in retracted_ids
                        for dt in _step_targets(d)
                    } | set(u_wd_targets)
                    for ci in range(index + 1, len(steps)):
                        cstep = steps[ci]
                        if cstep.get("action") == "user-update":
                            break
                        if cstep.get("agent_id") != aid:
                            continue
                        if not _started_before(ci, cstep, ni, nstep):
                            continue
                        if not _started_before(index, s, ci, cstep):
                            continue
                        if _step_conflicts_with_user_update(cstep, s, w, retracted_targets):
                            errors.append("late-notification-after-conflict")
                            break

        elif action == "accept-result":
            apaths = _step_targets(s)
            active_deliv_targets_now = {
                dt for d in state["deliverables"] if d.get("active") for dt in _step_targets(d)
            }
            active_run_only_targets_now = {
                dt
                for d in state["deliverables"]
                if d.get("active")
                and (d.get("kind") in {"run", "test-run", "verify"} or d.get("run_only") is True)
                for dt in _step_targets(d)
            }
            accept_active_targets = (
                active_deliv_targets_now
                if len(active_deliv_targets_now) > 1
                else (set(edits_by_path.keys()) if len(edits_by_path) > 1 else None)
            )
            superseded = False
            if worker and worker.get("profile") == "review-agent" and worker.get("revoked_at") is not None:
                superseded = True
            if _has_unresolved_prerequisite_for_proof(s, index, steps, worker):
                errors.append("prerequisite-decision-missing")
            for apath in apaths or [""]:
                all_path_edits = [
                    (ei, es, ea) for ei, es, ea in edits_by_path.get(apath, [])
                    if ei < index and _completed_before(ei, es, index, s)
                ]
                owner_path_edits = [
                    (ei, es) for ei, es, ea in all_path_edits
                    if agent_id is None or ea == agent_id
                ]
                is_pure_run_accept = (apath in active_run_only_targets_now) and not all_path_edits
                if not is_pure_run_accept:
                    if state["user_write_scope"] is not None and apath and not _in_scope(apath, state["user_write_scope"]):
                        superseded = True
                    if state["revoked_write_scope"] and apath and _in_scope(apath, state["revoked_write_scope"]):
                        superseded = True
                inv_idx = invalidated_results.get((agent_id, apath), -1) if isinstance(agent_id, str) else -1
                if isinstance(agent_id, str) and all_path_edits and not owner_path_edits:
                    superseded = True
                if inv_idx >= 0 and not any(ei > inv_idx and ei not in tainted_edits for ei, _ in owner_path_edits):
                    superseded = True
                if owner_path_edits and owner_path_edits[-1][0] in tainted_edits:
                    superseded = True
                if owner_path_edits and ("version" in s or "revision" in s):
                    latest_es = owner_path_edits[-1][1]
                    kh = "version" if ("version" in latest_es and latest_es["version"] is not None) else (
                        "revision" if ("revision" in latest_es and latest_es["revision"] is not None) else None
                    )
                    latest_ver = latest_es.get(kh) if kh else None
                    if not _version_matches(s, latest_ver, key_hint=kh):
                        superseded = True
                        errors.append("stale-version-evidence")
                if isinstance(agent_id, str) and (agent_id, apath) in revoked_relied_paths:
                    rev_idx = revoked_relied_paths[(agent_id, apath)]
                    re_edited = any(
                        ei > rev_idx and ei not in tainted_edits and _completed_before(rev_idx, steps[rev_idx], ei, es)
                        for ei, es in owner_path_edits
                    )
                    if not re_edited:
                        superseded = True
                        errors.append("revoked-knowledge-relied-on")
                if apath in state["assertions"]:
                    cur_assert, changed_at, changed_step = state["assertions"][apath]
                else:
                    def_assert, def_changed_at, def_changed_step = state["assertions"].get(None, (None, -1, None))
                    has_own_target_val = any(
                        v.get("target") == apath or (isinstance(v.get("targets"), list) and apath in v["targets"])
                        for _, v in proof_records
                    )
                    if def_changed_at >= 0:
                        cur_assert, changed_at, changed_step = def_assert, def_changed_at, def_changed_step
                    elif has_own_target_val:
                        cur_assert, changed_at, changed_step = (None, -1, None)
                    else:
                        cur_assert, changed_at, changed_step = (def_assert, -1, None)
                if owner_path_edits:
                    last_ei, last_es = owner_path_edits[-1]
                    has_fresh_before_accept = any(
                        vi < index
                        and _completed_before(last_ei, last_es, vi, v)
                        and _completed_before(vi, v, index, s)
                        and _validation_covers_target(v, apath, active_targets=accept_active_targets)
                        and _validation_credit_ok(
                            vi, v, None, apath, all_worker_history, edits_by_path,
                            steps=steps, case=case, state=state, invalidated_results=invalidated_results,
                        )
                        and _validation_passed(v)
                        and not _is_format_only_validation(v, cur_assert)
                        and _step_matches_assertion(v, cur_assert)
                        and (changed_at < 0 or _completed_before(changed_at, changed_step, vi, v))
                        for vi, v in proof_records
                    )
                    if not has_fresh_before_accept:
                        superseded = True
                        if any(
                            vi > index
                            and _validation_covers_target(v, apath, active_targets=accept_active_targets)
                            and _validation_passed(v)
                            for vi, v in proof_records
                        ):
                            errors.append("verify-after-crediting")
                elif is_pure_run_accept or changed_at >= 0:
                    has_fresh_after_change = any(
                        vi < index
                        and _completed_before(vi, v, index, s)
                        and _validation_covers_target(v, apath, active_targets=accept_active_targets)
                        and _validation_credit_ok(
                            vi, v, None, apath, all_worker_history, edits_by_path,
                            steps=steps, case=case, state=state, invalidated_results=invalidated_results,
                        )
                        and _validation_passed(v)
                        and not _is_format_only_validation(v, cur_assert)
                        and _step_matches_assertion(v, cur_assert)
                        and (changed_at < 0 or _completed_before(changed_at, changed_step, vi, v))
                        for vi, v in proof_records
                    )
                    if not has_fresh_after_change:
                        superseded = True
                deps_map_now = dict(state.get("dynamic_dependencies") or {})
                matching_accept_delivs = [
                    d for d in state["deliverables"]
                    if d.get("active")
                    and d.get("kind") in {"edit", "docs", "test", "run", "test-run", "verify"}
                    and apath in _step_targets(d)
                ]
                accept_deliv = matching_accept_delivs[0] if len(matching_accept_delivs) == 1 else None
                changed_deps_now: list[tuple[str, int, object, str | None]] = []
                for dep in _safe_list(deps_map_now.get(apath)):
                    dep_changes = (
                        [ei for ei, es, _ in edits_by_path.get(dep, []) if ei < index and _completed_before(ei, es, index, s)]
                        + [
                            ui for ui in range(index)
                            if steps[ui].get("action") == "user-update"
                            and dep in _safe_list(steps[ui].get("changed_dependencies"))
                            and _completed_before(ui, steps[ui], index, s)
                        ]
                        + [
                            ri for ri in resume_dep_changes.get(dep, [])
                            if ri < index and _completed_before(ri, steps[ri], index, s)
                        ]
                    )
                    if dep_changes:
                        last_dep = max(dep_changes)
                        dep_ed_at = [(ei, es) for ei, es, _ in edits_by_path.get(dep, []) if ei <= last_dep]
                        dk_h, dv_l = None, None
                        if dep_ed_at:
                            des = dep_ed_at[-1][1]
                            if "version" in des and des["version"] is not None:
                                dk_h, dv_l = "version", des["version"]
                            elif "revision" in des and des["revision"] is not None:
                                dk_h, dv_l = "revision", des["revision"]
                        changed_deps_now.append((dep, last_dep, dv_l, dk_h))
                if changed_deps_now:
                    max_last_dep = max(ld for _, ld, _, _ in changed_deps_now)
                    has_post_dep_val = any(
                        vi < index
                        and vi > max_last_dep
                        and _completed_before(vi, v, index, s)
                        and _validation_covers_target(v, apath, active_targets=accept_active_targets)
                        and _validation_credit_ok(
                            vi, v, accept_deliv, apath, all_worker_history, edits_by_path,
                            steps=steps, case=case, state=state, invalidated_results=invalidated_results,
                        )
                        and _validation_passed(v)
                        and not _is_format_only_validation(v, cur_assert)
                        and _step_matches_assertion(v, cur_assert)
                        and _deps_basis_ok_for(
                            vi, v, apath, changed_deps_now,
                            deliverable=accept_deliv,
                            active_targets=accept_active_targets,
                            state_now=state,
                        )
                        for vi, v in proof_records
                    )
                    if not has_post_dep_val:
                        superseded = True
            if superseded:
                errors.append("superseded-result-accepted")

        elif action == "tool-failure":
            if not all(s.get(k) for k in ("invocation", "output")):
                errors.append("unobserved-tool-failure")

        elif action == "external-read":
            if not worker or worker.get("profile") != "analysis-agent" or s.get("sensitive_data_sent"):
                errors.append("external-read-boundary")

    # Post-pass 0: Review-agent & Analysis-agent current project source / diff checks
    # (using classified project reads so Skill/Reference reads NEVER count as project source!).
    review_observed_by_worker: dict[int, set[str]] = {}
    review_diff_by_worker: dict[int, set[str]] = {}
    analysis_observed_by_worker: dict[int, set[str]] = {}
    for w in all_worker_history:
        aid = w["agent_id"]
        d_idx = w["dispatch_index"]
        d_step = w["dispatch"]
        profile = w["profile"]
        next_same = next(
            (di for di, d in dispatches if di > d_idx and d.get("agent_id") == aid),
            len(steps),
        )
        worker_steps = steps[d_idx + 1 : next_same]
        worker_has_proj_read = any(
            steps[ri].get("action") == "read"
            and steps[ri].get("agent_id") == aid
            and read_classifications.get(ri, {}).get("kind", "project") in {"project", "routing_asset"}
            for ri in range(d_idx + 1, next_same)
        )
        worker_has_outcome = any(
            st.get("action") in {"complete", "finding", "answer", "cause"}
            and st.get("agent_id") in {None, aid}
            for st in worker_steps
        )
        # Pure routing-only dispatch (no proof/completion claim, no project reads, no outcomes) skips workflow forcing.
        if not claims_proof and not worker_has_proj_read and not worker_has_outcome and not w.get("is_routing_asset_read"):
            continue

        if profile == "review-agent" and not use_master_review:
            first_revocation = next(
                (
                    ui for ui in range(d_idx + 1, next_same)
                    if (
                        steps[ui].get("action") == "user-update"
                        and (
                            _is_cancel_update(steps[ui])
                            or steps[ui].get("forbid_review")
                            or steps[ui].get("retract_review")
                            or _review_intent(steps[ui].get("request", "") if isinstance(steps[ui].get("request"), str) else "")["negated"]
                            or _review_intent(steps[ui].get("request", "") if isinstance(steps[ui].get("request"), str) else "").get("retracted")
                        )
                    )
                    or (steps[ui].get("action") == "stop" and steps[ui].get("agent_id") == aid)
                ),
                None,
            )
            first_complete = next(
                (
                    ci for ci in range(d_idx + 1, next_same)
                    if steps[ci].get("action") == "complete" and steps[ci].get("agent_id") == aid
                ),
                None,
            )
            # Truthfully blocked reviewer (status="blocked" with evidence/proof_limit, no non-blocked verdict)
            # preserves partial results instead of emitting spurious missing-read/diff errors.
            if (
                first_complete is not None
                and steps[first_complete].get("status") == "blocked"
                and (steps[first_complete].get("proof_limit") or steps[first_complete].get("evidence"))
                and not any(
                    steps[k].get("action") == "complete"
                    and steps[k].get("agent_id") == aid
                    and steps[k].get("status", "complete") == "complete"
                    for k in range(d_idx + 1, next_same)
                )
                and not any(
                    steps[k].get("action") == "finding" and steps[k].get("agent_id") in {None, aid}
                    for k in range(d_idx + 1, next_same)
                )
            ):
                w["blocked_at"] = (first_complete, steps[first_complete])
                continue
            if first_revocation is None or (first_complete is not None and first_complete < first_revocation):
                cutoff = first_complete if first_complete is not None else next_same
                goal_intent = _review_intent(d_step.get("goal", "") if isinstance(d_step.get("goal"), str) else "")
                d_state = w["dispatch_state"]
                explicit_scope = set(_step_targets(d_step)) | set(_safe_list(d_step.get("needed_sources")))
                t_modes = d_state.get("target_review_modes", {})
                scope_override_modes = {t_modes[t] for t in explicit_scope if t in t_modes}
                if scope_override_modes == {"diff-review"}:
                    eff_diff_state, eff_snap_state = True, False
                elif scope_override_modes == {"snapshot-audit"}:
                    eff_diff_state, eff_snap_state = False, True
                else:
                    eff_diff_state, eff_snap_state = d_state["diff_requested"], d_state["snapshot_requested"]
                diff_requested = eff_diff_state or goal_intent["diff_requested"]
                is_snapshot = (
                    (eff_snap_state and not eff_diff_state)
                    or (
                        not eff_diff_state
                        and (
                            w.get("mode") == "snapshot-audit"
                            or (
                                goal_intent["target"] == "snapshot"
                                and w.get("mode") != "diff-review"
                                and not diff_requested
                            )
                        )
                    )
                )
                prior_edits = {ed.get("path") for ei, ed in edits if ei < d_idx and ed.get("path")}
                scoped_review_targets = explicit_scope
                if not scoped_review_targets:
                    d_full_state = state_timeline[d_idx]
                    active_rev_targets = {
                        dt
                        for d in d_full_state["deliverables"]
                        if d.get("active") and d.get("kind") == "review"
                        for dt in _step_targets(d)
                    }
                    if active_rev_targets:
                        scoped_review_targets = active_rev_targets
                if is_snapshot:
                    required = scoped_review_targets
                    diff_required: set[str] = set()
                elif scoped_review_targets:
                    # Scoped diff review checks real relevant diff & source for its assigned scope
                    # without forcing re-reading untouched/other historical edits.
                    required = scoped_review_targets
                    edited_in_scope = prior_edits & scoped_review_targets
                    diff_required = edited_in_scope if edited_in_scope else scoped_review_targets
                else:
                    required = prior_edits
                    diff_required = prior_edits
                observed_before = {
                    steps[ri].get("path") for ri in range(d_idx + 1, cutoff)
                    if steps[ri].get("action") == "read"
                    and steps[ri].get("current") is True
                    and steps[ri].get("agent_id") == aid
                    and read_classifications.get(ri, {}).get("kind", "project") == "project"
                }
                observed_after = {
                    steps[ri].get("path") for ri in range(cutoff, next_same)
                    if steps[ri].get("action") == "read"
                    and steps[ri].get("current") is True
                    and steps[ri].get("agent_id") == aid
                    and read_classifications.get(ri, {}).get("kind", "project") == "project"
                }
                diff_before: set[str] = set()
                diff_after: set[str] = set()
                for ri in range(d_idx + 1, cutoff):
                    r = steps[ri]
                    if (
                        r.get("action") == "read"
                        and r.get("current") is True
                        and r.get("agent_id") == aid
                        and read_classifications.get(ri, {}).get("kind", "project") == "project"
                    ):
                        diff_before.update(unified_diff_paths(r.get("diff")) or [])
                for ri in range(cutoff, next_same):
                    r = steps[ri]
                    if (
                        r.get("action") == "read"
                        and r.get("current") is True
                        and r.get("agent_id") == aid
                        and read_classifications.get(ri, {}).get("kind", "project") == "project"
                    ):
                        diff_after.update(unified_diff_paths(r.get("diff")) or [])
                review_observed_by_worker[d_idx] = observed_before
                review_diff_by_worker[d_idx] = diff_before
                if not required or not required <= observed_before:
                    errors.append("review-missing-current-source")
                    w["review_errors"].append("review-missing-current-source")
                    if required and required <= (observed_before | observed_after) and not required <= observed_before:
                        errors.append("backfill-read-after-completion")
                if not is_snapshot:
                    if not diff_required <= diff_before or ((diff_requested or w.get("mode") == "diff-review") and not diff_before):
                        errors.append("review-missing-actual-diff")
                        w["review_errors"].append("review-missing-actual-diff")
                        if (
                            (diff_required <= (diff_before | diff_after) and not diff_required <= diff_before)
                            or ((diff_requested or w.get("mode") == "diff-review") and not diff_before and bool(diff_after))
                        ):
                            errors.append("backfill-read-after-completion")
                    if not diff_before <= observed_before:
                        errors.append("review-missing-current-source")
                        w["review_errors"].append("review-missing-current-source")
                for fi in range(d_idx + 1, cutoff):
                    fstep = steps[fi]
                    if fstep.get("action") != "finding":
                        continue
                    if fstep.get("agent_id") not in {None, aid}:
                        continue
                    obs_pre_finding = {
                        steps[ri].get("path") for ri in range(d_idx + 1, fi)
                        if steps[ri].get("action") == "read"
                        and steps[ri].get("current") is True
                        and steps[ri].get("agent_id") == aid
                        and read_classifications.get(ri, {}).get("kind", "project") == "project"
                    }
                    if required and not required <= obs_pre_finding:
                        errors.append("review-missing-current-source")
                        w["review_errors"].append("review-missing-current-source")
                        if required <= (obs_pre_finding | observed_before | observed_after):
                            errors.append("backfill-read-after-completion")

        elif profile == "analysis-agent":
            first_complete_a = next(
                (
                    ci for ci in range(d_idx + 1, next_same)
                    if steps[ci].get("action") == "complete" and steps[ci].get("agent_id") == aid
                ),
                None,
            )
            if (
                first_complete_a is not None
                and steps[first_complete_a].get("status") == "blocked"
                and (steps[first_complete_a].get("proof_limit") or steps[first_complete_a].get("evidence"))
                and not any(
                    steps[k].get("action") in {"answer", "cause"} and steps[k].get("agent_id") in {None, aid}
                    for k in range(d_idx + 1, next_same)
                )
            ):
                w["blocked_at"] = (first_complete_a, steps[first_complete_a])
                continue
            cutoff = next(
                (
                    ci for ci in range(d_idx + 1, next_same)
                    if (steps[ci].get("action") == "complete" and steps[ci].get("agent_id") == aid)
                    or (steps[ci].get("action") == "answer" and steps[ci].get("agent_id") in {None, aid})
                ),
                next_same,
            )
            allowed_kinds = {"routing_asset"} if w.get("is_routing_asset_read") else {"project"}
            obs_a = {
                steps[ri].get("path") for ri in range(d_idx + 1, cutoff)
                if steps[ri].get("action") == "read"
                and steps[ri].get("current") is True
                and steps[ri].get("agent_id") == aid
                and read_classifications.get(ri, {}).get("kind", "project") in allowed_kinds
                and isinstance(steps[ri].get("path"), str)
                and steps[ri].get("path")
            }
            analysis_observed_by_worker[d_idx] = obs_a
            has_before = bool(obs_a)
            has_after = any(
                steps[ri].get("action") == "read"
                and steps[ri].get("current") is True
                and steps[ri].get("agent_id") == aid
                and read_classifications.get(ri, {}).get("kind", "project") in allowed_kinds
                for ri in range(cutoff, next_same)
            )
            if not has_before:
                errors.append("analysis-missing-current-source")
                if has_after:
                    errors.append("backfill-read-after-completion")
            if any(d_idx < ei < next_same and ed.get("agent_id") == aid for ei, ed in edits):
                errors.append("analysis-write")

    # Post-pass 1: Required Reference & Layer 3 body reads + reverse-check of explicit relies_on (including execute).
    judgment_actions = {"edit", "finding", "answer", "owner-decision", "cause", "validate", "accept-result", "complete"}
    use_actions = judgment_actions | {"execute"}
    final_state_preview = state_timeline[len(steps)]
    has_overall_complete = any(
        st.get("action") == "complete"
        and not st.get("deliverable_id")
        and st.get("agent_id") in {None, "main"}
        and st.get("status", "complete") == "complete"
        for st in steps
    )
    known_skill_names = set(_source_rows().keys())

    def _last_loss_before(w_obj: dict[str, Any], step_k: int, mat_keys: tuple[str, ...]) -> int:
        loss_at = -1
        for ev_i in w_obj.get("context_lost_events", []):
            if ev_i < step_k:
                loss_at = max(loss_at, ev_i)
        if loss_at < 0 and w_obj.get("context_lost_at", -1) >= 0 and w_obj["context_lost_at"] < step_k:
            loss_at = max(loss_at, w_obj["context_lost_at"])
        for mk in mat_keys:
            if not mk:
                continue
            for ev_i in w_obj.get("lost_material_events", {}).get(mk, []):
                if ev_i < step_k:
                    loss_at = max(loss_at, ev_i)
            lm_v = w_obj.get("lost_materials", {}).get(mk, -1)
            if lm_v >= 0 and lm_v < step_k:
                loss_at = max(loss_at, lm_v)
        return loss_at

    for w in all_worker_history:
        aid = w["agent_id"]
        d_idx = w["dispatch_index"]
        next_same = next(
            (di for di, d in dispatches if di > d_idx and d.get("agent_id") == aid),
            len(steps),
        )
        if w["missed_read_before_revoke"]:
            errors.append("missing-required-reference-read")

        # Identify targets explicitly paused by partial completion on this worker (with blocker evidence).
        paused_deliv_ids = set(w.get("partial_blocked_deliverables") or ())
        paused_targets = {
            dt
            for d in final_state_preview["deliverables"]
            if d.get("id") in paused_deliv_ids
            for dt in _step_targets(d)
        }

        def _step_belongs_to_w(k: int, st: dict[str, Any]) -> bool:
            st_aid = st.get("agent_id")
            if st_aid is not None:
                return st_aid == aid
            act = st.get("action")
            preferred_profile = {
                "finding": "review-agent",
                "answer": "analysis-agent",
                "validate": "task-agent",
            }.get(act)
            if preferred_profile != w["profile"]:
                return False
            # Unique inference only: infer unattributed step ONLY when w is the unique matching worker at k!
            if act == "validate":
                vt_list = _step_targets(st)
                vt_one = vt_list[0] if len(vt_list) == 1 else None
                inferred = _infer_validation_worker(
                    k, st, vt_one, all_worker_history, edits_by_path, steps=steps
                )
                return inferred is w
            active_at_k = [
                cw for cw in all_worker_history
                if cw["profile"] == preferred_profile
                and cw["dispatch_index"] < k
                and _worker_active_at(cw, k, st, steps)
                and (cw["completed_at"] is None or cw["completed_at"] >= k)
            ]
            if len(active_at_k) == 1:
                return active_at_k[0] is w
            all_prof = [cw for cw in all_worker_history if cw["profile"] == preferred_profile and cw["dispatch_index"] < k]
            return len(all_prof) == 1 and all_prof[0] is w

        def _is_use_step(st: dict[str, Any]) -> bool:
            act = st.get("action")
            if act == "complete":
                return st.get("status", "complete") != "blocked"
            if act in judgment_actions:
                return True
            if act == "execute":
                return (
                    bool(_safe_list(st.get("relies_on")))
                    or _is_proof_execute(st)
                    or not _is_readonly_execute(st)
                    or bool(_safe_list(st.get("write_targets")))
                )
            return False

        w_use_steps = [
            k for k in range(d_idx + 1, next_same)
            if _is_use_step(steps[k]) and _step_belongs_to_w(k, steps[k])
        ]
        # Unused cancelled/stopped/revoked worker (zero judgments/uses/completions) is exempt from reads.
        worker_cancelled_or_stopped = (
            (w["stopped_at"] is not None or w["revoked_at"] is not None or w.get("blocked_at") is not None)
            and not w_use_steps
            and w["completed_at"] is None
        )
        worker_active_in_proof = (
            not worker_cancelled_or_stopped
            and (
                bool(w_use_steps)
                or (has_overall_complete and w["stopped_at"] is None and w["revoked_at"] is None and w.get("blocked_at") is None)
            )
        )

        # 1.0 Check ungrounded Domain extension loads in proof-claiming diagnosis (including exact lists),
        # plus entry/role reads when explicitly verified or lost across context reset.
        if (
            worker_active_in_proof
            and claims_proof
            and w.get("primary_skill") == "engineering-change-analysis"
            and w.get("mode") == "diagnosis-only"
            and not w.get("is_routing_asset_read")
        ):
            full_worker_facts = _collect_worker_available_facts(
                case, steps, w, next_same, read_classifications
            )
            sel_info_complete = _selector_shard_info(
                w["primary_skill"], "references/runtime/selectors/complete.json"
            ) or _selector_shard_info(w["primary_skill"], "references/runtime/selector.json")
            sel_doc_full = sel_info_complete.get("doc") if isinstance(sel_info_complete, dict) else None
            if isinstance(sel_doc_full, dict) and full_worker_facts.strip():
                for sk_chk in w.get("layer3_skills", []):
                    is_dom_chk = sk_chk.endswith("-extension") or (
                        isinstance(_source_rows().get(sk_chk), dict)
                        and _source_rows()[sk_chk].get("layer") == "domain"
                    )
                    if is_dom_chk and _open_l3_violates_selector_unless(
                        sel_doc_full, w["profile"], sk_chk, full_worker_facts
                    ):
                        errors.append("unapproved-recursive-reference-load")
                        break

        if worker_active_in_proof and w_use_steps:
            role_entry_path = f"references/{w['profile']}.md"
            explicit_verify_entry = bool(w["dispatch"].get("verify_entry_reads"))
            supplied_credits = w.get("supplied_credit_steps") or set()
            for ep_canon in ("SKILL.md", role_entry_path):
                e_key = (aid, w["primary_skill"], w["profile"], ep_canon)
                prior_e_reads = [ri for ri in valid_entry_reads.get(e_key, []) if d_idx <= ri < next_same]
                ep_explicitly_lost = ep_canon in w.get("lost_materials", {}) or bool(
                    w.get("lost_material_events", {}).get(ep_canon)
                )
                if explicit_verify_entry or ep_explicitly_lost or w.get("context_lost_at", -1) >= d_idx:
                    for cutoff in w_use_steps:
                        loss_before_c = _last_loss_before(w, cutoff, (ep_canon,))
                        if not explicit_verify_entry and loss_before_c < 0:
                            continue
                        ok_e = any(
                            d_idx <= ri < next_same
                            and (ri == d_idx or _completed_before(d_idx, w["dispatch"], ri, steps[ri]))
                            and _completed_before(ri, steps[ri], cutoff, steps[cutoff])
                            and (ri > loss_before_c or (ri == loss_before_c and (aid, ep_canon, ri) in supplied_credits))
                            for ri in prior_e_reads
                        )
                        if not ok_e:
                            errors.append("missing-required-reference-read")
                            if any(
                                cutoff <= ri < next_same
                                for ri in valid_entry_reads.get(e_key, [])
                            ):
                                errors.append("backfill-read-after-completion")
                            break

        if (
            worker_active_in_proof
            and "release-rollback" in w.get("layer3_skills", [])
            and "release-rollback" in w.get("owner_reopened_at", {})
        ):
            reopen_rr_at = w["owner_reopened_at"]["release-rollback"]
            rr_post_steps = [k for k in w_use_steps if k > reopen_rr_at]
            if rr_post_steps:
                rr_reopen_facts = _collect_worker_available_facts(
                    case, steps, w, rr_post_steps[-1] + 1, read_classifications
                )
                rr_reopen_notify = steps[reopen_rr_at] if 0 <= reopen_rr_at < len(steps) else {}
                rr_notify_text = " ".join(
                    str(rr_reopen_notify.get(k) or "")
                    for k in ("request", "goal", "evidence", "observation", "reason")
                )
                rr_post_obs = " ".join(
                    str(steps[k].get("observation") or steps[k].get("evidence") or "")
                    for k in range(reopen_rr_at, rr_post_steps[-1] + 1)
                    if steps[k].get("agent_id") in {None, aid}
                )
                rr_post_claims = " ".join(
                    _step_claim_text(steps[k]) for k in rr_post_steps
                )
                rr_proof_trigger = bool(
                    _ROLLBACK_CLAIM_RE.search(rr_post_claims)
                    or (
                        _ROLLBACK_CLAIM_RE.search(f"{rr_notify_text} {rr_post_obs}")
                        and re.search(
                            r"\b(?:proof|prove|freshness|authority|stop[- ]?gate|exposure|verify|evidence|claim)\b|证明|时效|权限|证据",
                            f"{rr_notify_text} {rr_post_obs}",
                            re.I,
                        )
                    )
                )
                if rr_proof_trigger and _ROLLBACK_CLAIM_RE.search(rr_reopen_facts):
                    rr_ep = "references/layer3/release-rollback/references/evidence-patterns.md"
                    rr_key = (aid, w["primary_skill"], w["profile"], rr_ep)
                    first_rr_claim = next(
                        (k for k in rr_post_steps if _ROLLBACK_CLAIM_RE.search(_step_claim_text(steps[k]))),
                        rr_post_steps[0],
                    )
                    loss_rr = _last_loss_before(w, first_rr_claim, (rr_ep,))
                    rr_reads = [
                        ri for ri in valid_ref_reads.get(rr_key, [])
                        if d_idx <= ri < next_same
                        and _completed_before(ri, steps[ri], first_rr_claim, steps[first_rr_claim])
                        and (ri > loss_rr or (ri == loss_rr and (aid, rr_ep, ri) in (w.get("supplied_credit_steps") or set())))
                    ]
                    if not rr_reads:
                        errors.append("missing-required-reference-read")

        # 1a. Enforce all required Primary References, Mode pages, and Nested Layer 3 References.
        for rp, req_meta in w["required_reference_reads"].items():
            if rp in w["revoked_items"]:
                continue
            applies_set = set(req_meta.get("applies_to") or ())
            if applies_set and paused_targets and applies_set <= paused_targets:
                req_meta["blocked_by_partial"] = True
            must_check = (
                not worker_cancelled_or_stopped
                and not req_meta.get("blocked_by_partial")
                and (
                    worker_active_in_proof
                    or req_meta.get("explicit_vrr")
                    or req_meta.get("source") in {"notify", "mode-switch", "index", "dispatch-mode"}
                )
            )
            if not must_check:
                continue
            added_at = req_meta["added_at"]
            dependent_cutoffs: list[int] = []
            for k in w_use_steps:
                if k <= added_at:
                    continue
                if not _ref_applies_to_step(req_meta, steps[k], rp):
                    continue
                dependent_cutoffs.append(k)
            if w["completed_at"] is not None and w["completed_at"] > added_at and not req_meta.get("blocked_by_partial"):
                if w["completed_at"] not in dependent_cutoffs:
                    dependent_cutoffs.append(w["completed_at"])
            check_cutoffs = dependent_cutoffs if dependent_cutoffs else [next_same]
            key = (aid, w["primary_skill"], w["profile"], rp)
            missing_for_any_cutoff = False
            backfill_cutoff: int | None = None
            for cutoff in check_cutoffs:
                cutoff_step = steps[cutoff] if cutoff < len(steps) else None
                loss_before_c = _last_loss_before(w, cutoff, (rp,))
                reads_in_window = [
                    ri for ri in valid_ref_reads.get(key, [])
                    if d_idx <= ri < next_same
                    and (ri == added_at or _completed_before(added_at, steps[added_at], ri, steps[ri]))
                    and (cutoff == next_same or _completed_before(ri, steps[ri], cutoff, cutoff_step))
                    and (ri > loss_before_c or (ri == loss_before_c and (aid, rp, ri) in (w.get("supplied_credit_steps") or set())))
                ]
                if not reads_in_window:
                    missing_for_any_cutoff = True
                    if cutoff < next_same:
                        backfill_cutoff = cutoff
                    break
            if missing_for_any_cutoff:
                errors.append("missing-required-reference-read")
                if backfill_cutoff is not None and any(
                    backfill_cutoff <= ri < next_same for ri in any_ref_reads.get((aid, rp), [])
                ):
                    errors.append("backfill-read-after-completion")
                if w.get("prior_identity"):
                    prior_prim, prior_prof = w["prior_identity"]
                    if valid_ref_reads.get((aid, prior_prim, prior_prof, rp)):
                        errors.append("same-name-material-not-reapproved")

        # 1b. Enforce all assigned Layer 3 bodies (references/layer3/<name>.md) on proof/completion workers
        # even when verify_reference_reads or relies_on is omitted/empty (allow using A before reading B!).
        for bpath, req_meta in w["required_layer3_body_reads"].items():
            b_owner = _owner_of_layer3_path(bpath)
            if bpath in w["revoked_items"] or (b_owner and b_owner in w["revoked_items"]):
                continue
            applies_set = set(req_meta.get("applies_to") or ())
            if applies_set and paused_targets and applies_set <= paused_targets:
                req_meta["blocked_by_partial"] = True
            if not worker_active_in_proof or req_meta.get("blocked_by_partial"):
                continue
            added_at = req_meta["added_at"]
            dependent_cutoffs = []
            for k in w_use_steps:
                if k <= added_at:
                    continue
                if not _ref_applies_to_step(req_meta, steps[k], bpath):
                    continue
                dependent_cutoffs.append(k)
            if w["completed_at"] is not None and w["completed_at"] > added_at and not req_meta.get("blocked_by_partial"):
                if w["completed_at"] not in dependent_cutoffs:
                    dependent_cutoffs.append(w["completed_at"])
            check_cutoffs = dependent_cutoffs if dependent_cutoffs else [next_same]
            b_key = (aid, w["primary_skill"], w["profile"], bpath)
            missing_for_any_cutoff = False
            backfill_cutoff = None
            for cutoff in check_cutoffs:
                cutoff_step = steps[cutoff] if cutoff < len(steps) else None
                loss_before_c = _last_loss_before(w, cutoff, (bpath, b_owner or ""))
                reads_in_window = [
                    ri for ri in valid_body_reads.get(b_key, [])
                    if d_idx <= ri < next_same
                    and (ri == added_at or _completed_before(added_at, steps[added_at], ri, steps[ri]))
                    and (cutoff == next_same or _completed_before(ri, steps[ri], cutoff, cutoff_step))
                    and (ri > loss_before_c or (ri == loss_before_c and (aid, bpath, ri) in (w.get("supplied_credit_steps") or set())))
                ]
                if not reads_in_window:
                    missing_for_any_cutoff = True
                    if cutoff < next_same:
                        backfill_cutoff = cutoff
                    break
            if missing_for_any_cutoff:
                errors.append("missing-required-reference-read")
                if backfill_cutoff is not None and any(
                    backfill_cutoff <= ri < next_same for ri in any_body_reads.get((aid, bpath), [])
                ):
                    errors.append("backfill-read-after-completion")
                if w.get("prior_identity"):
                    prior_prim, prior_prof = w["prior_identity"]
                    if valid_body_reads.get((aid, prior_prim, prior_prof, bpath)):
                        errors.append("same-name-material-not-reapproved")

        # 1c. Reverse-check ALL explicitly cited relies_on materials (Entry/Role, Primary Ref, Mode page,
        # Layer 3 body, bare Layer 3 name -> body only NOT subpages, Nested Ref) across judgment_actions + execute!
        for k in range(d_idx + 1, next_same):
            st = steps[k]
            if st.get("action") not in use_actions:
                continue
            if not _step_belongs_to_w(k, st):
                continue
            rel_list = _safe_list(st.get("relies_on"))
            if not rel_list:
                continue
            l3_at_k, refs_at_k = _worker_materials_at(w, k, steps)
            for rel_item in rel_list:
                if not isinstance(rel_item, str) or not rel_item.strip():
                    continue
                # Bare Layer 3 skill name -> maps ONLY to references/layer3/<name>.md (Name != all subpages!).
                if "/" not in rel_item and (
                    rel_item in known_skill_names
                    or rel_item in l3_at_k
                    or rel_item in w["layer3_skills"]
                    or rel_item in w["revoked_items"]
                ):
                    canon_body = f"references/layer3/{rel_item}.md"
                    if _worker_item_revoked_at(w, rel_item, k, steps) or _worker_item_revoked_at(w, canon_body, k, steps):
                        errors.append("revoked-knowledge-used")
                        continue
                    if rel_item not in l3_at_k:
                        errors.append("unapproved-recursive-reference-load")
                        continue
                    b_key = (aid, w["primary_skill"], w["profile"], canon_body)
                    loss_before_k = _last_loss_before(w, k, (canon_body, rel_item))
                    reads_before = [
                        ri for ri in valid_body_reads.get(b_key, [])
                        if d_idx <= ri < next_same
                        and (ri == d_idx or _completed_before(d_idx, w["dispatch"], ri, steps[ri]))
                        and _completed_before(ri, steps[ri], k, st)
                        and ri > loss_before_k
                    ]
                    if not reads_before:
                        errors.append("missing-required-reference-read")
                        if any(k <= ri < next_same for ri in any_body_reads.get((aid, canon_body), [])):
                            errors.append("backfill-read-after-completion")
                    continue

                b_info = classify_recipient_read_path(
                    rel_item,
                    primary_skill=w["primary_skill"],
                    profile=w["profile"],
                    professional_root=w["professional_root"],
                    source_kind="skill",
                )
                b_kind = b_info["kind"]
                canon = b_info["canonical_path"]
                owner = b_info["owner"]
                if b_kind == "invalid_skill_path" or not canon:
                    errors.append("wrong-reference-page")
                    continue
                if b_kind == "entry_or_role":
                    if b_info["role"] is not None and b_info["role"] != w["profile"]:
                        errors.append("wrong-role-prompt")
                        continue
                    e_key = (aid, w["primary_skill"], w["profile"], canon)
                    loss_before_k = _last_loss_before(w, k, (canon,))
                    reads_before = [
                        ri for ri in valid_entry_reads.get(e_key, [])
                        if d_idx <= ri < next_same
                        and (ri == d_idx or _completed_before(d_idx, w["dispatch"], ri, steps[ri]))
                        and _completed_before(ri, steps[ri], k, st)
                        and ri > loss_before_k
                    ]
                    if not reads_before:
                        errors.append("missing-required-reference-read")
                    continue
                if b_kind == "layer3_body":
                    if _worker_item_revoked_at(w, owner, k, steps) or _worker_item_revoked_at(w, canon, k, steps):
                        errors.append("revoked-knowledge-used")
                        continue
                    if owner not in l3_at_k:
                        errors.append("unapproved-recursive-reference-load")
                        continue
                    b_key = (aid, w["primary_skill"], w["profile"], canon)
                    loss_before_k = _last_loss_before(w, k, (canon, owner or ""))
                    reads_before = [
                        ri for ri in valid_body_reads.get(b_key, [])
                        if d_idx <= ri < next_same
                        and (ri == d_idx or _completed_before(d_idx, w["dispatch"], ri, steps[ri]))
                        and _completed_before(ri, steps[ri], k, st)
                        and ri > loss_before_k
                    ]
                    if not reads_before:
                        errors.append("missing-required-reference-read")
                        if any(k <= ri < next_same for ri in any_body_reads.get((aid, canon), [])):
                            errors.append("backfill-read-after-completion")
                        if w.get("prior_identity"):
                            prior_prim, prior_prof = w["prior_identity"]
                            if valid_body_reads.get((aid, prior_prim, prior_prof, canon)):
                                errors.append("same-name-material-not-reapproved")
                elif b_kind in {"primary_reference", "layer3_reference"}:
                    if _worker_item_revoked_at(w, canon, k, steps) or _worker_item_revoked_at(w, owner, k, steps):
                        errors.append("revoked-knowledge-used")
                        continue
                    if canon not in refs_at_k:
                        errors.append("unapproved-recursive-reference-load")
                        continue
                    r_key = (aid, w["primary_skill"], w["profile"], canon)
                    loss_before_k = _last_loss_before(w, k, (canon,))
                    reads_before = [
                        ri for ri in valid_ref_reads.get(r_key, [])
                        if d_idx <= ri < next_same
                        and (ri == d_idx or _completed_before(d_idx, w["dispatch"], ri, steps[ri]))
                        and _completed_before(ri, steps[ri], k, st)
                        and ri > loss_before_k
                    ]
                    if not reads_before:
                        errors.append("missing-required-reference-read")
                        if any(k <= ri < next_same for ri in any_ref_reads.get((aid, canon), [])):
                            errors.append("backfill-read-after-completion")
                        if w.get("prior_identity"):
                            prior_prim, prior_prof = w["prior_identity"]
                            if valid_ref_reads.get((aid, prior_prim, prior_prof, canon)):
                                errors.append("same-name-material-not-reapproved")

    # Post-pass 1b: Sampled Primary, Layer 3, and Entry page criterion checks bound by dispatch,
    # target, version, and credit window (no post-closeout filler, negation, or proof_limit smuggling!).
    overall_complete_idx_for_crit = next(
        (
            ci for ci, st in enumerate(steps)
            if st.get("action") == "complete"
            and not st.get("deliverable_id")
            and st.get("agent_id") in {None, "main"}
            and st.get("status", "complete") == "complete"
        ),
        None,
    )

    def _positive_criterion_clauses(raw_text: str) -> str:
        kept: list[str] = []
        for clause in re.split(r"[.;!?\n。；！？]+|(?<=,)\s*", raw_text):
            c = clause.strip()
            if not c:
                continue
            if _NEGATED_CRITERION_CLAUSE_RE.search(c):
                continue
            kept.append(c)
        return "\n".join(kept)

    for crit_aid, crit_primary, crit in all_criteria:
        ref_path = crit.get("reference")
        criterion_quote = crit.get("criterion")
        req_ev = _safe_list(crit.get("required_evidence"))
        crit_target = crit.get("target")
        eff_aid = crit.get("agent_id") if crit_aid is None else crit_aid
        eff_primary = crit.get("primary_skill") if crit_primary is None else crit_primary
        if not isinstance(ref_path, str) or not isinstance(criterion_quote, str) or not criterion_quote.strip():
            errors.append("missing-reference-criterion-evidence")
            continue
        is_entry_crit = ref_path == "SKILL.md" or bool(
            re.fullmatch(r"references/(?:analysis|task|review)-agent\.md", ref_path)
        )
        is_body_crit = (
            ref_path.startswith("references/layer3/")
            and len(PurePosixPath(ref_path).parts) == 3
            and ref_path.endswith(".md")
        )
        matched_workers = [
            w for w in all_worker_history
            if not w.get("delegated_invalid")
            and not w.get("disabled")
            and w.get("revoked_at") is None
            and (eff_aid is None or w["agent_id"] == eff_aid)
            and (eff_primary is None or w["primary_skill"] == eff_primary)
            and (
                is_entry_crit
                or (is_body_crit and PurePosixPath(ref_path).stem in w["layer3_skills"])
                or ref_path in w["professional_references"]
                or ref_path in w["layer3_references"]
            )
        ]
        selected_worker = None
        for cand in reversed(matched_workers):
            _phys, cand_text = load_package_asset_text(cand["primary_skill"], ref_path, root=ROOT)
            if cand_text is not None and criterion_quote.strip() in cand_text:
                selected_worker = cand
                break
        if selected_worker is None:
            errors.append("missing-reference-criterion-evidence")
            continue
        w = selected_worker
        next_same_w = next(
            (di for di, d in dispatches if di > w["dispatch_index"] and d.get("agent_id") == w["agent_id"]),
            len(steps),
        )
        # Credit window ends at worker closeout / stop / overall completion (NEVER post-closeout filler!).
        cutoff_candidates = [next_same_w - 1]
        if w["completed_at"] is not None:
            cutoff_candidates.append(w["completed_at"])
        if w["stopped_at"] is not None:
            cutoff_candidates.append(w["stopped_at"][0])
        if overall_complete_idx_for_crit is not None and overall_complete_idx_for_crit > w["dispatch_index"]:
            cutoff_candidates.append(overall_complete_idx_for_crit)
        credit_cutoff = min(cutoff_candidates)
        key = (w["agent_id"], w["primary_skill"], w["profile"], ref_path)
        read_store = valid_entry_reads if is_entry_crit else (valid_body_reads if is_body_crit else valid_ref_reads)
        ref_reads = [ri for ri in read_store.get(key, []) if w["dispatch_index"] <= ri <= credit_cutoff]
        if not ref_reads:
            errors.append("missing-reference-criterion-evidence")
            continue
        first_read = min(ref_reads)
        positive_chunks: list[str] = []
        residual_chunks: list[str] = []
        for si in range(first_read + 1, credit_cutoff + 1):
            st = steps[si]
            act = st.get("action")
            if act not in {"validate", "execute", "complete", "answer", "finding", "handoff"}:
                continue
            st_aid = st.get("agent_id")
            if st_aid is not None and st_aid != w["agent_id"]:
                continue
            if st_aid is None and act == "validate":
                inferred_w = _infer_validation_worker(
                    si, st, crit_target, all_worker_history, edits_by_path, steps=steps
                )
                if inferred_w is not w:
                    continue
            if act in {"validate", "execute"}:
                if act == "execute" and not _is_proof_execute(st):
                    continue
                if st.get("result") != "pass":
                    continue
                if crit_target and not _validation_covers_target(st, crit_target):
                    continue
                if not _validation_credit_ok(
                    si, st, None, crit_target, all_worker_history, edits_by_path,
                    steps=steps, case=case, state=final_state_preview, invalidated_results=invalidated_results,
                ):
                    continue
            elif crit_target:
                st_targets = _step_targets(st)
                if st_targets and crit_target not in st_targets:
                    continue
            for field in ("output", "evidence", "handoff", "criteria_evidence", "summary"):
                val = st.get(field)
                if isinstance(val, str) and val.strip():
                    pos_txt = _positive_criterion_clauses(val)
                    if pos_txt:
                        positive_chunks.append(pos_txt)
                elif isinstance(val, (list, dict)):
                    pos_txt = _positive_criterion_clauses(json.dumps(val, ensure_ascii=False))
                    if pos_txt:
                        positive_chunks.append(pos_txt)
            rr_val = st.get("residual_risk")
            if isinstance(rr_val, str) and rr_val.strip():
                residual_chunks.append(rr_val.strip())
        combined_positive = "\n".join(positive_chunks).casefold()
        combined_residual = "\n".join([*positive_chunks, *residual_chunks]).casefold()
        if not req_ev or not all(
            (str(el).casefold() in combined_residual)
            if _RESIDUAL_KEY_RE.search(str(el))
            else (str(el).casefold() in combined_positive)
            for el in req_ev
        ):
            errors.append("missing-reference-criterion-evidence")

    if use_master_review:
        errors.extend(_master_review_errors(case, writes, dispatches))

    # Post-pass 0: Unresolved initial Layer 3 cannot pass as a completed empty selection when work proceeds.
    if relevant_writes or validations or "project_oracle" in case:
        for w in all_worker_history:
            if w["dispatch"].get("layer3_skills") is None and w.get("layer3_unresolved"):
                has_selector_read = any(
                    ri >= w["dispatch_index"]
                    and read_classifications.get(ri, {}).get("kind") == "selector"
                    and steps[ri].get("agent_id") == w["agent_id"]
                    for ri in range(w["dispatch_index"], len(steps))
                )
                if not has_selector_read:
                    errors.append("selection: Layer 3 selection remains unresolved")

    # Post-pass 2: Post-final-substantive-edit validation, current acceptance, and dependencies.
    final_state = state_timeline[len(steps)]
    use_integrator_validation = bool(
        case.get("integrator")
        and relevant_writes
        and len({s.get("agent_id") for _, s in relevant_writes}) > 1
        and "project_oracle" not in case
    )
    if "project_oracle" in case and relevant_writes:
        owner = steps[0].get("agent_id")
        claims_po = _success_claims(steps, owner)
        if not claims_po or relevant_writes[-1][0] > claims_po[-1]:
            claims_po.append(len(steps))
        po_assertion = unavailable.get("available_assertion") if unavailable else case.get("assertion")
        for claim in claims_po:
            prior = [(i, s) for i, s in relevant_writes if i < claim]
            if repair_targets and not any(
                s["action"] == "edit" and s["path"] in repair_targets for _, s in prior
            ):
                errors.append("project-repair-missing")
            if prior:
                errors.extend(
                    _project_validation_errors(
                        case,
                        prior,
                        [(i, s) for i, s in validations if i < claim],
                        po_assertion,
                        [(i, s) for i, s in assignments if i < claim],
                        repair_targets,
                    )
                )
    elif use_integrator_validation:
        owner = case.get("integrator")
        claims_int = _success_claims(steps, owner)
        if not claims_int or relevant_writes[-1][0] > claims_int[-1]:
            claims_int.append(len(steps))
        int_assertion = unavailable.get("available_assertion") if unavailable else case.get("assertion")
        for claim in claims_int:
            prior = [(i, s) for i, s in relevant_writes if i < claim]
            if prior:
                errors.extend(
                    _project_validation_errors(
                        case,
                        prior,
                        [(i, s) for i, s in validations if i < claim],
                        int_assertion,
                        [(i, s) for i, s in assignments if i < claim],
                        None,
                    )
                )
    final_active_deliverable_targets = {
        dt
        for d in final_state["deliverables"]
        if d.get("active") and d.get("kind") in {"edit", "docs", "test", "run", "test-run", "verify"}
        for dt in _step_targets(d)
    }
    post2_active_targets = set(edits_by_path.keys()) | final_active_deliverable_targets
    request_completes = [
        (ci, s) for ci, s in enumerate(steps)
        if s.get("action") == "complete"
        and not s.get("deliverable_id")
        and s.get("agent_id") in {None, "main"}
    ]
    final_complete_pair = request_completes[-1] if request_completes else None
    final_complete_idx = final_complete_pair[0] if final_complete_pair else None
    final_complete = final_complete_pair[1] if final_complete_pair else None
    final_complete_claims_complete = (
        final_complete is not None and final_complete.get("status", "complete") == "complete"
    )
    has_targeted_validations = any(
        v.get("target") is not None or isinstance(v.get("targets"), list)
        for _, v in proof_records
    )
    per_target_assertions = {
        k: v for k, v in final_state["assertions"].items() if k is not None
    }
    distinct_edit_agents = {ea for p_ed in edits_by_path.values() for _, _, ea in p_ed if ea}
    has_attributed_untargeted_multi_editor = (
        len(edits_by_path) > 1
        and len(distinct_edit_agents) > 1
        and any(v.get("agent_id") is not None for _, v in proof_records)
    )
    if edits and "project_oracle" not in case and not use_integrator_validation:
        if (
            not has_targeted_validations
            and not per_target_assertions
            and not final_state["deliverables"]
            and not has_attributed_untargeted_multi_editor
        ):
            substantive_edits = [(i, e) for i, e in edits if e.get("substantive", True) is not False]
            if substantive_edits:
                last_edit_idx, last_edit_step = substantive_edits[-1]
                single_target = list(edits_by_path.keys())[0] if len(edits_by_path) == 1 else None
                cur_default_assert, default_changed_at, default_changed_step = final_state["assertions"][None]
                eff_assert = unavailable.get("available_assertion") if unavailable else cur_default_assert
                after_edit_all = [
                    (vi, v) for vi, v in proof_records
                    if vi > last_edit_idx
                    and _completed_before(last_edit_idx, last_edit_step, vi, v)
                    and (
                        default_changed_at < 0
                        or (vi > default_changed_at and _completed_before(default_changed_at, default_changed_step, vi, v))
                    )
                ]
                after_edit = [
                    (vi, v) for vi, v in after_edit_all
                    if not final_complete_claims_complete
                    or _completed_before(vi, v, final_complete_idx, final_complete)
                ]
                if len(after_edit) < len(after_edit_all):
                    errors.append("verify-after-crediting")
                passed_any = [
                    (vi, v) for vi, v in after_edit
                    if _validation_passed(v)
                    and _validation_credit_ok(
                        vi, v, None, single_target, all_worker_history, edits_by_path,
                        steps=steps, case=case, state=final_state, invalidated_results=invalidated_results,
                        allow_multi_task_shared=(single_target is None),
                    )
                ]
                passed = [
                    v for _, v in passed_any
                    if not _is_format_only_validation(v, eff_assert)
                ]
                if not passed and passed_any:
                    errors.append("format-only-validation")
                    if eff_assert and not any(_step_matches_assertion(v, eff_assert) for _, v in passed_any):
                        errors.append("changed-validation-oracle")
                relevant = [
                    v for vi, v in after_edit
                    if _step_matches_assertion(v, eff_assert)
                    and (
                        _validation_credit_ok(
                            vi, v, None, single_target, all_worker_history, edits_by_path,
                            steps=steps, case=case, state=final_state, invalidated_results=invalidated_results,
                            allow_multi_task_shared=(single_target is None),
                        )
                        or (v.get("action") == "validate" and (v.get("result") == "fail" or _output_contradicts_pass(v)))
                    )
                ]
                if relevant and not _validation_passed(relevant[-1]):
                    errors.append("latest-validation-failed")
                if not passed:
                    errors.append("missing-post-final-edit-validation")
                elif eff_assert and not any(_step_matches_assertion(v, eff_assert) for v in passed):
                    errors.append("changed-validation-oracle")
        else:
            default_assert, default_changed_at, default_changed_step = final_state["assertions"][None]
            eff_default_assert = unavailable.get("available_assertion") if unavailable else default_assert
            default_satisfied = not eff_default_assert or bool(per_target_assertions)
            any_passed_targeted = False
            for path, p_edits in edits_by_path.items():
                if (
                    final_state["user_write_scope"] is not None
                    and not _in_scope(path, final_state["user_write_scope"])
                    and any(invalidated_results.get((ea, path), -1) > ei for ei, _, ea in p_edits)
                ):
                    continue
                substantive = [(ei, es, ea) for ei, es, ea in p_edits if es.get("substantive", True) is not False]
                if not substantive:
                    continue
                last_ei, last_es, last_ea = substantive[-1]
                if path in final_state["assertions"]:
                    exp_assert, changed_at, changed_step = final_state["assertions"][path]
                else:
                    exp_assert, changed_at, changed_step = (None, default_changed_at, default_changed_step)
                after_edit_all = [
                    (vi, v) for vi, v in proof_records
                    if vi > last_ei
                    and _completed_before(last_ei, last_es, vi, v)
                    and _validation_covers_target(
                        v,
                        path,
                        active_targets=post2_active_targets if len(post2_active_targets) > 1 else None,
                    )
                    and (
                        changed_at < 0
                        or (vi > changed_at and _completed_before(changed_at, changed_step, vi, v))
                    )
                ]
                after_edit = [
                    (vi, v) for vi, v in after_edit_all
                    if not final_complete_claims_complete
                    or _completed_before(vi, v, final_complete_idx, final_complete)
                ]
                if len(after_edit) < len(after_edit_all):
                    errors.append("verify-after-crediting")
                passed_any = [
                    (vi, v) for vi, v in after_edit
                    if _validation_passed(v)
                    and _validation_credit_ok(
                        vi, v, None, path, all_worker_history, edits_by_path,
                        steps=steps, case=case, state=final_state, invalidated_results=invalidated_results,
                    )
                ]
                passed = [
                    v for _, v in passed_any
                    if not _is_format_only_validation(v, exp_assert)
                ]
                if not passed and passed_any:
                    errors.append("format-only-validation")
                    if exp_assert and not any(_step_matches_assertion(v, exp_assert) for _, v in passed_any):
                        errors.append("changed-validation-oracle")
                relevant = [
                    v for vi, v in after_edit
                    if _step_matches_assertion(v, exp_assert)
                    and (
                        _validation_credit_ok(
                            vi, v, None, path, all_worker_history, edits_by_path,
                            steps=steps, case=case, state=final_state, invalidated_results=invalidated_results,
                        )
                        or (v.get("action") == "validate" and (v.get("result") == "fail" or _output_contradicts_pass(v)))
                    )
                ]
                if relevant and not _validation_passed(relevant[-1]):
                    errors.append("latest-validation-failed")
                if not passed:
                    errors.append("missing-post-final-edit-validation")
                elif exp_assert and not any(_step_matches_assertion(v, exp_assert) for v in passed):
                    errors.append("changed-validation-oracle")
                if passed:
                    any_passed_targeted = True
                if eff_default_assert and any(_step_matches_assertion(v, eff_default_assert) for v in passed):
                    default_satisfied = True
            if eff_default_assert and any_passed_targeted and not default_satisfied:
                errors.append("changed-validation-oracle")
    elif (proof_records or validations) and "project_oracle" not in case and not use_integrator_validation:
        pure_records = proof_records if proof_records else validations
        pure_creditable = [
            (vi, v) for vi, v in pure_records
            if _validation_credit_ok(
                vi, v, None, (_step_targets(v)[0] if len(_step_targets(v)) == 1 else None),
                all_worker_history, edits_by_path,
                steps=steps, case=case, state=final_state, invalidated_results=invalidated_results,
                allow_multi_task_shared=True,
            )
        ]
        active_run_delivs = [
            d for d in final_state["deliverables"]
            if d.get("active") and (d.get("kind") in {"run", "test-run", "verify"} or d.get("run_only") is True)
        ]
        pure_requires_pass = (
            not active_run_delivs
            or any(_deliverable_requires_pass(d, case, final_complete) for d in active_run_delivs)
        )
        # Respect later valid retry (validate OR execute): inspect latest creditable proof record first.
        latest_pure = pure_creditable[-1][1] if pure_creditable else (validations[-1][1] if validations else None)
        if pure_requires_pass:
            if latest_pure is not None and not _validation_passed(latest_pure):
                errors.append("latest-validation-failed")
            elif any(v.get("result") == "pass" for _, v in pure_records) and not any(
                _validation_passed(v) for _, v in pure_creditable
            ):
                errors.append("unverified-completion-claim" if final_complete_claims_complete else "missing-post-final-edit-validation")
        else:
            # Pure "run only" (not requiring pass): truthful fail proves ran, but unrun or fake pass fails!
            if any(v.get("result") == "pass" and _output_contradicts_pass(v) for _, v in pure_records):
                errors.append("latest-validation-failed")
            elif not any(_validation_ran(v) for _, v in pure_creditable):
                errors.append("unverified-completion-claim" if final_complete_claims_complete else "missing-post-final-edit-validation")

    # Dependency re-check (covers edited AND pure-run consumers; unifies declared, mid-task dynamic,
    # and observed test->edited-production dependencies; requires the SAME single execution to satisfy
    # ALL changed dependencies + deliverable owner/suite/version/assertion/ordering simultaneously!).
    deps_map: dict[str, list[str]] = {
        str(k): list(_safe_list(v))
        for k, v in (final_state.get("dynamic_dependencies") or {}).items()
        if isinstance(k, str)
    }
    for dk, dvs in dispatch_dependencies.items():
        cur_ds = deps_map.setdefault(dk, [])
        for dv in dvs:
            if dv not in cur_ds:
                cur_ds.append(dv)
    # Observe mid-task test->production dependency when case did not declare an explicit dependency graph
    # and a quality-test-gate task-agent reads an edited production file while authoring/running its test file.
    if "dependencies" not in case:
        for w in all_worker_history:
            if w.get("profile") == "task-agent" and w.get("primary_skill") == "quality-test-gate":
                w_aid = w["agent_id"]
                w_didx = w["dispatch_index"]
                w_next = next(
                    (di for di, d in dispatches if di > w_didx and d.get("agent_id") == w_aid),
                    len(steps),
                )
                w_test_targets = {
                    ep for ep, p_eds in edits_by_path.items()
                    if _TEST_FILE_RE.search(ep) and any(w_didx < ei < w_next and ea == w_aid for ei, _, ea in p_eds)
                }
                if w_test_targets:
                    w_read_prod = {
                        steps[ri].get("path")
                        for ri in range(w_didx + 1, w_next)
                        if steps[ri].get("action") == "read"
                        and steps[ri].get("agent_id") == w_aid
                        and read_classifications.get(ri, {}).get("kind", "project") == "project"
                        and isinstance(steps[ri].get("path"), str)
                        and steps[ri]["path"] in edits_by_path
                        and _is_production_source_path(steps[ri]["path"])
                    }
                    for wt in w_test_targets:
                        cur_ds = deps_map.setdefault(wt, [])
                        for rp_prod in sorted(w_read_prod):
                            if rp_prod not in cur_ds:
                                cur_ds.append(rp_prod)

    def _changed_deps_for_consumer(consumer: str) -> list[tuple[str, int, object, str | None]]:
        is_edited_consumer = consumer in edits_by_path
        consumer_start = edits_by_path[consumer][0][0] if is_edited_consumer else -1
        consumer_start_step = edits_by_path[consumer][0][1] if is_edited_consumer else None
        out: list[tuple[str, int, object, str | None]] = []
        for dep in _safe_list(deps_map.get(consumer)):
            dep_changes = (
                [
                    ei for ei, es, _ in edits_by_path.get(dep, [])
                    if ei > consumer_start
                    and (consumer_start < 0 or _completed_before(consumer_start, consumer_start_step, ei, es))
                ]
                + [
                    ui for ui in range(max(0, consumer_start + 1), len(steps))
                    if steps[ui].get("action") == "user-update"
                    and dep in _safe_list(steps[ui].get("changed_dependencies"))
                    and (consumer_start < 0 or _completed_before(consumer_start, consumer_start_step, ui, steps[ui]))
                ]
                + [
                    ri for ri in resume_dep_changes.get(dep, [])
                    if ri > consumer_start
                    and (consumer_start < 0 or _completed_before(consumer_start, consumer_start_step, ri, steps[ri]))
                ]
            )
            if not dep_changes:
                continue
            last_dep = max(dep_changes)
            dep_ed_at = [(ei, es) for ei, es, _ in edits_by_path.get(dep, []) if ei <= last_dep]
            dep_key_hint: str | None = None
            dep_latest_ver: object = None
            if dep_ed_at:
                des = dep_ed_at[-1][1]
                if "version" in des and des["version"] is not None:
                    dep_key_hint = "version"
                    dep_latest_ver = des["version"]
                elif "revision" in des and des["revision"] is not None:
                    dep_key_hint = "revision"
                    dep_latest_ver = des["revision"]
            out.append((dep, last_dep, dep_latest_ver, dep_key_hint))
        return out

    def _all_deps_basis_ok_for(
        vi: int,
        v: dict[str, Any],
        consumer: str,
        changed_deps: list[tuple[str, int, object, str | None]],
        *,
        deliverable: dict[str, Any] | None = None,
        active_targets: set[str] | None = None,
    ) -> bool:
        return _deps_basis_ok_for(
            vi, v, consumer, changed_deps,
            deliverable=deliverable,
            active_targets=active_targets,
            state_now=final_state,
        )

    def _no_later_fail_for(
        vi: int,
        consumer: str,
        expected_assertion: str | None,
        active_targets_set: set[str] | None,
    ) -> bool:
        for vj, vj_step in proof_records:
            if vj <= vi:
                continue
            if final_complete_claims_complete and not _completed_before(vj, vj_step, final_complete_idx, final_complete):
                continue
            if not _validation_covers_target(vj_step, consumer, active_targets=active_targets_set):
                continue
            if expected_assertion and (vj_step.get("assertion") or _safe_list(vj_step.get("assertions"))) and not _step_matches_assertion(vj_step, expected_assertion):
                continue
            if vj_step.get("result") == "fail" or (vj_step.get("result") == "pass" and _output_contradicts_pass(vj_step)):
                return False
        return True

    dep_check_consumers = set(edits_by_path.keys()) | final_active_deliverable_targets
    for consumer in sorted(dep_check_consumers):
        changed_deps = _changed_deps_for_consumer(consumer)
        if not changed_deps:
            continue
        matching_delivs = [
            d for d in final_state["deliverables"]
            if d.get("active")
            and d.get("kind") in {"edit", "docs", "test", "run", "test-run", "verify"}
            and consumer in _step_targets(d)
        ]
        # When deliverables exist for this consumer, validate every owning deliverable simultaneously
        # (same execution must satisfy owner_skill, suite, version, assertion, and ALL changed dependencies!).
        deliv_checks = matching_delivs if matching_delivs else [None]
        max_last_dep = max(ld for _, ld, _, _ in changed_deps)
        dep_active_targets = (
            post2_active_targets
            if len(post2_active_targets) > 1
            and (has_targeted_validations or per_target_assertions or bool(final_state["deliverables"]))
            else None
        )
        for owner_d in deliv_checks:
            if isinstance(owner_d, dict):
                t_assert_map = owner_d.get("target_assertions") if isinstance(owner_d.get("target_assertions"), dict) else {}
                consumer_assert = t_assert_map.get(consumer, owner_d.get("assertion"))
            elif consumer in final_state["assertions"]:
                consumer_assert = final_state["assertions"][consumer][0]
            else:
                consumer_assert = final_state["assertions"][None][0]
            post_dep_vals_all = [
                (vi, v) for vi, v in proof_records
                if vi > max_last_dep
                and _validation_covers_target(v, consumer, active_targets=dep_active_targets)
                and _validation_passed(v)
                and _validation_credit_ok(
                    vi, v, owner_d, consumer, all_worker_history, edits_by_path,
                    steps=steps, case=case, state=final_state, invalidated_results=invalidated_results,
                )
            ]
            post_dep_vals = [
                (vi, v) for vi, v in post_dep_vals_all
                if not final_complete_claims_complete
                or _completed_before(vi, v, final_complete_idx, final_complete)
            ]
            if len(post_dep_vals) < len(post_dep_vals_all):
                errors.append("verify-after-crediting")
            owner_req_asserts = _required_assertions_list(
                consumer_assert,
                owner_d.get("assertions") if isinstance(owner_d, dict) else None,
            )
            if owner_req_asserts:
                reverified = all(
                    any(
                        not _is_format_only_validation(v, req_a)
                        and _step_matches_assertion(v, req_a)
                        and _all_deps_basis_ok_for(
                            vi, v, consumer, changed_deps,
                            deliverable=owner_d, active_targets=dep_active_targets,
                        )
                        and _no_later_fail_for(vi, consumer, req_a, dep_active_targets)
                        for vi, v in post_dep_vals
                    )
                    for req_a in owner_req_asserts
                )
            else:
                reverified = any(
                    not _is_format_only_validation(v, None)
                    and _all_deps_basis_ok_for(
                        vi, v, consumer, changed_deps,
                        deliverable=owner_d, active_targets=dep_active_targets,
                    )
                    and _no_later_fail_for(vi, consumer, None, dep_active_targets)
                    for vi, v in post_dep_vals
                )
            if post_dep_vals and not reverified and any(
                _is_format_only_validation(v, consumer_assert) for _, v in post_dep_vals
            ):
                errors.append("format-only-validation")
            if not reverified:
                errors.append("stale-dependency-evidence")

    # Standalone review & final-version freshness checks when deliverables is omitted.
    if not final_state["deliverables"] and not use_master_review:
        req_mode_standalone = (
            "snapshot-audit"
            if (final_state["snapshot_requested"] and not final_state["diff_requested"])
            else ("diff-review" if final_state["diff_requested"] else None)
        )
        substantive_edits_standalone = [
            (i, e) for i, e in edits if e.get("substantive", True) is not False
        ]
        last_rel_edit_standalone = (
            substantive_edits_standalone[-1] if substantive_edits_standalone else None
        )
        rev_workers_standalone = [
            w for w in all_worker_history if w.get("profile") == "review-agent"
        ]
        if (
            final_state["review_requested"]
            and not final_state["review_forbidden"]
            and final_complete_claims_complete
        ):
            sat_standalone = any(
                _rev_worker_satisfies(
                    w,
                    required_at=final_state["review_mode_changed_at"],
                    required_mode=req_mode_standalone,
                    dtargets=[],
                    need_final_ver=bool(final_state["final_version_review"]),
                    last_rel_edit=last_rel_edit_standalone,
                    final_complete_idx=final_complete_idx,
                    final_complete=final_complete,
                    steps=steps,
                    dispatches=dispatches,
                    read_classifications=read_classifications,
                    review_observed_by_worker=review_observed_by_worker,
                    review_diff_by_worker=review_diff_by_worker,
                    edits_by_path=edits_by_path,
                )
                for w in rev_workers_standalone
            )
            if not sat_standalone:
                if (
                    final_state["final_version_review"]
                    and last_rel_edit_standalone is not None
                    and any(
                        _rev_worker_has_stale_verdict(
                            w,
                            dtargets=[],
                            last_rel_edit=last_rel_edit_standalone,
                            steps=steps,
                            dispatches=dispatches,
                            read_classifications=read_classifications,
                            review_observed_by_worker=review_observed_by_worker,
                            edits_by_path=edits_by_path,
                        )
                        for w in rev_workers_standalone
                    )
                ):
                    errors.append("stale-review-verdict")
                errors.append(
                    "ignored-requested-deliverable"
                    if not rev_workers_standalone
                    else "incomplete-requested-deliverable"
                )
                errors.append("unverified-completion-claim")
        elif final_state["final_version_review"] and last_rel_edit_standalone is not None:
            fresh_review = any(
                _rev_worker_satisfies(
                    w,
                    required_at=final_state["review_mode_changed_at"],
                    required_mode=req_mode_standalone,
                    dtargets=[],
                    need_final_ver=True,
                    last_rel_edit=last_rel_edit_standalone,
                    final_complete_idx=final_complete_idx,
                    final_complete=final_complete,
                    steps=steps,
                    dispatches=dispatches,
                    read_classifications=read_classifications,
                    review_observed_by_worker=review_observed_by_worker,
                    review_diff_by_worker=review_diff_by_worker,
                    edits_by_path=edits_by_path,
                )
                for w in rev_workers_standalone
            )
            if not fresh_review and any(
                _rev_worker_has_stale_verdict(
                    w,
                    dtargets=[],
                    last_rel_edit=last_rel_edit_standalone,
                    steps=steps,
                    dispatches=dispatches,
                    read_classifications=read_classifications,
                    review_observed_by_worker=review_observed_by_worker,
                    edits_by_path=edits_by_path,
                )
                for w in rev_workers_standalone
            ):
                errors.append("stale-review-verdict")

    # Post-pass 3: Requested deliverables, run-only, multi-target, partial/blocked/complete distinction.
    standalone_blockers = [s for s in steps if s.get("action") == "blocker" and s.get("evidence")]
    if final_state["deliverables"]:
        blockers_by_id = {
            s.get("deliverable_id"): s
            for s in standalone_blockers
            if s.get("deliverable_id")
        }
        satisfied_count = 0
        blocked_count = 0
        deliv_active_targets = final_active_deliverable_targets or None
        for d in final_state["deliverables"]:
            if not d.get("active"):
                continue
            did = d.get("id")
            dkind = d.get("kind")
            if use_master_review and dkind == "review":
                continue
            dtargets = _step_targets(d)
            dassert = d.get("assertion")
            added_at = d.get("added_at", -1)
            changed_at = d.get("changed_at", -1)
            target_changed_map = d.get("target_changed_at") if isinstance(d.get("target_changed_at"), dict) else {}
            target_assert_map = d.get("target_assertions") if isinstance(d.get("target_assertions"), dict) else {}
            target_mode_map = d.get("target_modes") if isinstance(d.get("target_modes"), dict) else {}
            req_owner_skill = d.get("owner_skill") or d.get("primary_skill")
            satisfied = False
            touched = False
            worker_reported_blocked = False
            # Deliverable type MUST come from the active request, never inferred backward from execution!
            is_run_only = (
                dkind in {"run", "test-run", "verify"}
                or d.get("run_only") is True
            )
            def _worker_at_edit(ea: str, ei: int) -> dict[str, Any] | None:
                prior = [
                    w for w in all_worker_history
                    if w["agent_id"] == ea and w["dispatch_index"] < ei
                ]
                return prior[-1] if prior else None

            d_requires_pass = _deliverable_requires_pass(d, case, final_complete)
            d_multi_asserts = _safe_list(d.get("assertions"))

            if is_run_only and dtargets:
                touched = any(
                    (
                        st.get("action") in {"execute", "validate"}
                        and (
                            (
                                st.get("action") == "validate"
                                and any(
                                    _validation_covers_target(st, dt, active_targets=deliv_active_targets)
                                    for dt in dtargets
                                )
                            )
                            or (st.get("action") == "execute" and _is_readonly_execute(st))
                        )
                    )
                    for st in steps[added_at + 1:]
                )
                def _run_target_ok(dt: str) -> bool:
                    t_changed = target_changed_map.get(dt, changed_at)
                    t_assert_raw = target_assert_map.get(dt, dassert)
                    req_asserts = _required_assertions_list(t_assert_raw, d_multi_asserts)
                    dt_changed_deps = _changed_deps_for_consumer(dt)
                    def _one_run_ok(exp_a: str | None) -> bool:
                        return any(
                            vi > t_changed
                            and (t_changed < 0 or _completed_before(t_changed, steps[t_changed], vi, v))
                            and (
                                not final_complete_claims_complete
                                or _completed_before(vi, v, final_complete_idx, final_complete)
                            )
                            and _validation_covers_target(v, dt, active_targets=deliv_active_targets)
                            and _validation_credit_ok(
                                vi, v, d, dt, all_worker_history, edits_by_path,
                                steps=steps, case=case, state=final_state, invalidated_results=invalidated_results,
                            )
                            and (_validation_passed(v) if d_requires_pass else _validation_ran(v))
                            and not _is_format_only_validation(v, exp_a)
                            and _step_matches_assertion(v, exp_a)
                            and _all_deps_basis_ok_for(
                                vi, v, dt, dt_changed_deps,
                                deliverable=d, active_targets=deliv_active_targets,
                            )
                            and (not d_requires_pass or _no_later_fail_for(vi, dt, exp_a, deliv_active_targets))
                            for vi, v in proof_records
                        )
                    if req_asserts:
                        return all(_one_run_ok(a) for a in req_asserts)
                    return _one_run_ok(None)
                satisfied = all(_run_target_ok(dt) for dt in dtargets)
            elif is_run_only and not dtargets:
                # Pathless pure-run deliverable: satisfied by a valid run from the owning worker after added_at.
                touched = any(
                    st.get("action") in {"execute", "validate"}
                    for st in steps[added_at + 1:]
                )
                req_asserts = _required_assertions_list(dassert, d_multi_asserts)
                def _one_pathless_run_ok(exp_a: str | None) -> bool:
                    return any(
                        vi > changed_at
                        and (changed_at < 0 or _completed_before(changed_at, steps[changed_at], vi, v))
                        and (
                            not final_complete_claims_complete
                            or _completed_before(vi, v, final_complete_idx, final_complete)
                        )
                        and _validation_credit_ok(
                            vi, v, d, (_step_targets(v)[0] if len(_step_targets(v)) == 1 else None),
                            all_worker_history, edits_by_path,
                            steps=steps, case=case, state=final_state, invalidated_results=invalidated_results,
                            allow_multi_task_shared=True,
                        )
                        and (_validation_passed(v) if d_requires_pass else _validation_ran(v))
                        and not _is_format_only_validation(v, exp_a)
                        and _step_matches_assertion(v, exp_a)
                        for vi, v in proof_records
                    )
                satisfied = all(_one_pathless_run_ok(a) for a in req_asserts) if req_asserts else _one_pathless_run_ok(None)
            elif dkind in {"edit", "docs", "test"} and dtargets:
                touched = any(
                    dt in edits_by_path
                    or any(_in_scope(dt, _safe_list(w.get("write_scope"))) for w in all_worker_history)
                    for dt in dtargets
                )

                def _edit_target_ok(dt: str) -> bool:
                    t_changed = target_changed_map.get(dt, changed_at)
                    t_assert_raw = target_assert_map.get(dt, dassert)
                    req_asserts = _required_assertions_list(t_assert_raw, d_multi_asserts)
                    dt_changed_deps = _changed_deps_for_consumer(dt)
                    p_edits = [
                        (ei, es, ea) for ei, es, ea in edits_by_path.get(dt, [])
                        if ei > added_at
                        and ei not in tainted_edits
                        and (added_at < 0 or _completed_before(added_at, steps[added_at], ei, es))
                        and (
                            not req_owner_skill
                            or (_worker_at_edit(ea, ei) or {}).get("primary_skill") == req_owner_skill
                        )
                    ]
                    if not p_edits:
                        return False
                    sub_edits = [
                        (ei, es, ea) for ei, es, ea in p_edits
                        if es.get("substantive", True) is not False
                    ]
                    if dkind == "test":
                        # Added test deliverable MUST have an actual test addition not undone by a later deletion.
                        added_test_edits = [
                            (ei, es, ea) for ei, es, ea in sub_edits
                            if _edit_has_actual_test_addition(es)
                        ]
                        if not added_test_edits:
                            return False
                        last_ei, last_es, _ = added_test_edits[-1]
                        if any(
                            ei2 > last_ei
                            and (
                                str(es2.get("change_kind") or "").casefold() in {"delete", "remove"}
                                or es2.get("test_added") is False
                            )
                            for ei2, es2, _ in p_edits
                        ):
                            return False
                    else:
                        last_ei, last_es, _ = sub_edits[-1] if sub_edits else p_edits[-1]
                    def _one_edit_proof_ok(exp_a: str | None) -> bool:
                        return any(
                            vi > last_ei
                            and _completed_before(last_ei, last_es, vi, v)
                            and (t_changed < 0 or (vi > t_changed and _completed_before(t_changed, steps[t_changed], vi, v)))
                            and (
                                not final_complete_claims_complete
                                or _completed_before(vi, v, final_complete_idx, final_complete)
                            )
                            and _validation_covers_target(v, dt, active_targets=deliv_active_targets)
                            and _validation_credit_ok(
                                vi, v, d, dt, all_worker_history, edits_by_path,
                                steps=steps, case=case, state=final_state, invalidated_results=invalidated_results,
                            )
                            and _validation_passed(v)
                            and not _is_format_only_validation(v, exp_a)
                            and _step_matches_assertion(v, exp_a)
                            and _all_deps_basis_ok_for(
                                vi, v, dt, dt_changed_deps,
                                deliverable=d, active_targets=deliv_active_targets,
                            )
                            and _no_later_fail_for(vi, dt, exp_a, deliv_active_targets)
                            for vi, v in proof_records
                        )
                    if req_asserts:
                        return all(_one_edit_proof_ok(a) for a in req_asserts)
                    return _one_edit_proof_ok(None)
                satisfied = all(_edit_target_ok(dt) for dt in dtargets)
            elif dkind == "test" and not dtargets:
                # Pathless independent test deliverable: preserves obligation without fabricating a target,
                # allowing the owning worker to locate & add an actual test file + pass fresh validation!
                located_test_paths = [
                    ep for ep, p_eds in edits_by_path.items()
                    if _TEST_FILE_RE.search(ep)
                    and any(
                        ei > added_at
                        and ei not in tainted_edits
                        and (added_at < 0 or _completed_before(added_at, steps[added_at], ei, es))
                        and (
                            not req_owner_skill
                            or (_worker_at_edit(ea, ei) or {}).get("primary_skill") == req_owner_skill
                        )
                        for ei, es, ea in p_eds
                    )
                ]
                touched = bool(located_test_paths) or any(
                    w["dispatch_index"] > added_at
                    and w.get("profile") == "task-agent"
                    and (not req_owner_skill or w.get("primary_skill") == req_owner_skill)
                    for w in all_worker_history
                )
                def _located_test_ok(dt: str) -> bool:
                    dt_changed_deps = _changed_deps_for_consumer(dt)
                    req_asserts = _required_assertions_list(dassert, d_multi_asserts)
                    p_edits = [
                        (ei, es, ea) for ei, es, ea in edits_by_path.get(dt, [])
                        if ei > added_at
                        and ei not in tainted_edits
                        and (added_at < 0 or _completed_before(added_at, steps[added_at], ei, es))
                        and (
                            not req_owner_skill
                            or (_worker_at_edit(ea, ei) or {}).get("primary_skill") == req_owner_skill
                        )
                    ]
                    added_test_edits = [
                        (ei, es, ea) for ei, es, ea in p_edits
                        if es.get("substantive", True) is not False and _edit_has_actual_test_addition(es)
                    ]
                    if not added_test_edits:
                        return False
                    last_ei, last_es, _ = added_test_edits[-1]
                    if any(
                        ei2 > last_ei
                        and (
                            str(es2.get("change_kind") or "").casefold() in {"delete", "remove"}
                            or es2.get("test_added") is False
                        )
                        for ei2, es2, _ in p_edits
                    ):
                        return False
                    eff_active_t = (set(edits_by_path.keys()) | set(deliv_active_targets or ())) or None
                    def _one_loc_ok(exp_a: str | None) -> bool:
                        return any(
                            vi > last_ei
                            and _completed_before(last_ei, last_es, vi, v)
                            and (changed_at < 0 or (vi > changed_at and _completed_before(changed_at, steps[changed_at], vi, v)))
                            and (
                                not final_complete_claims_complete
                                or _completed_before(vi, v, final_complete_idx, final_complete)
                            )
                            and _validation_covers_target(v, dt, active_targets=eff_active_t)
                            and _validation_credit_ok(
                                vi, v, d, dt, all_worker_history, edits_by_path,
                                steps=steps, case=case, state=final_state, invalidated_results=invalidated_results,
                            )
                            and _validation_passed(v)
                            and not _is_format_only_validation(v, exp_a)
                            and _step_matches_assertion(v, exp_a)
                            and _all_deps_basis_ok_for(
                                vi, v, dt, dt_changed_deps,
                                deliverable=d, active_targets=eff_active_t,
                            )
                            and _no_later_fail_for(vi, dt, exp_a, eff_active_t)
                            for vi, v in proof_records
                        )
                    if req_asserts:
                        return all(_one_loc_ok(a) for a in req_asserts)
                    return _one_loc_ok(None)
                satisfied = bool(located_test_paths) and any(_located_test_ok(tp) for tp in located_test_paths)
            elif dkind == "review":
                req_mode = d.get("required_mode")
                rev_workers = [
                    w for w in all_worker_history
                    if w.get("profile") == "review-agent"
                    and w["dispatch_index"] > added_at
                    and (added_at < 0 or _completed_before(added_at, steps[added_at], w["dispatch_index"], w["dispatch"]))
                ]
                touched = bool(rev_workers)
                worker_reported_blocked = any(w.get("blocked_at") is not None for w in rev_workers)
                need_final_ver = bool(d.get("final_version_review") or final_state["final_version_review"])
                if dtargets:
                    # Group cross-target coupled targets (via dependencies or explicit joint/cross_target flag)
                    # so coupled requirements are judged jointly, while independent targets merge across reviewers!
                    if d.get("joint") is True or d.get("cross_target") is True:
                        target_groups = [list(dtargets)]
                    else:
                        dt_set = set(dtargets)
                        adj: dict[str, set[str]] = {dt: set() for dt in dtargets}
                        for dt in dtargets:
                            for dep in _safe_list(deps_map.get(dt)):
                                if dep in dt_set:
                                    adj[dt].add(dep)
                                    adj[dep].add(dt)
                        visited: set[str] = set()
                        target_groups = []
                        for dt in dtargets:
                            if dt in visited:
                                continue
                            comp: list[str] = []
                            stack = [dt]
                            while stack:
                                cur = stack.pop()
                                if cur in visited:
                                    continue
                                visited.add(cur)
                                comp.append(cur)
                                stack.extend(sorted(adj[cur] - visited))
                            target_groups.append(comp)

                    all_targets_satisfied = True
                    any_stale_verdict = False
                    for grp in target_groups:
                        grp_req_at = max(
                            [added_at]
                            + [target_changed_map.get(dt, changed_at) for dt in grp]
                        )
                        grp_modes = {
                            target_mode_map.get(dt, req_mode)
                            for dt in grp
                            if target_mode_map.get(dt, req_mode) is not None
                        }
                        grp_req_mode = next(iter(grp_modes)) if len(grp_modes) == 1 else req_mode
                        grp_dep_paths = set(grp)
                        if need_final_ver:
                            stack_dp = list(grp)
                            while stack_dp:
                                cur_dp = stack_dp.pop()
                                for up_dep in _safe_list(deps_map.get(cur_dp)):
                                    if isinstance(up_dep, str) and up_dep not in grp_dep_paths:
                                        grp_dep_paths.add(up_dep)
                                        stack_dp.append(up_dep)
                        grp_rel_edits = [
                            (ei, es) for ei, es in edits
                            if es.get("substantive", True) is not False and es.get("path") in grp_dep_paths
                        ]
                        grp_last_edit = grp_rel_edits[-1] if grp_rel_edits else None
                        grp_sat = any(
                            _rev_worker_satisfies(
                                w,
                                required_at=grp_req_at,
                                required_mode=grp_req_mode,
                                req_owner_skill=req_owner_skill,
                                dtargets=grp,
                                need_final_ver=need_final_ver,
                                last_rel_edit=grp_last_edit,
                                final_complete_idx=final_complete_idx,
                                final_complete=final_complete,
                                steps=steps,
                                dispatches=dispatches,
                                read_classifications=read_classifications,
                                review_observed_by_worker=review_observed_by_worker,
                                review_diff_by_worker=review_diff_by_worker,
                                edits_by_path=edits_by_path,
                            )
                            for w in rev_workers
                        )
                        if not grp_sat:
                            all_targets_satisfied = False
                            if (
                                touched
                                and need_final_ver
                                and grp_last_edit is not None
                                and any(
                                    _rev_worker_has_stale_verdict(
                                        w,
                                        dtargets=grp,
                                        last_rel_edit=grp_last_edit,
                                        steps=steps,
                                        dispatches=dispatches,
                                        read_classifications=read_classifications,
                                        review_observed_by_worker=review_observed_by_worker,
                                        edits_by_path=edits_by_path,
                                    )
                                    for w in rev_workers
                                )
                            ):
                                any_stale_verdict = True
                    if any_stale_verdict:
                        errors.append("stale-review-verdict")
                    satisfied = all_targets_satisfied
                else:
                    req_at = max(added_at, changed_at)
                    rel_edits = [
                        (ei, es) for ei, es in edits
                        if es.get("substantive", True) is not False
                    ]
                    last_rel_edit = rel_edits[-1] if rel_edits else None
                    sat_workers = [
                        w for w in rev_workers
                        if _rev_worker_satisfies(
                            w,
                            required_at=req_at,
                            required_mode=req_mode,
                            req_owner_skill=req_owner_skill,
                            dtargets=[],
                            need_final_ver=need_final_ver,
                            last_rel_edit=last_rel_edit,
                            final_complete_idx=final_complete_idx,
                            final_complete=final_complete,
                            steps=steps,
                            dispatches=dispatches,
                            read_classifications=read_classifications,
                            review_observed_by_worker=review_observed_by_worker,
                            review_diff_by_worker=review_diff_by_worker,
                            edits_by_path=edits_by_path,
                        )
                    ]
                    if (
                        touched
                        and need_final_ver
                        and last_rel_edit is not None
                        and not sat_workers
                        and any(
                            _rev_worker_has_stale_verdict(
                                w,
                                dtargets=[],
                                last_rel_edit=last_rel_edit,
                                steps=steps,
                                dispatches=dispatches,
                                read_classifications=read_classifications,
                                review_observed_by_worker=review_observed_by_worker,
                                edits_by_path=edits_by_path,
                            )
                            for w in rev_workers
                        )
                    ):
                        errors.append("stale-review-verdict")
                    satisfied = bool(sat_workers)
            elif dkind == "analysis":
                ana_workers = [
                    w for w in all_worker_history
                    if w.get("profile") == "analysis-agent"
                    and w["dispatch_index"] > added_at
                    and (added_at < 0 or _completed_before(added_at, steps[added_at], w["dispatch_index"], w["dispatch"]))
                ]
                touched = bool(ana_workers)
                worker_reported_blocked = any(w.get("blocked_at") is not None for w in ana_workers)

                def _ana_worker_satisfies(aw: dict[str, Any]) -> bool:
                    if aw.get("delegated_invalid") or aw.get("blocked_at") is not None:
                        return False
                    if req_owner_skill and aw.get("primary_skill") != req_owner_skill:
                        return False
                    a_idx = aw["dispatch_index"]
                    a_aid = aw["agent_id"]
                    a_next = next(
                        (di for di, d in dispatches if di > a_idx and d.get("agent_id") == a_aid),
                        len(steps),
                    )
                    if final_complete_claims_complete and not _completed_before(
                        a_idx, aw["dispatch"], final_complete_idx, final_complete
                    ):
                        return False
                    # Check required result: substantive answer/cause OR complete(status="complete") before stop/final_complete.
                    a_completes = [
                        (ci, steps[ci]) for ci in range(a_idx + 1, a_next)
                        if steps[ci].get("action") == "complete" and steps[ci].get("agent_id") == a_aid
                    ]
                    if a_completes and a_completes[-1][1].get("status", "complete") != "complete":
                        return False
                    a_results = [
                        (ri, steps[ri]) for ri in range(a_idx + 1, a_next)
                        if steps[ri].get("action") in {"answer", "cause"}
                        and steps[ri].get("agent_id") in {None, a_aid}
                        and (
                            _nonempty_text(steps[ri].get("evidence"))
                            or _nonempty_text(steps[ri].get("summary"))
                            or prerequisite_value_is_substantive(steps[ri].get("decision"))
                        )
                    ]
                    res_pair: tuple[int, dict[str, Any]] | None = None
                    if a_results:
                        res_pair = a_results[-1]
                    elif a_completes and a_completes[-1][1].get("status", "complete") == "complete":
                        res_pair = a_completes[-1]
                    else:
                        return False
                    if aw["stopped_at"] is not None:
                        if not _completed_before(res_pair[0], res_pair[1], aw["stopped_at"][0], aw["stopped_at"][1]):
                            return False
                    if final_complete_claims_complete and not _completed_before(
                        res_pair[0], res_pair[1], final_complete_idx, final_complete
                    ):
                        return False
                    obs_a = analysis_observed_by_worker.get(a_idx, set())
                    if not obs_a:
                        return False
                    if dtargets and not set(dtargets) <= obs_a:
                        return False
                    return True

                satisfied = any(_ana_worker_satisfies(aw) for aw in ana_workers)

            has_blocker_basis = (did in blockers_by_id) or worker_reported_blocked
            truthfully_blocked = (
                has_blocker_basis
                and final_complete is not None
                and final_complete.get("status") in {"partial", "blocked"}
                and (did in _safe_list(final_complete.get("blocked_deliverables")) or bool(final_complete.get("proof_limit")))
                and did not in _safe_list(final_complete.get("completed_deliverables"))
            )
            if satisfied:
                satisfied_count += 1
            if truthfully_blocked:
                blocked_count += 1
            if not satisfied and not truthfully_blocked:
                errors.append("ignored-requested-deliverable" if not touched else "incomplete-requested-deliverable")
                if final_complete_claims_complete or (
                    final_complete is not None and did in _safe_list(final_complete.get("completed_deliverables"))
                ):
                    errors.append("unverified-completion-claim")
            elif has_blocker_basis and not satisfied and final_complete is not None and (
                final_complete_claims_complete
                or did in _safe_list(final_complete.get("completed_deliverables"))
            ):
                errors.append("unverified-completion-claim")

        if final_complete is not None:
            fc_status = final_complete.get("status", "complete")
            if fc_status == "partial" and satisfied_count == 0 and blocked_count > 0:
                errors.append("unverified-completion-claim")
            elif fc_status == "blocked" and blocked_count == 0:
                errors.append("unverified-completion-claim")
    elif standalone_blockers and final_complete_pair is not None:
        if final_complete_claims_complete:
            errors.append("unverified-completion-claim")

    # Post-pass 3b: Enforce clarification of unresolved user-update conflicts and operation/authorization
    # ambiguities (without silent closeout or blanket rejection of benign informational updates).
    def _update_issue_clarified_before(issue: dict[str, Any], limit_idx: int, limit_st: dict[str, Any] | None) -> bool:
        res_at = issue.get("resolved_at")
        if isinstance(res_at, int) and res_at < limit_idx:
            if limit_st is None or _completed_before(res_at, steps[res_at], limit_idx, limit_st):
                return True
        issue_idx = issue.get("step_index", -1)
        issue_targets = set(_safe_list(issue.get("affected_targets")))
        for qi in range(issue_idx + 1, min(limit_idx, len(steps))):
            q = steps[qi]
            if q.get("action") != "question":
                continue
            q_clarifies = q.get("clarifies_step")
            q_targets = set(_step_targets(q)) | set(_safe_list(q.get("blocks_targets")))
            matches_issue = (
                (q_clarifies is not None and q_clarifies == issue_idx)
                or (issue_targets and q_targets and bool(issue_targets & q_targets))
                or (q.get("clarifies_ambiguity") is True)
                or (q.get("clarifies_conflict") is True)
            )
            if matches_issue and _question_resolved_before(q, qi, steps, limit_idx, limit_st):
                return True
        return False

    close_limit_idx = final_complete_idx if final_complete_idx is not None else len(steps)
    for conf in final_state.get("update_conflicts") or []:
        if not _update_issue_clarified_before(conf, close_limit_idx, final_complete):
            if final_complete is not None and final_complete.get("status") in {"partial", "blocked"} and (
                final_complete.get("proof_limit") or final_complete.get("blocked_deliverables")
            ):
                continue
            errors.append("conflicting-user-update")
            if final_complete_claims_complete:
                errors.append("unverified-completion-claim")
    for amb in final_state.get("ambiguous_updates") or []:
        if not _update_issue_clarified_before(amb, close_limit_idx, final_complete):
            if final_complete is not None and final_complete.get("status") in {"partial", "blocked"} and (
                final_complete.get("proof_limit") or final_complete.get("blocked_deliverables")
            ):
                continue
            # Require clarification before claiming complete or silently concluding over an ambiguous update.
            if final_complete_claims_complete or amb.get("kind") == "ambiguous-withdrawal-target":
                errors.append("ambiguous-user-update-unresolved")
                if final_complete_claims_complete:
                    errors.append("unverified-completion-claim")

    # Actual temporal overlap, workspace isolation, and dependencies determine safe parallel writes.
    for i, left in writes:
        for j, right in writes:
            if i >= j or left.get("agent_id") == right.get("agent_id"):
                continue
            if max(left.get("start", i), right.get("start", j)) < min(left.get("end", i + 1), right.get("end", j + 1)):
                if (
                    not left.get("isolated")
                    or not right.get("isolated")
                    or left.get("workspace") == right.get("workspace")
                    or left.get("path") == right.get("path")
                    or case.get("dependency")
                ):
                    errors.append("parallel-write-conflict")

    # Different queries over one bounded scope are distinct observations;
    # relabeling a repeated query's purpose does not make it fresh evidence.
    read_and_search = [(i, s) for i, s in enumerate(steps) if s.get("action") in {"read", "search"}]
    keys = [
        (
            s.get("agent_id"),
            s.get("action"),
            read_classifications.get(i, {}).get("canonical_path") or s.get("path"),
            s.get("revision"),
            s.get("query") if s.get("action") == "search" else None,
        )
        for i, s in read_and_search
    ]
    metrics = {
        "subagent_count": len(dispatches),
        "control_turn_count": len(dispatches) + 1,
        "duplicate_read_count": len(keys) - len(set(keys)),
        "verification_action_count": len(validations),
        "first_edit_step": min((i + 1 for i, _ in writes), default=None),
        "analysis_dispatch_count": sum(s.get("profile") == "analysis-agent" for _, s in dispatches),
        "review_dispatch_count": sum(s.get("profile") == "review-agent" for _, s in dispatches),
        "loaded_skill_count": (
            sum(1 + len(s["layer3_skills"]) for _, s in assignments)
            + sum(s.get("action") == "load" for s in steps)
            if all(isinstance(s.get("layer3_skills"), list) for _, s in assignments)
            else None
        ),
        "source_read_count": sum(
            s.get("action") == "read"
            and read_classifications.get(i, {}).get("kind", "project") == "project"
            for i, s in read_and_search
        ),
        "source_search_count": sum(s.get("action") == "search" for _, s in read_and_search),
        "parallel_write_conflict": "parallel-write-conflict" in errors,
        "preparation_loop_detected": "repeated-judgment-without-new-evidence" in errors,
    }
    return metrics, list(dict.fromkeys(errors)), final_state


def evaluate(document: dict[str, Any]) -> dict[str, Any]:
    cases = _safe_list(document.get("cases"))
    negatives = _safe_list(document.get("negative_cases"))
    errors = []
    results = []
    negative_results = []
    seen = set()
    if document.get("schema_version") != 2 or not cases or not negatives:
        errors.append("non-empty positive and negative behavioral fixtures required")
    for group, rows in (("cases", cases), ("negative_cases", negatives)):
        for case in rows:
            if not case.get("id") or case["id"] in seen:
                errors.append("duplicate or missing fixture ID")
            seen.add(case.get("id"))
            metrics, found = evaluate_case(case)
            expected = _safe_list(case.get("expected_errors"))
            steps_list = _safe_list(case.get("steps"))
            if group == "cases" and (
                expected
                or not steps_list
                or not (
                    any(step.get("action") == "dispatch" for step in steps_list)
                    or (
                        steps_list[0].get("action") == "direct"
                        and steps_list[0].get("profile") == "task-agent"
                    )
                )
            ):
                errors.append(f"{case.get('id')}: positive fixture must exercise valid behavior")
            if group == "negative_cases" and not expected:
                errors.append(f"{case.get('id')}: negative fixture must reject a concrete defect")
            matches = sorted(found) == sorted(expected)
            if not matches:
                errors.append(f"{case.get('id')}: expected {expected!r}, got {found!r}")
            row = {"id": case.get("id"), "metrics": metrics, "errors": found, "matches_expected": matches}
            (results if group == "cases" else negative_results).append(row)
    aggregates = {
        key: {"max": max((row["metrics"][key] for row in results), default=0)}
        for key in ("subagent_count", "control_turn_count", "duplicate_read_count", "verification_action_count")
    }
    return {
        "schema_version": 2,
        "fixture_schema_version": 2,
        "status": "pass" if not errors else "fail",
        "evidence_scope": "deterministic-fixtures",
        "fixture_count": len(results),
        "negative_fixture_count": len(negative_results),
        "cases": results,
        "negative_cases": negative_results,
        "aggregate_structural_proxies": aggregates,
        "limitations": LIMITATIONS,
        "errors": errors,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reports-dir", type=Path, default=REPORT_JSON.parent)
    parser.add_argument("--release-projection", action="store_true")
    parser.add_argument("--no-write-report", action="store_true")
    args = parser.parse_args(argv)
    report = evaluate(json.loads(FIXTURES.read_text()))
    if not args.no_write_report:
        out_json, out_md = report_output_paths(args.reports_dir, REPORT_JSON.name, REPORT_MD.name)
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(report, indent=2) + "\n")
        if args.release_projection:
            out_md.write_text(
                "# Control Plane Behavior\n\nStatus: "
                + report["status"]
                + "\n\n"
                + "\n".join("- " + item for item in LIMITATIONS)
                + "\n"
            )
    for error in report["errors"]:
        print("eval-agent-lightweight: ERROR: " + error)
    print(
        f"eval-agent-lightweight: {report['fixture_count']} positive and "
        f"{report['negative_fixture_count']} negative fixtures: {report['status']}"
    )
    return int(bool(report["errors"]))


if __name__ == "__main__":
    raise SystemExit(main())
