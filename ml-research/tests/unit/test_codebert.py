"""CodeBERT trainer (T-MLD-005): dry run, exact resume, guards, safetensors outputs.

Torch must never load in the test process (its OpenMP runtime crashes next to xgboost's on macOS),
so every run of the trainer is a child process, as it is in the notebook. The torch-free
bookkeeping (`_codebert_data`) is tested directly.
"""

from __future__ import annotations

import json
import random
import re
import shutil
import subprocess
import sys
from pathlib import Path

import _codebert_data as cbd
import numpy as np
import pyarrow.parquet as pq
import pytest
import tokens
from _acquire import sha256_file
from _metrics import TrainError
from safetensors.numpy import load_file

RESEARCH = Path(__file__).resolve().parents[2]
TRAINER = RESEARCH / "train" / "codebert.py"
VERSION = "data-2026.12.9"


def _rows(count: int, seed: int) -> tuple[list[tuple[str, int, str]], list[list[int]]]:
    """Synthetic token rows; label 1 rows carry token 7 so a tiny model can learn something."""
    rng = random.Random(seed)  # noqa: S311 - synthetic test data
    rows, ids = [], []
    for index in range(count):
        label = index % 2
        body = [rng.randrange(8, 60) for _ in range(rng.randrange(4, 30))]
        if label:
            body[rng.randrange(len(body))] = 7
        rows.append((f"devign:{seed}-{index}", label, f"c{index % 5}"))
        ids.append([0, *body, 2])
    return rows, ids


def _dataset(folder: Path, train_rows: int = 48, valid_rows: int = 16) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    fingerprints = {}
    for split, count, seed in (("train", train_rows, 1), ("valid", valid_rows, 2)):
        rows, ids = _rows(count, seed)
        tokens._write_tokens(folder / f"{split}.tokens.arrow", rows, ids, [len(r) for r in ids])
        fingerprints[split] = tokens._fingerprint(rows, ids)
    manifest = {"version": VERSION, "setup": "S-A", "tokens": {"fingerprints": fingerprints}}
    (folder / f"{VERSION}.json").write_text(json.dumps(manifest), encoding="utf-8")
    return folder


def _separable_dataset(folder: Path) -> Path:
    """Label 1 rows use tokens 8-29 and label 0 rows tokens 31-58: a tiny model must learn it."""
    folder.mkdir(parents=True, exist_ok=True)
    fingerprints = {}
    for split, count, seed in (("train", 96, 1), ("valid", 32, 2)):
        rng = random.Random(seed)  # noqa: S311 - synthetic test data
        rows, ids = [], []
        for index in range(count):
            label = index % 2
            low, high = (8, 30) if label else (31, 59)
            body = [rng.randrange(low, high) for _ in range(rng.randrange(4, 20))]
            rows.append((f"devign:{seed}-{index}", label, "c"))
            ids.append([0, *body, 2])
        tokens._write_tokens(folder / f"{split}.tokens.arrow", rows, ids, [len(r) for r in ids])
        fingerprints[split] = tokens._fingerprint(rows, ids)
    manifest = {"version": VERSION, "setup": "S-A", "tokens": {"fingerprints": fingerprints}}
    (folder / f"{VERSION}.json").write_text(json.dumps(manifest), encoding="utf-8")
    return folder


