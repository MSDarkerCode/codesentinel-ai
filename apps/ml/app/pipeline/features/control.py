"""Control-flow features 15-19: goto, early returns, unchecked calls, switch without default,
recursion."""

from __future__ import annotations

from tree_sitter import Node

from app.pipeline.features._api import API
from app.pipeline.features._ast import (
    callee,
    declared_name,
    descendants,
    first_child,
    skip_wrappers,
    text,
)
from app.pipeline.features._tables import CALL_NODES, FUNCTION_NODES
from app.pipeline.features._view import UnitView

NAME = "control"
FEATURES = ("n_goto", "n_early_returns", "n_unchecked_calls", "switch_no_default", "is_recursive")

_CONDITION_OWNERS = frozenset(
    {"if_statement", "while_statement", "do_statement", "for_statement", "conditional_expression"}
)
_CHECKED_NODES = frozenset(
    {"identifier", "field_expression", "pointer_expression", "subscript_expression"}
)


def _last_statement(body: Node) -> Node | None:
    for index in range(body.named_child_count - 1, -1, -1):
        child = body.named_child(index)
        if child is not None and child.type != "comment":
            return child
    return None


def _is_early(node: Node, body: Node | None) -> bool:
    """A return that is not the last statement of its nearest enclosing function body."""
    if body is None or node.parent is None or node.parent.id != body.id:
        return True
    last = _last_statement(body)
    return last is None or last.id != node.id


def _has_default(switch: Node) -> bool:
    body = switch.child_by_field_name("body")
    if body is None:
        return True  # a broken switch is not evidence of a missing default
    for child in body.named_children:
        first = first_child(child)
        if child.type == "switch_default" or (
            child.type == "case_statement" and first is not None and first.type == "default"
        ):
            return True
    return False


def _checked_texts(view: UnitView, conditions: list[Node]) -> set[str]:
    texts: set[str] = set()
    for condition in conditions:
        for node in descendants(condition):
            if node.type in _CHECKED_NODES:
                texts.add(text(view.source, node))
    return texts


def _unchecked_target(view: UnitView, call: Node) -> tuple[bool, str | None]:
    """(result is dropped or stored, the variable it is stored in)."""
    outer, parent = skip_wrappers(call)
    if parent is None:
        return False, None
    if parent.type == "expression_statement":
        return True, None
    if parent.type == "init_declarator":
        value = parent.child_by_field_name("value")
        if value is not None and value.id == outer.id:
            return True, declared_name(view.source, parent.child_by_field_name("declarator"))
    if parent.type == "assignment_expression":
        right = parent.child_by_field_name("right")
        operator = parent.child_by_field_name("operator")
        if (
            right is not None
            and right.id == outer.id
            and operator is not None
            and operator.type == "="
        ):
            return True, text(view.source, parent.child_by_field_name("left"))
    return False, None


def compute(view: UnitView) -> dict[str, float]:
    language = view.language
    functions = FUNCTION_NODES[language]
    call_type = CALL_NODES[language]
    short_name = view.name.rsplit(".", 1)[-1] if view.kind != "module" else ""
    goto = early = no_default = recursive = 0
    function_bodies: list[tuple[int, Node | None]] = []  # (end byte, body) of enclosing functions
    conditions: list[Node] = []
    must_check_calls: list[Node] = []
    for node in view.nodes:
        kind = node.type
        while function_bodies and function_bodies[-1][0] <= node.start_byte:
            function_bodies.pop()
        if kind in functions:
            function_bodies.append((node.end_byte, node.child_by_field_name("body")))
        elif kind == "goto_statement":
            goto += 1
        elif kind == "return_statement":
            early += _is_early(node, function_bodies[-1][1] if function_bodies else None)
        elif kind == "switch_statement":
            no_default += not _has_default(node)
        elif kind == call_type:
            target = callee(view.source, node)
            if target is not None:
                if short_name and target.last == short_name:
                    recursive = 1
                if target.bare and target.last in API.must_check:
                    must_check_calls.append(node)
        if kind in _CONDITION_OWNERS:
            condition = node.child_by_field_name("condition")
            if condition is not None:
                conditions.append(condition)
    unchecked = 0
    if must_check_calls:
        checked = _checked_texts(view, conditions)
        for call in must_check_calls:
            stored, name = _unchecked_target(view, call)
            if stored and (name is None or name not in checked):
                unchecked += 1
    return {
        "n_goto": float(goto),
        "n_early_returns": float(early),
        "n_unchecked_calls": float(unchecked),
        "switch_no_default": float(no_default),
        "is_recursive": float(recursive),
    }
