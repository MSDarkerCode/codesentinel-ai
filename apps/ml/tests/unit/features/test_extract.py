"""MLT-03 / MLT-24 / FI-2 / FI-3 / UCH-3 / UCH-7 for the matrix entry point `extract`."""

from __future__ import annotations

import dataclasses

import numpy as np
import pytest
import structlog.testing

from app.pipeline import features as features_module
from app.pipeline import prepare
from app.pipeline.errors import PipelineError
from app.pipeline.features import (
    FEATURE_SPEC,
    SLOW_UNIT_SECONDS,
    Extractor,
    FeatureError,
    UnitContext,
    contexts_for,
    digest,
    extract,
    whole_text_context,
)
from app.pipeline.features._view import build_view
from app.pipeline.parse import Deadline, Language, parse
from app.pipeline.sanitize import sanitize
from tests.unit.features.helpers import context

MARKER = "CODE_MARKER_f4c1d9"


def _snippet(language: Language, i: int) -> str:
    """A small synthetic function; constants and shapes depend on `i`."""
    n = i % 7 + 2
    if language in {"c", "cpp"}:
        body = (
            f"if (a > {n}) {{ b = b * {n}; }}\n  for (int k = 0; k < {n}; k++) {{ b += a[k]; }}\n"
        )
        return f"int fn{i}(int *a, int b) {{\n  {body}  return b + {i};\n}}\n"
    if language == "python":
        return (
            f"def fn{i}(a, b):\n    t = {i}\n    for k in range({n}):\n"
            f"        if a[k] > {n}:\n            t += b\n    return t\n"
        )
    return (
        f"function fn{i}(a, b) {{\n  let t = {i};\n"
        f"  for (let k = 0; k < {n}; k++) {{ if (a[k] > {n}) {{ t += b; }} }}\n  return t;\n}}\n"
    )


def _units(count: int = 500) -> list[UnitContext]:
    languages: tuple[Language, ...] = ("c", "cpp", "python", "javascript")
    units: list[UnitContext] = []
    for i in range(count):
        language = languages[i % 4]
        prepared = prepare(_snippet(language, i), language)
        units.extend(contexts_for(prepared, scored_only=False)[:1])
    return units


def test_the_matrix_is_float32_with_one_column_per_feature() -> None:
    matrix = extract(_units(8))
    assert matrix.dtype == np.float32
    assert matrix.shape == (8, len(FEATURE_SPEC)) == (8, 49)


def test_mlt_03_five_hundred_units_re_extract_to_identical_bytes() -> None:
    units = _units()
    assert len(units) == 500
    first = extract(units)
    second = extract(_units())  # fresh parses of the same text
    assert first.tobytes() == second.tobytes()


def test_fi_2_the_row_of_a_unit_does_not_depend_on_its_neighbours_or_order() -> None:
    units = _units(40)
    together = extract(units)
    shuffled = [
        *range(len(units) - 1, -1, -2),
        *range(len(units) - 2, -1, -2),
    ]  # a fixed permutation
    assert sorted(shuffled) == list(range(len(units)))
    reordered = extract([units[i] for i in shuffled])
    for position, original in enumerate(shuffled):
        assert reordered[position].tobytes() == together[original].tobytes()
        assert extract([units[original]])[0].tobytes() == together[original].tobytes()


def test_mlt_24_every_value_is_finite() -> None:
    assert np.isfinite(extract(_units())).all()


def test_digest_is_sixteen_hex_characters_and_follows_the_values() -> None:
    row = extract(_units(1))[0]
    assert len(digest(row)) == 16
    int(digest(row), 16)
    changed = row.copy()
    changed[0] += 1
    assert digest(changed) != digest(row)
    assert digest(row.copy()) == digest(row)


def test_contexts_for_skips_unscored_units_unless_asked() -> None:
    prepared = prepare("int a(void) { return 1; }\nint b(int x) { x = 1; return x; }\n", "c")
    scored = contexts_for(prepared)
    everything = contexts_for(prepared, scored_only=False)
    assert len(everything) >= len(scored)
    assert all(
        unit.scored for unit in prepared.segmentation.units if unit.name in {c.name for c in scored}
    )


