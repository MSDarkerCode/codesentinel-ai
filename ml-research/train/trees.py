"""Tune and fit the tree models (MODEL_TRAINING §5 and the two model specifications).

    uv run python train/trees.py --model xgboost --setup S-A --trials 50 --out build/xgboost
    uv run python train/trees.py --model gboost  --setup S-A --trials 30 --out build/gboost

Search: Optuna TPE (seed 42) with a median pruner over `StratifiedGroupKFold(5)` grouped by
`commit_id` on the train split, maximising mean PR-AUC. The study lives in `optuna.db`, so an
interrupted run resumes. Final fit: best parameters on the full train split, early stopping or
the model's own stopping as specified, validated on the valid split. Only train and valid are ever
read (EP-1); the test split is not loaded. Outputs hold numbers and uids, never code.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

import _data
import joblib
import numpy as np
import optuna
import pyarrow as pa
import pyarrow.parquet as pq
import sklearn
import xgboost as xgb
from app.pipeline.rules import pack_version
from numpy.typing import NDArray
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    f1_score,
    log_loss,
    matthews_corrcoef,
    precision_recall_curve,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedGroupKFold

Model = Literal["xgboost", "gboost"]
SEED = 42
FOLDS = 5
REPO_ROOT = Path(__file__).resolve().parents[2]
RESEARCH_ROOT = Path(__file__).resolve().parents[1]
#: Early stopping (and later calibration and thresholds) use the valid split, so its metrics are
#: optimistic. The unbiased number is the single test run of T-MLD-006 (EP-1).
VALID_NOTE = (
    "valid metrics are optimistic: early stopping and later calibration use the valid split; "
    "the unbiased number is the single final test run"
)
_PRUNER_STARTUP = 5
_PRUNER_WARMUP_STEPS = (
    1  # the first fold report is not judged; pruning starts after the 2nd fold (MODEL_TRAINING §5)
)


@dataclass(frozen=True)
class TreeConfig:
    model: Model
    setup: str
    trials: int
    out: Path
    #: Threads for the tuning fits (XGBoost `hist` is deterministic on CPU). The final fit uses 1.
    jobs: int = 0
    processed_dir: Path = RESEARCH_ROOT / "data" / "processed"
    manifest_dir: Path = RESEARCH_ROOT / "data" / "manifests"
    tracking_uri: str = f"file:{RESEARCH_ROOT / 'mlruns'}"
    #: R-2: refuse a dirty git tree. Only tests turn this off.
    require_clean: bool = True
    clock: Callable[[], float] = time.monotonic
    progress: Callable[[str], None] = lambda _message: None


@dataclass
class TreeResult:
    params: dict[str, Any]
    metrics: dict[str, Any]
    outputs: list[Path] = field(default_factory=list)


# ───────────────────────── search spaces ─────────────────────────


def suggest_xgboost(trial: optuna.Trial) -> dict[str, Any]:
    return {
        "max_depth": trial.suggest_int("max_depth", 3, 10),
        "learning_rate": trial.suggest_float("learning_rate", 0.01, 0.3, log=True),
        "subsample": trial.suggest_float("subsample", 0.5, 1.0),
        "colsample_bytree": trial.suggest_float("colsample_bytree", 0.5, 1.0),
        "min_child_weight": trial.suggest_float("min_child_weight", 1.0, 10.0),
        "gamma": trial.suggest_float("gamma", 0.0, 5.0),
        "reg_lambda": trial.suggest_float("reg_lambda", 1e-3, 10.0, log=True),
        "reg_alpha": trial.suggest_float("reg_alpha", 1e-4, 1.0, log=True),
        "scale_pos_weight_mode": trial.suggest_categorical(
            "scale_pos_weight_mode", ["none", "balanced"]
        ),
    }


def suggest_gboost(trial: optuna.Trial) -> dict[str, Any]:
    return {
        "n_estimators": trial.suggest_int("n_estimators", 100, 800),
        "learning_rate": trial.suggest_float("learning_rate", 0.01, 0.2, log=True),
        "max_depth": trial.suggest_int("max_depth", 2, 6),
        "subsample": trial.suggest_float("subsample", 0.6, 1.0),
        "min_samples_leaf": trial.suggest_int("min_samples_leaf", 1, 50),
        "max_features": trial.suggest_categorical("max_features", ["sqrt", "all"]),
    }


SUGGEST = {"xgboost": suggest_xgboost, "gboost": suggest_gboost}


def _as_float(value: float | list[float]) -> float:
    return float(value[0] if isinstance(value, list) else value)


def _positive_weight(y: NDArray[np.int8]) -> float:
    positives = int((y == 1).sum())
    return float((len(y) - positives) / positives) if positives else 1.0


def make_xgboost(
    params: dict[str, Any], jobs: int, balance: float, *, early_stopping: bool = True
) -> xgb.XGBClassifier:
    values = {k: v for k, v in params.items() if k != "scale_pos_weight_mode"}
    return xgb.XGBClassifier(
        objective="binary:logistic",
        tree_method="hist",
        max_bin=256,
        n_estimators=2000,
        # Early stopping uses the last metric of the list: PR-AUC.
        eval_metric=["logloss", "aucpr"],
        early_stopping_rounds=50 if early_stopping else None,
        scale_pos_weight=balance if params["scale_pos_weight_mode"] == "balanced" else 1.0,
        random_state=SEED,
        n_jobs=jobs,
        **values,
    )


def make_gboost(params: dict[str, Any]) -> GradientBoostingClassifier:
    values = dict(params)
    max_features = None if values.pop("max_features") == "all" else "sqrt"
    return GradientBoostingClassifier(
        loss="log_loss",
        n_iter_no_change=20,
        validation_fraction=0.1,
        tol=1e-4,
        random_state=SEED,
        max_features=max_features,
        **values,
    )


# ───────────────────────── search ─────────────────────────


def _fit_fold(
    model: Model,
    params: dict[str, Any],
    jobs: int,
    balance: float,
    train: tuple[NDArray[np.float32], NDArray[np.int8]],
    held: tuple[NDArray[np.float32], NDArray[np.int8]],
) -> tuple[float, int]:
    """PR-AUC on the held-out fold and the number of trees used."""
    if model == "xgboost":
        clf = make_xgboost(params, jobs, balance)
        clf.fit(train[0], train[1], eval_set=[held], verbose=False)
        probabilities = clf.predict_proba(held[0], iteration_range=(0, clf.best_iteration + 1))
        trees = int(clf.best_iteration) + 1
    else:
        gbm = make_gboost(params)
        gbm.fit(train[0], train[1])
        probabilities = gbm.predict_proba(held[0])
        trees = int(gbm.n_estimators_)
    return float(average_precision_score(held[1], probabilities[:, 1])), trees


def make_folds(train: _data.Split) -> list[tuple[NDArray[np.intp], NDArray[np.intp]]]:
    """`StratifiedGroupKFold(5)` over the train split, grouped by `commit_id`."""
    splitter = StratifiedGroupKFold(n_splits=FOLDS, shuffle=True, random_state=SEED)
    return list(splitter.split(train.x, train.y, groups=train.groups))


def search(config: TreeConfig, train: _data.Split) -> optuna.Study:
    """Run (or resume) the Optuna study; stops once `config.trials` trials are finished."""
    config.out.mkdir(parents=True, exist_ok=True)
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    study = optuna.create_study(
        study_name=f"{config.model}-{config.setup}",
        storage=f"sqlite:///{config.out / 'optuna.db'}",
        direction="maximize",
        sampler=optuna.samplers.TPESampler(seed=SEED),
        pruner=optuna.pruners.MedianPruner(
            n_startup_trials=_PRUNER_STARTUP, n_warmup_steps=_PRUNER_WARMUP_STEPS
        ),
        load_if_exists=True,
    )
    done = sum(1 for t in study.trials if t.state.is_finished() and t.state.name != "FAIL")
    folds = make_folds(train)
    balance = _positive_weight(train.y)
    suggest = SUGGEST[config.model]

    def objective(trial: optuna.Trial) -> float:
        params = suggest(trial)
        scores: list[float] = []
        used: list[int] = []
        for step, (fit_index, held_index) in enumerate(folds):
            score, trees = _fit_fold(
                config.model,
                params,
                config.jobs,
                balance,
                (train.x[fit_index], train.y[fit_index]),
                (train.x[held_index], train.y[held_index]),
            )
            scores.append(score)
            used.append(trees)
            trial.set_user_attr("fold_scores", scores)
            trial.set_user_attr("fold_trees", used)
            trial.report(float(np.mean(scores)), step)
            if trial.should_prune():
                raise optuna.TrialPruned
        return float(np.mean(scores))

    remaining = config.trials - done
    if remaining > 0:
        study.optimize(objective, n_trials=remaining, catch=())
    return study


def write_cv_results(path: Path, study: optuna.Study) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            ["trial", "state", "mean_pr_auc", *[f"fold_{i}" for i in range(FOLDS)], "params"]
        )
        for trial in study.trials:
            folds = list(trial.user_attrs.get("fold_scores", []))
            folds += [""] * (FOLDS - len(folds))
            writer.writerow(
                [
                    trial.number,
                    trial.state.name,
                    "" if trial.value is None else f"{trial.value:.6f}",
                    *[f"{v:.6f}" if v != "" else "" for v in folds],
                    json.dumps(trial.params, sort_keys=True),
                ]
            )


# ───────────────────────── final fit ─────────────────────────


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _scores(y: NDArray[np.int8], p: NDArray[np.float64]) -> dict[str, float]:
    precision, recall, thresholds = precision_recall_curve(y, p)
    f1 = 2 * precision * recall / np.maximum(precision + recall, 1e-12)
    best = int(np.nanargmax(f1[:-1]))
    at_half = (p >= 0.5).astype(int)
    at_best = (p >= thresholds[best]).astype(int)
    base_rate = float(np.mean(y))
    return {
        "pr_auc": float(average_precision_score(y, p)),
        "roc_auc": float(roc_auc_score(y, p)),
        "log_loss": float(log_loss(y, np.clip(p, 1e-7, 1 - 1e-7))),
        "f1_at_0.5": float(f1_score(y, at_half)),
        "accuracy_at_0.5": float(accuracy_score(y, at_half)),
        "best_f1": float(f1[best]),
        "best_f1_threshold": float(thresholds[best]),
        "mcc_at_best_f1": float(matthews_corrcoef(y, at_best)),
        "flagged_share_at_best_f1": float(np.mean(at_best)),
        "no_skill_pr_auc": base_rate,
        "no_skill_f1": 2 * base_rate / (1 + base_rate),
    }


def fit_final(
    config: TreeConfig, params: dict[str, Any], train: _data.Split, valid: _data.Split
) -> tuple[NDArray[np.float64], dict[str, Any], Path, dict[str, float]]:
    """Refit on the full train split (one thread). Returns valid probabilities and artefacts."""
    balance = _positive_weight(train.y)
    if config.model == "xgboost":
        clf = make_xgboost(params, 1, balance)
        clf.fit(train.x, train.y, eval_set=[(valid.x, valid.y)], verbose=False)
        booster = clf.get_booster()
        booster.feature_names = list(_data.FEATURE_NAMES)
        trees = int(clf.best_iteration) + 1
        probabilities = clf.predict_proba(valid.x, iteration_range=(0, trees))[:, 1]
        path = config.out / "model.ubj"
        booster.save_model(path)
        gain = booster.get_score(importance_type="gain")
        importance = {name: _as_float(gain.get(name, 0.0)) for name in _data.FEATURE_NAMES}
        extra = {"best_iteration": int(clf.best_iteration), "n_trees": trees}
    else:
        gbm = make_gboost(params)
        gbm.fit(train.x, train.y)
        probabilities = gbm.predict_proba(valid.x)[:, 1]
        path = config.out / "model.joblib"
        joblib.dump(gbm, path, compress=3)
        importance = {
            name: float(v)
            for name, v in zip(_data.FEATURE_NAMES, gbm.feature_importances_, strict=True)
        }
        extra = {
            "n_estimators_used": int(gbm.n_estimators_),
            "sklearn_version": sklearn.__version__,
        }
    return probabilities.astype(np.float64), extra, path, importance


def _git(*args: str) -> str:
    git = shutil.which("git")
    if git is None:
        raise _data.TrainError("NO_GIT")
    done = subprocess.run(  # noqa: S603 - fixed arguments, no shell, no user input
        [git, *args], cwd=REPO_ROOT, capture_output=True, text=True, timeout=30, check=False
    )
    return done.stdout.strip()


def _write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def run(config: TreeConfig) -> TreeResult:
    """Tune, fit and write the artefacts. Raises `TrainError`; never echoes dataset content."""
    started = config.clock()
    commit = _git("rev-parse", "HEAD")
    if config.require_clean and _git("status", "--porcelain", "--untracked-files=no"):
        raise _data.TrainError("DIRTY_TREE")
    manifest = _data.data_manifest(config.manifest_dir, config.setup)
    _data.check_excluded_share(manifest)
    train = _data.load_split(config.processed_dir, config.setup, "train", manifest)
    valid = _data.load_split(config.processed_dir, config.setup, "valid", manifest)
    config.progress(f"train {len(train.uids)} rows, valid {len(valid.uids)} rows")

    study = search(config, train)
    complete = [t for t in study.trials if t.state.name == "COMPLETE"]
    if not complete:
        raise _data.TrainError("NO_COMPLETE_TRIAL")
    best = study.best_trial
    search_done = config.clock()
    probabilities, extra, model_path, importance = fit_final(config, best.params, train, valid)
    metrics = _scores(valid.y, probabilities)
    metrics["cv_mean_pr_auc"] = float(best.value) if best.value is not None else float("nan")
    metrics["trials_complete"] = float(len(complete))
    metrics["trials_pruned"] = float(sum(1 for t in study.trials if t.state.name == "PRUNED"))

    params = {
        "model": config.model,
        "setup": config.setup,
        "feature_spec": "v1",
        "feature_names": list(_data.FEATURE_NAMES),
        "hyperparameters": best.params,
        "best_trial": best.number,
        "seed": SEED,
        "folds": FOLDS,
        "trials_requested": config.trials,
        "final_fit_threads": 1,
        "data_version": manifest["version"],
        "rule_pack": pack_version(),
        **extra,
    }
    pred_path = config.out / "valid_pred.parquet"
    pq.write_table(
        pa.table(
            {"uid": valid.uids, "label": pa.array(valid.y, pa.int8()), "p_raw": probabilities}
        ),
        pred_path,
    )
    outputs = [model_path, pred_path]
    for name, value in (
        ("params.json", params),
        ("metrics.json", {"valid": metrics, "note": VALID_NOTE}),
        ("importance.json", importance),
    ):
        _write_json(config.out / name, value)
        outputs.append(config.out / name)
    write_cv_results(config.out / "cv_results.csv", study)
    outputs += [config.out / "cv_results.csv", config.out / "optuna.db"]
    stage = {
        "inputs": {
            "train.features.parquet": train.sha256,
            "valid.features.parquet": valid.sha256,
            "data_version": manifest["version"],
            "features_fingerprints": manifest["features"]["fingerprints"],
        },
        "output_sha256": {model_path.name: sha256_file(model_path)},
        "commit": commit,
        "python": platform.python_version(),
        "libraries": {
            "xgboost": xgb.__version__,
            "scikit-learn": sklearn.__version__,
            "optuna": optuna.__version__,
            "numpy": np.__version__,
        },
        "timings_seconds": {
            "search": round(search_done - started, 2),
            "final_fit": round(config.clock() - search_done, 2),
            "total": round(config.clock() - started, 2),
        },
    }
    _write_json(config.out / "stage.json", stage)
    outputs.append(config.out / "stage.json")
    _track(config, params, metrics, stage, commit)
    return TreeResult(params, metrics, outputs)


def _track(
    config: TreeConfig,
    params: dict[str, Any],
    metrics: dict[str, Any],
    stage: dict[str, Any],
    commit: str,
) -> None:
    """MODEL_TRAINING R-6: one MLflow run per invocation in the local file store."""
    os.environ.setdefault("MLFLOW_ALLOW_FILE_STORE", "true")
    os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
    import mlflow

    mlflow.set_tracking_uri(config.tracking_uri)
    mlflow.set_experiment("codesentinel/trees")
    with mlflow.start_run(run_name=f"{config.model}-{config.setup}"):
        mlflow.set_tags(
            {
                "commit": commit,
                "data_version": params["data_version"],
                "model": config.model,
                "valid_metrics": "optimistic",
            }
        )
        mlflow.log_params(
            {
                "seed": SEED,
                "folds": FOLDS,
                "trials_requested": config.trials,
                "rule_pack": params["rule_pack"],
                "feature_spec": "v1",
                **{f"hp.{k}": v for k, v in params["hyperparameters"].items()},
                **{f"lib.{k}": v for k, v in stage["libraries"].items()},
            }
        )
        mlflow.log_metrics({k: float(v) for k, v in metrics.items()})
        for name in ("params.json", "metrics.json", "cv_results.csv", "stage.json"):
            mlflow.log_artifact(str(config.out / name))


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Tune and fit XGBoost or Gradient Boosting.")
    parser.add_argument("--model", choices=("xgboost", "gboost"), required=True)
    parser.add_argument("--setup", choices=("S-A", "S-B"), required=True)
    parser.add_argument("--trials", type=int, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=0, help="threads for tuning (0 = all cores)")
    args = parser.parse_args(argv)
    config = TreeConfig(
        model=args.model,
        setup=args.setup,
        trials=args.trials,
        out=args.out,
        jobs=args.jobs,
        progress=lambda m: print(m, file=sys.stderr),
    )
    try:
        result = run(config)
    except _data.TrainError as error:
        print(f"training refused: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result.metrics, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
