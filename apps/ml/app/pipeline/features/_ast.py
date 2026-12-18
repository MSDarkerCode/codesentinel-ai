"""Small tree helpers shared by the extractors. All iterative (UCH-7)."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass

from tree_sitter import Node

from app.pipeline.features._tables import CALL_NODES
from app.pipeline.parse import Language

_WRAPPERS = frozenset({"parenthesized_expression", "cast_expression"})


def text(source: bytes, node: Node | None) -> str:
    return (
        "" if node is None else source[node.start_byte : node.end_byte].decode("utf-8", "replace")
    )


def descendants(node: Node) -> Iterator[Node]:
    """`node` and everything under it, in document order."""
    stack = [node]
    while stack:
        current = stack.pop()
        yield current
        stack.extend(reversed(current.children))


def ancestors(node: Node) -> Iterator[Node]:
    parent = node.parent
    while parent is not None:
        yield parent
        parent = parent.parent


def named_args(call: Node) -> list[Node]:
    """Named children of a call's argument list, comments excluded."""
    arguments = call.child_by_field_name("arguments")
    if arguments is None:
        return []
    return [child for child in arguments.named_children if child.type != "comment"]


def first_child(node: Node) -> Node | None:
    return node.child(0) if node.child_count else None


def unwrap(node: Node) -> Node:
    """Strip parentheses (`(p)` is `p`)."""
    while node.type == "parenthesized_expression" and node.named_child_count == 1:
        node = node.named_child(0)
    return node


def declared_name(source: bytes, node: Node | None) -> str | None:
    """Name declared by a C/C++ declarator chain of pointers, arrays and parentheses.

    `None` when the chain ends in anything but a plain identifier (a function, a member).
    """
    while node is not None and node.type in {
        "pointer_declarator",
        "array_declarator",
        "parenthesized_declarator",
        "reference_declarator",
        "init_declarator",
    }:
        inner = node.child_by_field_name("declarator")
        node = inner if inner is not None else node.named_child(0)
    if node is not None and node.type == "identifier":
        return text(source, node)
    return None


def skip_wrappers(node: Node) -> tuple[Node, Node | None]:
    """Climb out of parentheses and casts: (outermost wrapper, its parent)."""
    parent = node.parent
    while parent is not None and parent.type in _WRAPPERS:
        node = parent
        parent = parent.parent
    return node, parent


@dataclass(frozen=True, slots=True)
class Callee:
    """What a call invokes, reduced to names.

    `last` is the final name (`system` for `os.system`); `qual` the last two names joined by a dot
    (`os.system`, empty when the receiver is not a plain name); `bare` is true when there is no
    receiver at all (`eval(x)`, `std::malloc(n)`).
    """

    last: str
    qual: str
    bare: bool


def _receiver(source: bytes, node: Node | None) -> str:
    if node is None:
        return ""
    if node.type in {"identifier", "this", "self"}:
        return text(source, node)
    last = node.child_by_field_name("attribute") or node.child_by_field_name("property")
    if node.type in {"attribute", "member_expression", "field_expression"} and last is not None:
        return text(source, last)
    return ""


def callee(source: bytes, call: Node) -> Callee | None:
    target = call.child_by_field_name("function")
    if target is None:
        return None
    kind = target.type
    if kind == "identifier":
        name = text(source, target)
        return Callee(name, "", True)
    if kind == "qualified_identifier":
        name = text(source, target.child_by_field_name("name"))
        return Callee(name, "", True) if name else None
    if kind == "template_function":
        name = text(source, target.child_by_field_name("name"))
        return Callee(name, "", True) if name else None
    if kind in {"attribute", "member_expression", "field_expression"}:
        last_node = (
            target.child_by_field_name("attribute")
            or target.child_by_field_name("property")
            or target.child_by_field_name("field")
        )
        name = text(source, last_node)
        if not name:
            return None
        receiver = _receiver(
            source, target.child_by_field_name("object") or target.child_by_field_name("argument")
        )
        return Callee(name, f"{receiver}.{name}" if receiver else "", False)
    return None


def calls(language: Language, nodes: list[Node]) -> Iterator[Node]:
    kind = CALL_NODES[language]
    return (node for node in nodes if node.type == kind)
