"""Normalization for hashing (DATA_PREPROCESSING §6): invariance, sensitivity, safety."""

from __future__ import annotations

import pytest

from app.pipeline.normalize import hash_unit, normalize
from app.pipeline.parse import Language, Parsed, parse
from app.pipeline.sanitize import Limits, sanitize


def _parsed(source: str, language: Language) -> Parsed:
    return parse(sanitize(source), language, max_error_coverage=None)


def _hash(source: str, language: Language) -> str:
    return hash_unit(_parsed(source, language))


BASE: dict[Language, str] = {
    "c": "int f(int a, int b) {\n    int s = a + b;\n    return s * 2;\n}\n",
    "cpp": "int f(int a, int b) {\n    int s = a + b;\n    return s * 2;\n}\n",
    "python": "def f(a, b):\n    s = a + b\n    return s * 2\n",
    "javascript": "function f(a, b) {\n  let s = a + b;\n  return s * 2;\n}\n",
}
RENAMED: dict[Language, str] = {
    "c": "int total(int x, int y) { int t = x + y; return t * 2; }\n",
    "cpp": "int total(int x, int y) { int t = x + y; return t * 2; }\n",
    "python": "def total(x, y):\n    t = x + y\n    return t * 2\n",
    "javascript": "function total(x, y) { let t = x + y; return t * 2; }\n",
}
CHANGED: dict[Language, str] = {
    "c": "int f(int a, int b) {\n    int s = a - b;\n    return s * 2;\n}\n",
    "cpp": "int f(int a, int b) {\n    int s = a - b;\n    return s * 2;\n}\n",
    "python": "def f(a, b):\n    s = a - b\n    return s * 2\n",
    "javascript": "function f(a, b) {\n  let s = a - b;\n  return s * 2;\n}\n",
}


@pytest.mark.parametrize("language", ["c", "cpp", "python", "javascript"])
def test_normalize_rename_and_reformat_keep_the_hash(language: Language) -> None:
    assert _hash(RENAMED[language], language) == _hash(BASE[language], language)


@pytest.mark.parametrize("language", ["c", "cpp", "python", "javascript"])
def test_normalize_a_logic_change_changes_the_hash(language: Language) -> None:
    assert _hash(CHANGED[language], language) != _hash(BASE[language], language)


@pytest.mark.parametrize(
    ("language", "plain", "commented"),
    [
        ("c", "int f(void) { return 1; }\n", "/* a */ int f(void) { // b\n return 1; }\n"),
        ("python", "def f():\n    return 1\n", "def f():\n    # a\n    return 1  # b\n"),
        ("javascript", "const f = () => 1;\n", "// a\nconst f = () => 1; /* b */\n"),
    ],
)
def test_normalize_comments_do_not_count(language: Language, plain: str, commented: str) -> None:
    assert _hash(plain, language) == _hash(commented, language)


def test_normalize_abstracts_strings_numbers_and_chars() -> None:
    text = normalize(_parsed("int f(void) { char c = 'x'; char *s = \"hi\"; return 0x10; }", "c"))
    assert text == "int ID ( void ) { char ID = CHR ; char * ID = STR ; return NUM ; }"


def test_normalize_keeps_keywords_and_operators() -> None:
    text = normalize(_parsed("def f(a):\n    return a and not a\n", "python"))
    assert "and" in text.split()
    assert "not" in text.split()


def test_normalize_python_nesting_is_part_of_the_hash() -> None:
    inside = "def f(a):\n    if a:\n        x = 1\n        y = 2\n"
    outside = "def f(a):\n    if a:\n        x = 1\n    y = 2\n"
    assert _hash(inside, "python") != _hash(outside, "python")


def test_normalize_language_is_part_of_the_hash() -> None:
    same = "int f(int a) { return a; }\n"
    assert _hash(same, "c") != _hash(same, "cpp")


def test_normalize_range_limits_the_unit() -> None:
    source = "int a(void) { return 1; }\nint b(void) { return 2; }\n"
    parsed = _parsed(source, "c")
    first_end = source.index("\n") + 1
    assert normalize(parsed, 0, first_end) == "int ID ( void ) { return NUM ; }"
    assert hash_unit(parsed, first_end) == hash_unit(_parsed("int b(void) { return 2; }\n", "c"))


def test_normalize_hash_is_stable_across_calls() -> None:
    assert _hash(BASE["c"], "c") == _hash(BASE["c"], "c")
    assert len(_hash(BASE["c"], "c")) == 64


@pytest.mark.parametrize("language", ["c", "python", "javascript"])
def test_uch_7_normalize_deep_nesting_does_not_recurse(language: Language) -> None:
    source = f"x = {'(\n' * 5_000}1{')\n' * 5_000}"
    clean = sanitize(source, limits=Limits(max_lines=20_000))
    parsed = parse(clean, language, max_error_coverage=None)
    assert isinstance(normalize(parsed), str)


def test_uch_3_normalize_of_broken_code_does_not_echo_identifiers() -> None:
    marker = "CODE_MARKER_91c2"
    text = normalize(_parsed(f"def f(:\n    {marker} ===\n", "python"))
    assert marker not in text
