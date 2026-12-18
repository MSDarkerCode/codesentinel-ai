"""Normalization for hashing only (DATA_PREPROCESSING §6, ADR-0015).

Leaf tokens of a unit without comments, with identifiers, strings, numbers and characters
replaced by `ID`, `STR`, `NUM` and `CHR`. Keywords, operators and punctuation stay as they are.
The result is used for `unit_hash`, cache keys, dataset dedup and fingerprints. It is never model
input. The walk is iterative, so a deeply nested tree cannot raise `RecursionError` (UCH-7), and
nothing here puts source text in an error (UCH-3).
"""

from __future__ import annotations

import hashlib

from tree_sitter import Node

from app.pipeline.parse import Language, Parsed

_COMMENTS = frozenset({"comment"})
#: Whole subtree is one string-like token, whatever it contains.
_STRINGS = frozenset(
    {
        "string",
        "string_literal",
        "raw_string_literal",
        "concatenated_string",
        "template_string",
        "system_lib_string",
    }
)
_CHARS = frozenset({"char_literal"})
_NUMBERS = frozenset({"number_literal", "integer", "float", "number"})


def _token(node: Node, source: bytes) -> str | None:
    """The normalized token for a leaf-like node, or `None` when it contributes nothing."""
    kind = node.type
    if kind in _STRINGS:
        return "STR"
    if kind in _CHARS:
        return "CHR"
    if kind in _NUMBERS:
        return "NUM"
    if node.is_named and kind.endswith("identifier"):
        return "ID"
    if node.is_missing:
        return None
    text = source[node.start_byte : node.end_byte].decode("utf-8", "replace")
    return " ".join(text.split()) or None


def normalized_tokens(
    parsed: Parsed, start_byte: int = 0, end_byte: int | None = None
) -> list[str]:
    """Normalized leaf tokens of `parsed` inside `[start_byte, end_byte)`, in source order."""
    end = len(parsed.source) if end_byte is None else end_byte
    tokens: list[str] = []
    stack: list[Node | str] = [parsed.root]
    while stack:
        node = stack.pop()
        if isinstance(node, str):
            tokens.append(node)  # a block-closing marker pushed below
            continue
        if node.end_byte <= start_byte or node.start_byte >= end:
            continue
        if node.type in _COMMENTS:
            continue
        if node.type in _STRINGS or node.type in _CHARS or node.child_count == 0:
            if node.start_byte >= start_byte and node.end_byte <= end:
                token = _token(node, parsed.source)
                if token is not None:
                    tokens.append(token)
            continue
        if parsed.language == "python" and node.type == "block":
            # Python has no braces: mark nesting, or moving a statement out of an `if` is invisible.
            tokens.append("INDENT")
            stack.append("DEDENT")
        stack.extend(reversed(node.children))
    return tokens


def normalize(parsed: Parsed, start_byte: int = 0, end_byte: int | None = None) -> str:
    """The normalized string: tokens joined by single spaces."""
    return " ".join(normalized_tokens(parsed, start_byte, end_byte))


def unit_hash(language: Language, normalized: str) -> str:
    """`sha256(language + "\\n" + normalized)` as hex."""
    return hashlib.sha256(f"{language}\n{normalized}".encode()).hexdigest()


def hash_unit(parsed: Parsed, start_byte: int = 0, end_byte: int | None = None) -> str:
    """Hash of one unit's range (or the whole source) of a parse."""
    return unit_hash(parsed.language, normalize(parsed, start_byte, end_byte))
