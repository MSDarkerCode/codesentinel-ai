"""Dataset loaders: fixed columns, caps, typed errors, no row content in messages (UCH-3)."""

from __future__ import annotations

from pathlib import Path

import _schema
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from _schema import DataError, read_bigvul, read_devign, read_devign_split
from synth import make_function, write_bigvul, write_devign


def test_devign_rows_are_read_in_split_order_with_unified_fields(tmp_path: Path) -> None:
    paths = write_devign(
        tmp_path,
        [(make_function(1), 1), (make_function(2), 0)],
        [(make_function(3), 0)],
        [(make_function(4), 1)],
    )
    rows = list(
        read_devign({"train": paths["train"], "valid": paths["valid"], "test": paths["test"]})
    )
    assert [r.official_split for r in rows] == ["train", "train", "valid", "test"]
    assert [r.label for r in rows] == [1, 0, 0, 1]
    assert rows[0].uid == "devign:0"
    assert {r.source for r in rows} == {"devign"}
    assert {r.language for r in rows} == {"c"}


def test_devign_missing_column_is_a_typed_error(tmp_path: Path) -> None:
    path = tmp_path / "bad.parquet"
    pq.write_table(pa.table({"id": pa.array([1], pa.int32()), "func": ["x"]}), path)
    with pytest.raises(DataError) as info:
        list(read_devign_split(path, "train"))
    assert info.value.code == "MISSING_COLUMN"


def test_devign_wrong_column_type_is_a_typed_error(tmp_path: Path) -> None:
    path = tmp_path / "bad.parquet"
    table = pa.table(
        {
            "id": pa.array([1], pa.int32()),
            "func": ["x"],
            "target": pa.array([1], pa.int64()),
            "project": ["p"],
            "commit_id": ["c"],
        }
    )
    pq.write_table(table, path)
    with pytest.raises(DataError) as info:
        list(read_devign_split(path, "train"))
    assert info.value.code == "WRONG_COLUMN_TYPE"


def test_devign_null_value_is_a_typed_error(tmp_path: Path) -> None:
    path = tmp_path / "bad.parquet"
    table = pa.table(
        {
            "id": pa.array([1], pa.int32()),
            "func": pa.array([None], pa.string()),
            "target": pa.array([True], pa.bool_()),
            "project": ["p"],
            "commit_id": ["c"],
        }
    )
    pq.write_table(table, path)
    with pytest.raises(DataError) as info:
        list(read_devign_split(path, "train"))
    assert info.value.code == "NULL_VALUE"


def test_devign_row_cap(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    paths = write_devign(tmp_path, [(make_function(i), 0) for i in range(5)], [], [])
    monkeypatch.setattr(_schema, "MAX_ROWS_DEVIGN_FILE", 4)
    with pytest.raises(DataError) as info:
        list(read_devign_split(paths["train"], "train"))
    assert info.value.code == "TOO_MANY_ROWS"


def test_oversized_function_is_refused_without_echoing_it(tmp_path: Path) -> None:
    marker = "CODE_MARKER_5d1e"
    paths = write_devign(
        tmp_path, [(f"int {marker};" + " " * (_schema.MAX_CODE_BYTES + 1), 0)], [], []
    )
    with pytest.raises(DataError) as info:
        list(read_devign_split(paths["train"], "train"))
    assert info.value.code == "CODE_TOO_LARGE"
    assert marker not in str(info.value)
    assert marker not in repr(info.value.details)


def test_unreadable_file_is_a_typed_error(tmp_path: Path) -> None:
    bad = tmp_path / "bad.parquet"
    bad.write_bytes(b"not a parquet file")
    with pytest.raises(DataError) as info:
        list(read_devign_split(bad, "train"))
    assert info.value.code == "UNREADABLE_FILE"


def test_bigvul_rows_language_from_extension(tmp_path: Path) -> None:
    path = write_bigvul(
        tmp_path / "b.csv",
        [
            (make_function(1), 1, "a.c"),
            (make_function(2), 0, "b.cpp"),
            (make_function(3), 0, "c.hpp"),
        ],
    )
    rows = list(read_bigvul(path))
    assert [r.language for r in rows] == ["c", "cpp", "cpp"]
    assert [r.label for r in rows] == [1, 0, 0]
    assert rows[0].cwe == "CWE-119"
    assert rows[0].official_split is None


def test_bigvul_bad_label_and_missing_column(tmp_path: Path) -> None:
    bad = write_bigvul(tmp_path / "b.csv", [(make_function(1), 7, "a.c")])
    with pytest.raises(DataError) as info:
        list(read_bigvul(bad))
    assert info.value.code == "BAD_LABEL"
    nocols = tmp_path / "n.csv"
    nocols.write_text("a,b\n1,2\n", encoding="utf-8")
    with pytest.raises(DataError) as info2:
        list(read_bigvul(nocols))
    assert info2.value.code == "MISSING_COLUMN"
