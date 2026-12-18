"""Unified record schema and loaders for the public datasets (DATASET_SPECIFICATION §5.2).

Dataset content is untrusted (UNTRUSTED_CODE_HANDLING): Parquet is read with fixed columns and
fixed types only (no pickle, no eval), row counts and sizes are capped, every failure is a typed
`DataError`, and no row content is ever put in a message or a log.
"""

from __future__ import annotations

import csv
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import pyarrow as pa
import pyarrow.parquet as pq

Source = Literal["devign", "bigvul"]
Split = Literal["train", "valid", "test"]
Language = Literal["c", "cpp"]

#: One function larger than this (bytes of UTF-8) is hostile or broken data: the run stops.
MAX_CODE_BYTES = 1024 * 1024
MAX_ROWS_DEVIGN_FILE = 100_000
MAX_ROWS_BIGVUL = 400_000

_DEVIGN_COLUMNS = {
    "id": pa.int32(),
    "func": pa.string(),
    "target": pa.bool_(),
    "project": pa.string(),
    "commit_id": pa.string(),
}
_BATCH_ROWS = 1_000
#: Big-Vul authors' CSV column names (MSR 2020 release). Not verified against the real file yet:
#: Big-Vul is deferred (D-013). The loader fails with `MISSING_COLUMN` rather than guessing.
BIGVUL_COLUMNS = {
    "code": "func_before",
    "label": "vul",
    "project": "project",
    "commit_id": "commit_id",
    "cwe": "CWE ID",
    "file": "file_name",
}
_CPP_EXTENSIONS = frozenset({".cc", ".cpp", ".cxx", ".hpp", ".hh"})


class DataError(Exception):
    """A dataset or pipeline refusal. The message holds a code and numbers, never row content."""

    def __init__(self, code: str, **details: int | str) -> None:
        self.code = code
        self.details = details
        extra = " ".join(f"{k}={v}" for k, v in sorted(details.items()))
        super().__init__(f"{code} {extra}".strip())


@dataclass(frozen=True, slots=True)
class Record:
    uid: str
    source: Source
    project: str
    commit_id: str
    cwe: str | None
    language: Language
    code: str
    label: int
    official_split: Split | None


def _check_code(code: str) -> str:
    if len(code) > MAX_CODE_BYTES or len(code.encode("utf-8", "replace")) > MAX_CODE_BYTES:
        raise DataError("CODE_TOO_LARGE", limit=MAX_CODE_BYTES)
    return code


def read_devign_split(path: Path, split: Split) -> Iterator[Record]:
    """Rows of one Devign Parquet file, in file order."""
    try:
        parquet = pq.ParquetFile(path)
    except (OSError, pa.ArrowException):
        raise DataError("UNREADABLE_FILE", split=split) from None
    schema = parquet.schema_arrow
    for name, kind in _DEVIGN_COLUMNS.items():
        if name not in schema.names:
            raise DataError("MISSING_COLUMN", column=name, split=split)
        if schema.field(name).type != kind:
            raise DataError("WRONG_COLUMN_TYPE", column=name, split=split)
    if parquet.metadata.num_rows > MAX_ROWS_DEVIGN_FILE:
        raise DataError("TOO_MANY_ROWS", split=split, limit=MAX_ROWS_DEVIGN_FILE)
    for batch in parquet.iter_batches(batch_size=_BATCH_ROWS, columns=list(_DEVIGN_COLUMNS)):
        columns = batch.to_pydict()
        for index, code in enumerate(columns["func"]):
            if None in (
                code,
                columns["id"][index],
                columns["target"][index],
                columns["project"][index],
                columns["commit_id"][index],
            ):
                raise DataError("NULL_VALUE", split=split)
            yield Record(
                uid=f"devign:{columns['id'][index]}",
                source="devign",
                project=columns["project"][index],
                commit_id=columns["commit_id"][index],
                cwe=None,
                language="c",
                code=_check_code(code),
                label=int(columns["target"][index]),
                official_split=split,
            )


def read_devign(files: Mapping[Split, Path]) -> Iterator[Record]:
    """Train, then valid, then test, each in file order."""
    for split in ("train", "valid", "test"):
        yield from read_devign_split(files[split], split)


def _language_of(file_name: str) -> Language:
    suffix = Path(file_name).suffix.lower()
    return "cpp" if suffix in _CPP_EXTENSIONS else "c"


def read_bigvul(path: Path) -> Iterator[Record]:
    """Rows of the Big-Vul authors' CSV. Only reachable once the source is approved (D-013)."""
    csv.field_size_limit(MAX_CODE_BYTES * 2)
    try:
        handle = path.open(encoding="utf-8", errors="replace", newline="")
    except OSError:
        raise DataError("UNREADABLE_FILE", source="bigvul") from None
    with handle:
        reader = csv.DictReader(handle)
        missing = [c for c in BIGVUL_COLUMNS.values() if c not in (reader.fieldnames or [])]
        if missing:
            raise DataError("MISSING_COLUMN", column=missing[0], source="bigvul")
        for row_number, row in enumerate(reader):
            if row_number >= MAX_ROWS_BIGVUL:
                raise DataError("TOO_MANY_ROWS", source="bigvul", limit=MAX_ROWS_BIGVUL)
            label = row[BIGVUL_COLUMNS["label"]]
            if label not in {"0", "1"}:
                raise DataError("BAD_LABEL", source="bigvul", row=row_number)
            cwe = row[BIGVUL_COLUMNS["cwe"]].strip() or None
            yield Record(
                uid=f"bigvul:{row_number}",
                source="bigvul",
                project=row[BIGVUL_COLUMNS["project"]],
                commit_id=row[BIGVUL_COLUMNS["commit_id"]],
                cwe=cwe,
                language=_language_of(row[BIGVUL_COLUMNS["file"]]),
                code=_check_code(row[BIGVUL_COLUMNS["code"]]),
                label=int(label),
                official_split=None,
            )
