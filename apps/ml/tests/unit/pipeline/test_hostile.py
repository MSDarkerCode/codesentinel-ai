"""UCH-1/3/7: hostile input gives typed errors or a result, never a crash, never code in logs."""

from __future__ import annotations

import logging

import pytest

from app.pipeline import prepare
from app.pipeline.errors import PipelineError

CODE_MARKER = "CODE_MARKER_MARKER_7f3a"


def _run(source: str, language: str | None = None) -> PipelineError | None:
    try:
        prepare(source, language)
    except PipelineError as error:
        return error
    return None


@pytest.mark.parametrize("language", ["c", "cpp", "python", "javascript"])
@pytest.mark.parametrize("opener", ["(", "[", "{"])
def test_uch_7_ten_thousand_nested_brackets_do_not_recurse(language: str, opener: str) -> None:
    closer = {"(": ")", "[": "]", "{": "}"}[opener]
    source = f"x = {opener * 10_000}{closer * 10_000}\n"
    error = _run(source, language)  # no RecursionError, whatever the outcome
    assert error is None or error.code in {"PARSE_ERROR", "PAYLOAD_TOO_LARGE"}


@pytest.mark.parametrize(
    ("language", "source"),
    [
        ("javascript", "".join(f"function f{i}() {{\n" for i in range(800)) + "}\n" * 800),
        (
            "python",
            "".join(f"{' ' * i}def f{i}():\n" for i in range(150)) + f"{' ' * 150}return 1\n",
        ),
    ],
)
def test_uch_7_deeply_nested_functions(language: str, source: str) -> None:
    error = _run(source, language)
    assert error is None or error.code in {"PARSE_ERROR", "PAYLOAD_TOO_LARGE"}


def test_uch_7_long_line_is_refused_as_minified() -> None:
    error = _run("x = '" + "a" * 2_000 + "'\n", "python")
    assert error is not None
    assert (error.code, error.reason) == ("PARSE_ERROR", "MINIFIED")


def test_uch_7_nul_byte_is_refused() -> None:
    error = _run("x = 1\x00\n", "python")
    assert error is not None
    assert (error.code, error.reason) == ("PARSE_ERROR", "NUL_BYTE")


def test_uch_1_bidi_characters_are_data() -> None:
    result = prepare("def f():\n    s = 'a\u202eb\u2066c'\n    return s\n", "python")
    assert [u.name for u in result.segmentation.units] == ["f"]


@pytest.mark.parametrize(
    "source",
    [
        f"x = '{CODE_MARKER}' )))(((]]][[[\n",
        f"{CODE_MARKER}\x00\n",
        f"{CODE_MARKER} " * 400 + "\n",
        f"def f(:\n    {CODE_MARKER} ===\n",
    ],
)
def test_uch_3_errors_and_logs_never_contain_the_code(
    source: str, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.DEBUG):
        error = _run(source, "python")
    assert error is not None
    assert CODE_MARKER not in str(error)
    assert CODE_MARKER not in repr(error)
    assert CODE_MARKER not in repr(error.details)
    assert CODE_MARKER not in caplog.text
