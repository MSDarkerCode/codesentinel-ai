"""Held-out detection regression (UT-ML-02): 40 snippets the detector was never tuned on.

Measured once, before any tuning to it: 39/40 = 97.5%. The only miss is C code that uses `new`
as an identifier, which is read as C++. The threshold is the measured value rounded down to two
decimals. This does not measure assumption A-11 (real repositories).
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

from app.pipeline.detect import detect
from app.pipeline.errors import PipelineError
from app.pipeline.sanitize import sanitize

THRESHOLD = 0.97


def _cases() -> dict[str, list[str]]:
    path = Path(__file__).parent / "detect" / "heldout_cases.py"
    spec = importlib.util.spec_from_file_location("heldout", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    cases: dict[str, list[str]] = module.CASES
    return cases


def _outcome(snippet: str) -> str:
    try:
        return detect(sanitize(snippet)).language
    except PipelineError as error:
        return error.code


def test_heldout_detect_has_ten_snippets_per_language() -> None:
    assert {lang: len(cases) for lang, cases in _cases().items()} == {
        "python": 10,
        "javascript": 10,
        "c": 10,
        "cpp": 10,
    }


def test_heldout_detect_accuracy_does_not_regress() -> None:
    total = right = 0
    for language, snippets in _cases().items():
        for snippet in snippets:
            total += 1
            right += _outcome(snippet) == language
    assert right / total >= THRESHOLD, f"{right}/{total}"
