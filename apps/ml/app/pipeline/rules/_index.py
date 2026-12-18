"""A parent index for predicates: `Node.parent` costs O(depth) in tree-sitter, so predicates climb
with this list instead (found in T-MLD-003). Built lazily, once per file, iteratively."""

from __future__ import annotations

from collections.abc import Iterator
from typing import TYPE_CHECKING

from tree_sitter import Node

if TYPE_CHECKING:
    from app.pipeline.parse import Deadline

_DEADLINE_EVERY = 1024


class TreeIndex:
    def __init__(self, root: Node, deadline: Deadline, on_expired: Exception) -> None:
        self.nodes: list[Node] = []
        self.parents: list[int] = []
        self.position: dict[int, int] = {}
        stack: list[tuple[Node, int]] = [(root, -1)]
        while stack:
            node, parent = stack.pop()
            here = len(self.nodes)
            if here % _DEADLINE_EVERY == _DEADLINE_EVERY - 1 and deadline.expired():
                raise on_expired
            self.nodes.append(node)
            self.parents.append(parent)
            self.position[node.id] = here
            stack.extend((child, here) for child in reversed(node.children))

    def parent(self, node: Node) -> Node | None:
        index = self.parents[self.position[node.id]]
        return None if index < 0 else self.nodes[index]

    def ancestors(self, node: Node) -> Iterator[Node]:
        index = self.parents[self.position[node.id]]
        while index >= 0:
            yield self.nodes[index]
            index = self.parents[index]

    def enclosing(self, node: Node, types: frozenset[str]) -> Node | None:
        return next((a for a in self.ancestors(node) if a.type in types), None)