def _train(data: Path, out: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    command = [
        sys.executable,
        str(TRAINER),
        "--setup",
        "S-A",
        "--data",
        str(data),
        "--data-version",
        VERSION,
        "--out",
        str(out),
        "--threads",
        "1",
        "--allow-dirty",
        *extra,
    ]
    if "--base" not in extra:
        command.append("--tiny")
    return subprocess.run(  # noqa: S603 - our own script with fixed arguments
        command, cwd=RESEARCH, capture_output=True, text=True, timeout=600, check=False
    )


SMALL = ("--batch", "4", "--accumulation", "2", "--checkpoint-every", "2", "--no-mlflow")


# ───────────────────────── torch-free bookkeeping ─────────────────────────


def test_the_trainer_fingerprint_equals_the_token_stage_fingerprint() -> None:
    rows, ids = _rows(10, 3)
    expected = tokens._fingerprint(rows, ids)
    assert cbd.fingerprint([r[0] for r in rows], [r[1] for r in rows], ids) == expected


def test_the_plan_follows_the_spec_batch_accumulation_and_ten_percent_warmup() -> None:
    plan = cbd.make_plan(rows=1000, batch=8, accumulation=4, epochs=5)
    assert (plan.micro_batches, plan.steps_per_epoch) == (125, 32)
    assert plan.total_steps == 160
    assert plan.warmup_steps == 16


def test_the_epoch_order_depends_only_on_seed_and_epoch() -> None:
    first = cbd.epoch_order(100, 42, 0)
    assert np.array_equal(first, cbd.epoch_order(100, 42, 0))
    assert not np.array_equal(first, cbd.epoch_order(100, 42, 1))
    assert sorted(first.tolist()) == list(range(100))


def test_step_groups_cover_every_row_once_and_the_last_group_may_be_short() -> None:
    plan = cbd.make_plan(rows=50, batch=8, accumulation=4, epochs=1)
    groups = cbd.step_groups(cbd.epoch_order(50, 42, 0), plan)
    assert [len(g) for g in groups] == [4, 3]
    seen = [int(i) for group in groups for micro in group for i in micro]
    assert sorted(seen) == list(range(50))


def test_class_weights_are_none_or_negatives_over_positives() -> None:
    labels = np.array([0, 0, 0, 1], dtype=np.int64)
    assert cbd.class_weights(labels, "none") is None
    assert cbd.class_weights(labels, "balanced") == [1.0, 3.0]
    with pytest.raises(TrainError, match="NO_POSITIVES"):
        cbd.class_weights(np.zeros(4, dtype=np.int64), "balanced")


def test_ep_1_the_test_split_is_refused(tmp_path: Path) -> None:
    data = _dataset(tmp_path / "data")
    manifest = cbd.load_manifest(data, VERSION)
    with pytest.raises(TrainError, match="SPLIT_NOT_ALLOWED"):
        cbd.load_tokens(data, "test", manifest)
    (data / "test.tokens.arrow").write_bytes(b"")
    with pytest.raises(TrainError, match="TEST_FILE_PRESENT"):
        cbd.refuse_test_files(data)


def test_a_token_file_that_does_not_match_the_manifest_is_refused(tmp_path: Path) -> None:
    data = _dataset(tmp_path / "data")
    manifest = cbd.load_manifest(data, VERSION)
    manifest["tokens"]["fingerprints"]["train"] = "0" * 64
    with pytest.raises(TrainError, match="FINGERPRINT_MISMATCH"):
        cbd.load_tokens(data, "train", manifest)


def test_git_state_reports_a_dirty_tree(tmp_path: Path) -> None:
    executable = shutil.which("git")
    assert executable is not None

    def git(*args: str) -> None:
        subprocess.run([executable, *args], cwd=tmp_path, check=True, capture_output=True)  # noqa: S603

    git("init", "-q")
    git(
        "-c",
        "user.email=t@example.invalid",
        "-c",
        "user.name=t",
        "commit",
        "-q",
        "--allow-empty",
        "-m",
        "x",
    )
    (tmp_path / "f.txt").write_text("a")
    git("add", "f.txt")
    git("-c", "user.email=t@example.invalid", "-c", "user.name=t", "commit", "-q", "-m", "y")
    commit, dirty = cbd.git_state(tmp_path)
    assert commit is not None and len(commit) == 40 and dirty is False
    (tmp_path / "f.txt").write_text("b")
    assert cbd.git_state(tmp_path)[1] is True


# ───────────────────────── the trainer, as a child process ─────────────────────────


def test_a_one_epoch_dry_run_on_a_subset_completes(tmp_path: Path) -> None:
    data = _dataset(tmp_path / "data", train_rows=120)
    out = tmp_path / "run"
    done = _train(
        data, out, "--epochs", "1", "--subset", "100", "--batch", "1", "--accumulation", "1"
    )
    assert done.returncode == 0, done.stderr[-2000:]
    assert "estimated time per epoch" in done.stdout  # printed after the first 50 steps
    assert (out / "best" / "model.safetensors").is_file()
    assert not list(out.rglob("*.bin"))  # never pickle for the model
    metrics = json.loads((out / "metrics.json").read_text())
    assert "optimistic" in metrics["note"]
    assert {"pr_auc", "roc_auc", "f1_at_0.5", "no_skill_f1"} <= set(metrics["valid"])
    assert pq.read_table(out / "valid_pred.parquet").num_rows == 16
    stage = json.loads((out / "stage.json").read_text())
    assert stage["run"]["subset"] == 100 and stage["steps"] == 100
    assert stage["dirty_tree"] in (True, False) and stage["run"]["model"] == "tiny"
    assert (out / "mlruns.zip").is_file()


@pytest.mark.parametrize("crash_at", [5, 8])
def test_resume_after_a_crash_gives_exactly_the_uninterrupted_run(
    tmp_path: Path, crash_at: int
) -> None:
    data = _dataset(tmp_path / "data")
    straight = _train(data, tmp_path / "straight", "--epochs", "2", *SMALL)
    assert straight.returncode == 0, straight.stderr[-2000:]

    interrupted = tmp_path / "interrupted"
    crash = _train(data, interrupted, "--epochs", "2", "--stop-after-steps", str(crash_at), *SMALL)
    assert crash.returncode == 3, crash.stderr[-2000:]
    resumed = _train(data, interrupted, "--epochs", "2", *SMALL)
    assert resumed.returncode == 0, resumed.stderr[-2000:]
    assert "resumed from" in resumed.stdout

    a = load_file(str(tmp_path / "straight" / "best" / "model.safetensors"))
    b = load_file(str(interrupted / "best" / "model.safetensors"))
    assert a.keys() == b.keys()
    assert all(np.array_equal(a[k], b[k]) for k in a)
    history_a = json.loads((tmp_path / "straight" / "history.json").read_text())
    history_b = json.loads((interrupted / "history.json").read_text())
    for x, y in zip(history_a, history_b, strict=True):
        x.pop("seconds"), y.pop("seconds")
        assert x == y
    pred_a = pq.read_table(tmp_path / "straight" / "valid_pred.parquet").to_pydict()
    assert pred_a == pq.read_table(interrupted / "valid_pred.parquet").to_pydict()


def test_the_labels_reach_the_loss_the_right_way_round(tmp_path: Path) -> None:
    data = _separable_dataset(tmp_path / "data")
    out = tmp_path / "run"
    done = _train(
        data,
        out,
        "--epochs",
        "3",
        "--lr",
        "3e-3",
        "--batch",
        "8",
        "--accumulation",
        "1",
        "--no-mlflow",
    )
    assert done.returncode == 0, done.stderr[-2000:]
    valid = json.loads((out / "metrics.json").read_text())["valid"]
    assert valid["roc_auc"] > 0.95 and valid["f1_at_0.5"] > 0.9


def test_checkpoints_load_without_pickle_code_execution() -> None:
    source = TRAINER.read_text(encoding="utf-8")
    calls = re.findall(r"torch\.load\([^)]*\)", source)
    assert calls and all("weights_only=True" in call for call in calls)
    assert "import pickle" not in source and "safe_serialization=True" in source


def test_early_stopping_ends_after_one_epoch_without_improvement(tmp_path: Path) -> None:
    data = _dataset(tmp_path / "data")
    done = _train(data, tmp_path / "run", "--epochs", "5", "--lr", "0", *SMALL)
    assert done.returncode == 0, done.stderr[-2000:]
    history = json.loads((tmp_path / "run" / "history.json").read_text())
    assert len(history) == 2  # epoch 1 did not beat epoch 0, patience 1
    assert json.loads((tmp_path / "run" / "metrics.json").read_text())["best_epoch"] == 0


def test_a_finished_run_rerun_does_not_train_again(tmp_path: Path) -> None:
    data = _dataset(tmp_path / "data")
    first = _train(data, tmp_path / "run", "--epochs", "1", *SMALL)
    assert first.returncode == 0, first.stderr[-2000:]
    again = _train(data, tmp_path / "run", "--epochs", "1", *SMALL)
    assert again.returncode == 0, again.stderr[-2000:]

    def trained(out: str) -> bool:
        return any(line.startswith("epoch ") for line in out.splitlines())

    assert trained(first.stdout) and not trained(again.stdout)
    assert json.loads((tmp_path / "run" / "stage.json").read_text())["steps"] == 6
    assert len(json.loads((tmp_path / "run" / "history.json").read_text())) == 1


def test_a_checkpoint_of_another_configuration_is_refused(tmp_path: Path) -> None:
    data = _dataset(tmp_path / "data")
    out = tmp_path / "run"
    crash = _train(data, out, "--epochs", "2", "--stop-after-steps", "3", *SMALL)
    assert crash.returncode == 3
    other = _train(data, out, "--epochs", "2", "--lr", "3e-5", *SMALL)
    assert other.returncode == 2 and "RESUME_CONFIG_MISMATCH" in other.stderr


def test_a_data_folder_with_test_tokens_is_refused(tmp_path: Path) -> None:
    data = _dataset(tmp_path / "data")
    (data / "test.tokens.arrow").write_bytes(b"")
    done = _train(data, tmp_path / "run", "--epochs", "1", *SMALL)
    assert done.returncode == 2 and "TEST_FILE_PRESENT" in done.stderr


BASE = (
    "import sys, torch\n"
    "from transformers import RobertaConfig, RobertaForSequenceClassification\n"
    "torch.manual_seed(0)\n"
    "c = RobertaConfig(vocab_size=64, hidden_size=32, num_hidden_layers=2, num_attention_heads=2,"
    " intermediate_size=64, max_position_embeddings=514, type_vocab_size=1, pad_token_id=1)\n"
    "m = RobertaForSequenceClassification(c)\n"
    "c.save_pretrained(sys.argv[1])\n"
    "torch.save(m.roberta.state_dict(), sys.argv[1] + '/pytorch_model.bin')\n"
)


def _base(folder: Path) -> str:
    folder.mkdir(parents=True)
    subprocess.run(  # noqa: S603 - fixed interpreter and script
        [sys.executable, "-I", "-c", BASE, str(folder)],
        check=True,
        capture_output=True,
        timeout=300,
    )
    return sha256_file(folder / "pytorch_model.bin")


def test_a_base_checkpoint_needs_a_gpu_unless_allowed(tmp_path: Path) -> None:
    data = _dataset(tmp_path / "data")
    base = tmp_path / "base"
    _base(base)
    done = _train(data, tmp_path / "run", "--base", str(base), "--epochs", "1", *SMALL)
    assert done.returncode == 2 and "NO_GPU" in done.stderr


def test_a_base_checkpoint_loads_after_its_sha256_is_checked(tmp_path: Path) -> None:
    data = _dataset(tmp_path / "data")
    base = tmp_path / "base"
    digest = _base(base)
    wrong = _train(
        data,
        tmp_path / "wrong",
        "--base",
        str(base),
        "--base-sha256",
        "0" * 64,
        "--allow-cpu",
        "--epochs",
        "1",
        *SMALL,
    )
    assert wrong.returncode == 2 and "BASE_WEIGHTS_SHA256_MISMATCH" in wrong.stderr
    right = _train(
        data,
        tmp_path / "right",
        "--base",
        str(base),
        "--base-sha256",
        digest,
        "--allow-cpu",
        "--epochs",
        "1",
        *SMALL,
    )
    assert right.returncode == 0, right.stderr[-2000:]
    stage = json.loads((tmp_path / "right" / "stage.json").read_text())
    assert stage["run"]["model"] == digest


def test_torch_never_loads_in_the_test_process() -> None:
    assert "torch" not in sys.modules
