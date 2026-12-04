"""Shared fixture-owner access for mechanically split affected tests."""

from __future__ import annotations

import importlib.util
import json
import shutil
import sys
from functools import cache
from pathlib import Path


def impact_fixture_owner():
    from tests.scripts.test_impact_graph import ImpactGraphResolutionTests

    return ImpactGraphResolutionTests


def core_fixture_owner():
    from tests.scripts.test_eval_core_principles import CorePrinciplesOutcomeTests

    return CorePrinciplesOutcomeTests


def core_fixture_symbols():
    from tests.scripts.test_eval_core_principles import (
        CorePrinciplesOutcomeTests,
        PROCESS_PASS,
    )

    return CorePrinciplesOutcomeTests, PROCESS_PASS


REPOSITORY_FIXTURE_IGNORE = shutil.ignore_patterns(
    ".git", "dist", ".rd-skills", "__pycache__", ".pytest_cache"
)


@cache
def affected_professionalism_tooling():
    scripts = Path(__file__).resolve().parents[2] / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))

    def load(name: str, filename: str):
        spec = importlib.util.spec_from_file_location(name, scripts / filename)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        return module

    return (
        load("affected_skill_professionalism", "eval-skill-professionalism.py"),
        load("affected_professionalism_regression", "validate-professionalism-regression.py"),
        load("affected_core_principles_context", "eval-core-principles.py"),
    )


def affected_professionalism_context(
    *, scope: str = "packages", ids: list[str] | None = None
) -> str:
    return json.dumps(
        {
            "schema_version": 1,
            "mode": "affected",
            "base_sha": "a" * 40,
            "head_sha": "b" * 40,
            "professionalism": {
                "scope": scope,
                "direct_package_ids": ids or [],
                "reason_chains": [],
            },
        },
        separators=(",", ":"),
        sort_keys=True,
    )
