"""UCH-1/3/7: deep and wide input gives a result, never a `RecursionError` or a hang."""

from __future__ import annotations

import numpy as np
import pytest

from app.pipeline import normalize as normalize_module
from app.pipeline.features import FEATURE_SPEC, UnitContext, extract
from app.pipeline.parse import Language, parse
from app.pipeline.sanitize import Limits, sanitize
from tests.unit.features.helpers import context, vector

BIG = Limits(max_lines=20_000)


def _values(source: str, language: Language) -> dict[str, float]:
    """Features of a whole text, parsed with the larger limits these inputs need."""
    parsed = parse(sanitize(source, BIG), language, max_error_coverage=None)
    row = extract([UnitContext(parsed, 0, len(parsed.source), "f", "function")])[0]
    assert np.isfinite(row).all()
    return {feature.name: float(row[i]) for i, feature in enumerate(FEATURE_SPEC)}


def test_one_thousand_nested_ifs_are_walked_iteratively() -> None:
    source = "function f(a) {\n" + "if (a) {\n" * 1_000 + "}\n" * 1_000 + "}\n"
    values = _values(source, "javascript")
    assert values["max_nesting"] == 1_000
    assert values["cyclomatic"] == 1_001


def test_a_deep_left_leaning_expression_does_not_recurse() -> None:
    source = "int f(int a) {\n  return a\n" + "    + a\n" * 3_000 + "  ;\n}\n"
    values = _values(source, "c")
    assert values["n_returns"] == 1


def test_deeply_nested_subscripts_do_not_recurse() -> None:
    depth = 1_500
    source = "int f(int *a, int i) {\n  return " + "a[\n" * depth + "i" + "]\n" * depth + ";\n}\n"
    assert _values(source, "c")["n_array_index"] == depth


def test_deeply_nested_python_blocks() -> None:
    lines = [f"{' ' * (i + 1)}if a:" for i in range(100)]
    source = "def f(a):\n" + "\n".join(lines) + f"\n{' ' * 101}return a\n"
    assert vector(source, "python")["max_nesting"] == 100


@pytest.mark.parametrize("language", ["c", "python", "javascript"])
def test_n_tokens_equals_the_token_count_used_for_hashing(language: Language) -> None:
    source = {
        "c": "int f(int a) { char *s = \"x y\"; return a + 'c' + 0x10; /* c */ }\n",
        "python": 'def f(a):\n    s = f"x{a}y"\n    return a + 0x10  # c\n',
        "javascript": "function f(a) { const s = `x${a}`; return a + 'c' + /ab+/g.test(s); }\n",
    }[language]
    unit = context(source, language)
    tokens = [
        t
        for t in normalize_module.normalized_tokens(unit.parsed, unit.start_byte, unit.end_byte)
        if t not in {"INDENT", "DEDENT"}
    ]
    assert vector(source, language)["n_tokens"] == len(tokens)
