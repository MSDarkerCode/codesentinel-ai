"""Stage 4: split a parsed file into scoring units (DATA_PREPROCESSING §5, FR-ML-01).

One iterative walk over the tree keeps a context (class scope and innermost unit) per node, so a
deeply nested input cannot raise `RecursionError` (UCH-7). Unit names are identifiers taken from
the tree; they are returned to the caller but never logged or put in an error.

CLI for a quick look: `python -m app.pipeline.segment --file sample.py`.
"""

from __future__ import annotations

import argparse
import json
from bisect import bisect_left
from dataclasses import asdict, dataclass
from typing import Literal

from tree_sitter import Node

from app.pipeline.parse import Language, Parsed

MAX_MODEL_UNITS = 500
MIN_STATEMENTS = 2
MODULE_MIN_STATEMENTS = 3

UnscoredReason = Literal["TOO_SMALL", "UNIT_CAP"]

_DECLARATIONS = frozenset(
    {"declaration", "lexical_declaration", "variable_declaration", "field_definition"}
)
_DECLARATOR_WRAPPERS = frozenset(
    {
        "function_declarator",
        "pointer_declarator",
        "reference_declarator",
        "parenthesized_declarator",
        "array_declarator",
    }
)
_CLASS_SCOPES: dict[Language, frozenset[str]] = {
    "c": frozenset(),
    "cpp": frozenset({"class_specifier", "struct_specifier"}),
    "python": frozenset({"class_definition"}),
    "javascript": frozenset({"class_declaration", "class"}),
}
_FUNCTION_NODES: dict[Language, frozenset[str]] = {
    "c": frozenset({"function_definition"}),
    "cpp": frozenset({"function_definition", "lambda_expression"}),
    "python": frozenset({"function_definition"}),
    "javascript": frozenset(
        {
            "function_declaration",
            "generator_function_declaration",
            "method_definition",
            "function_expression",
            "generator_function",
            "arrow_function",
        }
    ),
}
#: Top-level nodes that are not counted as module statements.
_MODULE_SKIP_PREFIXES = ("preproc_",)
_MODULE_SKIP = frozenset(
    {"comment", "import_statement", "import_from_statement", "future_import_statement"}
)


@dataclass(frozen=True, slots=True)
class Unit:
    """One scoring unit. Lines are 1-based and inclusive."""

    id: str
    name: str
    kind: Literal["function", "method", "module"]
    start_line: int
    end_line: int
    start_byte: int
    end_byte: int
    parent_id: str | None
    statements: int
    scored: bool
    unscored_reason: UnscoredReason | None


@dataclass(frozen=True, slots=True)
class Segmentation:
    units: tuple[Unit, ...]
    units_truncated: bool


@dataclass(slots=True)
class _Draft:
    name: str
    kind: Literal["function", "method", "module"]
    node_start: Node
    node_end: Node
    parent: int | None
    statements: int = 0


def _text(node: Node | None, source: bytes) -> str:
    return (
        "" if node is None else source[node.start_byte : node.end_byte].decode("utf-8", "replace")
    )


def _declarator_name(node: Node | None, source: bytes) -> str:
    """Walk a C/C++ declarator chain down to the name; `A::g` becomes `A.g`."""
    while node is not None and node.type in _DECLARATOR_WRAPPERS:
        inner = node.child_by_field_name("declarator")
        if inner is None and node.type == "parenthesized_declarator":
            # `MACRO(name) { ... }`: the name sits directly inside the parentheses.
            inner = next((c for c in node.named_children if c.type != "comment"), None)
        node = inner
    return _text(node, source).replace("::", ".")


def _assigned_name(node: Node, source: bytes) -> str:
    """Name of the variable, property or field a JS function expression is assigned to."""
    parent = node.parent
    if parent is None:
        return ""
    if parent.type == "variable_declarator" and parent.child_by_field_name("value") == node:
        return _text(parent.child_by_field_name("name"), source)
    if parent.type == "pair" and parent.child_by_field_name("value") == node:
        return _text(parent.child_by_field_name("key"), source)
    if parent.type == "field_definition" and parent.child_by_field_name("value") == node:
        return _text(parent.child_by_field_name("property"), source)
    if parent.type == "assignment_expression" and parent.child_by_field_name("right") == node:
        left = parent.child_by_field_name("left")
        if left is not None and left.type == "member_expression":
            left = left.child_by_field_name("property")
        return _text(left, source)
    return ""


