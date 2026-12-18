"""Complexity features 7-14.

Cyclomatic complexity and nesting come from the tree-sitter tree alone (owner decision on
T-MLD-003: no lizard), with one definition for every unit whether or not it is a recognised
function: `cyclomatic = 1 + decision points`, `max_nesting = deepest stack of control structures`.
Halstead counts come from the unit's leaf tokens.
"""

from __future__ import annotations

import math

from tree_sitter import Node

from app.pipeline.features._ast import first_child
from app.pipeline.features._tables import (
    BRANCHES,
    DECISIONS,
    HALSTEAD_DELIMITERS,
    LOGICAL_OPERATORS,
    LOOPS,
    NESTING,
    OPERAND_TYPES,
)
from app.pipeline.features._view import UnitView

NAME = "complexity"
FEATURES = (
    "cyclomatic",
    "max_nesting",
    "n_branches",
    "n_loops",
    "halstead_volume",
    "halstead_difficulty",
    "halstead_effort",
    "n_returns",
)


def _is_case(node: Node) -> bool:
    """A `case` label of a C/C++ switch (the `default` label is not a decision)."""
    first = first_child(node)
    return node.type == "case_statement" and first is not None and first.type == "case"


def _is_else_if(view: UnitView, index: int) -> bool:
    """An `if` directly under an `else` continues the `if` above it, so it adds no level."""
    parent = view.parents[index]
    return parent >= 0 and view.nodes[parent].type == "else_clause"


def _is_logical(view: UnitView, node: Node) -> bool:
    if node.type != "binary_expression":
        return False
    operator = node.child_by_field_name("operator")
    return operator is not None and operator.type in LOGICAL_OPERATORS[view.language]


def _halstead(view: UnitView) -> tuple[float, float, float]:
    operand_types = OPERAND_TYPES[view.language]
    delimiters = HALSTEAD_DELIMITERS[view.language]
    operators: dict[bytes, int] = {}
    operands: dict[bytes, int] = {}
    for token in view.tokens:
        raw = view.source[token.start_byte : token.end_byte]
        is_operand = token.is_named and (
            token.type in operand_types or token.type.endswith("identifier")
        )
        if is_operand:
            operands[raw] = operands.get(raw, 0) + 1
        elif token.is_named or raw.decode("utf-8", "replace") not in delimiters:
            operators[raw] = operators.get(raw, 0) + 1
    n1, n2 = len(operators), len(operands)
    total = sum(operators.values()) + sum(operands.values())
    distinct = n1 + n2
    volume = total * math.log2(distinct) if distinct > 1 else 0.0
    difficulty = (n1 / 2) * (sum(operands.values()) / n2) if n2 else 0.0
    return volume, difficulty, difficulty * volume


def compute(view: UnitView) -> dict[str, float]:
    decisions = DECISIONS[view.language]
    branches = BRANCHES[view.language]
    loops = LOOPS[view.language]
    nesting = NESTING[view.language]
    n_decisions = n_branches = n_loops = n_returns = 0
    max_nesting = 0
    open_controls: list[int] = []  # end bytes of the control structures around the current node
    for index, node in enumerate(view.nodes):
        kind = node.type
        while open_controls and open_controls[-1] <= node.start_byte:
            open_controls.pop()
        if kind in nesting and not (kind == "if_statement" and _is_else_if(view, index)):
            open_controls.append(node.end_byte)
            max_nesting = max(max_nesting, len(open_controls))
        case = _is_case(node)
        if kind in decisions or case or _is_logical(view, node):
            n_decisions += 1
        if kind in branches or case:
            n_branches += 1
        if kind in loops:
            n_loops += 1
        if kind == "return_statement":
            n_returns += 1
    volume, difficulty, effort = _halstead(view)
    return {
        "cyclomatic": float(1 + n_decisions),
        "max_nesting": float(max_nesting),
        "n_branches": float(n_branches),
        "n_loops": float(n_loops),
        "halstead_volume": volume,
        "halstead_difficulty": difficulty,
        "halstead_effort": effort,
        "n_returns": float(n_returns),
    }