def test_whole_text_context_is_a_module_unit_over_all_bytes() -> None:
    parsed = parse(sanitize("x = 1\n"), "python", max_error_coverage=None)
    whole = whole_text_context(parsed)
    assert (whole.start_byte, whole.end_byte, whole.kind, whole.name) == (
        0,
        len(parsed.source),
        "module",
        "",
    )


def _with_extractor(monkeypatch: pytest.MonkeyPatch, replacement: Extractor) -> None:
    others = tuple(e for e in features_module.EXTRACTORS if e.name != replacement.name)
    monkeypatch.setattr(features_module, "EXTRACTORS", (replacement, *others))


def test_a_non_finite_value_is_an_internal_error_without_code(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = f"int {MARKER}(int a) {{ return a; }}\n"
    real = next(e for e in features_module.EXTRACTORS if e.name == "size")
    broken = dataclasses.replace(
        real, compute=lambda view: {**real.compute(view), "loc": float("inf")}
    )
    _with_extractor(monkeypatch, broken)
    with pytest.raises(FeatureError) as caught:
        extract([context(source, "c")])
    assert caught.value.code == "NON_FINITE"
    assert MARKER not in str(caught.value) + repr(caught.value)


def test_an_extractor_returning_other_keys_is_a_spec_mismatch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real = next(e for e in features_module.EXTRACTORS if e.name == "language")
    broken = dataclasses.replace(real, compute=lambda view: {"lang_c": 1.0})
    _with_extractor(monkeypatch, broken)
    with pytest.raises(FeatureError, match="SPEC_MISMATCH"):
        extract([context("int f(void) { return 1; }\n", "c")])


def test_uch_7_an_expired_deadline_is_a_typed_timeout() -> None:
    expired = Deadline(0.0, clock=lambda: 1.0)
    with pytest.raises(PipelineError) as caught:
        extract([context("int f(void) { return 1; }\n", "c")], deadline=expired)
    assert (caught.value.code, caught.value.reason) == ("PARSE_ERROR", "TIMEOUT")


def test_uch_7_the_walk_itself_checks_the_deadline_on_a_large_unit() -> None:
    body = "".join(f"  x{i} = {i};\n" for i in range(400))
    unit = context(f"function big() {{\n{body}}}\n", "javascript")
    with pytest.raises(PipelineError) as caught:
        build_view(unit, Deadline(0.0, clock=lambda: 1.0))
    assert caught.value.reason == "TIMEOUT"


def test_fi_3_a_slow_unit_is_logged_with_hash_and_language_only() -> None:
    ticks = iter([0.0, SLOW_UNIT_SECONDS * 3, 10.0, 10.0])
    unit = context(f"int {MARKER}(int a) {{ return a + 1; }}\n", "c")
    with structlog.testing.capture_logs() as logs:
        extract([unit], clock=lambda: next(ticks))
    assert [entry["event"] for entry in logs] == ["features.slow_unit"]
    entry = logs[0]
    assert set(entry) == {"event", "log_level", "unit_hash", "language", "seconds"}
    assert entry["language"] == "c"
    assert len(entry["unit_hash"]) == 64
    assert MARKER not in repr(logs)


def test_a_fast_unit_logs_nothing() -> None:
    unit = context("int f(int a) { return a; }\n", "c")
    with structlog.testing.capture_logs() as logs:
        extract([unit])
    assert logs == []


def test_uch_3_no_error_or_log_carries_the_code_marker() -> None:
    source = f"def {MARKER}(a):\n    return {MARKER}(a)\n"
    unit = context(source, "python")
    with structlog.testing.capture_logs() as logs:
        extract([unit])
        with pytest.raises(PipelineError) as caught:
            extract([unit], deadline=Deadline(0.0, clock=lambda: 1.0))
    error = caught.value
    assert MARKER not in str(error) + repr(error) + repr(error.details) + repr(logs)
