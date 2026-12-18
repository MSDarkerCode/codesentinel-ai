"""Typed pipeline errors (DATA_PREPROCESSING §2-§4, UNTRUSTED_CODE_HANDLING UCH-3).

Messages and details are built from fixed vocabulary, line numbers and language names only. No
source text is ever put in an exception, so no code can reach a log through one.
"""

from __future__ import annotations

from typing import Literal

PipelineErrorCode = Literal[
    "PARSE_ERROR",
    "UNSUPPORTED_LANGUAGE",
    "LANGUAGE_AMBIGUOUS",
    "PAYLOAD_TOO_LARGE",
]

DetailValue = int | str | list[str]


class PipelineError(Exception):
    """A request the pipeline refuses; T-MLS-005 maps it to the ML error envelope."""

    def __init__(self, code: PipelineErrorCode, reason: str, **details: DetailValue) -> None:
        super().__init__(f"{code}: {reason}")
        self.code: PipelineErrorCode = code
        self.reason = reason
        self.details: dict[str, DetailValue] = details