def _unit_name(language: Language, node: Node, source: bytes) -> str:
    """Identifier of a function node, or "" when it is not a unit (anonymous callback)."""
    if language in ("c", "cpp"):
        if node.type == "lambda_expression":
            parent = node.parent
            if parent is not None and parent.type == "init_declarator":
                return _declarator_name(parent.child_by_field_name("declarator"), source)
            return ""
        return _declarator_name(node.child_by_field_name("declarator"), source)
    if node.type in ("function_expression", "generator_function", "arrow_function"):
        own = _text(node.child_by_field_name("name"), source)
        return own or _assigned_name(node, source)
    return _text(node.child_by_field_name("name"), source)


def _call_name(call: Node, source: bytes) -> str:
    """Name of a header written as a call: `name(args)` or `MACRO(name)(args)`."""
    target = call.child_by_field_name("function")
    if target is None:
        return ""
    if target.type == "call_expression":  # MACRO(name)(args): the macro argument is the name
        arguments = target.child_by_field_name("arguments")
        first = arguments.named_child(0) if arguments is not None else None
        if first is not None and first.type in {"identifier", "type_identifier"}:
            return _text(first, source)
        return _call_name(target, source)
    return _text(target, source) if target.type == "identifier" else ""


def _header_name(header: Node, source: bytes) -> str:
    if header.type == "macro_type_specifier":
        return _text(header.child_by_field_name("name") or header.named_child(0), source)
    call = header.named_child(0)
    if call is None or call.type != "call_expression":
        return ""
    # A real statement ends in `;`. Here the parser had to invent it (a MISSING node), which means
    # the text is a header followed by a block, not a call: `name(args) { ... }`.
    terminator = header.children[-1]
    if terminator.type == ";" and not terminator.is_missing:
        return ""
    return _call_name(call, source)


def _header_pairs(root: Node, source: bytes) -> dict[int, Node]:
    """Top-level C/C++ `header { body }` pairs the grammar could not read as a function.

    Macro-wrapped or type-less headers (`FUNC(name)(args) {`, `name(args) {`) parse as a call or a
    macro type followed by a separate block. Maps the header node id to its block.
    """
    pairs: dict[int, Node] = {}
    previous: Node | None = None
    for child in root.children:
        if child.type == "comment" or (child.type == ";" and child.is_missing):
            continue
        if (
            previous is not None
            and child.type == "compound_statement"
            and previous.type in {"expression_statement", "macro_type_specifier"}
            and _header_name(previous, source)
        ):
            pairs[previous.id] = child
        previous = child
    return pairs


def _scope_name(node: Node, source: bytes) -> str:
    return _text(node.child_by_field_name("name"), source)


def _is_statement(node: Node) -> bool:
    """A statement or declaration; the braces of a block are not a statement of their own."""
    if node.type == "compound_statement":
        return False
    return node.type.endswith("statement") or node.type in _DECLARATIONS


def _is_prototype(node: Node) -> bool:
    """A C/C++ function declaration without a body: not code, so it is not a module statement."""
    declarator = node.child_by_field_name("declarator") if node.type == "declaration" else None
    return declarator is not None and declarator.type == "function_declarator"


def segment(parsed: Parsed) -> Segmentation:
    language, source, root = parsed.language, parsed.source, parsed.root
    class_scopes = _CLASS_SCOPES[language]
    function_nodes = _FUNCTION_NODES[language]
    drafts: list[_Draft] = []
    # Stack of (node, class scope chain, innermost unit index). Children are pushed reversed so
    # units come out in source order.
    stack: list[tuple[Node, tuple[str, ...], int | None]] = [(root, (), None)]
    pairs = _header_pairs(root, source) if language in ("c", "cpp") else {}
    body_owner: dict[int, int] = {}  # id of a header's block -> index of its draft
    while stack:
        node, scope, owner = stack.pop()
        kind_scope = scope
        current = owner
        if node.id in pairs:
            drafts.append(
                _Draft(_header_name(node, source), "function", node, pairs[node.id], owner)
            )
            body_owner[pairs[node.id].id] = len(drafts) - 1
            for child in reversed(node.children):
                stack.append((child, kind_scope, owner))
            continue  # the header is not a statement of the unit
        if node.id in body_owner:
            current = body_owner[node.id]
        elif node.type in function_nodes:
            name = _unit_name(language, node, source)
            if name:
                kind: Literal["function", "method"] = (
                    "method" if scope or (language == "cpp" and "." in name) else "function"
                )
                full = f"{scope[-1]}.{name}" if scope and "." not in name else name
                first = node
                wrapper = node.parent
                if wrapper is not None and wrapper.type == "decorated_definition":
                    first = wrapper
                drafts.append(_Draft(full, kind, first, node, owner))
                current = len(drafts) - 1
                if node.type == "arrow_function":
                    body = node.child_by_field_name("body")
                    if body is not None and body.type != "statement_block":
                        drafts[current].statements += 1
                kind_scope = ()  # code inside a function is not directly in the class
        elif node.type in class_scopes:
            name = _scope_name(node, source)
            if name:
                kind_scope = (*scope, name)
        if _is_statement(node) and current is not None:
            drafts[current].statements += 1
        for child in reversed(node.children):
            stack.append((child, kind_scope, current))

    # A nested unit's statements also belong to its parent. Parents precede children.
    for index in range(len(drafts) - 1, -1, -1):
        parent = drafts[index].parent
        if parent is not None:
            drafts[parent].statements += drafts[index].statements

    units = _finalise(drafts)
    module = _module_unit(root, units)
    if module is not None:
        units.append(module)
    return _apply_limits(units)


