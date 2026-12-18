"""Named predicates for checks a query cannot express (STATIC_ANALYSIS_DESIGN §2).

A predicate is a pure function of one match: no I/O, no state, no recursion over the tree. It reads
the captures and the file's `TreeIndex`; it never runs or evaluates any code (UCH-1).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from tree_sitter import Node

from app.pipeline.parse import Language
from app.pipeline.rules._index import TreeIndex


@dataclass(slots=True)
class MatchContext:
    language: Language
    source: bytes
    captures: dict[str, list[Node]]
    anchor: Node
    index: TreeIndex

    def text(self, node: Node) -> str:
        return self.source[node.start_byte : node.end_byte].decode("utf-8", "replace")

    def first(self, name: str) -> Node | None:
        nodes = self.captures.get(name)
        return nodes[0] if nodes else None


Predicate = Callable[[MatchContext], bool]

PREDICATES: dict[str, Predicate] = {}


def predicate(name: str) -> Callable[[Predicate], Predicate]:
    def register(function: Predicate) -> Predicate:
        if name in PREDICATES:
            raise ValueError(f"predicate {name} is registered twice")
        PREDICATES[name] = function
        return function

    return register


_PLAIN_LITERALS = frozenset(
    {
        "string_literal",
        "char_literal",
        "number_literal",
        "raw_string_literal",
        "true",
        "false",
        "null",
        "nullptr",
        "integer",
        "float",
        "none",
        "number",
        "regex",
        "undefined",
    }
)
_PARTS = frozenset({"concatenated_string", "string", "template_string"})
_INTERPOLATIONS = frozenset({"interpolation", "template_substitution"})


def is_literal(node: Node) -> bool:
    """A literal value with nothing computed in it: `"ls"`, `42`, `"a" "b"`, `f"x"` without `{}`."""
    if node.type in _PLAIN_LITERALS:
        return True
    if node.type == "parenthesized_expression" and node.named_child_count == 1:
        inner = node.named_child(0)
        return inner is not None and is_literal(inner)
    if node.type in _PARTS:
        return not any(child.type in _INTERPOLATIONS for child in node.children) and all(
            child.type
            in _PLAIN_LITERALS | _PARTS | {"string_content", "string_start", "string_end"}
            or not child.is_named
            or child.type in {"escape_sequence", "string_fragment", "comment"}
            for child in node.children
        )
    return False


@predicate("arg-not-literal")
def arg_not_literal(context: MatchContext) -> bool:
    """The captured `@arg` is computed or comes from a variable, not a literal."""
    node = context.first("arg")
    return node is not None and not is_literal(node)
