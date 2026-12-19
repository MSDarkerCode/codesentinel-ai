"""Features stage (T-MLD-004): MLT-07 parity, the unit rule, exclusion accounting, public safety."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import _features
import features
import numpy as np
import pyarrow.parquet as pq
import pytest
from _report import validate_public
from _schema import DataError
from app.pipeline import prepare as serving_prepare
from app.pipeline.features import FEATURE_SPEC, contexts_for, extract
from app.pipeline.rules import run_rules
from prepare import run as run_prepare
from synth import make_function
from test_prepare import fn, workspace

TINY = "int tiny(void)\n{\n    return 1;\n}\n"
MODULE_ONLY = "int a = 1;\nint b = 2;\nint c = 3;\nint d = 4;\n"
COMMENT_ONLY = "/* nothing here */\n"
GARBAGE = "}}}} ((( int ;; ]] ]] ))) {{{ ,, ,, ~~\n" * 20


def _service_vector(code: str) -> np.ndarray:
    """The serving composition written out in full, independent of `_features`."""
    prepared = serving_prepare(code, "c")
    hits = [h.to_rule_hit() for h in run_rules(prepared).hits]
    contexts = contexts_for(prepared, hits, scored_only=False)
    unit = next(i for i, u in enumerate(prepared.segmentation.units) if u.kind != "module")
    return np.asarray(extract([contexts[unit]])[0])


def test_mlt_07_training_vector_is_byte_identical_to_the_serving_vector() -> None:
    sample = [make_function(seed, statements=6 + seed % 9) for seed in range(40)]
    sample.append("void f(char *b)\n{\n    gets(b);\n    strcpy(b, b);\n    return;\n}\n")
    for code in sample:
        row = _features.featurize(code, "c")
        assert row.vector is not None and row.reason is None
        assert row.vector.tobytes() == _service_vector(code).tobytes()


def test_mlt_07_rule_signal_columns_are_present_through_the_stage() -> None:
    code = "void f(char *b)\n{\n    gets(b);\n    strcpy(b, b);\n    return;\n}\n"
    row = _features.featurize(code, "c")
    assert row.vector is not None
    names = [f.name for f in FEATURE_SPEC]
    assert row.vector[names.index("rule_critical")] == 1
    assert row.vector[names.index("rule_high")] == 1


def test_unit_rule_scores_the_first_function_unit_and_ignores_later_ones() -> None:
    code = make_function(1, statements=8, name="first") + make_function(2, statements=3, name="x")
    row = _features.featurize(code, "c")
    assert row.vector is not None
    first_only = _features.featurize(make_function(1, statements=8, name="first"), "c")
    assert first_only.vector is not None
    assert row.vector.tobytes() == first_only.vector.tobytes()


def test_unit_rule_excludes_a_first_unit_the_service_never_scores() -> None:
    row = _features.featurize(TINY + make_function(3, statements=10), "c")
    assert (row.vector, row.reason) == (None, "TOO_SMALL")


def test_unit_rule_uses_the_module_unit_when_there_is_no_function() -> None:
    row = _features.featurize(MODULE_ONLY, "c")
    assert row.reason is None and row.vector is not None
    names = [f.name for f in FEATURE_SPEC]
    assert row.vector[names.index("is_module")] == 1 if "is_module" in names else True


def test_unit_rule_excludes_a_module_unit_the_service_does_not_score() -> None:
    assert _features.featurize("int a = 1;\nint b = 2;\n", "c").reason == _features.NO_UNIT


def test_unit_rule_excludes_text_with_no_unit() -> None:
    assert _features.featurize(COMMENT_ONLY, "c").reason == "NO_UNIT"


def test_rows_the_service_refuses_are_excluded_with_the_typed_error() -> None:
    assert _features.featurize(GARBAGE, "c").reason == "PARSE_ERROR:SYNTAX"
    too_long = "int x;\n" * 2_500
    assert _features.featurize(too_long, "c").reason == "PAYLOAD_TOO_LARGE:LINES"


def test_every_row_is_accounted_for_per_split_source_and_reason(tmp_path: Path) -> None:
    train = [(fn(i), i % 2) for i in range(1, 7)] + [(TINY, 0), (GARBAGE, 1), (COMMENT_ONLY, 0)]
    valid = [(fn(20), 0), (TINY, 1), (GARBAGE, 0), (fn(21), 1)]
    config = workspace(tmp_path, train, valid, valid[:2])
    run_prepare(config)
    result = features.run(config)
    splits = result.manifest["features"]["splits"]
    for split in ("train", "valid", "test"):
        entry = splits[split]["devign"]
        assert entry["rows_in"] == entry["rows_out"] + entry["excluded_total"]
        assert entry["excluded_total"] == sum(entry["excluded"].values())
    assert splits["train"]["devign"]["excluded"] == {
        "NO_UNIT": 1,
        "PARSE_ERROR:SYNTAX": 1,
        "TOO_SMALL": 1,
    }
    assert splits["valid"]["devign"]["excluded"] == {"PARSE_ERROR:SYNTAX": 1, "TOO_SMALL": 1}
    assert splits["valid"]["devign"]["rows_out"] == 2


def test_outputs_have_the_spec_columns_and_the_excluded_uids(tmp_path: Path) -> None:
    train = [(fn(i), i % 2) for i in range(1, 6)] + [(GARBAGE, 1)]
    valid = [(fn(30), 0), (fn(31), 1), (TINY, 0)]
    config = workspace(tmp_path, train, valid, valid)
    run_prepare(config)
    features.run(config)
    table = pq.read_table(features.features_path(config.processed_dir, "S-A", "train"))
    assert table.column_names[:4] == ["uid", "label", "commit_id", "language"]
    assert table.column_names[4:] == [f.name for f in FEATURE_SPEC]  # MLT-13: spec order
    assert {str(table.schema.field(name).type) for name in table.column_names[4:]} == {"float"}
    assert table.num_rows == 5
    excluded = pq.read_table(features.excluded_path(config.processed_dir, "S-A", "train"))
    assert excluded.column("uid").to_pylist() == ["devign:5"]
    assert excluded.column("reason").to_pylist() == ["PARSE_ERROR:SYNTAX"]
    row = _features.featurize(fn(1), "c").vector
    assert row is not None
    first = [table.column(f.name)[0].as_py() for f in FEATURE_SPEC]
    assert np.array(first, dtype=np.float32).tobytes() == row.tobytes()


def test_the_stage_is_deterministic_and_makes_a_new_data_version(tmp_path: Path) -> None:
    train = [(fn(i), i % 2) for i in range(1, 9)]
    valid = [(fn(40), 0), (fn(41), 1)]
    config = workspace(tmp_path, train, valid, valid, today=date(2026, 12, 19))
    run_prepare(config)
    first = features.run(config)
    second = features.run(config)
    assert first.manifest["features"]["fingerprints"] == second.manifest["features"]["fingerprints"]
    assert first.manifest["derived_from"] == "data-2026.12.1"
    assert first.manifest["version"] == "data-2026.12.2"
    assert second.manifest["version"] == "data-2026.12.3"
    assert second.manifest["outputs_fingerprint"] == first.manifest["outputs_fingerprint"]


def test_more_than_ten_percent_excluded_is_flagged(tmp_path: Path) -> None:
    train = [(fn(i), i % 2) for i in range(1, 5)] + [(GARBAGE, 0)]
    valid = [(fn(50), 0), (fn(51), 1)]
    config = workspace(tmp_path, train, valid, valid)
    run_prepare(config)
    manifest = features.run(config).manifest
    assert manifest["features"]["splits"]["train"]["devign"]["excluded_share"] == 0.2
    assert any("train" in w and "10 percent" in w for w in manifest["warnings"])


def test_manifest_and_report_hold_counts_only(tmp_path: Path) -> None:
    marker = "ZZ_MARKER_77aa"
    train = [(fn(i), i % 2) for i in range(1, 6)]
    valid = [(f"int {marker}(void)\n{{\n    return 1;\n}}\n", 0), (fn(60), 1)]
    config = workspace(tmp_path, train, valid, valid)
    run_prepare(config)
    result = features.run(config)
    validate_public(result.manifest)
    for path in result.outputs:
        if path.suffix in {".json", ".md"}:
            assert marker not in path.read_text(encoding="utf-8")
    report = next(p for p in result.outputs if p.suffix == ".md").read_text(encoding="utf-8")
    assert "Features (serving path)" in report
    assert json.loads(next(p for p in result.outputs if p.suffix == ".json").read_text())[
        "features"
    ]


def test_a_missing_meta_row_is_a_typed_error(tmp_path: Path) -> None:
    config = workspace(tmp_path, [(fn(1), 0), (fn(2), 1)], [(fn(3), 0)], [(fn(4), 1)])
    run_prepare(config)
    meta = config.processed_dir / "S-A" / "train.meta.parquet"
    table = pq.read_table(meta)
    ghost = table.set_column(0, "uid", [["devign:999", *table.column("uid").to_pylist()[1:]]])
    pq.write_table(ghost, meta)
    with pytest.raises(DataError):
        features.run(config)


def test_constant_features_are_listed_per_split_and_warned_for_train(tmp_path: Path) -> None:
    train = [(fn(i), i % 2) for i in range(1, 7)]
    config = workspace(tmp_path, train, train[:3], train[:3])
    run_prepare(config)
    result = features.run(config)
    train_constant = result.manifest["features"]["splits"]["train"]["devign"]["constant_features"]
    assert {"lang_cpp", "lang_python", "lang_javascript"} <= set(train_constant)
    assert "lang_c" in train_constant  # every kept row is language c
    assert any(w.startswith("train: ") and "constant" in w for w in result.manifest["warnings"])
    assert (
        "| train | devign | lang_cpp |"
        in (config.report_dir / f"{result.manifest['version']}.md").read_text()
    )
    assert features.constant_features(np.zeros((0, 49), np.float32)) == []
