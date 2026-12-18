"""The public manifest and report refuse code and row content (LIC-2, public repository)."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest
from _report import render_report, validate_public, write_manifest, write_report
from _schema import DataError

CODE = "int main(void) { return 0; }"


def _manifest() -> dict[str, Any]:
    return {
        "version": "data-2026.12.1",
        "setup": "S-A",
        "seed": 42,
        "sources": {
            "devign": {
                "licence_id": "L-01",
                "revision": "69bd48c03223c2104342acd9a807caf61ac3efb8",
                "files": {"train-00000-of-00001.parquet": {"sha256": "ab" * 32, "size": 10}},
                "rows_read": 3,
            }
        },
        "splits": {"train": {"rows": 2, "positive_rate": 0.5}},
        "counts": {"devign_train_exact_duplicates_dropped": 1},
        "overlap": {"train_vs_test": {"exact_rows": 0, "near_rows": 0}},
        "assertions": {"leakage_violations": 0},
        "warnings": [],
        "pipeline": {
            "commit": "a" * 40,
            "grammars": {"tree-sitter": "0.27.0"},
            "minhash": {"permutations": 128, "gram": 5, "threshold": 0.9},
        },
        "timings_seconds": {"total": 1.5},
    }


def test_a_plain_manifest_is_accepted_and_written(tmp_path: Path) -> None:
    path = tmp_path / "m" / "data.json"
    write_manifest(path, _manifest())
    assert json.loads(path.read_text(encoding="utf-8"))["version"] == "data-2026.12.1"


@pytest.mark.parametrize("key", ["code", "func", "func_before", "snippet", "text", "body"])
def test_manifest_refuses_a_code_field(tmp_path: Path, key: str) -> None:
    bad = _manifest()
    bad["counts"][key] = 1
    path = tmp_path / "m.json"
    with pytest.raises(DataError) as info:
        write_manifest(path, bad)
    assert info.value.code == "UNSAFE_PUBLIC_VALUE"
    assert not path.exists()


@pytest.mark.parametrize(
    "value", [CODE, "line one\nline two", "a;b", "x = {1}", '"quoted"', "y" * 500]
)
def test_manifest_refuses_code_like_string_values(tmp_path: Path, value: str) -> None:
    bad = _manifest()
    bad["warnings"] = [value]
    with pytest.raises(DataError) as info:
        write_manifest(tmp_path / "m.json", bad)
    assert CODE not in str(info.value)
    assert value not in str(info.value)


def test_refusal_names_the_path_not_the_value() -> None:
    bad = _manifest()
    bad["sources"]["devign"]["revision"] = CODE
    with pytest.raises(DataError) as info:
        validate_public(bad)
    assert info.value.details["where"] == "$.sources.devign.revision"
    assert CODE not in repr(info.value.details)


def test_manifest_refuses_unexpected_types_and_non_finite_numbers() -> None:
    for bad_value in (b"bytes", {1, 2}, float("nan"), float("inf")):
        bad = _manifest()
        bad["counts"]["x"] = bad_value
        with pytest.raises(DataError):
            validate_public(bad)


def test_report_is_built_from_the_manifest_and_contains_no_code(tmp_path: Path) -> None:
    path = tmp_path / "r" / "data.md"
    write_report(path, _manifest())
    text = path.read_text(encoding="utf-8")
    assert "Data report: data-2026.12.1" in text
    assert "50.00%" in text
    assert not any(ch in text for ch in "{};")


def test_report_refuses_a_poisoned_manifest(tmp_path: Path) -> None:
    bad = copy.deepcopy(_manifest())
    bad["warnings"] = [CODE]
    path = tmp_path / "r.md"
    with pytest.raises(DataError):
        write_report(path, bad)
    assert not path.exists()
    with pytest.raises(DataError):
        render_report(bad)
