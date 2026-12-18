"""Golden detection set (UT-ML-02): >= 200 synthetic snippets, >= 95% correct.

This is a correctness set for the algorithm, not validation on real repositories: it does not
measure assumption A-11. Labels are fixed by hand; if accuracy drops, fix the algorithm.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from app.pipeline.detect import detect
from app.pipeline.errors import PipelineError
from app.pipeline.sanitize import sanitize

_DIR = Path(__file__).parent / "detect"
_LABELS = {
    "python": "python_cases.py",
    "javascript": "javascript_cases.py",
    "c": "c_cases.py",
    "cpp": "cpp_cases.py",
}
THRESHOLD = 0.95


def _cases(file: str) -> list[str]:
    spec = importlib.util.spec_from_file_location(file, _DIR / file)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    cases: list[str] = module.CASES
    return cases


def _ambiguous() -> dict[str, set[str]]:
    spec = importlib.util.spec_from_file_location("ambiguous", _DIR / "ambiguous_cases.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    cases: dict[str, set[str]] = module.CASES
    return cases


def _outcome(snippet: str) -> str:
    try:
        return detect(sanitize(snippet)).language
    except PipelineError as error:
        return error.code


def test_golden_detect_set_has_at_least_fifty_snippets_per_language() -> None:
    assert all(len(_cases(f)) >= 50 for f in _LABELS.values())


@pytest.mark.parametrize("language", list(_LABELS))
def test_golden_detect_per_language_accuracy(language: str) -> None:
    cases = _cases(_LABELS[language])
    wrong = [(i, _outcome(s)) for i, s in enumerate(cases) if _outcome(s) != language]
    accuracy = 1 - len(wrong) / len(cases)
    assert accuracy >= THRESHOLD, f"{language}: {accuracy:.3f}, wrong (index, got): {wrong}"


def test_golden_detect_overall_accuracy_and_report(capsys: pytest.CaptureFixture[str]) -> None:
    total = right = 0
    for language, file in _LABELS.items():
        for snippet in _cases(file):
            total += 1
            right += _outcome(snippet) == language
    with capsys.disabled():
        print(f"\ndetect golden: {right}/{total} = {right / total:.3f}")
    assert total >= 200
    assert right / total >= THRESHOLD


def test_golden_detect_ambiguous_snippets_are_typed_or_a_valid_reading() -> None:
    for snippet, valid in _ambiguous().items():
        outcome = _outcome(snippet)
        assert outcome == "LANGUAGE_AMBIGUOUS" or outcome in valid
