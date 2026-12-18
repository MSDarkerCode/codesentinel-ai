"""Lexical features 36-41, from the unit's leaf tokens (a string or char literal is one token)."""

from __future__ import annotations

from app.pipeline.features._tables import NUMBERS, STRING_LITERALS
from app.pipeline.features._view import UnitView

NAME = "lexical"
FEATURES = (
    "n_unique_ids",
    "avg_id_len",
    "literal_ratio",
    "n_string_literals",
    "n_numeric_literals",
    "n_magic_numbers",
)

_NOT_MAGIC = frozenset({-1.0, 0.0, 1.0, 2.0})
_SUFFIXES = "uUlLfFnjJ"


def _value(raw: str) -> float | None:
    """Numeric value of a literal in any of the four languages, `None` when it is not readable."""
    cleaned = raw.replace("_", "").replace("'", "")
    negative = cleaned.startswith("-")
    cleaned = cleaned.lstrip("+-")
    try:
        lowered = cleaned.lower()
        if lowered.startswith(("0x", "0b", "0o")):
            number = float(int(lowered.rstrip("ul"), 0))
        elif len(cleaned) > 1 and cleaned[0] == "0" and cleaned.isdigit():
            number = float(int(cleaned, 8))  # C octal
        else:
            number = float(cleaned.rstrip(_SUFFIXES))
    except ValueError:
        return None
    return -number if negative else number


def compute(view: UnitView) -> dict[str, float]:
    source = view.source
    identifiers: list[str] = []
    strings = chars = numbers = magic = 0
    for token in view.tokens:
        kind = token.type
        raw = source[token.start_byte : token.end_byte].decode("utf-8", "replace")
        if token.is_named and kind.endswith("identifier"):
            identifiers.append(raw)
        elif kind in STRING_LITERALS:
            strings += 1
        elif kind == "char_literal":
            chars += 1
        elif kind in NUMBERS:
            numbers += 1
            value = _value(raw)
            magic += value is None or value not in _NOT_MAGIC
    n_tokens = len(view.tokens)
    return {
        "n_unique_ids": float(len(set(identifiers))),
        "avg_id_len": sum(map(len, identifiers)) / len(identifiers) if identifiers else 0.0,
        "literal_ratio": (strings + chars + numbers) / n_tokens if n_tokens else 0.0,
        "n_string_literals": float(strings),
        "n_numeric_literals": float(numbers),
        "n_magic_numbers": float(magic),
    }
