"""CodeBERT input: model text and token windows (DATA_PREPROCESSING §7, CODEBERT_SPECIFICATION §3).

Pure Python with no tokenizer dependency. Training (`ml-research/data/tokens.py`) and serving call
the same two functions, so the model sees the same text in both (AR-1, MLT-07).

* `model_text` takes a unit's source, drops comments (and a Python docstring), replaces the body of
  a nested unit with a one-line stub, and collapses every whitespace run to one space (CodeXGLUE
  style). Nothing left means the unit is not scored by CodeBERT (`EMPTY_AFTER_CLEANING`).
* `windows` cuts the token ids of one unit into 510-token windows with stride 256, at most 8.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

from tree_sitter import Node

from app.pipeline.parse import Parsed
from app.pipeline.segment import Unit

EMPTY_AFTER_CLEANING: Final = "EMPTY_AFTER_CLEANING"
#: Replaces the body of a unit nested inside the unit being scored.
CHILD_STUB: Final = "..."

#: RoBERTa special token ids of `microsoft/codebert-base` (checked against the tokenizer at build).
CLS_ID: Final = 0
PAD_ID: Final = 1
SEP_ID: Final = 2

WINDOW_SIZE: Final = 510
WINDOW_STRIDE: Final = 256
MAX_WINDOWS: Final = 8

_PYTHON_DOCSTRING_PARENTS: Final = frozenset({"function_definition", "class_definition"})


def _overlaps(node: Node, start: int, end: int) -> bool:
    return node.start_byte < end and node.end_byte > start


def _docstring(block: Node) -> Node | None:
    """The string expression that opens a Python block, when there is one."""
    first = next((c for c in block.named_children if c.type != "comment"), None)
    if first is None or first.type != "expression_statement":
        return None
    inner = first.named_children
    if len(inner) == 1 and inner[0].type in {"string", "concatenated_string"}:
        return first
    return None


def _removals(parsed: Parsed, start: int, end: int) -> list[tuple[int, int]]:
    """Byte ranges of comments and Python docstrings that lie inside `[start, end)`."""
    found: list[tuple[int, int]] = []
    stack: list[Node] = [parsed.root]
    while stack:
        node = stack.pop()
        if not _overlaps(node, start, end):
            continue
        if node.type == "comment":
            found.append((max(node.start_byte, start), min(node.end_byte, end)))
            continue
        if (
            parsed.language == "python"
            and node.type == "block"
            and node.parent is not None
            and node.parent.type in _PYTHON_DOCSTRING_PARENTS
        ):
            doc = _docstring(node)
            if doc is not None and doc.start_byte >= start and doc.end_byte <= end:
                found.append((doc.start_byte, doc.end_byte))
        stack.extend(node.children)
    return found


def _stubs(unit: Unit, units: Sequence[Unit]) -> list[tuple[int, int]]:
    """Ranges of the outermost units nested inside `unit`; a module keeps its own top-level code."""
    inside = sorted(
        (
            (other.start_byte, other.end_byte)
            for other in units
            if other.id != unit.id
            and other.kind != "module"
            and other.start_byte >= unit.start_byte
            and other.end_byte <= unit.end_byte
            and (other.start_byte, other.end_byte) != (unit.start_byte, unit.end_byte)
        ),
        key=lambda r: (r[0], -r[1]),
    )
    outer: list[tuple[int, int]] = []
    for start, end in inside:
        if outer and start < outer[-1][1]:
            continue
        outer.append((start, end))
    return outer if unit.kind != "module" else []


def model_text(parsed: Parsed, unit: Unit, units: Sequence[Unit] = ()) -> str | None:
    """The CodeBERT input text of `unit`, or `None` when nothing is left after cleaning."""
    edits = [(s, e, " ") for s, e in _removals(parsed, unit.start_byte, unit.end_byte)]
    edits += [(s, e, f" {CHILD_STUB} ") for s, e in _stubs(unit, units)]
    edits.sort()
    pieces: list[str] = []
    cursor = unit.start_byte
    source = parsed.source
    for start, end, replacement in edits:
        if start < cursor:  # inside an earlier edit (a comment within a stubbed child)
            cursor = max(cursor, end)
            continue
        pieces.append(source[cursor:start].decode("utf-8", "replace"))
        pieces.append(replacement)
        cursor = end
    pieces.append(source[cursor : unit.end_byte].decode("utf-8", "replace"))
    text = " ".join("".join(pieces).split())
    return text or None


def window_starts(
    length: int, size: int = WINDOW_SIZE, stride: int = WINDOW_STRIDE, cap: int = MAX_WINDOWS
) -> tuple[list[int], bool]:
    """Start offsets of the windows and whether the cap cut some off (`windows_truncated`)."""
    if length <= 0:
        return [], False
    if length <= size:
        return [0], False
    starts = list(range(0, length - size + 1, stride))
    if starts[-1] + size < length:
        starts.append(length - size)  # the last window ends at the final token
    return starts[:cap], len(starts) > cap


def windows(
    ids: Sequence[int],
    size: int = WINDOW_SIZE,
    stride: int = WINDOW_STRIDE,
    cap: int = MAX_WINDOWS,
) -> list[list[int]]:
    """Token windows without special tokens. An empty input gives no window."""
    starts, _ = window_starts(len(ids), size, stride, cap)
    return [list(ids[s : s + size]) for s in starts]


def with_special_tokens(window: Sequence[int]) -> list[int]:
    """`<s>` + window + `</s>`."""
    return [CLS_ID, *window, SEP_ID]
