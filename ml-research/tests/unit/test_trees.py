"""Tree trainers (T-MLD-004): grouped CV, determinism, resume, MLT-13, EP-1, public safety."""

from __future__ import annotations

import hashlib
import json
from datetime import date
from pathlib import Path

import _data
import _metrics
import features
import numpy as np
import optuna
import pyarrow.parquet as pq
import pytest
import trees
import xgboost as xgb
from app.pipeline.features import FEATURE_SPEC
from prepare import Config
from prepare import run as run_prepare
from synth import make_function
from test_prepare import workspace
from trees import TreeConfig

MARKER = "zz_marker_fn_93b1"


def _rows(start: int, count: int, name: str | None = None) -> list[tuple[str, int]]:
    """Synthetic functions; the label follows the statement count, so the models can learn it."""
    rows = []
    for i in range(count):
        statements = 6 + (start + i) % 12
        rows.append((make_function(start + i, statements, name), int(statements >= 12)))
    return rows


@pytest.fixture(scope="module")
def data(tmp_path_factory: pytest.TempPathFactory) -> Config:
    root = tmp_path_factory.mktemp("trees-data")
    config = workspace(
        root,
        [*_rows(1, 150, None), (make_function(900, 8, MARKER), 0)],
        _rows(300, 50),
        _rows(400, 30),
        today=date(2026, 12, 19),
    )
    run_prepare(config)
    features.run(config)
    return config


def _config(data: Config, model: str, out: Path, trials: int = 3, **extra: object) -> TreeConfig:
    base = {
        "model": model,
        "setup": "S-A",
        "trials": trials,
        "out": out,
        "jobs": 1,
        "processed_dir": data.processed_dir,
        "manifest_dir": data.manifest_dir,
        "tracking_uri": f"file:{out.parent / 'mlruns'}",
        "require_clean": False,
    }
    return TreeConfig(**{**base, **extra})  # type: ignore[arg-type]


def test_ep_1_the_test_split_is_refused_and_never_needed(data: Config, tmp_path: Path) -> None:
    manifest = _data.data_manifest(data.manifest_dir, "S-A")
    with pytest.raises(_data.TrainError, match="SPLIT_NOT_ALLOWED"):
        _data.load_split(data.processed_dir, "S-A", "test", manifest)
    hidden = data.processed_dir / "S-A" / "test.features.parquet"
    moved = hidden.with_suffix(".moved")
    hidden.rename(moved)
    try:
        trees.run(_config(data, "xgboost", tmp_path / "xgb", trials=1))
    finally:
        moved.rename(hidden)


def test_cv_folds_keep_every_commit_in_one_fold_and_hold_out_every_row_once(data: Config) -> None:
    manifest = _data.data_manifest(data.manifest_dir, "S-A")
    train = _data.load_split(data.processed_dir, "S-A", "train", manifest)
    folds = trees.make_folds(train)
    assert len(folds) == 5
    held_all: list[int] = []
    for fit, held in folds:
        assert {train.groups[i] for i in fit}.isdisjoint({train.groups[i] for i in held})
        held_all += held.tolist()
    assert sorted(held_all) == list(range(len(train.uids)))


def test_xgboost_artefacts_match_the_spec_and_the_feature_order(
    data: Config, tmp_path: Path
) -> None:
    out = tmp_path / "xgb"
    result = trees.run(_config(data, "xgboost", out))
    booster = xgb.Booster()
    booster.load_model(out / "model.ubj")
    assert booster.feature_names == [f.name for f in FEATURE_SPEC]  # MLT-13
    params = json.loads((out / "params.json").read_text())
    assert params["feature_names"] == [f.name for f in FEATURE_SPEC]
    assert (
        params["feature_spec"] == "v1" and params["seed"] == 42 and params["final_fit_threads"] == 1
    )
    assert params["n_trees"] == params["best_iteration"] + 1
    assert result.metrics["pr_auc"] > result.metrics["no_skill_pr_auc"]
    saved = json.loads((out / "metrics.json").read_text())
    assert "optimistic" in saved["note"] and saved["valid"]["pr_auc"] == result.metrics["pr_auc"]
    for name in (
        "model.ubj",
        "params.json",
        "metrics.json",
        "cv_results.csv",
        "optuna.db",
        "valid_pred.parquet",
        "importance.json",
        "stage.json",
    ):
        assert (out / name).is_file()
    assert set(json.loads((out / "importance.json").read_text())) == {f.name for f in FEATURE_SPEC}


def test_the_no_skill_baseline_is_the_valid_positive_rate(data: Config, tmp_path: Path) -> None:
    result = trees.run(_config(data, "xgboost", tmp_path / "xgb", trials=1))
    valid = pq.read_table(data.processed_dir / "S-A" / "valid.features.parquet", columns=["label"])
    labels = valid.column("label").to_pylist()
    assert result.metrics["no_skill_pr_auc"] == pytest.approx(sum(labels) / len(labels))


def test_ml_threshold_metrics_report_mcc_flagged_share_and_the_flag_everything_f1() -> None:
    y = np.array([1, 0, 1, 0, 0, 1, 0, 0], dtype=np.int8)
    scores = _metrics.scores(y, np.full(8, 0.5))  # a constant score flags every row
    rate = float(y.mean())
    assert scores["no_skill_f1"] == pytest.approx(2 * rate / (1 + rate))
    assert scores["best_f1"] == pytest.approx(scores["no_skill_f1"])
    assert scores["flagged_share_at_best_f1"] == 1.0
    assert scores["mcc_at_best_f1"] == 0.0


