"""Golden feature set (MLT-03, FE-4): the 40 segmentation files, extracted twice.

Each file's unit vectors are pinned by digest in `features/digests.json`, so a change to any
definition, table, list or the column order shows up here (FEATURE_SPEC v1 is frozen; a change is
v2). Regenerate only with a written reason in the commit message:
`UPDATE_GOLDEN=1 uv run pytest tests/golden -k features`, then review the diff.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

import numpy as np
import pytest

from app.pipeline import prepare
from app.pipeline.errors import PipelineError
from app.pipeline.features import SLOW_UNIT_SECONDS, contexts_for, digest, extract
from app.pipeline.parse import Language

_SEGMENT_ROOT = Path(__file__).parent / "segment"
_DIGESTS = Path(__file__).parent / "features" / "digests.json"
_LANGUAGE: dict[str, Language] = {
    ".c": "c",
    ".cpp": "cpp",
    ".hpp": "cpp",
    ".py": "python",
    ".js": "javascript",
}
_SOURCES = sorted(p for p in _SEGMENT_ROOT.glob("*/*") if p.suffix in _LANGUAGE)


def _key(path: Path) -> str:
    return f"{path.parent.name}/{path.name}"


def _extract(path: Path) -> tuple[list[str], np.ndarray]:
    try:
        prepared = prepare(path.read_text(), _LANGUAGE[path.suffix])
    except PipelineError as error:
        return [f"error:{error.code}:{error.reason}"], np.zeros((0, 49), dtype=np.float32)
    contexts = contexts_for(prepared, scored_only=False)
    return [c.name for c in contexts], extract(contexts)


def _actual(path: Path) -> list[dict[str, str]]:
    names, matrix = _extract(path)
    if names and names[0].startswith("error:"):
        return [{"unit": names[0], "digest": ""}]
    return [{"unit": name, "digest": digest(row)} for name, row in zip(names, matrix, strict=True)]


def _update() -> None:
    _DIGESTS.write_text(
        json.dumps({_key(p): _actual(p) for p in _SOURCES}, indent=2, sort_keys=True) + "\n"
    )


@pytest.fixture(scope="module", autouse=True)
def _maybe_update() -> None:
    if os.environ.get("UPDATE_GOLDEN") == "1":
        _update()


@pytest.mark.parametrize("path", _SOURCES, ids=_key)
def test_golden_features_are_pinned(path: Path) -> None:
    expected = json.loads(_DIGESTS.read_text())
    assert expected[_key(path)] == _actual(path)


@pytest.mark.parametrize("path", _SOURCES, ids=_key)
def test_mlt_03_golden_files_re_extract_to_identical_bytes_and_stay_finite(path: Path) -> None:
    _, first = _extract(path)
    _, second = _extract(path)
    assert first.tobytes() == second.tobytes()
    assert np.isfinite(first).all()


def test_the_digest_file_covers_exactly_the_golden_sources() -> None:
    assert set(json.loads(_DIGESTS.read_text())) == {_key(p) for p in _SOURCES}


def test_fe_4_no_golden_unit_takes_as_long_as_the_slow_unit_threshold() -> None:
    slowest = 0.0
    for path in _SOURCES:
        try:
            prepared = prepare(path.read_text(), _LANGUAGE[path.suffix])
        except PipelineError:
            continue
        for context in contexts_for(prepared, scored_only=False):
            started = time.perf_counter()
            extract([context])
            slowest = max(slowest, time.perf_counter() - started)
    assert slowest < SLOW_UNIT_SECONDS
