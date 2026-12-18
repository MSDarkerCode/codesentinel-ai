"""FEATURE_SPEC v1: the 49 features of the tree models (FEATURE_ENGINEERING, FR-ML-03).

Serving and training both call `extract`, so the same unit gives the same vector (FE-1). The
order of the columns is the order of `v1.json`; any change to a definition, the order or the
lists in `api_lists.v1.json` is a new version (v2) and needs both tree models retrained.

Nothing here executes, imports or compiles the analysed code (UCH-1), every walk is iterative and
runs under a `Deadline` (UCH-7), and no error or log line carries source text (UCH-3): they name a
feature, a language and a unit hash only.

CLI for a quick look: `python -m app.pipeline.features --file sample.c --language c`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import numpy as np
import numpy.typing as npt
import structlog

from app.pipeline import Prepared, prepare
from app.pipeline.errors import PipelineError
from app.pipeline.features import (
    complexity,
    control,
    language,
    lexical,
    memory,
    risky_api,
    rule_signal,
    size,
)
from app.pipeline.features._view import RuleHit, UnitContext, UnitView, build_view
from app.pipeline.normalize import hash_unit
from app.pipeline.parse import SUPPORTED_LANGUAGES, Deadline, Language, Parsed

__all__ = [
    "EXTRACTORS",
    "FEATURE_SPEC",
    "SLOW_UNIT_SECONDS",
    "SPEC_VERSION",
    "UNIT_TIMEOUT_SECONDS",
    "Feature",
    "FeatureError",
    "RuleHit",
    "UnitContext",
    "contexts_for",
    "digest",
    "extract",
    "load_spec",
    "main",
    "whole_text_context",
]

SPEC_VERSION = "v1"
#: A unit that takes longer than this is logged (unit hash and language only, FI-3).
SLOW_UNIT_SECONDS = 0.2
#: Time budget of one unit when the caller passes no shared `Deadline` (UCH-7).
UNIT_TIMEOUT_SECONDS = 2.0
_SPEC_PATH = Path(__file__).with_name("v1.json")

log = structlog.get_logger(__name__)


class FeatureError(Exception):
    """An internal fault of the extractor (500 INTERNAL). Never carries source text."""

    def __init__(self, code: Literal["NON_FINITE", "SPEC_MISMATCH"], reason: str) -> None:
        super().__init__(f"{code}: {reason}")
        self.code = code
        self.reason = reason


@dataclass(frozen=True, slots=True)
class Feature:
    index: int
    name: str
    group: str
    dtype: str
    extractor: str
    languages: tuple[Language, ...]
    label: str


@dataclass(frozen=True, slots=True)
class Extractor:
    name: str
    features: tuple[str, ...]
    compute: Callable[[UnitView], dict[str, float]]


EXTRACTORS: tuple[Extractor, ...] = tuple(
    Extractor(module.NAME, module.FEATURES, module.compute)
    for module in (
        size,
        complexity,
        control,
        memory,
        risky_api,
        lexical,
        rule_signal,
        language,
    )
)


def load_spec(path: Path = _SPEC_PATH) -> tuple[Feature, ...]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return tuple(
        Feature(
            index=item["index"],
            name=item["name"],
            group=item["group"],
            dtype=item["dtype"],
            extractor=item["extractor"],
            languages=tuple(item["languages"]),
            label=item["label"],
        )
        for item in raw["features"]
    )


def validate_spec(spec: Sequence[Feature], extractors: Sequence[Extractor]) -> None:
    """FI-1: the spec and the extractors describe the same columns, in a contiguous order."""
    if [f.index for f in spec] != list(range(1, len(spec) + 1)):
        raise FeatureError("SPEC_MISMATCH", "feature indexes are not 1..n in order")
    if len({f.name for f in spec}) != len(spec):
        raise FeatureError("SPEC_MISMATCH", "duplicate feature name")
    for extractor in extractors:
        listed = [f.name for f in spec if f.extractor == extractor.name]
        if listed != list(extractor.features):
            raise FeatureError("SPEC_MISMATCH", f"extractor {extractor.name} disagrees with spec")
    if {f.extractor for f in spec} != {e.name for e in extractors}:
        raise FeatureError("SPEC_MISMATCH", "spec names an unknown extractor")


FEATURE_SPEC: tuple[Feature, ...] = load_spec()
validate_spec(FEATURE_SPEC, EXTRACTORS)

_COLUMN = {f.name: i for i, f in enumerate(FEATURE_SPEC)}
_EXTRACTOR_LANGUAGES: dict[str, frozenset[Language]] = {
    e.name: frozenset(lang for f in FEATURE_SPEC if f.extractor == e.name for lang in f.languages)
    for e in EXTRACTORS
}
_APPLIES: dict[Language, npt.NDArray[np.bool_]] = {
    lang: np.array([lang in f.languages for f in FEATURE_SPEC], dtype=np.bool_)
    for lang in SUPPORTED_LANGUAGES
}


def _extract_one(context: UnitContext, deadline: Deadline, row: npt.NDArray[np.float32]) -> None:
    view = build_view(context, deadline)
    for extractor in EXTRACTORS:
        if context.language not in _EXTRACTOR_LANGUAGES[extractor.name]:
            continue
        if deadline.expired():
            raise PipelineError("PARSE_ERROR", "TIMEOUT", stage="features")
        values = extractor.compute(view)
        if values.keys() != set(extractor.features):
            raise FeatureError("SPEC_MISMATCH", f"extractor {extractor.name} returned other keys")
        for name, value in values.items():
            row[_COLUMN[name]] = value
    row[~_APPLIES[context.language]] = 0.0


def extract(
    units: Sequence[UnitContext],
    *,
    deadline: Deadline | None = None,
    clock: Callable[[], float] = time.perf_counter,
) -> npt.NDArray[np.float32]:
    """The feature matrix of `units`: float32, shape `(len(units), 49)`, in `v1.json` order.

    `deadline` is the request budget shared by every unit; without one each unit gets
    `UNIT_TIMEOUT_SECONDS`. Raises `PipelineError("PARSE_ERROR", "TIMEOUT")` on an overrun and
    `FeatureError` when a value is not finite.
    """
    rows = np.zeros((len(units), len(FEATURE_SPEC)), dtype=np.float32)
    for i, context in enumerate(units):
        started = clock()
        _extract_one(context, deadline or Deadline(UNIT_TIMEOUT_SECONDS), rows[i])
        elapsed = clock() - started
        if elapsed > SLOW_UNIT_SECONDS:
            log.warning(
                "features.slow_unit",
                unit_hash=hash_unit(context.parsed, context.start_byte, context.end_byte),
                language=context.language,
                seconds=round(elapsed, 3),
            )
    if not np.isfinite(rows).all():
        raise FeatureError("NON_FINITE", "a feature value is not finite")
    return rows


def digest(row: npt.NDArray[np.float32]) -> str:
    """`features_digest` of one row (16 hex characters), reused as the SHAP cache key."""
    return hashlib.sha256(np.ascontiguousarray(row, dtype=np.float32).tobytes()).hexdigest()[:16]


def contexts_for(
    prepared: Prepared, rule_hits: Sequence[RuleHit] = (), *, scored_only: bool = True
) -> list[UnitContext]:
    """One `UnitContext` per unit of a prepared file (the scored ones unless told otherwise)."""
    hits = tuple(rule_hits)
    return [
        UnitContext(prepared.parsed, unit.start_byte, unit.end_byte, unit.name, unit.kind, hits)
        for unit in prepared.segmentation.units
        if unit.scored or not scored_only
    ]


def whole_text_context(parsed: Parsed, rule_hits: Sequence[RuleHit] = ()) -> UnitContext:
    """The whole parsed text as one module-style unit (dataset rows that did not segment)."""
    return UnitContext(parsed, 0, len(parsed.source), "", "module", tuple(rule_hits))


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Print the FEATURE_SPEC v1 vector of each unit.")
    parser.add_argument("--file", type=Path, required=True)
    parser.add_argument("--language", choices=SUPPORTED_LANGUAGES, default=None)
    args = parser.parse_args(argv)
    prepared = prepare(args.file.read_text(encoding="utf-8"), args.language, args.file.name)
    contexts = contexts_for(prepared, scored_only=False)
    matrix = extract(contexts)
    for context, row in zip(contexts, matrix, strict=True):
        print(
            json.dumps(
                {
                    "unit": context.name,
                    "digest": digest(row),
                    "features": {f.name: float(row[i]) for i, f in enumerate(FEATURE_SPEC)},
                }
            )
        )
    return 0
