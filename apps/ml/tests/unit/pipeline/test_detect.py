"""UT-ML-02 language detection (FR-ML-01, DATA_PREPROCESSING §3)."""

from __future__ import annotations

import pytest

from app.pipeline.detect import detect, keyword_identifiers, marker_hits
from app.pipeline.errors import PipelineError
from app.pipeline.parse import Deadline, parse
from app.pipeline.sanitize import sanitize

C_WITH_DECOYS = (
    "#include <stdio.h>\n"
    "// import os; def f(): pass\n"
    'static const char *note = "import os def f(): => ===";\n'
    'int main(void) { printf("%s", note); return 0; }\n'
)


class _Clock:
    def __init__(self, step: float) -> None:
        self.now = 0.0
        self.step = step

    def __call__(self) -> float:
        value = self.now
        self.now += self.step
        return value


def test_ut_ml_02_hint_wins() -> None:
    result = detect(sanitize("x = 1\n"), hint="javascript")
    assert (result.language, result.method) == ("javascript", "hint")


def test_ut_ml_02_unsupported_hint_lists_supported_languages() -> None:
    with pytest.raises(PipelineError) as info:
        detect(sanitize("x = 1\n"), hint="rust")
    assert info.value.code == "UNSUPPORTED_LANGUAGE"
    assert info.value.details["supported"] == ["c", "cpp", "python", "javascript"]


@pytest.mark.parametrize(
    ("name", "language"),
    [("a.c", "c"), ("a.cc", "cpp"), ("a.HPP", "cpp"), ("a.py", "python"), ("a.mjs", "javascript")],
)
def test_ut_ml_02_extension(name: str, language: str) -> None:
    assert detect(sanitize("x\n"), filename=name).language == language


def test_ut_ml_02_header_with_cpp_constructs_is_cpp() -> None:
    clean = sanitize("namespace n { class A { public: int f() const; }; }\n")
    assert detect(clean, filename="a.h").language == "cpp"


def test_ut_ml_02_plain_header_is_c() -> None:
    clean = sanitize("#ifndef X\n#define X\nint f(int a);\n#endif\n")
    assert detect(clean, filename="a.h").language == "c"


def test_ut_ml_02_comment_and_string_keywords_do_not_sway_detection() -> None:
    result = detect(sanitize(C_WITH_DECOYS))
    assert result.language == "c"


@pytest.mark.parametrize(
    ("language", "decoyed", "plain"),
    [
        ("python", "# import os\ns = 'def f(): pass  # lambda'\n", "s = ''\n"),
        (
            "javascript",
            "// import x from 'y'\nconst s = 'function f() { return 1 === 2 }';\n",
            "const s = '';\n",
        ),
        ("c", '// #include <x.h>\nchar *s = "#define X 1 a->b struct";\n', 'char *s = "";\n'),
    ],
)
def test_ut_ml_02_markers_in_own_tree_ignore_comments_and_strings(
    language: str, decoyed: str, plain: str
) -> None:
    """Hits with decoys in a comment and a string equal hits without them."""
    a = parse(sanitize(decoyed), language, max_error_coverage=None)  # type: ignore[arg-type]
    b = parse(sanitize(plain), language, max_error_coverage=None)  # type: ignore[arg-type]
    assert marker_hits(a) == marker_hits(b)


def test_ut_ml_02_python_javascript_and_cpp_by_score() -> None:
    assert detect(sanitize("import os\n\ndef f(x):\n    return x\n")).language == "python"
    assert detect(sanitize("const f = (a) => a === 1;\n")).language == "javascript"
    cpp = "class A { public: int f() const { return 1; } };\n"
    assert detect(sanitize(cpp)).language == "cpp"


def test_ut_ml_02_prose_is_not_supported() -> None:
    with pytest.raises(PipelineError) as info:
        detect(sanitize("Hello there, this is a plain sentence with no code at all.\n"))
    assert info.value.code in {"UNSUPPORTED_LANGUAGE", "LANGUAGE_AMBIGUOUS"}


def test_ut_ml_02_detection_shares_one_time_budget_across_four_parses() -> None:
    # Each clock read advances 1 s and the budget is 2 s: the shared deadline expires part way
    # through the four parses, instead of every parse getting a fresh 2 s.
    clean = sanitize("x = 1\n" * 2000)
    with pytest.raises(PipelineError) as info:
        detect(clean, deadline=Deadline(2.0, _Clock(1.0)))
    assert (info.value.code, info.value.reason) == ("PARSE_ERROR", "TIMEOUT")


C_KEYWORD_NAMES = [
    "int new = 1;\nint class_id = 2;\nint delete_count = new + class_id;\n",
    "int class = 3;\nint f(int x) { return x + class; }\n",
    "struct node { int template; int namespace; };\n"
    "int g(struct node *n) { return n->template + n->namespace; }\n",
    "int try = 0;\nint this = 1;\nint h(void) { return try + this; }\n",
    "int delete(int *p) { return *p; }\nint k(int *p) { return delete(p); }\n",
    "int *new_buf(int n) { int *new = malloc(n); return new; }\n",
]
CPP_WITH_KEYWORD_ONLY_EVIDENCE = [
    "class A { int x; };\n",
    "int *p = new int;\n",
    "void f(int *p) { delete p; }\n",
    "template <typename T> T id(T x) { return x; }\n",
    "namespace n { int x; }\n",
    "void f() { try { g(); } catch (int e) { h(); } }\n",
    "struct S { void f() { this->x = 1; } int x; };\n",
]


@pytest.mark.parametrize("source", C_KEYWORD_NAMES)
def test_ut_ml_02_c_code_naming_things_with_cpp_keywords_is_c(source: str) -> None:
    assert detect(sanitize(source)).language == "c"


@pytest.mark.parametrize("source", CPP_WITH_KEYWORD_ONLY_EVIDENCE)
def test_ut_ml_02_real_cpp_keyword_constructs_stay_cpp(source: str) -> None:
    assert detect(sanitize(source)).language == "cpp"


def test_ut_ml_02_keyword_identifiers_are_read_from_the_c_tree_only_as_names() -> None:
    clean = sanitize("int new = 1;\nint f(void) { return new; }\n")
    starts = keyword_identifiers(parse(clean, "c", deadline=Deadline()))
    assert starts == {4, clean.text.index("return new") + len("return ")}
    types = sanitize("class A { int x; };\n")
    assert (
        keyword_identifiers(parse(types, "c", deadline=Deadline(), max_error_coverage=None))
        == set()
    )


def test_ut_ml_02_keyword_names_in_comments_and_strings_do_not_count() -> None:
    clean = sanitize('// int new = 1;\nchar *s = "int delete = 2;";\nint v = 3;\n')
    assert keyword_identifiers(parse(clean, "c", deadline=Deadline())) == set()


def test_ut_ml_02_keyword_named_c_does_not_hide_real_cpp_nodes_elsewhere() -> None:
    mixed = "int new = 1;\nclass A { public: int f() const; };\n"
    assert detect(sanitize(mixed)).language == "cpp"
