"""The API lists of FEATURE_SPEC v1 (`api_lists.v1.json`), loaded once."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from app.pipeline.features._ast import Callee

_PATH = Path(__file__).with_name("api_lists.v1.json")


@dataclass(frozen=True, slots=True)
class ApiLists:
    version: str
    must_check: frozenset[str]
    copy: frozenset[str]
    format_arg_index: dict[str, int]
    exec_: dict[str, tuple[str, ...]]
    deserialize: dict[str, tuple[str, ...]]
    sql_sinks: frozenset[str]
    file_open: dict[str, tuple[str, ...]]
    random: tuple[str, ...]
    html_sinks: tuple[str, ...]


def load_api_lists(path: Path = _PATH) -> ApiLists:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return ApiLists(
        version=raw["version"],
        must_check=frozenset(raw["must_check"]),
        copy=frozenset(raw["copy"]),
        format_arg_index=dict(raw["format_arg_index"]),
        exec_={key: tuple(value) for key, value in raw["exec"].items()},
        deserialize={key: tuple(value) for key, value in raw["deserialize"].items()},
        sql_sinks=frozenset(raw["sql_sinks"]),
        file_open={key: tuple(value) for key, value in raw["file_open"].items()},
        random=tuple(raw["random"]),
        html_sinks=tuple(raw["html_sinks"]),
    )


API = load_api_lists()


def matches(target: Callee, entry: str, *, any_receiver: bool = False) -> bool:
    """A list entry matches a call: `os.system` by its last two names, `eval` by a bare call.

    With `any_receiver` a bare entry also matches `x.entry(...)`.
    """
    if "." in entry:
        return target.qual == entry
    return target.last == entry and (target.bare or any_receiver)
