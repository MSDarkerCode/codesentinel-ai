"""Helpers for the feature tests: source text in, `{feature name: value}` out."""

from __future__ import annotations

from collections.abc import Sequence

from app.pipeline import prepare
from app.pipeline.features import (
    FEATURE_SPEC,
    RuleHit,
    UnitContext,
    contexts_for,
    extract,
    whole_text_context,
)
from app.pipeline.parse import Language, parse
from app.pipeline.sanitize import sanitize


def context(
    source: str,
    language: Language,
    unit: str | None = None,
    hits: Sequence[RuleHit] = (),
) -> UnitContext:
    """The named unit of `source`; without a name the first function, else the module unit."""
    prepared = prepare(source, language)
    contexts = contexts_for(prepared, hits, scored_only=False)
    if unit is not None:
        return next(c for c in contexts if c.name == unit)
    functions = [c for c in contexts if c.kind != "module"]
    return (functions or contexts)[0]


def vector(
    source: str,
    language: Language,
    unit: str | None = None,
    hits: Sequence[RuleHit] = (),
) -> dict[str, float]:
    row = extract([context(source, language, unit, hits)])[0]
    return {feature.name: float(row[i]) for i, feature in enumerate(FEATURE_SPEC)}


def only(values: dict[str, float], *names: str) -> dict[str, float]:
    return {name: values[name] for name in names}


def whole(source: str, language: Language, hits: Sequence[RuleHit] = ()) -> dict[str, float]:
    """Features of the whole text as one unit (how dataset rows that do not segment are read)."""
    parsed = parse(sanitize(source), language, max_error_coverage=None)
    row = extract([whole_text_context(parsed, hits)])[0]
    return {feature.name: float(row[i]) for i, feature in enumerate(FEATURE_SPEC)}
