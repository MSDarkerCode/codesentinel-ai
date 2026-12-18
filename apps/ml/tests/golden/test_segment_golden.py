"""Golden segmentation set (UT-ML-03): 40 synthetic files, each expected result reviewed by hand.

Regenerate one expected file only with a written reason in the commit message:
`UPDATE_GOLDEN=1 uv run pytest tests/golden -k segment`, then review the diff line by line.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict
from pathlib import Path
from typing import Any

import pytest

from app.pipeline import prepare
from app.pipeline.errors import PipelineError

_ROOT = Path(__file__).parent / "segment"
_LANGUAGE = {".c": "c", ".cpp": "cpp", ".hpp": "cpp", ".py": "python", ".js": "javascript"}
_SOURCES = sorted(p for p in _ROOT.glob("*/*") if p.suffix in _LANGUAGE)
_UNIT_FIELDS = (
    "id",
    "name",
    "kind",
    "start_line",
    "end_line",
    "parent_id",
    "statements",
    "scored",
    "unscored_reason",
)


def _actual(path: Path) -> dict[str, Any]:
    try:
        result = prepare(path.read_text(), _LANGUAGE[path.suffix])
    except PipelineError as error:
        return {"error": {"code": error.code, "reason": error.reason}}
    units = [{k: asdict(u)[k] for k in _UNIT_FIELDS} for u in result.segmentation.units]
    return {"units": units, "units_truncated": result.segmentation.units_truncated}


def test_golden_segment_set_has_at_least_ten_files_per_language() -> None:
    per_language = {lang: 0 for lang in set(_LANGUAGE.values())}
    for path in _SOURCES:
        per_language[_LANGUAGE[path.suffix]] += 1
    assert all(count >= 10 for count in per_language.values()), per_language
    assert len(_SOURCES) >= 40


@pytest.mark.parametrize("path", _SOURCES, ids=lambda p: f"{p.parent.name}/{p.name}")
def test_golden_segment(path: Path) -> None:
    expected_path = path.with_name(path.name + ".expected.json")
    actual = _actual(path)
    if os.environ.get("UPDATE_GOLDEN") == "1":
        expected_path.write_text(json.dumps(actual, indent=2) + "\n")
    assert json.loads(expected_path.read_text()) == actual
