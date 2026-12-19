"""CodeBERT model text (DATA_PREPROCESSING §7) and token windows (CODEBERT §3, MLT-06)."""

from __future__ import annotations

from dataclasses import replace

import pytest

from app.pipeline import prepare
from app.pipeline.tokenize import (
    CHILD_STUB,
    CLS_ID,
    MAX_WINDOWS,
    SEP_ID,
    WINDOW_SIZE,
    WINDOW_STRIDE,
    model_text,
    window_starts,
    windows,
    with_special_tokens,
)


def _text(source: str, language: str = "c", index: int = 0) -> str | None:
    prepared = prepare(source, language)
    units = prepared.segmentation.units
    return model_text(prepared.parsed, units[index], units)


C_FUNCTION = (
    "/* header comment */\nint f(int a, int b)\n{\n    // line comment\n    int s = a + b;\n"
    "    return s;   /* trailing */\n}\n"
)


def test_mlt_07_comments_are_removed_and_whitespace_collapses_to_single_spaces() -> None:
    assert _text(C_FUNCTION) == "int f(int a, int b) { int s = a + b; return s; }"


def test_mlt_07_a_comment_between_tokens_never_glues_them() -> None:
    text = _text("int f(int a)\n{\n    int s = a/*x*/+/*y*/1;\n    return s;\n}\n")
    assert text is not None and "a + 1" in text


def test_mlt_07_a_python_docstring_is_removed_but_a_later_string_is_kept() -> None:
    source = 'def f(a):\n    """Adds one."""\n    s = "kept"\n    return a + 1\n'
    text = _text(source, "python")
    assert text == 'def f(a): s = "kept" return a + 1'


def test_mlt_07_a_nested_unit_is_replaced_by_a_one_line_stub() -> None:
    source = (
        "function outer(a) {\n  const b = a + 1;\n  function inner(x) {\n    return x * 2;\n  }\n"
        "  return inner(b);\n}\n"
    )
    prepared = prepare(source, "javascript")
    units = prepared.segmentation.units
    outer = next(u for u in units if u.name == "outer")
    text = model_text(prepared.parsed, outer, units)
    assert text is not None
    assert CHILD_STUB in text and "x * 2" not in text and "inner(b)" in text


def test_mlt_07_a_range_that_holds_only_a_comment_is_empty_after_cleaning() -> None:
    prepared = prepare("/* only a comment */\nint a = 1;\nint b = 2;\nint c = 3;\n", "c")
    comment_only = replace(prepared.segmentation.units[0], start_byte=0, end_byte=20)
    assert model_text(prepared.parsed, comment_only, ()) is None


def test_mlt_07_model_text_is_deterministic_and_ignores_formatting() -> None:
    compact = _text("int f(int a,int b){int s=a+b;return s;}")
    assert compact is not None and _text(C_FUNCTION) is not None
    assert compact.replace(" ", "") == _text(C_FUNCTION).replace(" ", "")  # type: ignore[union-attr]
    assert _text(C_FUNCTION) == _text(C_FUNCTION)


def test_mlt_06_a_short_input_is_one_window() -> None:
    ids = list(range(WINDOW_SIZE))
    assert windows(ids) == [ids]
    assert window_starts(WINDOW_SIZE) == ([0], False)


def test_mlt_06_an_empty_input_has_no_window() -> None:
    assert windows([]) == []
    assert window_starts(0) == ([], False)


def test_mlt_06_windows_overlap_by_254_and_the_last_ends_at_the_final_token() -> None:
    length = 1000
    ids = list(range(length))
    cut = windows(ids)
    starts, truncated = window_starts(length)
    assert starts == [0, 256, 490]
    assert truncated is False
    assert all(len(w) == WINDOW_SIZE for w in cut)
    assert cut[0][WINDOW_STRIDE:] == cut[1][: WINDOW_SIZE - WINDOW_STRIDE]
    assert cut[-1][-1] == length - 1


def test_mlt_06_an_exact_stride_fit_adds_no_extra_window() -> None:
    length = WINDOW_SIZE + 2 * WINDOW_STRIDE
    assert window_starts(length)[0] == [0, 256, 512]


def test_mlt_06_at_most_eight_windows_and_the_flag_is_set() -> None:
    length = 5000
    starts, truncated = window_starts(length)
    assert len(starts) == MAX_WINDOWS
    assert truncated is True
    assert len(windows(list(range(length)))) == MAX_WINDOWS


def test_mlt_06_every_token_of_a_long_unit_is_covered_until_the_cap() -> None:
    length = 2000
    covered = {i for w in windows(list(range(length))) for i in w}
    assert covered == set(range(length))


def test_mlt_06_special_tokens_surround_a_window() -> None:
    assert with_special_tokens([7, 8]) == [CLS_ID, 7, 8, SEP_ID]


@pytest.mark.parametrize("length", [1, 509, 510, 511, 766, 767, 1023, 1024, 2300, 2301])
def test_mlt_06_window_starts_are_valid_for_every_boundary_length(length: int) -> None:
    starts, _ = window_starts(length)
    assert starts[0] == 0
    assert all(0 <= s <= max(0, length - WINDOW_SIZE) for s in starts)
    assert starts == sorted(set(starts))