def test_ml_mcc_and_flagged_share_are_taken_at_the_best_f1_threshold_not_at_half() -> None:
    y = np.array([1, 1, 1, 0, 0, 0, 0, 0], dtype=np.int8)
    p = np.array([0.40, 0.35, 0.30, 0.20, 0.15, 0.10, 0.05, 0.01])  # perfect order, all below 0.5
    scores = _metrics.scores(y, p)
    assert scores["best_f1"] == pytest.approx(1.0)
    assert scores["best_f1_threshold"] == pytest.approx(0.30)
    assert scores["flagged_share_at_best_f1"] == pytest.approx(3 / 8)
    assert scores["mcc_at_best_f1"] == pytest.approx(1.0)
    assert scores["f1_at_0.5"] == 0.0


def test_early_stopping_uses_pr_auc_and_fifty_rounds() -> None:
    model = trees.make_xgboost({"scale_pos_weight_mode": "none"}, 1, 1.0)
    assert model.get_params()["eval_metric"][-1] == "aucpr"
    assert model.get_params()["early_stopping_rounds"] == 50


def test_gboost_artefacts_record_the_hash_and_the_sklearn_version(
    data: Config, tmp_path: Path
) -> None:
    out = tmp_path / "gb"
    trees.run(_config(data, "gboost", out, trials=2))
    stage = json.loads((out / "stage.json").read_text())
    digest = hashlib.sha256((out / "model.joblib").read_bytes()).hexdigest()
    assert stage["output_sha256"]["model.joblib"] == digest
    params = json.loads((out / "params.json").read_text())
    assert params["sklearn_version"] == stage["libraries"]["scikit-learn"]


@pytest.mark.parametrize("model", ["xgboost", "gboost"])
def test_runs_are_reproducible_from_seed_and_data(data: Config, tmp_path: Path, model: str) -> None:
    first, second = tmp_path / "a", tmp_path / "b"
    trees.run(_config(data, model, first, trials=3))
    trees.run(_config(data, model, second, trials=3))
    for name in ("params.json", "metrics.json", "importance.json", "cv_results.csv"):
        assert (first / name).read_bytes() == (second / name).read_bytes(), name
    assert pq.read_table(first / "valid_pred.parquet").equals(
        pq.read_table(second / "valid_pred.parquet")
    )


def test_an_interrupted_study_resumes_and_keeps_its_first_trials(
    data: Config, tmp_path: Path
) -> None:
    out = tmp_path / "xgb"
    trees.run(_config(data, "xgboost", out, trials=2))
    before = (out / "cv_results.csv").read_text().splitlines()[1:3]
    trees.run(_config(data, "xgboost", out, trials=4))
    after = (out / "cv_results.csv").read_text().splitlines()
    assert len(after) - 1 == 4
    assert after[1:3] == before


def test_the_median_pruner_judges_after_the_second_fold() -> None:
    study = optuna.create_study(
        direction="maximize",
        pruner=optuna.pruners.MedianPruner(
            n_startup_trials=trees._PRUNER_STARTUP, n_warmup_steps=trees._PRUNER_WARMUP_STEPS
        ),
    )
    for _ in range(trees._PRUNER_STARTUP):
        trial = study.ask()
        for step in range(5):
            trial.report(0.9, step)
        study.tell(trial, 0.9)
    bad = study.ask()
    decisions = []
    for step in range(3):
        bad.report(0.1, step)
        decisions.append(bad.should_prune())
    assert [bool(d) for d in decisions] == [False, True, True]


def test_a_dirty_tree_is_refused(
    data: Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(trees, "_git", lambda *args: " M file" if args[0] == "status" else "abc")
    with pytest.raises(_data.TrainError, match="DIRTY_TREE"):
        trees.run(_config(data, "xgboost", tmp_path / "x", require_clean=True))


def test_more_than_ten_percent_excluded_stops_before_training(data: Config, tmp_path: Path) -> None:
    manifest = _data.data_manifest(data.manifest_dir, "S-A")
    manifest["features"]["splits"]["valid"]["devign"]["excluded_share"] = 0.11
    with pytest.raises(_data.TrainError, match="EXCLUDED_SHARE"):
        _data.check_excluded_share(manifest)


def test_a_tampered_features_file_is_refused(data: Config, tmp_path: Path) -> None:
    manifest = _data.data_manifest(data.manifest_dir, "S-A")
    path = data.processed_dir / "S-A" / "valid.features.parquet"
    original = path.read_bytes()
    table = pq.read_table(path)
    column = table.column_names.index(FEATURE_SPEC[0].name)
    changed = table.set_column(
        column, FEATURE_SPEC[0].name, [[float(v) + 1.0 for v in table.column(column).to_pylist()]]
    )
    pq.write_table(changed.cast(table.schema), path)
    try:
        with pytest.raises(_data.TrainError, match="FINGERPRINT_MISMATCH"):
            _data.load_split(data.processed_dir, "S-A", "valid", manifest)
    finally:
        path.write_bytes(original)


def test_mlflow_logs_the_run_to_the_local_file_store(data: Config, tmp_path: Path) -> None:
    trees.run(_config(data, "xgboost", tmp_path / "xgb", trials=1))
    runs = list((tmp_path / "mlruns").rglob("params/seed"))
    assert runs, "no MLflow run was written"
    assert runs[0].read_text().strip() == "42"
    assert any(p.name == "pr_auc" for p in (tmp_path / "mlruns").rglob("metrics/pr_auc"))


def test_outputs_hold_no_code(data: Config, tmp_path: Path) -> None:
    out = tmp_path / "xgb"
    trees.run(_config(data, "xgboost", out, trials=1))
    for path in [*out.iterdir(), *(tmp_path / "mlruns").rglob("*")]:
        if path.is_file():
            assert MARKER.encode() not in path.read_bytes(), path.name
    assert np is not None
