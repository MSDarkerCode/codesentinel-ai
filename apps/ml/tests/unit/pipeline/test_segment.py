"""UT-ML-03 unit segmentation (DATA_PREPROCESSING §5, FR-ML-01)."""

from __future__ import annotations

import pytest

from app.pipeline import prepare
from app.pipeline.segment import MAX_MODEL_UNITS


def _units(source: str, language: str) -> dict[str, tuple[str, int, int]]:
    result = prepare(source, language).segmentation
    return {u.name: (u.kind, u.start_line, u.end_line) for u in result.units}


def test_ut_ml_03_python_decorators_methods_and_nesting() -> None:
    source = (
        "@dec\n"
        "def f(a):\n"
        "    a = 1\n"
        "    def inner():\n"
        "        return 2\n"
        "    return inner\n"
        "class A:\n"
        "    def m(self):\n"
        "        x = 1\n"
        "        return x\n"
    )
    result = prepare(source, "python").segmentation
    by_name = {u.name: u for u in result.units}
    assert by_name["f"].start_line == 1  # the decorator is inside the range
    assert by_name["A.m"].kind == "method"
    inner = by_name["inner"]
    assert inner.parent_id == by_name["f"].id
    assert not inner.scored
    assert inner.unscored_reason == "TOO_SMALL"
    assert by_name["f"].statements == 3  # includes the nested function's statement


def test_ut_ml_03_module_unit_needs_three_statements() -> None:
    few = prepare("import os\nx = 1\ny = 2\n\ndef f():\n    a = 1\n    return a\n", "python")
    assert "<module>" not in {u.name for u in few.segmentation.units}
    enough = prepare("x = 1\ny = 2\nz = 3\n\ndef f():\n    a = 1\n    return a\n", "python")
    module = next(u for u in enough.segmentation.units if u.name == "<module>")
    assert (module.kind, module.start_line, module.end_line, module.statements) == (
        "module",
        1,
        3,
        3,
    )


def test_ut_ml_03_c_finds_functions_inside_preprocessor_conditionals() -> None:
    source = (
        "#include <x.h>\n"
        "#define N 3\n"
        "#ifdef Z\n"
        "int f(int a) { int b = a; return b; }\n"
        "#endif\n"
        "static int *g(void) { return 0; }\n"
    )
    assert set(_units(source, "c")) == {"f", "g"}


def test_ut_ml_03_cpp_methods_qualified_names_lambdas_and_templates() -> None:
    source = (
        "class K { public: int m() { int a = 1; return a; } };\n"
        "int K2::n() { int a = 2; return a; }\n"
        "auto l = [](int x) { int y = x; return y; };\n"
        "namespace ns { template <class T> T t(T x) { T y = x; return y; } }\n"
    )
    units = _units(source, "cpp")
    assert units["K.m"][0] == "method"
    assert units["K2.n"][0] == "method"
    assert units["l"][0] == "function"
    assert "t" in units


def test_ut_ml_03_javascript_named_assigned_and_class_units_but_not_callbacks() -> None:
    source = (
        "const f = (x) => x + 1;\n"
        "class B { m() { let y = 1; return y; } }\n"
        "const o = { g: function () { return 1; }, h() { return 2; } };\n"
        "arr.map(function (z) { return z; });\n"
        "function top() { var q = 1; return q; }\n"
    )
    units = _units(source, "javascript")
    assert set(units) == {"f", "B.m", "g", "h", "top"}
    assert units["B.m"][0] == "method"


def test_ut_ml_03_same_line_units_get_distinct_ids() -> None:
    result = prepare("const a = () => 1, b = () => 2;\n", "javascript").segmentation
    ids = [u.id for u in result.units]
    assert len(ids) == len(set(ids)) == 2


def test_ut_ml_03_unit_cap_keeps_the_largest_for_scoring() -> None:
    count = MAX_MODEL_UNITS + 5
    small = "".join(f"function s{i}() {{ var a = 1; return a; }}\n" for i in range(count))
    big = "function big() { var a = 1; var b = 2; var c = 3; return a + b + c; }\n"
    result = prepare(small + big, "javascript").segmentation
    assert result.units_truncated
    scored = [u for u in result.units if u.scored]
    assert len(scored) == MAX_MODEL_UNITS
    assert next(u for u in result.units if u.name == "big").scored
    assert {u.unscored_reason for u in result.units if not u.scored} == {"UNIT_CAP"}


