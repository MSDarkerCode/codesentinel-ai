"""Inputs of the tree trainers: train and valid features only, checked (MODEL_TRAINING §5, EP-1).

The test split is never loaded here (`load_split` refuses it; only `eval/benchmark.py --final` may
read it, MODEL_TRAINING R-4). The features file must match the recorded fingerprint and hold the
FEATURE_SPEC v1 columns in order (MLT-13), and no split may have more than 10% excluded rows.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow.parquet as pq
from app.pipeline.features import FEATURE_SPEC
from numpy.typing import NDArray

FEATURE_NAMES = tuple(f.name for f in FEATURE_SPEC)
TRAINING_SPLITS = ("train", "valid")
MAX_EXCLUDED_SHARE = 0.10
_VERSION = re.compile(r"^data-(\d{4}\.\d{2})\.(\d+)\.json$")


class TrainError(Exception):
    """A refusal with a code and numbers, never a row's content."""

    def __init__(self, code: str, **details: object) -> None:
        extra = " ".join(f"{k}={v}" for k, v in sorted(details.items()))
        super().__init__(f"{code} {extra}".strip())
        self.code = code


@dataclass(frozen=True)
class Split:
    uids: list[str]
    x: NDArray[np.float32]
    y: NDArray[np.int8]
    groups: list[str]
    sha256: str


def fingerprint(uids: list[str], matrix: NDArray[np.float32]) -> str:
    """The digest `data/features.py` records for a features file."""
    digest = hashlib.sha256()
    for uid in uids:
        digest.update(uid.encode() + b"\n")
    digest.update(np.ascontiguousarray(matrix, dtype=np.float32).tobytes())
    return digest.hexdigest()


def data_manifest(manifest_dir: Path, setup: str) -> dict[str, Any]:
    """The newest data manifest of the setup that has a features section."""
    found = sorted(
        (m.group(1), int(m.group(2)), p)
        for p in manifest_dir.glob("data-*.json")
        if (m := _VERSION.match(p.name))
    )
    for _, _, path in reversed(found):
        manifest: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        if manifest.get("setup") == setup and "features" in manifest:
            return manifest
    raise TrainError("NO_FEATURES_MANIFEST", setup=setup)


def check_excluded_share(manifest: dict[str, Any]) -> None:
    for split, sources in manifest["features"]["splits"].items():
        for source, entry in sources.items():
            if entry["excluded_share"] > MAX_EXCLUDED_SHARE:
                raise TrainError(
                    "EXCLUDED_SHARE", split=split, source=source, share=entry["excluded_share"]
                )


def load_split(processed: Path, setup: str, split: str, manifest: dict[str, Any]) -> Split:
    if split not in TRAINING_SPLITS:
        raise TrainError("SPLIT_NOT_ALLOWED", split=split)
    path = processed / setup / f"{split}.features.parquet"
    if not path.is_file():
        raise TrainError("MISSING_FEATURES", split=split)
    table = pq.read_table(path)
    if tuple(table.column_names[4:]) != FEATURE_NAMES or tuple(table.column_names[:4]) != (
        "uid",
        "label",
        "commit_id",
        "language",
    ):
        raise TrainError("FEATURE_COLUMNS_MISMATCH", split=split)
    x = np.column_stack([table.column(n).to_numpy() for n in FEATURE_NAMES]).astype(np.float32)
    uids = [str(u) for u in table.column("uid").to_pylist()]
    if not np.isfinite(x).all():
        raise TrainError("NON_FINITE_FEATURES", split=split)
    recorded = manifest["features"]["fingerprints"][split]
    if fingerprint(uids, x) != recorded:
        raise TrainError("FINGERPRINT_MISMATCH", split=split)
    y = np.asarray(table.column("label").to_pylist(), dtype=np.int8)
    if not set(np.unique(y).tolist()) <= {0, 1}:
        raise TrainError("BAD_LABELS", split=split)
    groups = [str(c) for c in table.column("commit_id").to_pylist()]
    return Split(uids, x, y, groups, hashlib.sha256(path.read_bytes()).hexdigest())
