"""The fast rule engine (STATIC_ANALYSIS_DESIGN §3): tree-sitter queries plus small predicates.

Runs in-process on the tree the preprocessing already parsed. Every query run is time-capped through
the request `Deadline` (UCH-7); a rule that raises is skipped for the file and logged by id only
(UCH-3); the result is deterministic for the same input and pack.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

import structlog
from tree_sitter import Node, QueryCursor

from app.pipeline import Prepared
from app.pipeline.errors import PipelineError
from app.pipeline.parse import Deadline, Language
from app.pipeline.rules._index import TreeIndex
from app.pipeline.rules.loader import rules_for
from app.pipeline.rules.model import PLACEHOLDER, Category, Rule, RuleKind, Severity
from app.pipeline.rules.predicates import PREDICATES, MatchContext

if TYPE_CHECKING:
    from app.pipeline.features import RuleHit

log = structlog.get_logger(__name__)

#: In-flight matches a cursor may keep; deeply ambiguous patterns stop instead of growing.
MATCH_LIMIT = 1_000
#: Output caps (UCH-7): hits per rule and hits per file.
MAX_HITS_PER_RULE = 100
MAX_HITS_PER_FILE = 1_000
#: Longest capture text copied into a message (STATIC_ANALYSIS_DESIGN §2).
CAPTURE_TEXT_MAX = 40
#: What replaces a capture that is not a plain (dotted) identifier.
CAPTURE_PLACEHOLDER = "…"

_IDENTIFIER = re.compile(r"^[A-Za-z_$][A-Za-z0-9_$]*((\.|->)[A-Za-z_$][A-Za-z0-9_$]*)*$")


@dataclass(frozen=True, slots=True)
class Hit:
    """One fast-rule finding before it becomes a `Finding` (MODEL_OUTPUT_SCHEMA §2.4)."""

    rule_id: str
    kind: RuleKind
    category: Category
    cwe: str | None
    severity: Severity
    confidence: float
    message: str
    remediation: str
    start_byte: int
    end_byte: int
    #: 1-based lines and columns (characters); `end_col` is exclusive.
    start_line: int
    start_col: int
    end_line: int
    end_col: int
    #: Innermost containing unit, `None` when the hit lies outside every unit.
    unit_id: str | None

    def to_rule_hit(self) -> RuleHit:
        """The input of the rule-signal features, rows 42-45 (FEATURE_ENGINEERING §3.2)."""
        from app.pipeline.features import RuleHit

        return RuleHit(self.severity, self.kind, self.start_byte, self.end_byte)


@dataclass(frozen=True, slots=True)
class RuleRun:
    hits: tuple[Hit, ...]
    #: A cap was reached and hits were dropped.
    truncated: bool
    #: Ids of rules skipped for this file because they raised.
    skipped: tuple[str, ...]


def _timeout() -> PipelineError:
    return PipelineError("PARSE_ERROR", "TIMEOUT", stage="rules")


def _message(rule: Rule, captures: dict[str, list[Node]], source: bytes) -> str:
    def fill(found: re.Match[str]) -> str:
        nodes = captures.get(found.group(1))
        if not nodes:
            return CAPTURE_PLACEHOLDER
        text = source[nodes[0].start_byte : nodes[0].end_byte].decode("utf-8", "replace")
        if len(text) > CAPTURE_TEXT_MAX or not _IDENTIFIER.match(text):
            return CAPTURE_PLACEHOLDER
        return text

    return PLACEHOLDER.sub(fill, rule.file.message)


def _position(source: bytes, offset: int, line_starts: list[int]) -> tuple[int, int]:
    """1-based line and character column of a byte offset."""
    low, high = 0, len(line_starts) - 1
    while low < high:
        middle = (low + high + 1) // 2
        if line_starts[middle] <= offset:
            low = middle
        else:
            high = middle - 1
    column = len(source[line_starts[low] : offset].decode("utf-8", "replace")) + 1
    return low + 1, column


def _line_starts(source: bytes) -> list[int]:
    starts = [0]
    position = source.find(b"\n")
    while position != -1:
        starts.append(position + 1)
        position = source.find(b"\n", position + 1)
    return starts


def _run_rule(
    rule: Rule, language: Language, root: Node, source: bytes, index: TreeIndex, deadline: Deadline
) -> list[tuple[int, int, str, Rule]]:
    expired = False

    def progress(_offset: int) -> bool:
        nonlocal expired
        expired = expired or deadline.expired()
        return expired

    cursor = QueryCursor(rule.queries[language], match_limit=MATCH_LIMIT)
    matches = cursor.matches(root, progress_callback=progress)
    if expired:
        raise _timeout()
    check = PREDICATES[rule.file.predicate] if rule.file.predicate else None
    found: list[tuple[int, int, str, Rule]] = []
    for _pattern, captures in matches:
        anchors = captures.get(rule.file.anchor)
        if not anchors:
            continue
        anchor = anchors[0]
        if check is not None:
            verdict = check(MatchContext(language, source, captures, anchor, index))
            if not verdict:
                continue
            if isinstance(verdict, Node):
                anchor = verdict
        found.append((anchor.start_byte, anchor.end_byte, _message(rule, captures, source), rule))
    return found


def _units(prepared: Prepared) -> list[tuple[int, int, str]]:
    return [(u.start_byte, u.end_byte, u.id) for u in prepared.segmentation.units]


def _innermost(units: list[tuple[int, int, str]], start: int, end: int) -> str | None:
    best: tuple[int, str] | None = None
    for unit_start, unit_end, unit_id in units:
        if unit_start <= start and end <= unit_end:
            span = unit_end - unit_start
            if best is None or span < best[0]:
                best = (span, unit_id)
    return None if best is None else best[1]


def run_rules(
    prepared: Prepared,
    *,
    packs: tuple[str, ...] | None = None,
    deadline: Deadline | None = None,
    rules: tuple[Rule, ...] | None = None,
) -> RuleRun:
    """Run the fast rules over a prepared file.

    Raises `PipelineError("PARSE_ERROR", "TIMEOUT", stage="rules")` when the deadline passes.
    """
    parsed = prepared.parsed
    language = parsed.language
    deadline = deadline or Deadline()
    selected = rules if rules is not None else rules_for(language, packs)
    index = TreeIndex(parsed.root, deadline, _timeout())
    raw: list[tuple[int, int, str, Rule]] = []
    skipped: list[str] = []
    truncated = False
    for rule in selected:
        if deadline.expired():
            raise _timeout()
        try:
            found = _run_rule(rule, language, parsed.root, parsed.source, index, deadline)
        except PipelineError:
            raise
        except Exception as error:
            skipped.append(rule.id)
            log.warning("rule_skipped", rule_id=rule.id, error=type(error).__name__)
            continue
        if len(found) > MAX_HITS_PER_RULE:
            truncated = True
            found.sort(key=lambda item: (item[0], item[1]))
            found = found[:MAX_HITS_PER_RULE]
        raw.extend(found)
    raw.sort(key=lambda item: (item[3].id, item[0], item[1]))
    units = _units(prepared)
    line_starts = _line_starts(parsed.source)
    hits: list[Hit] = []
    last: dict[tuple[str, str | None], int] = {}
    for start, end, message, rule in raw:
        unit_id = _innermost(units, start, end)
        key = (rule.id, unit_id)
        if key in last and start < last[key]:
            last[key] = max(last[key], end)
            continue
        last[key] = end
        start_line, start_col = _position(parsed.source, start, line_starts)
        end_line, end_col = _position(parsed.source, end, line_starts)
        file = rule.file
        hits.append(
            Hit(
                file.id,
                file.kind,
                file.category,
                file.cwe,
                file.severity,
                file.confidence,
                message,
                file.remediation,
                start,
                end,
                start_line,
                start_col,
                end_line,
                end_col,
                unit_id,
            )
        )
    hits.sort(key=lambda hit: (hit.start_byte, hit.end_byte, hit.rule_id))
    if len(hits) > MAX_HITS_PER_FILE:
        truncated = True
        hits = hits[:MAX_HITS_PER_FILE]
    return RuleRun(tuple(hits), truncated, tuple(skipped))
