"""Stage 3: parse with tree-sitter (DATA_PREPROCESSING §4).

Grammars are four pinned PyPI wheels (tree-sitter-c, -cpp, -python, -javascript) on py-tree-sitter
0.27: installed offline, nothing is downloaded at runtime. Source code is parsed, never executed
(UCH-1).
The parse time cap uses `progress_callback` (py-tree-sitter 0.27 has no `timeout_micros`). Nothing
here recurses over the tree, so a deeply nested input cannot raise `RecursionError` (UCH-7).
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from importlib.metadata import version
from typing import Literal

import tree_sitter_c
import tree_sitter_cpp
import tree_sitter_javascript
import tree_sitter_python
from tree_sitter import Language as TSLanguage
from tree_sitter import Node, Parser, Tree

from app.pipeline.errors import PipelineError
from app.pipeline.sanitize import CleanSource

Language = Literal["c", "cpp", "python", "javascript"]
SUPPORTED_LANGUAGES: tuple[Language, ...] = ("c", "cpp", "python", "javascript")

PARSE_TIMEOUT_SECONDS = 2.0
#: Error nodes may cover at most this share of the source bytes (DATA_PREPROCESSING §4).
MAX_ERROR_COVERAGE = 0.30
_READ_CHUNK = 64 * 1024

_GRAMMAR_DISTRIBUTIONS = (
    "tree-sitter",
    "tree-sitter-c",
    "tree-sitter-cpp",
    "tree-sitter-python",
    "tree-sitter-javascript",
)

_LANGUAGE_CAPSULES: dict[Language, Callable[[], object]] = {
    "c": tree_sitter_c.language,
    "cpp": tree_sitter_cpp.language,
    "python": tree_sitter_python.language,
    "javascript": tree_sitter_javascript.language,
}


def grammar_versions() -> dict[str, str]:
    """Installed versions of the parser and the four grammars (manifest `pipeline.grammars`).

    They affect segmentation and features, so a model set records the versions it was trained with.
    """
    return {name: version(name) for name in _GRAMMAR_DISTRIBUTIONS}


class Deadline:
    """A time budget on an injectable clock, shared by every parse of one request."""

    def __init__(
        self, seconds: float = PARSE_TIMEOUT_SECONDS, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self._clock = clock
        self._end = clock() + seconds

    def expired(self) -> bool:
        return self._clock() >= self._end


_local = threading.local()


def _parser(language: Language) -> Parser:
    """One parser per language per thread: a `Parser` is not safe to share between threads."""
    parsers: dict[Language, Parser] | None = getattr(_local, "parsers", None)
    if parsers is None:
        parsers = {}
        _local.parsers = parsers
    parser = parsers.get(language)
    if parser is None:
        parser = Parser(TSLanguage(_LANGUAGE_CAPSULES[language]()))
        parsers[language] = parser
    return parser


def warm_up() -> None:
    """Create this thread's parsers now instead of on the first request."""
    for language in SUPPORTED_LANGUAGES:
        _parser(language)


@dataclass(frozen=True, slots=True)
class Parsed:
    """A parse result: the tree plus how much of the source the error nodes cover."""

    language: Language
    source: bytes
    tree: Tree
    #: Share of the source bytes inside ERROR or MISSING nodes, 0.0 to 1.0.
    error_coverage: float
    #: 1-based line of the first error node, `None` for a clean parse.
    first_error_line: int | None

    @property
    def root(self) -> Node:
        return self.tree.root_node


def error_coverage(root: Node, size: int) -> tuple[float, int | None]:
    """Share of `size` bytes covered by error nodes, and the 1-based line of the first one.

    Iterative: it only descends into nodes that contain an error.
    """
    if not root.has_error:
        return 0.0, None
    spans: list[tuple[int, int]] = []
    first: tuple[int, int] | None = None  # (start_byte, row)
    stack = [root]
    while stack:
        node = stack.pop()
        if node.is_error or node.is_missing:
            end = node.end_byte if node.is_error else min(node.start_byte + 1, size)
            spans.append((node.start_byte, end))
            if first is None or node.start_byte < first[0]:
                first = (node.start_byte, node.start_point.row)
        elif node.has_error:
            stack.extend(node.children)
    spans.sort()
    covered = 0
    reach = 0
    for start, end in spans:
        start = max(start, reach)
        if end > start:
            covered += end - start
            reach = end
    return min(covered / max(size, 1), 1.0), None if first is None else first[1] + 1


def parse(
    clean: CleanSource,
    language: Language,
    *,
    deadline: Deadline | None = None,
    max_error_coverage: float | None = MAX_ERROR_COVERAGE,
) -> Parsed:
    """Parse `clean` as `language`.

    Raises `PipelineError("PARSE_ERROR")` with reason `TIMEOUT` when the deadline passes, or
    `SYNTAX`
    (with `line`, the first error) when error nodes cover more than `max_error_coverage` of the
    source. Pass `max_error_coverage=None` to get the tree whatever its quality (for detection).
    """
    deadline = deadline or Deadline()
    parser = _parser(language)
    data = clean.data
    timed_out = False

    def progress(_offset: int, _has_error: bool) -> bool:
        nonlocal timed_out
        timed_out = timed_out or deadline.expired()
        return timed_out

    try:
        tree = parser.parse(lambda i, _p: data[i : i + _READ_CHUNK], progress_callback=progress)
    except ValueError:
        # A cancelled parse leaves the parser mid-way: reset it so the next input starts clean.
        parser.reset()
        raise PipelineError("PARSE_ERROR", "TIMEOUT" if timed_out else "PARSE_FAILED") from None

    coverage, line = error_coverage(tree.root_node, len(data))
    parsed = Parsed(language, data, tree, coverage, line)
    if max_error_coverage is not None and coverage > max_error_coverage:
        raise PipelineError("PARSE_ERROR", "SYNTAX", line=line or 1)
    return parsed
