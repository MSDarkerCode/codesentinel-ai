"""Size features 1-6, values computed by hand (FE-3: one fixture per language)."""

from __future__ import annotations

import pytest

from app.pipeline.parse import Language
from tests.unit.features.helpers import only, vector

NAMES = ("loc", "sloc", "comment_ratio", "n_params", "n_statements", "n_tokens")

C = """\
/* header, outside the unit */
int add(int a, int b)
{
    // sum
    int s = a + b;   /* total */

    return s;
}
"""
PYTHON = '''\
def total(items, scale=1, *rest):
    """doc"""
    # add up
    t = 0
    for x in items:
        t += x
    return t * scale
'''
JAVASCRIPT = """\
function pick(a, b) {
  // choose
  const c = a;

  if (c) { return b; }
  return a;
}
"""
CPP = "struct S { int f(int x, int y) const { return x + y; } };\n"


def test_c_size_values() -> None:
    # loc 7 (lines 2-8); code on 5 lines (comment-only and blank lines excluded);
    # comment on 2 lines; 2 params; declaration + return; 21 tokens counted one by one.
    assert only(vector(C, "c"), *NAMES) == {
        "loc": 7,
        "sloc": 5,
        "comment_ratio": pytest.approx(2 / 7, rel=1e-6),
        "n_params": 2,
        "n_statements": 2,
        "n_tokens": 21,
    }


def test_python_size_values() -> None:
    # 7 lines; the `# add up` line is comment-only; params items, scale=1, *rest;
    # statements: docstring, t = 0, for, t += x, return; 29 tokens.
    assert only(vector(PYTHON, "python"), *NAMES) == {
        "loc": 7,
        "sloc": 6,
        "comment_ratio": pytest.approx(1 / 7, rel=1e-6),
        "n_params": 3,
        "n_statements": 5,
        "n_tokens": 29,
    }


def test_javascript_size_values() -> None:
    # 7 lines, the comment line and the blank line are not code; params a, b;
    # statements: const, if, the `return b;` inside it, the last return.
    values = only(vector(JAVASCRIPT, "javascript"), *NAMES)
    assert values["loc"] == 7
    assert values["sloc"] == 5
    assert values["comment_ratio"] == pytest.approx(1 / 7, rel=1e-6)
    assert values["n_params"] == 2
    assert values["n_statements"] == 4


def test_cpp_method_size_values() -> None:
    values = vector(CPP, "cpp", "S.f")
    assert values["n_params"] == 2
    assert values["n_statements"] == 1


@pytest.mark.parametrize(
    ("language", "source"),
    [
        ("c", "int f(void) { return 1; }\n"),
        ("cpp", "int f() { return 1; }\n"),
        ("python", "def f():\n    return 1\n"),
        ("javascript", "function f() { return 1; }\n"),
    ],
)
def test_no_parameters_is_zero(language: Language, source: str) -> None:
    assert vector(source, language)["n_params"] == 0


def test_javascript_arrow_with_one_bare_parameter_has_one_parameter() -> None:
    values = vector("const g = x => { return x; };\n", "javascript", "g")
    assert values["n_params"] == 1


def test_module_unit_has_no_parameters_and_starts_after_the_imports() -> None:
    source = "import os\nx = 1\ny = 2\nz = x + y\n"
    values = vector(source, "python")
    assert values["n_params"] == 0
    assert values["loc"] == 3  # the unit is lines 2-4, imports are not part of it


def test_a_statement_row_is_not_double_counted_with_a_trailing_comment() -> None:
    values = vector("def f():\n    x = 1  # note\n    return x\n", "python")
    assert only(values, "loc", "sloc", "comment_ratio") == {
        "loc": 3,
        "sloc": 3,
        "comment_ratio": pytest.approx(1 / 3, rel=1e-6),
    }


_PAIR_BODY = "{\n    int x;\n    x = 1;\n    return x;\n}\n"


@pytest.mark.parametrize(
    ("header", "expected"),
    [
        ("gen_code(CPUState *cpu, bool search_pc, int n)", 3),
        ("g_malloc(size_t n_bytes)", 1),
        ("report_it(char *s, int n)", 2),
        ("with_pointer(int (*cb)(int, int), int n)", 2),
        ("shutdown_hook()", 0),
        ("shutdown_hook(void)", 0),
    ],
)
def test_t_mls_011_header_pair_unit_counts_the_parameters_of_its_argument_list(
    header: str, expected: int
) -> None:
    # The unit has no function node (T-MLS-010), so the count comes from the header's `(…)`.
    values = vector(f"{header}\n{_PAIR_BODY}", "c")
    assert values["n_params"] == expected


def test_t_mls_011_header_pair_unit_of_a_curried_macro_counts_the_last_argument_list() -> None:
    values = vector(f"FUNC(add)(int a, int b)\n{_PAIR_BODY}", "c")
    assert values["n_params"] == 2


def test_t_mls_011_header_pair_unit_in_cpp_counts_its_parameters() -> None:
    assert vector(f"init_box(int n, int m)\n{_PAIR_BODY}", "cpp")["n_params"] == 2


def test_t_mls_011_a_module_unit_still_has_no_parameters() -> None:
    source = "int a;\nint b;\nint c;\ngen_code(1, 2);\n"
    assert vector(source, "c")["n_params"] == 0
