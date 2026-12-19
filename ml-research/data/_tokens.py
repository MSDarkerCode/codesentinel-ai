"""One dataset row to its CodeBERT input text, through the serving path (T-MLD-005).

The row is read as the service reads a request with a language hint, and the unit is the one the
T-MLD-004 rule picks (`_features.select_unit`, one rule for train and valid). The text is
`app.pipeline.tokenize.model_text`, the same function serving calls. Reasons are plain codes.
"""

from __future__ import annotations

from dataclasses import dataclass

import _features
from app.pipeline import prepare
from app.pipeline.errors import PipelineError
from app.pipeline.tokenize import EMPTY_AFTER_CLEANING, model_text


@dataclass(frozen=True, slots=True)
class RowText:
    """The model text of one row, or the reason it has none."""

    text: str | None
    reason: str | None


def row_text(code: str, language: str) -> RowText:
    try:
        prepared = prepare(code, language)
        chosen, reason = _features.select_unit(prepared)
        if chosen is None:
            return RowText(None, reason)
        units = prepared.segmentation.units
        text = model_text(prepared.parsed, units[chosen], units)
    except PipelineError as error:
        return RowText(None, _features.error_reason(error))
    return RowText(text, None) if text is not None else RowText(None, EMPTY_AFTER_CLEANING)
