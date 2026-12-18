"""Parse stage: time cap, parser reuse, error coverage, grammar versions (UCH-7)."""

from __future__ import annotations

import pytest

from app.pipeline.errors import PipelineError
from app.pipeline.parse import Deadline, grammar_versions, parse, warm_up
from app.pipeline.sanitize import sanitize


class _Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        value = self.now
        self.now += 1.0
        return value


def test_ut_ml_03_clean_parse_has_no_error_coverage() -> None:
    parsed = parse(sanitize("def f():\n    return 1\n"), "python")
    assert parsed.error_coverage == 0.0
    assert parsed.first_error_line is None


def test_ut_ml_03_syntax_error_beyond_the_limit_is_typed() -> None:
    with pytest.raises(PipelineError) as info:
        parse(sanitize("))) ((( ]]] [[[ }}} {{{\n"), "python")
    assert (info.value.code, info.value.reason) == ("PARSE_ERROR", "SYNTAX")
    assert info.value.details["line"] == 1


def test_ut_ml_03_detection_mode_returns_the_tree_whatever_its_quality() -> None:
    parsed = parse(sanitize("))) (((\n"), "python", max_error_coverage=None)
    assert parsed.error_coverage > 0.3


def test_ut_ml_03_expired_deadline_times_out_and_parser_recovers() -> None:
    clock = _Clock()
    source = sanitize("x = 1\n" * 2000)
    with pytest.raises(PipelineError) as info:
        parse(source, "python", deadline=Deadline(0.5, clock))
    assert info.value.reason == "TIMEOUT"
    # The parser was reset: the next parse must not resume the cancelled one.
    again = parse(sanitize("def f():\n    return 1\n"), "python")
    assert again.error_coverage == 0.0
    assert again.root.child_count == 1


def test_ut_ml_03_grammar_versions_lists_parser_and_four_grammars() -> None:
    versions = grammar_versions()
    assert set(versions) == {
        "tree-sitter",
        "tree-sitter-c",
        "tree-sitter-cpp",
        "tree-sitter-python",
        "tree-sitter-javascript",
    }
    assert versions["tree-sitter"] == "0.27.0"
    assert all(v for v in versions.values())


def test_ut_ml_03_warm_up_is_idempotent() -> None:
    warm_up()
    warm_up()
