"""Preprocessing pipeline: sanitize, detect, parse, segment (DATA_PREPROCESSING §2-§5).

Serving and training both call `prepare`, so they see the same units.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.pipeline.detect import Detection, detect
from app.pipeline.errors import PipelineError
from app.pipeline.parse import MAX_ERROR_COVERAGE, Deadline, Parsed, parse
from app.pipeline.sanitize import CleanSource, sanitize
from app.pipeline.segment import Segmentation, segment


@dataclass(frozen=True, slots=True)
class Prepared:
    clean: CleanSource
    detection: Detection
    parsed: Parsed
    segmentation: Segmentation


def prepare(
    text: str,
    hint: str | None = None,
    filename: str | None = None,
    *,
    deadline: Deadline | None = None,
) -> Prepared:
    """Run the four stages. Raises `PipelineError` with a typed code on any refusal."""
    deadline = deadline or Deadline()
    clean = sanitize(text)
    detection = detect(clean, hint, filename, deadline=deadline)
    parsed = detection.parsed
    if parsed is None:
        parsed = parse(clean, detection.language, deadline=deadline)
    elif parsed.error_coverage > MAX_ERROR_COVERAGE:
        raise PipelineError("PARSE_ERROR", "SYNTAX", line=parsed.first_error_line or 1)
    return Prepared(clean, detection, parsed, segment(parsed))
