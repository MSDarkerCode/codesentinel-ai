"""One dataset row to one FEATURE_SPEC v1 vector, through the serving path (T-MLD-004).

The row is read exactly as the service would read a request with a language hint: `prepare`, the
fast rules, then `contexts_for` and `extract`. The vector is the one of the unit the service would
score (one rule for train, valid and test):

1. the first non-module unit; if serving never model-scores it (`TOO_SMALL`, `UNIT_CAP`) the row is
   excluded with that reason;
2. no such unit: the segmentation's `<module>` unit when it exists (serving scores it);
3. otherwise the row is excluded with reason `NO_UNIT`.

A row `prepare` refuses is excluded with the typed error as the reason (for example
`PARSE_ERROR:SYNTAX`). Reasons are plain codes, so counting them never touches the code itself.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from app.pipeline import Prepared, prepare
from app.pipeline.errors import PipelineError
from app.pipeline.features import contexts_for, extract
from app.pipeline.rules import run_rules
from numpy.typing import NDArray

#: Reasons that are not a `PipelineError`.
NO_UNIT = "NO_UNIT"


@dataclass(frozen=True, slots=True)
class RowFeatures:
    """The vector of one row, or the reason it has none."""

    vector: NDArray[np.float32] | None
    reason: str | None
    #: Language the service would score the row as (the hint decides; kept for the report).
    language: str | None = None


def error_reason(error: PipelineError) -> str:
    return f"{error.code}:{error.reason}"


def select_unit(prepared: Prepared) -> tuple[int | None, str | None]:
    """Index of the unit the service would score (rule above) or the reason there is none."""
    units = prepared.segmentation.units
    function = next((i for i, unit in enumerate(units) if unit.kind != "module"), None)
    if function is not None:
        reason = units[function].unscored_reason
        return (None, reason) if reason is not None else (function, None)
    module = next((i for i, unit in enumerate(units) if unit.kind == "module"), None)
    if module is None or not units[module].scored:
        return None, NO_UNIT
    return module, None


def featurize(code: str, language: str) -> RowFeatures:
    """The serving-path vector of a row, or why the service would not score it."""
    try:
        prepared = prepare(code, language)
        hits = [hit.to_rule_hit() for hit in run_rules(prepared).hits]
        contexts = contexts_for(prepared, hits, scored_only=False)
        chosen, reason = select_unit(prepared)
        if chosen is None:
            return RowFeatures(None, reason, prepared.parsed.language)
        vector = extract([contexts[chosen]])[0]
    except PipelineError as error:
        return RowFeatures(None, error_reason(error))
    return RowFeatures(np.asarray(vector, dtype=np.float32), None, prepared.parsed.language)
