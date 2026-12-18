"""Rule-signal features 42-45 and language one-hot 46-49."""

from __future__ import annotations

import pytest

from app.pipeline.features import RuleHit
from app.pipeline.parse import Language
from tests.unit.features.helpers import context, only, vector

SOURCE = "int f(int a) {\n  int b = a;\n  return b;\n}\nint g(int a) { return a; }\n"
NAMES = ("rule_low", "rule_medium", "rule_high", "rule_critical")


def _hits_for(source: str) -> list[RuleHit]:
    first = source.index("int b")
    second = source.index("g(")
    return [
        RuleHit("low", "bug", first, first + 5),
        RuleHit("high", "security", first, first + 5),
        RuleHit("high", "bug", first, first + 5),
        RuleHit("critical", "security", first, first + 5),
        RuleHit("medium", "quality", first, first + 5),  # quality rules never count
        RuleHit("critical", "security", second, second + 1),  # in the next function
        RuleHit("critical", "security", 0, len(source)),  # larger than the unit
    ]


def test_hits_are_counted_by_severity_inside_the_unit() -> None:
    assert only(vector(SOURCE, "c", "f", _hits_for(SOURCE)), *NAMES) == {
        "rule_low": 1,
        "rule_medium": 0,
        "rule_high": 2,
        "rule_critical": 1,
    }


def test_no_hits_gives_zeros() -> None:
    assert only(vector(SOURCE, "c", "f"), *NAMES) == dict.fromkeys(NAMES, 0)


def test_hit_range_must_lie_inside_the_unit() -> None:
    unit = context(SOURCE, "c", "f")
    edge = RuleHit("low", "bug", unit.start_byte - 1, unit.end_byte)
    assert vector(SOURCE, "c", "f", [edge])["rule_low"] == 0


@pytest.mark.parametrize(
    ("language", "source"),
    [
        ("c", "int f(int a) { return a; }\n"),
        ("cpp", "int f(int a) { return a; }\n"),
        ("python", "def f(a):\n    return a\n"),
        ("javascript", "function f(a) { return a; }\n"),
    ],
)
def test_language_one_hot(language: Language, source: str) -> None:
    values = only(vector(source, language), "lang_c", "lang_cpp", "lang_python", "lang_javascript")
    assert values == {
        f"lang_{name}": float(name == language) for name in ("c", "cpp", "python", "javascript")
    }
