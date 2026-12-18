"""Control-flow features 15-19, values computed by hand."""

from __future__ import annotations

from tests.unit.features.helpers import only, vector

NAMES = ("n_goto", "n_early_returns", "n_unchecked_calls", "switch_no_default", "is_recursive")

C = """\
int r(int n, char *p) {
  char *q = malloc(4);
  char *w = malloc(8);
  if (w == 0) goto done;
  fopen(p, "r");
  if (!(read(0, p, n) > 0)) return -1;
  switch (n) { case 1: n = 2; break; }
  n = r(n - 1, p);
done:
  n += 1;
  return n;
}
"""


def test_c_control_values() -> None:
    # goto 1. Returns: `return -1` sits inside an `if` (early), the last one ends the body.
    # Unchecked: q is never tested, the discarded fopen is dropped -> 2 (w is tested in an `if`,
    # read() is used inside a condition). The switch has no default. r() calls itself.
    assert only(vector(C, "c"), *NAMES) == {
        "n_goto": 1,
        "n_early_returns": 1,
        "n_unchecked_calls": 2,
        "switch_no_default": 1,
        "is_recursive": 1,
    }


def test_c_checked_assignment_and_cast_discard() -> None:
    source = """\
void f(int n) {
  char *a;
  a = malloc(n);
  if (a) { free(a); }
  (void)malloc(n);
}
"""
    # `a` is tested in a condition; `(void)malloc(n);` drops the result.
    assert vector(source, "c")["n_unchecked_calls"] == 1


def test_python_recursion_and_early_return() -> None:
    source = "def fact(n):\n    if n < 2:\n        return 1\n    return n * fact(n - 1)\n"
    assert only(vector(source, "python"), "is_recursive", "n_early_returns") == {
        "is_recursive": 1,
        "n_early_returns": 1,
    }


def test_a_method_is_recursive_when_it_calls_its_own_name_on_a_receiver() -> None:
    source = "class A:\n    def walk(self, n):\n        return self.walk(n - 1)\n"
    assert vector(source, "python", "A.walk")["is_recursive"] == 1


def test_a_call_to_another_function_is_not_recursion() -> None:
    assert vector("def f(a):\n    return g(a)\n", "python")["is_recursive"] == 0


def test_javascript_switch_default_detection() -> None:
    source = (
        "function s(a) { switch (a) { case 1: return 1; } switch (a) { default: return 0; } }\n"
    )
    assert vector(source, "javascript")["switch_no_default"] == 1


def test_nested_function_return_is_judged_against_its_own_body() -> None:
    source = """\
function outer(a) {
  const inner = () => { return 1; };
  return inner();
}
"""
    # Both returns end their own function body.
    assert vector(source, "javascript")["n_early_returns"] == 0


def test_module_unit_is_never_recursive() -> None:
    source = "x = 1\ny = f(x)\nz = y\n"
    assert vector(source, "python")["is_recursive"] == 0


def test_t_mls_011_header_pair_unit_judges_returns_against_its_block() -> None:
    # `name(args) { ... }` has no function node (T-MLS-010): the block is the body.
    source = "gen_code(int n)\n{\n    if (n) return 1;\n    n = 2;\n    return n;\n}\n"
    assert vector(source, "c")["n_early_returns"] == 1


def test_t_mls_011_header_pair_unit_with_only_a_final_return_has_no_early_return() -> None:
    source = "gen_code(int n)\n{\n    n = 2;\n    return n;\n}\n"
    assert vector(source, "c")["n_early_returns"] == 0


def test_t_mls_011_header_pair_unit_matches_the_same_function_with_a_return_type() -> None:
    body = "{\n    if (n) return 1;\n    n = 2;\n    return n;\n}\n"
    pair = vector(f"gen_code(int n)\n{body}", "c")
    ordinary = vector(f"int gen_code(int n)\n{body}", "c")
    assert only(pair, "n_early_returns") == only(ordinary, "n_early_returns")
    assert pair["n_params"] == ordinary["n_params"]
