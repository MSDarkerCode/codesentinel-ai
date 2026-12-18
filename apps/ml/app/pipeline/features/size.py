"""Size features 1-6: loc, sloc, comment_ratio, n_params, n_statements, n_tokens."""

from __future__ import annotations

from tree_sitter import Node

from app.pipeline.features._tables import STATEMENT_EXCLUDED, STATEMENT_EXTRA
from app.pipeline.features._view import UnitView

NAME = "size"
FEATURES = ("loc", "sloc", "comment_ratio", "n_params", "n_statements", "n_tokens")


def _last_row(node: Node) -> int:
    """Last source row a node occupies (a node ending at column 0 stops on the row above)."""
    row, column = node.end_point
    return row - 1 if column == 0 and row > node.start_point.row else row


def _rows(nodes: list[Node], base: int, loc: int) -> set[int]:
    rows: set[int] = set()
    for node in nodes:
        first = max(node.start_point.row - base, 0)
        last = min(_last_row(node) - base, loc - 1)
        rows.update(range(first, last + 1))
    return rows


def _parameter_list(function: Node) -> Node | None:
    node: Node | None = function
    while node is not None:
        found = node.child_by_field_name("parameters") or node.child_by_field_name("parameter")
        if found is not None:
            return found
        node = node.child_by_field_name("declarator")
    return None


def _header_params(view: UnitView, span: tuple[int, int]) -> int:
    """Arguments of a header pair's `(…)`: top-level commas plus one, 0 for `()` and `(void)`."""
    depth = 0
    commas = 0
    inside: list[bytes] = []
    for token in view.tokens:
        if token.start_byte < span[0] or token.end_byte > span[1]:
            continue
        word = view.source[token.start_byte : token.end_byte]
        if word in (b"(", b"[", b"{"):
            depth += 1
            if depth == 1:
                continue
        elif word in (b")", b"]", b"}"):
            depth -= 1
            if depth == 0:
                continue
        elif word == b"," and depth == 1:
            commas += 1
        inside.append(word)
    if not inside or inside == [b"void"]:
        return 0
    return commas + 1


def _n_params(view: UnitView) -> int:
    if view.function is None:
        return 0 if view.header_params is None else _header_params(view, view.header_params)
    parameters = _parameter_list(view.function)
    if parameters is None:
        return 0
    if parameters.type in {"identifier", "parameter"}:  # `x => x`
        return 1
    named = [child for child in parameters.named_children if child.type != "comment"]
    if len(named) == 1 and named[0].type == "parameter_declaration":
        only = named[0]
        if only.named_child_count == 1 and view.source[only.start_byte : only.end_byte] == b"void":
            return 0  # `(void)`
    return len(named)


def _is_statement(view: UnitView, node_type: str) -> bool:
    if node_type in STATEMENT_EXCLUDED:
        return False
    return node_type.endswith("_statement") or node_type in STATEMENT_EXTRA[view.language]


def compute(view: UnitView) -> dict[str, float]:
    chunk = view.source[view.start_byte : view.end_byte].rstrip(b"\r\n")
    loc = chunk.count(b"\n") + 1 if chunk else 0
    base = view.source.count(b"\n", 0, view.start_byte)
    sloc = len(_rows(view.tokens, base, loc))
    comment_rows = len(_rows(view.comments, base, loc))
    return {
        "loc": float(loc),
        "sloc": float(sloc),
        "comment_ratio": comment_rows / loc if loc else 0.0,
        "n_params": float(_n_params(view)),
        "n_statements": float(sum(_is_statement(view, node.type) for node in view.nodes)),
        "n_tokens": float(len(view.tokens)),
    }
