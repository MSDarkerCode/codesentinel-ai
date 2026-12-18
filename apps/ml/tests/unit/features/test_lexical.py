"""Lexical features 36-41, values computed by hand."""

from __future__ import annotations

import pytest

from app.pipeline.features._tables import NUMBERS
from app.pipeline.parse import Language
from tests.unit.features.helpers import only, vector

NAMES = (
    "n_unique_ids",
    "avg_id_len",
    "literal_ratio",
    "n_string_literals",
    "n_numeric_literals",
    "n_magic_numbers",
)
C = (
    "int lx(int count) { char c = 'x'; const char *s = \"hi\";"
    " return count * 100 + 2 + 0xFF + 010 + 1 - 7; }\n"
)


def test_c_lexical_values() -> None:
    # identifiers lx, count, c, s, count: 4 distinct, mean length (2+5+1+1+5)/5 = 2.8.
    # literals: 'x', "hi" and six numbers = 8 of 35 tokens. Magic: 100, 0xFF=255, 010=8, 7
    # (2 and 1 are not).
    assert only(vector(C, "c"), *NAMES) == {
        "n_unique_ids": 4,
        "avg_id_len": pytest.approx(2.8, rel=1e-6),
        "literal_ratio": pytest.approx(8 / 35, rel=1e-6),
        "n_string_literals": 1,
        "n_numeric_literals": 6,
        "n_magic_numbers": 4,
    }


def test_python_numbers_and_strings() -> None:
    source = "def lx(c):\n    return c * 1_000 + 3.5 + 0 + 2 + \"a\" + 'b'\n"
    values = vector(source, "python")
    assert only(values, "n_string_literals", "n_numeric_literals", "n_magic_numbers") == {
        "n_string_literals": 2,
        "n_numeric_literals": 4,
        "n_magic_numbers": 2,  # 1_000 and 3.5
    }


def test_javascript_exponent_bigint_and_template() -> None:
    source = "function lx(c) { return c * 1e3 + 0 + 5n + 'a' + `t${c}`; }\n"
    values = vector(source, "javascript")
    assert only(values, "n_string_literals", "n_numeric_literals", "n_magic_numbers") == {
        "n_string_literals": 2,  # 'a' and the template literal
        "n_numeric_literals": 3,
        "n_magic_numbers": 2,  # 1e3 and 5n
    }


def test_negative_one_is_not_magic() -> None:
    assert vector("int f(void) { return -1; }\n", "c")["n_magic_numbers"] == 0


def test_literal_ratio_is_zero_without_tokens_and_never_nan() -> None:
    assert vector("def f():\n    pass\n", "python")["literal_ratio"] == 0


@pytest.mark.parametrize(("language", "kind"), [("c", "number_literal"), ("python", "integer")])
def test_number_node_types_are_known(language: Language, kind: str) -> None:
    assert kind in NUMBERS
