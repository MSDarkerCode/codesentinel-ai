"""Valid-split scores shared by the trainers (no torch, no xgboost, so the GPU notebook can use it).

Valid metrics are optimistic: early stopping (and later calibration and thresholds) use the valid
split. The unbiased number is the single test run of T-MLD-006 (EP-1).
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    f1_score,
    log_loss,
    matthews_corrcoef,
    precision_recall_curve,
    roc_auc_score,
)

VALID_NOTE = (
    "valid metrics are optimistic: early stopping and later calibration use the valid split; "
    "the unbiased number is the single final test run"
)


class TrainError(Exception):
    """A refusal with a code and numbers, never a row's content."""

    def __init__(self, code: str, **details: object) -> None:
        extra = " ".join(f"{k}={v}" for k, v in sorted(details.items()))
        super().__init__(f"{code} {extra}".strip())
        self.code = code


def scores(y: NDArray[np.int8], p: NDArray[np.float64]) -> dict[str, float]:
    """Threshold-free and threshold metrics, next to the no-skill baselines (flag everything)."""
    precision, recall, thresholds = precision_recall_curve(y, p)
    f1 = 2 * precision * recall / np.maximum(precision + recall, 1e-12)
    best = int(np.nanargmax(f1[:-1]))
    at_half = (p >= 0.5).astype(int)
    at_best = (p >= thresholds[best]).astype(int)
    base_rate = float(np.mean(y))
    return {
        "pr_auc": float(average_precision_score(y, p)),
        "roc_auc": float(roc_auc_score(y, p)),
        "log_loss": float(log_loss(y, np.clip(p, 1e-7, 1 - 1e-7), labels=[0, 1])),
        "f1_at_0.5": float(f1_score(y, at_half, zero_division=0)),
        "accuracy_at_0.5": float(accuracy_score(y, at_half)),
        "best_f1": float(f1[best]),
        "best_f1_threshold": float(thresholds[best]),
        "mcc_at_best_f1": float(matthews_corrcoef(y, at_best)),
        "flagged_share_at_best_f1": float(np.mean(at_best)),
        "no_skill_pr_auc": base_rate,
        "no_skill_f1": 2 * base_rate / (1 + base_rate),
    }