def test_ut_ml_03_segmentation_is_deterministic() -> None:
    source = "def f():\n    a = 1\n    return a\n"
    assert prepare(source, "python").segmentation == prepare(source, "python").segmentation


# T-MLS-010: headers the grammar cannot read as a function (macro-wrapped or without a type).
_BODY = "{\n    int x;\n    x = 1;\n    return x;\n}\n"


def _only_unit(source: str, language: str = "c") -> tuple[str, str, int, int, int]:
    (unit,) = prepare(source, language).segmentation.units
    return unit.name, unit.kind, unit.start_line, unit.end_line, unit.statements


def test_t_mls_010_macro_wrapped_name_inside_parentheses_is_the_unit_name() -> None:
    # `MACRO(name)` parses as a function whose declarator is `(name)` with no inner declarator.
    assert _only_unit("START_TEST(escaped_string)\n" + _BODY) == (
        "escaped_string",
        "function",
        1,
        6,
        3,
    )
    assert _only_unit("DISAS_INSN(divw)\n" + _BODY)[0] == "divw"


def test_t_mls_010_curried_macro_header_is_named_after_the_macro_argument() -> None:
    assert _only_unit("FUNC(name)(int a, int b)\n" + _BODY)[0] == "name"


@pytest.mark.parametrize("language", ["c", "cpp"])
def test_t_mls_010_header_without_a_type_is_a_unit_with_its_block(language: str) -> None:
    # `name(args)` then a block parses as a call plus a block; the unit spans both.
    assert _only_unit("gen_code(CPUState *cpu, int n)\n" + _BODY, language) == (
        "gen_code",
        "function",
        1,
        6,
        3,  # the header is not a statement of the unit
    )


def test_t_mls_010_an_unknown_type_in_the_parameters_does_not_hide_the_unit() -> None:
    source = "gen_code(MIPSCPU *cpu, bool flag, int n)\n" + _BODY
    assert _only_unit(source)[0] == "gen_code"


def test_t_mls_010_macro_type_header_is_a_unit() -> None:
    assert _only_unit("g_malloc(size_t n_bytes)\n" + _BODY)[0] == "g_malloc"


def test_t_mls_010_two_headers_give_two_units_in_source_order() -> None:
    source = "first(int a)\n" + _BODY + "second(int b)\n" + _BODY
    units = prepare(source, "c").segmentation.units
    assert [(u.name, u.start_line, u.end_line) for u in units] == [
        ("first", 1, 6),
        ("second", 7, 12),
    ]


def test_t_mls_010_a_real_call_statement_followed_by_a_block_is_not_a_unit() -> None:
    units = prepare("foo(1);\n" + _BODY, "c").segmentation.units
    assert [u.name for u in units] == []


def test_t_mls_010_header_pairs_mix_with_ordinary_functions() -> None:
    source = "int plain(int a)\n" + _BODY + "later(int b)\n" + _BODY
    names = [u.name for u in prepare(source, "c").segmentation.units]
    assert names == ["plain", "later"]


def test_t_mls_010_python_and_javascript_are_not_affected() -> None:
    assert prepare("foo(1)\n{ x }\n", "javascript").segmentation.units == ()


def test_t_mls_010_known_limitation_a_macro_line_before_a_function_is_read_as_its_type() -> None:
    """Pins today's behaviour so that any change shows up: `END_TEST` on the line before
    `DISAS_INSN(add_word)` is read as the return type, so the unit starts on the `END_TEST` line
    and is named after the macro (`DISAS_INSN`), not the function (`add_word`).
    Known limitation (T-MLS-010 handoff), not a goal."""
    source = "END_TEST\n\nDISAS_INSN(add_word)\n" + _BODY
    (unit,) = prepare(source, "c").segmentation.units
    assert (unit.name, unit.start_line, unit.end_line) == ("DISAS_INSN", 1, 8)
