"""The input of the extractors: one unit of a parsed file, walked once.

`UnitContext` is what callers build (from a `Prepared` or from a parse and a `Unit`);
`UnitView` is the single pre-order walk of that unit that every extractor reads, so no extractor
walks the tree again. The walk is iterative and checks the request `Deadline` (UCH-7); no source
text is put in an error (UCH-3).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from tree_sitter import Node

from app.pipeline.errors import PipelineError
from app.pipeline.features._tables import ATOMIC, FUNCTION_NODES
from app.pipeline.parse import Deadline, Language, Parsed

Severity = Literal["low", "medium", "high", "critical"]
RuleKind = Literal["security", "bug", "quality"]
UnitKind = Literal["function", "method", "module"]

_DEADLINE_EVERY = 1024


@dataclass(frozen=True, slots=True)
class RuleHit:
    """A fast-rule hit (T-MLS-003). Only `security` and `bug` hits feed features 42-45."""

    severity: Severity
    kind: RuleKind
    start_byte: int
    end_byte: int


@dataclass(frozen=True, slots=True)
class UnitContext:
    """One unit to extract: the parse, its byte range, name and kind, and the rule hits."""

    parsed: Parsed
    start_byte: int
    end_byte: int
    name: str = ""
    kind: UnitKind = "function"
    rule_hits: tuple[RuleHit, ...] = ()

    @property
    def language(self) -> Language:
        return self.parsed.language


@dataclass(slots=True)
class UnitView:
    language: Language
    source: bytes
    start_byte: int
    end_byte: int
    name: str
    kind: UnitKind
    rule_hits: tuple[RuleHit, ...]
    #: Pre-order nodes that lie entirely inside the unit (comments and string insides included).
    nodes: list[Node]
    #: `parents[i]` is the index in `nodes` of the parent of `nodes[i]`, -1 at the unit root.
    #: `Node.parent` costs O(depth) in tree-sitter, so extractors climb with this list instead.
    parents: list[int]
    #: Non-comment leaf tokens; a string or character literal is one token (as in `normalize`).
    tokens: list[Node]
    comments: list[Node]
    #: The outermost function node of a function or method unit, `None` for a module unit.
    function: Node | None
    deadline: Deadline

    def check(self) -> None:
        """Raise the typed timeout when the budget is spent; long extractor loops call this."""
        if self.deadline.expired():
            raise _timeout()


def _timeout() -> PipelineError:
    return PipelineError("PARSE_ERROR", "TIMEOUT", stage="features")


def build_view(context: UnitContext, deadline: Deadline) -> UnitView:
    parsed = context.parsed
    start, end = context.start_byte, context.end_byte
    function_types = FUNCTION_NODES[parsed.language]
    nodes: list[Node] = []
    parents: list[int] = []
    tokens: list[Node] = []
    comments: list[Node] = []
    function: Node | None = None
    atomic_end = -1
    visited = 0
    stack: list[tuple[Node, int]] = [(parsed.root, -1)]
    while stack:
        node, parent = stack.pop()
        if node.end_byte <= start or node.start_byte >= end:
            continue
        visited += 1
        if visited % _DEADLINE_EVERY == 0 and deadline.expired():
            raise _timeout()
        inside = node.start_byte >= start and node.end_byte <= end
        here = -1
        if inside:
            here = len(nodes)
            nodes.append(node)
            parents.append(parent)
            if node.type == "comment":
                comments.append(node)
                continue
            if function is None and context.kind != "module" and node.type in function_types:
                function = node
            if node.start_byte >= atomic_end and (node.type in ATOMIC or node.child_count == 0):
                if not node.is_missing:
                    tokens.append(node)
                if node.type in ATOMIC:
                    atomic_end = node.end_byte
        stack.extend((child, here) for child in reversed(node.children))
    return UnitView(
        parsed.language,
        parsed.source,
        start,
        end,
        context.name,
        context.kind,
        context.rule_hits,
        nodes,
        parents,
        tokens,
        comments,
        function,
        deadline,
    )
