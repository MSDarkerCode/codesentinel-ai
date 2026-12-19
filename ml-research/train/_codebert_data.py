"""Inputs and bookkeeping of the CodeBERT trainer, without torch (T-MLD-005, CODEBERT §4).

Everything here is plain Python, numpy and pyarrow, so the tests can check it in the test process
(torch must not load next to xgboost there) and the GPU notebook needs only the `train/` folder.

* Token files: only `train` and `valid`; a `test*` file in the data folder is refused (EP-1, the
  owner's rule that test tokens never reach the notebook). Each file must match the fingerprint in
  the data manifest.
* Batches: the order of an epoch is a permutation seeded with `seed + epoch`, so a run that resumes
  in the middle of an epoch replays exactly the batches it had not yet seen.
"""

from __future__ import annotations

import hashlib
import json
import math
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import numpy as np
import pyarrow as pa
from _metrics import TrainError
from numpy.typing import NDArray

TRAINING_SPLITS = ("train", "valid")
WARMUP_SHARE = 0.10
ClassWeights = Literal["none", "balanced"]


@dataclass(frozen=True)
class TokenSplit:
    uids: list[str]
    labels: NDArray[np.int64]
    ids: list[list[int]]

    def __len__(self) -> int:
        return len(self.uids)

    def head(self, rows: int | None) -> TokenSplit:
        """The first `rows` rows (a subset for a dry run), or everything."""
        if rows is None or rows >= len(self):
            return self
        return TokenSplit(self.uids[:rows], self.labels[:rows], self.ids[:rows])


@dataclass(frozen=True)
class Plan:
    rows: int
    batch: int
    accumulation: int
    epochs: int
    micro_batches: int
    steps_per_epoch: int
    total_steps: int
    warmup_steps: int


def fingerprint(uids: list[str], labels: list[int], ids: list[list[int]]) -> str:
    """Same bytes as `data/tokens.py` writes into the manifest (a test keeps them equal)."""
    digest = hashlib.sha256()
    for uid, label, row in zip(uids, labels, ids, strict=True):
        digest.update(f"{uid}\n{label}\n".encode() + np.asarray(row, dtype="<i4").tobytes())
    return digest.hexdigest()


def load_manifest(data_dir: Path, version: str) -> dict[str, Any]:
    path = data_dir / f"{version}.json"
    if not path.is_file():
        raise TrainError("NO_DATA_MANIFEST", version=version)
    manifest: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    if manifest.get("version") != version or "tokens" not in manifest:
        raise TrainError("NO_TOKENS_IN_MANIFEST", version=version)
    return manifest


def refuse_test_files(data_dir: Path) -> None:
    """The test split must never be uploaded next to the training data (EP-1)."""
    if any(p.name.startswith("test") for p in data_dir.iterdir()):
        raise TrainError("TEST_FILE_PRESENT")


def load_tokens(data_dir: Path, split: str, manifest: dict[str, Any]) -> TokenSplit:
    if split not in TRAINING_SPLITS:
        raise TrainError("SPLIT_NOT_ALLOWED", split=split)
    path = data_dir / f"{split}.tokens.arrow"
    if not path.is_file():
        raise TrainError("MISSING_TOKENS", split=split)
    with pa.memory_map(str(path)) as source:
        table = pa.ipc.open_file(source).read_all()
    if table.column_names[:4] != ["uid", "label", "commit_id", "input_ids"]:
        raise TrainError("TOKEN_COLUMNS_MISMATCH", split=split)
    uids = [str(u) for u in table.column("uid").to_pylist()]
    labels = [int(v) for v in table.column("label").to_pylist()]
    ids = [list(map(int, row)) for row in table.column("input_ids").to_pylist()]
    if fingerprint(uids, labels, ids) != manifest["tokens"]["fingerprints"].get(split):
        raise TrainError("FINGERPRINT_MISMATCH", split=split)
    if set(labels) - {0, 1}:
        raise TrainError("BAD_LABELS", split=split)
    return TokenSplit(uids, np.asarray(labels, dtype=np.int64), ids)


def make_plan(rows: int, batch: int, accumulation: int, epochs: int) -> Plan:
    micro = math.ceil(rows / batch)
    steps = math.ceil(micro / accumulation)
    total = steps * epochs
    return Plan(rows, batch, accumulation, epochs, micro, steps, total, int(WARMUP_SHARE * total))


def epoch_order(rows: int, seed: int, epoch: int) -> NDArray[np.int64]:
    """The row order of one epoch; depends only on the seed and the epoch number."""
    return np.random.Generator(np.random.PCG64(seed + epoch)).permutation(rows)


def step_groups(order: NDArray[np.int64], plan: Plan) -> list[list[NDArray[np.int64]]]:
    """Micro-batches grouped per optimizer step (the last group of an epoch may be shorter)."""
    micro = [order[i : i + plan.batch] for i in range(0, len(order), plan.batch)]
    return [micro[i : i + plan.accumulation] for i in range(0, len(micro), plan.accumulation)]


def class_weights(labels: NDArray[np.int64], mode: ClassWeights) -> list[float] | None:
    """`None` (plain cross-entropy) or `[1, neg/pos]` (CODEBERT §4, setup S-B)."""
    if mode == "none":
        return None
    positives = int(labels.sum())
    if positives == 0:
        raise TrainError("NO_POSITIVES")
    return [1.0, (len(labels) - positives) / positives]


def git_state(root: Path) -> tuple[str | None, bool]:
    """(commit, dirty) of the checkout; `(None, False)` when git or the repository is missing."""
    git = shutil.which("git")
    if git is None:
        return None, False

    def run(*args: str) -> str:
        done = subprocess.run(  # noqa: S603 - fixed arguments, no shell, no user input
            [git, *args], cwd=root, capture_output=True, text=True, timeout=30, check=False
        )
        return done.stdout.strip() if done.returncode == 0 else ""

    commit = run("rev-parse", "HEAD") or None
    dirty = bool(commit) and bool(run("status", "--porcelain", "--untracked-files=no"))
    return commit, dirty
