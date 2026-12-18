"""UT-ML-01 sanitize (DATA_PREPROCESSING §2, UCH-3, UCH-7)."""

from __future__ import annotations

import pytest

from app.pipeline.errors import PipelineError
from app.pipeline.sanitize import Limits, sanitize


def _reason(text: str, **limits: int) -> tuple[str, str]:
    kwargs = {"limits": Limits(**limits)} if limits else {}
    with pytest.raises(PipelineError) as info:
        sanitize(text, **kwargs)
    return info.value.code, info.value.reason


def test_ut_ml_01_strips_bom_and_normalises_newlines() -> None:
    clean = sanitize("﻿a = 1\r\nb = 2\rc = 3\n")
    assert clean.text == "a = 1\nb = 2\nc = 3\n"
    assert clean.data == clean.text.encode()
    assert clean.line_count == 3


def test_ut_ml_01_nul_byte_is_a_typed_error() -> None:
    assert _reason("a = 1\x00\n") == ("PARSE_ERROR", "NUL_BYTE")


def test_ut_ml_01_empty_input() -> None:
    assert _reason("   \n") == ("PARSE_ERROR", "EMPTY")


def test_ut_ml_01_too_many_lines() -> None:
    assert _reason("x\n" * 11, max_lines=10) == ("PAYLOAD_TOO_LARGE", "LINES")


def test_ut_ml_01_too_many_bytes() -> None:
    assert _reason("x" * 50, max_bytes=40, max_line_chars=100) == ("PAYLOAD_TOO_LARGE", "BYTES")


def test_ut_ml_01_minified_line() -> None:
    assert _reason("a" * 2001) == ("PARSE_ERROR", "MINIFIED")


def test_ut_ml_01_replacement_characters_mean_binary() -> None:
    assert _reason("�" * 50 + "ok") == ("PARSE_ERROR", "BINARY_OR_ENCODING")


def test_ut_ml_01_lone_surrogate_cannot_be_encoded() -> None:
    assert _reason("a = '\ud800'\n") == ("PARSE_ERROR", "ENCODING")


def test_ut_ml_01_bidi_controls_are_kept_as_data() -> None:
    clean = sanitize("s = 'a‮b'\nt = 1\n")
    assert "‮" in clean.text
