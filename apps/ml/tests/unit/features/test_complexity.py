"""Complexity features 7-14, values computed by hand.

Cyclomatic complexity is `1 + decision points` and nesting is the deepest stack of control
structures, both from the tree alone (one definition for every unit, FEATURE_ENGINEERING §3).
"""

from __future__ import annotations

import math

import pytest

from app.pipeline.parse import Language
from tests.unit.features.helpers import only, vector, whole

SHAPE = ("cyclomatic", "max_nesting", "n_branches", "n_loops", "n_returns")

C = """\
int g(int a, int b) {
  while (a > 0 && b > 0) {
    if (a > b) { a -= b; }
    else if (a < b) { b -= a; }
    else { break; }
  }
  switch (a) { case 1: return 1; case 2: return 2; default: return 0; }
}
"""
CPP = """\
int m(std::vector<int>& v) {
  int n = 0;
  for (auto x : v) { if (x > 0 or x < -5) ++n; }
  try { n++; } catch (...) { n--; }
  return n;
}
"""
PYTHON = """\
def h(xs):
    out = []
    for x in xs:
        if x and x > 1:
            out.append(x)
        elif x < 0:
            continue
    return [y for y in out if y] if out else None
"""
JAVASCRIPT = """\
function k(a, b) {
  for (const x of a) {
    if (x && b) { continue; }
  }
  try { a(); } catch (e) { b(); }
  return a ?? b ? 1 : 2;
}
"""


def test_c_shape() -> None:
    # decisions: while, &&, if, else-if, case, case = 6 (default is not one) -> 7.
    # nesting: while > if = 2; the else-if is the same level as its if; the switch is a sibling.
    assert only(vector(C, "c"), *SHAPE) == {
        "cyclomatic": 7,
        "max_nesting": 2,
        "n_branches": 4,  # if, else-if, case, case
        "n_loops": 1,
        "n_returns": 3,
    }


def test_cpp_shape() -> None:
    # decisions: range-for, if, `or`, catch = 4 -> 5; nesting: for > if = 2, try is a sibling.
    assert only(vector(CPP, "cpp"), *SHAPE) == {
        "cyclomatic": 5,
        "max_nesting": 2,
        "n_branches": 1,
        "n_loops": 1,
        "n_returns": 1,
    }


def test_python_shape() -> None:
    # decisions: for, if, and, elif, conditional expression, comprehension for, comprehension if
    # = 7 -> 8; nesting: for > if = 2 (the elif is a sibling of the if).
    assert only(vector(PYTHON, "python"), *SHAPE) == {
        "cyclomatic": 8,
        "max_nesting": 2,
        "n_branches": 3,  # if, elif, conditional expression
        "n_loops": 1,
        "n_returns": 1,
    }


def test_javascript_shape() -> None:
    # decisions: for-of, if, &&, catch, ??, ternary = 6 -> 7; nesting: for > if = 2, try = 1.
    assert only(vector(JAVASCRIPT, "javascript"), *SHAPE) == {
        "cyclomatic": 7,
        "max_nesting": 2,
        "n_branches": 2,  # if, ternary
        "n_loops": 1,
        "n_returns": 1,
    }


@pytest.mark.parametrize(
    ("language", "source"),
    [
        ("c", "int f(int a) { return a + a * 2; }\n"),
        ("python", "def f(a):\n    return a + a * 2\n"),
        ("javascript", "function f(a) { return a + a * 2; }\n"),
    ],
)
def test_halstead_by_hand(language: Language, source: str) -> None:
    """Operators: return, +, * and the type or keyword (C: `int` twice, so N1=5, n1=4;
    Python/JS: `def`/`function`, N1=4, n1=4). Operands: f, a, a, a, 2 (N2=5, n2=3)."""
    values = vector(source, language)
    n1_total = 5 if language == "c" else 4
    total = n1_total + 5
    volume = total * math.log2(7)
    difficulty = (4 / 2) * (5 / 3)
    assert values["halstead_volume"] == pytest.approx(volume, rel=1e-6)
    assert values["halstead_difficulty"] == pytest.approx(difficulty, rel=1e-6)
    assert values["halstead_effort"] == pytest.approx(volume * difficulty, rel=1e-6)


def test_halstead_of_a_unit_with_distinct_symbols_by_hand() -> None:
    # operators def, pass (n1=2, N1=2); operand f (n2=1, N2=1): N=3, n=3.
    values = vector("def f():\n    pass\n", "python")
    assert values["halstead_volume"] == pytest.approx(3 * math.log2(3), rel=1e-6)
    assert values["halstead_difficulty"] == pytest.approx(1.0)


def test_halstead_with_a_single_distinct_symbol_is_zero_not_nan() -> None:
    values = whole("x\n", "python")  # one operand, no operator: n = 1, so log2(n) = 0
    assert only(values, "halstead_volume", "halstead_difficulty", "halstead_effort") == {
        "halstead_volume": 0,
        "halstead_difficulty": 0,
        "halstead_effort": 0,
    }


def test_cyclomatic_is_defined_for_a_unit_that_is_not_a_recognised_function() -> None:
    values = vector("if (a && b) { x(); }\nwhile (c) { y(); }\nz();\n", "javascript")
    assert values["cyclomatic"] == 4  # 1 + if + && + while
    assert values["max_nesting"] == 1


def test_default_label_is_not_a_decision() -> None:
    values = vector("int f(int a) { switch (a) { default: return 0; } }\n", "c")
    assert values["cyclomatic"] == 1
