"""Memory features 20-27 (C and C++), values computed by hand."""

from __future__ import annotations

import pytest

from app.pipeline.parse import Language
from tests.unit.features.helpers import only, vector

NAMES = (
    "n_ptr_arith",
    "n_array_index",
    "n_index_unchecked",
    "n_alloc",
    "n_free",
    "alloc_free_delta",
    "n_sizeof_ptr",
    "n_casts",
)

C = """\
void m(char *buf, int n) {
  char local[16];
  char *p = buf;
  p = p + 1;
  p++;
  local[n] = 0;
  if (n < 16) { local[n] = 1; }
  buf[0] = 2;
  char *q = (char *)malloc(n);
  free(q);
  n = sizeof(p) + sizeof(local) + sizeof(*p);
}
"""
CPP = "void c(int x) { int *a = new int[3]; delete[] a; double d = static_cast<double>(x); }\n"


@pytest.mark.parametrize("language", ["c", "cpp"])
def test_c_and_cpp_memory_values(language: Language) -> None:
    # ptr arithmetic: `p + 1` and `p++` (p is declared with *); the `+` between sizeofs is not.
    # subscripts: local[n] (n never tested), local[n] inside `if (n < 16)` (tested), buf[0]
    # (constant index, not counted as unchecked). One malloc, one free, one explicit cast.
    # sizeof(p) is a pointer; sizeof(local) is an array and sizeof(*p) a dereference.
    assert only(vector(C, language), *NAMES) == {
        "n_ptr_arith": 2,
        "n_array_index": 3,
        "n_index_unchecked": 1,
        "n_alloc": 1,
        "n_free": 1,
        "alloc_free_delta": 0,
        "n_sizeof_ptr": 1,
        "n_casts": 1,
    }


def test_cpp_new_delete_and_named_cast() -> None:
    assert only(vector(CPP, "cpp"), "n_alloc", "n_free", "alloc_free_delta", "n_casts") == {
        "n_alloc": 1,
        "n_free": 1,
        "alloc_free_delta": 0,
        "n_casts": 1,
    }


def test_alloc_free_delta_is_negative_when_a_function_only_frees() -> None:
    assert vector("void f(char *a, char *b) { free(a); free(b); }\n", "c")["alloc_free_delta"] == -2


def test_cpp_subscript_with_an_unchecked_index() -> None:
    source = "int g(int *a, int i) { return a[i]; }\n"
    assert only(vector(source, "cpp"), "n_array_index", "n_index_unchecked") == {
        "n_array_index": 1,
        "n_index_unchecked": 1,
    }


def test_a_loop_condition_that_names_the_index_counts_as_checked() -> None:
    source = (
        "int s(int *a, int n) { int t = 0; for (int i = 0; i < n; i++) t += a[i]; return t; }\n"
    )
    assert vector(source, "c")["n_index_unchecked"] == 0


def test_features_are_zero_outside_c_and_cpp() -> None:
    values = vector("def f(a):\n    return a[0] + a[1]\n", "python")
    assert only(values, "n_ptr_arith", "n_index_unchecked", "n_alloc", "n_free", "n_casts") == {
        "n_ptr_arith": 0,
        "n_index_unchecked": 0,
        "n_alloc": 0,
        "n_free": 0,
        "n_casts": 0,
    }
    assert values["n_array_index"] == 2  # row 21 applies to every language


def test_c_only_features_are_masked_for_javascript() -> None:
    # `new Foo()` and `free(a)` look like an allocation and a free to the extractor; row 23-25 are
    # C/C++ only, so the language mask must zero them.
    values = vector("function f(a) {\n  const b = new Foo();\n  free(a);\n}\n", "javascript")
    assert only(values, "n_alloc", "n_free", "alloc_free_delta") == {
        "n_alloc": 0,
        "n_free": 0,
        "alloc_free_delta": 0,
    }
