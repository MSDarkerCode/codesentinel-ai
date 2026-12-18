"""Stage 1: sanitize (DATA_PREPROCESSING §2, CODE_INPUT_VALIDATION §2).

Sanitizing never changes what the code means: it removes a BOM, unifies line endings and refuses
input the later stages must not see. Reported line numbers refer to the sanitized text, which has
the same lines as the user's text.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.pipeline.errors import PipelineError


@dataclass(frozen=True, slots=True)
class Limits:
    """Snippet limits (CODE_INPUT_VALIDATION §2); configuration-backed in T-MLS-005."""

    max_lines: int = 2_000
    max_bytes: int = 200 * 1024
    max_line_chars: int = 2_000
    max_replacement_ratio: float = 0.01


DEFAULT_LIMITS = Limits()


@dataclass(frozen=True, slots=True)
class CleanSource:
    """Sanitized source: the text, its UTF-8 bytes (what the parser reads) and its line count."""

    text: str
    data: bytes
    line_count: int


def _line_count(text: str) -> int:
    # Only "\n" ends a line, as for tree-sitter; str.splitlines also splits on U+2028 and others.
    return text.count("\n") + (0 if text == "" or text.endswith("\n") else 1)


def sanitize(text: str, limits: Limits = DEFAULT_LIMITS) -> CleanSource:
    """Return the cleaned source or raise `PipelineError` (`PARSE_ERROR` or `PAYLOAD_TOO_LARGE`)."""
    # A string longer than the byte limit in characters is longer in bytes too.
    if len(text) > limits.max_bytes:
        raise PipelineError("PAYLOAD_TOO_LARGE", "BYTES", limit=limits.max_bytes)
    if text.startswith("﻿"):
        text = text[1:]
    if "\x00" in text:
        raise PipelineError("PARSE_ERROR", "NUL_BYTE")
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    try:
        data = text.encode("utf-8")
    except UnicodeEncodeError:
        raise PipelineError("PARSE_ERROR", "ENCODING") from None
    if len(data) > limits.max_bytes:
        raise PipelineError("PAYLOAD_TOO_LARGE", "BYTES", limit=limits.max_bytes)

    lines = _line_count(text)
    if lines > limits.max_lines:
        raise PipelineError("PAYLOAD_TOO_LARGE", "LINES", limit=limits.max_lines)
    if not text.strip():
        raise PipelineError("PARSE_ERROR", "EMPTY")
    if text.count("�") > limits.max_replacement_ratio * len(text):
        raise PipelineError("PARSE_ERROR", "BINARY_OR_ENCODING")
    if max(map(len, text.split("\n"))) > limits.max_line_chars:
        raise PipelineError("PARSE_ERROR", "MINIFIED")
    return CleanSource(text=text, data=data, line_count=lines)