def _line_id(start: int, end: int, used: set[str]) -> str:
    base = f"u_{start}-{end}"
    candidate, n = base, 2
    while candidate in used:
        candidate = f"{base}_{n}"
        n += 1
    used.add(candidate)
    return candidate


def _finalise(drafts: list[_Draft]) -> list[Unit]:
    used: set[str] = set()
    ids: list[str] = []
    units: list[Unit] = []
    for d in drafts:
        start = d.node_start.start_point.row + 1
        end = d.node_end.end_point.row + 1
        uid = _line_id(start, end, used)
        ids.append(uid)
        units.append(
            Unit(
                id=uid,
                name=d.name,
                kind=d.kind,
                start_line=start,
                end_line=end,
                start_byte=d.node_start.start_byte,
                end_byte=d.node_end.end_byte,
                parent_id=None if d.parent is None else ids[d.parent],
                statements=d.statements,
                scored=True,
                unscored_reason=None,
            )
        )
    return units


def _module_unit(root: Node, units: list[Unit]) -> Unit | None:
    """Top-level code outside every unit, when there are at least three statements of it."""
    starts = sorted(u.start_byte for u in units)
    counted: list[Node] = []
    statements = 0
    for child in root.children:
        if child.type in _MODULE_SKIP or child.type.startswith(_MODULE_SKIP_PREFIXES):
            continue
        at = bisect_left(starts, child.start_byte)
        if at < len(starts) and starts[at] < child.end_byte:
            continue  # contains a unit: the unit, not the module, owns it
        if _is_statement(child) and not _is_prototype(child):
            counted.append(child)
            statements += 1
    if statements < MODULE_MIN_STATEMENTS:
        return None
    first, last = counted[0], counted[-1]
    start, end = first.start_point.row + 1, last.end_point.row + 1
    used = {u.id for u in units}
    return Unit(
        id=_line_id(start, end, used),
        name="<module>",
        kind="module",
        start_line=start,
        end_line=end,
        start_byte=first.start_byte,
        end_byte=last.end_byte,
        parent_id=None,
        statements=statements,
        scored=True,
        unscored_reason=None,
    )


def _apply_limits(units: list[Unit]) -> Segmentation:
    marked: dict[str, UnscoredReason] = {
        u.id: "TOO_SMALL" for u in units if u.statements < MIN_STATEMENTS
    }
    candidates = [u for u in units if u.id not in marked]
    truncated = len(candidates) > MAX_MODEL_UNITS
    if truncated:
        largest = sorted(
            candidates, key=lambda u: (-u.statements, -(u.end_byte - u.start_byte), u.start_byte)
        )
        for u in largest[MAX_MODEL_UNITS:]:
            marked[u.id] = "UNIT_CAP"
    out = tuple(
        Unit(**{**asdict(u), "scored": u.id not in marked, "unscored_reason": marked.get(u.id)})
        for u in units
    )
    return Segmentation(out, truncated)


def _main() -> None:
    from app.pipeline import prepare

    parser = argparse.ArgumentParser(description="Segment a source file into units.")
    parser.add_argument("--file", required=True)
    parser.add_argument("--language", default=None)
    args = parser.parse_args()
    with open(args.file, encoding="utf-8") as handle:
        text = handle.read()
    result = prepare(text, args.language, args.file)
    print(json.dumps([asdict(u) for u in result.segmentation.units], indent=2))


if __name__ == "__main__":
    _main()
