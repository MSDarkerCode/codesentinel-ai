"""Memory features 20-27 (C and C++ only). Heuristics are spelled out in FEATURE_ENGINEERING §3."""

from __future__ import annotations

from itertools import islice

from tree_sitter import Node

from app.pipeline.features._ast import (
    callee,
    declared_name,
    descendants,
    text,
    unwrap,
)
from app.pipeline.features._tables import FUNCTION_NODES
from app.pipeline.features._view import UnitView

NAME = "memory"
FEATURES = (
    "n_ptr_arith",
    "n_array_index",
    "n_index_unchecked",
    "n_alloc",
    "n_free",
    "alloc_free_delta",
    "n_sizeof_ptr",
    "n_casts",
)

_ALLOC = frozenset({"malloc", "calloc", "realloc"})
_NAMED_CASTS = frozenset({"static_cast", "dynamic_cast", "reinterpret_cast", "const_cast"})
_CONDITION_OWNERS = frozenset(
    {"if_statement", "while_statement", "do_statement", "for_statement", "conditional_expression"}
)


def _index_node(subscript: Node) -> Node | None:
    """C spells the index `index`, C++ `indices` (a `subscript_argument_list`)."""
    return subscript.child_by_field_name("index") or subscript.child_by_field_name("indices")


#: Heuristic bounds of rows 22 (part of the v1 definition): an index or a condition is read for at
#: most this many nodes, and a subscript looks at most this many enclosing nodes up. They keep the
#: work linear on deeply nested input.
MAX_SCANNED_NODES = 256
MAX_ENCLOSING = 64


def _identifiers(source: bytes, root: Node) -> frozenset[str]:
    return frozenset(
        text(source, n)
        for n in islice(descendants(root), MAX_SCANNED_NODES)
        if n.type == "identifier"
    )


def _is_pointer_name(node: Node, names: set[str], source: bytes) -> bool:
    node = unwrap(node)
    return node.type == "identifier" and text(source, node) in names


def compute(view: UnitView) -> dict[str, float]:
    source = view.source
    pointers: set[str] = set()  # declared with `*`
    arrays: set[str] = set()  # declared with `[]`
    bases: set[str] = set()  # used as `x[...]`
    subscripts: list[int] = []
    arithmetic: list[Node] = []
    alloc = free = casts = 0
    sizeofs: list[Node] = []
    for index, node in enumerate(view.nodes):
        kind = node.type
        if kind in {"pointer_declarator", "array_declarator"}:
            name = declared_name(source, node)
            if name is not None:
                (pointers if kind == "pointer_declarator" else arrays).add(name)
        elif kind in {"subscript_expression", "subscript"}:  # `subscript` is Python
            subscripts.append(index)
            base = node.child_by_field_name("argument")
            if base is not None and base.type == "identifier":
                bases.add(text(source, base))
        elif kind in {"binary_expression", "update_expression", "assignment_expression"}:
            arithmetic.append(node)
        elif kind == "sizeof_expression":
            sizeofs.append(node)
        elif kind == "cast_expression":
            casts += 1
        elif kind == "new_expression":
            alloc += 1
        elif kind == "delete_expression":
            free += 1
        elif kind == "call_expression":
            target = callee(source, node)
            if target is not None and target.bare:
                alloc += target.last in _ALLOC
                free += target.last == "free"
                casts += target.last in _NAMED_CASTS
    address_like = pointers | arrays | bases
    ptr_arith = 0
    for node in arithmetic:
        operator = node.child_by_field_name("operator")
        if node.type == "update_expression":
            operand = node.child_by_field_name("argument")
            ptr_arith += operand is not None and _is_pointer_name(operand, address_like, source)
        elif operator is not None and (
            (node.type == "binary_expression" and operator.type in {"+", "-"})
            or (node.type == "assignment_expression" and operator.type in {"+=", "-="})
        ):
            sides = [node.child_by_field_name("left")]
            if node.type == "binary_expression":
                sides.append(node.child_by_field_name("right"))
            ptr_arith += any(
                side is not None and _is_pointer_name(side, address_like, source) for side in sides
            )
    sizeof_ptr = 0
    for node in sizeofs:
        operand = node.child_by_field_name("value")
        sizeof_ptr += operand is not None and _is_pointer_name(operand, pointers, source)
    unchecked = _unchecked_indexes(view, subscripts)
    return {
        "n_ptr_arith": float(ptr_arith),
        "n_array_index": float(len(subscripts)),
        "n_index_unchecked": float(unchecked),
        "n_alloc": float(alloc),
        "n_free": float(free),
        "alloc_free_delta": float(alloc - free),
        "n_sizeof_ptr": float(sizeof_ptr),
        "n_casts": float(casts),
    }


def _unchecked_indexes(view: UnitView, subscripts: list[int]) -> int:
    """Subscripts whose index names a variable that no enclosing condition mentions."""
    functions = FUNCTION_NODES[view.language]
    condition_ids: dict[int, frozenset[str]] = {}
    count = 0
    for position in subscripts:
        view.check()
        index = _index_node(view.nodes[position])
        if index is None:
            continue
        index_ids = _identifiers(view.source, index)
        if not index_ids:
            continue
        checked = False
        owner_index = view.parents[position]
        for _ in range(MAX_ENCLOSING):
            if owner_index < 0:
                break
            owner = view.nodes[owner_index]
            if owner.type in functions:
                break
            if owner.type in _CONDITION_OWNERS:
                condition = owner.child_by_field_name("condition")
                if condition is not None:
                    if condition.id not in condition_ids:
                        condition_ids[condition.id] = _identifiers(view.source, condition)
                    if index_ids & condition_ids[condition.id]:
                        checked = True
                        break
            owner_index = view.parents[owner_index]
        count += not checked
    return count
