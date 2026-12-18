"""Fast rules (STATIC_ANALYSIS_DESIGN, ADR-0012): own tree-sitter rules, run in every request."""

from __future__ import annotations

from app.pipeline.rules.fast import Hit, RuleRun, run_rules
from app.pipeline.rules.loader import (
    RuleLoadError,
    default_packs,
    load_pack,
    pack_version,
    rules_for,
)
from app.pipeline.rules.model import Rule, RuleFile

__all__ = [
    "Hit",
    "Rule",
    "RuleFile",
    "RuleLoadError",
    "RuleRun",
    "default_packs",
    "load_pack",
    "pack_version",
    "rules_for",
    "run_rules",
]
