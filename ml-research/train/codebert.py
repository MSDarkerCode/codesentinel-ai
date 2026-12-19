"""Fine-tune CodeBERT on the token files (T-MLD-005, CODEBERT_SPECIFICATION §4, MODEL_TRAINING §4).

Usage (GPU notebook, from the cloned repository; see notebooks/codebert_finetune.ipynb):
    python ml-research/train/codebert.py --setup S-A --data DATA_DIR --data-version data-2026.12.5 \
        --base BASE_DIR --base-sha256 HEX --out CHECKPOINT_DIR/RUN_NAME
Dry run on a laptop (tiny random model, no download, CPU):
    uv run python train/codebert.py --setup S-A --data data/processed/S-A \
        --manifest-dir data/manifests --data-version data-2026.12.5 --tiny --subset 256 \
        --epochs 1 --out build/cb-dry

A plain PyTorch loop (the spec allows it) so that resume is exact:
* AdamW (lr 2e-5, weight decay 0.01), linear decay with 10% warm-up, batch 8 x 4 accumulation,
  gradient norm clipped at 1.0, fp16 autocast on CUDA only, seed 42, at most 5 epochs, early
  stopping on valid F1 (at 0.5) with patience 1.
* A checkpoint every 500 optimizer steps and at every epoch end, written atomically. It holds the
  model (safetensors), optimizer, scheduler, scaler, the torch RNG states, the step, the position
  in the epoch, the best F1 and the early-stop counter. Rerunning the same command resumes from
  the latest checkpoint; the epoch order is a permutation seeded with `seed + epoch`, so the
  remaining batches are exactly the ones the interrupted run had not seen.
* `best/` is saved with safetensors (never pickle); checkpoints load with `weights_only=True`.
* Only `train` and `valid` token files are read; a `test*` file in the data folder is refused.
  Valid metrics are optimistic (early stopping uses the valid split).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import sys
import time
import zipfile
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import _codebert_data as cbd
import _metrics
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import sklearn
import torch
import transformers
from _metrics import TrainError
from safetensors.torch import load_file, save_file
from torch import nn
from transformers import RobertaConfig, RobertaForSequenceClassification
from transformers.optimization import get_linear_schedule_with_warmup

REPO_ROOT = Path(__file__).resolve().parents[2]
SEED = 42
PAD_ID = 1
MAX_GRAD_NORM = 1.0
PATIENCE = 1
KEEP_CHECKPOINTS = 2
ETA_AFTER_STEPS = 50
EXIT_INTERRUPTED = 3


@dataclass(frozen=True)
class RunConfig:
    """Everything a resume must agree with (a checkpoint of another run is refused)."""

    setup: str
    data_version: str
    fingerprints: dict[str, str]
    model: str  # "tiny" or the base checkpoint's sha256
    lr: float
    weight_decay: float
    epochs: int
    batch: int
    accumulation: int
    class_weights: str
    subset: int | None
    seed: int
    fp16: bool


@dataclass
class Progress:
    epoch: int = 0
    next_micro: int = 0  # first micro-batch of `epoch` not trained yet (a step boundary)
    global_step: int = 0
    best_f1: float = -1.0
    best_epoch: int = -1
    bad_epochs: int = 0
    done: bool = False
    history: list[dict[str, float]] = field(default_factory=list)


def _args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fine-tune CodeBERT (resumes automatically).")
    parser.add_argument("--setup", choices=("S-A", "S-B"), required=True)
    parser.add_argument("--data", type=Path, required=True, help="folder with the token files")
    parser.add_argument("--manifest-dir", type=Path, help="data manifest folder (default: --data)")
    parser.add_argument("--data-version", required=True)
    parser.add_argument("--out", type=Path, required=True)
    model = parser.add_mutually_exclusive_group(required=True)
    model.add_argument("--base", type=Path, help="folder with codebert-base config and weights")
    model.add_argument("--tiny", action="store_true", help="tiny random model (dry runs, tests)")
    parser.add_argument("--base-sha256", help="expected sha256 of the base weights file")
    parser.add_argument("--lr", type=float, default=2e-5)
    parser.add_argument("--weight-decay", type=float, default=0.01)
    parser.add_argument("--epochs", type=int, default=5)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--accumulation", type=int, default=4)
    parser.add_argument("--eval-batch", type=int, default=32)
    parser.add_argument("--class-weights", choices=("none", "balanced"), default="none")
    parser.add_argument("--subset", type=int, help="use only the first N rows of each split")
    parser.add_argument("--checkpoint-every", type=int, default=500)
    parser.add_argument("--log-every", type=int, default=50)
    parser.add_argument("--threads", type=int, default=0, help="CPU threads (0 = torch default)")
    parser.add_argument("--no-mlflow", action="store_true")
    parser.add_argument("--allow-cpu", action="store_true", help="real base model on CPU")
    parser.add_argument("--allow-dirty", action="store_true", help="tests only; recorded")
    parser.add_argument("--stop-after-steps", type=int, help=argparse.SUPPRESS)  # crash drill
    return parser.parse_args(argv)


def _device(args: argparse.Namespace) -> torch.device:
    if torch.cuda.is_available():
        return torch.device("cuda")
    if not args.tiny and not args.allow_cpu:
        raise TrainError("NO_GPU", hint="real training runs in the GPU notebook (T-HUM-007)")
    return torch.device("cpu")


def _seed_everything(seed: int, device: torch.device) -> None:
    torch.manual_seed(seed)
    np.random.seed(seed)
    if device.type == "cpu":
        torch.use_deterministic_algorithms(True)
    else:
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


def _base_weights(base: Path) -> Path:
    for name in ("model.safetensors", "pytorch_model.bin"):
        if (base / name).is_file():
            return base / name
    raise TrainError("NO_BASE_WEIGHTS")


def _build_model(
    args: argparse.Namespace, vocab: int
) -> tuple[RobertaForSequenceClassification, str]:
    torch.manual_seed(SEED)  # the classifier head (and the tiny model) start the same every time
    if args.tiny:
        config = RobertaConfig(
            vocab_size=vocab,
            hidden_size=32,
            num_hidden_layers=2,
            num_attention_heads=2,
            intermediate_size=64,
            max_position_embeddings=514,
            type_vocab_size=1,
            pad_token_id=PAD_ID,
            bos_token_id=0,
            eos_token_id=2,
        )
        config.num_labels = 2
        return RobertaForSequenceClassification(config), "tiny"
    weights = _base_weights(args.base)
    digest = _sha256(weights)
    if args.base_sha256 and digest != args.base_sha256:
        raise TrainError("BASE_WEIGHTS_SHA256_MISMATCH")
    model = RobertaForSequenceClassification.from_pretrained(str(args.base), num_labels=2)
    return model, digest


def _collate(
    split: cbd.TokenSplit, rows: np.ndarray, device: torch.device
) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
    width = max(len(split.ids[i]) for i in rows)
    ids = torch.full((len(rows), width), PAD_ID, dtype=torch.long)
    mask = torch.zeros((len(rows), width), dtype=torch.long)
    for k, i in enumerate(rows):
        row = split.ids[i]
        ids[k, : len(row)] = torch.tensor(row, dtype=torch.long)
        mask[k, : len(row)] = 1
    labels = torch.as_tensor(split.labels[rows], dtype=torch.long)
    return ids.to(device), mask.to(device), labels.to(device)


def _autocast(device: torch.device, fp16: bool) -> Any:
    return torch.autocast(device_type=device.type, dtype=torch.float16, enabled=fp16)


@torch.no_grad()
def _predict(
    model: nn.Module, split: cbd.TokenSplit, device: torch.device, batch: int, fp16: bool
) -> np.ndarray:
    model.eval()
    order = np.argsort([len(r) for r in split.ids], kind="stable")
    probabilities = np.zeros(len(split), dtype=np.float64)
    for start in range(0, len(order), batch):
        rows = order[start : start + batch]
        ids, mask, _ = _collate(split, rows, device)
        with _autocast(device, fp16):
            logits = model(input_ids=ids, attention_mask=mask).logits
        probabilities[rows] = torch.softmax(logits.float(), dim=-1)[:, 1].cpu().numpy()
    model.train()
    return probabilities


# ───────────────────────── checkpoints ─────────────────────────


def _rng_state(device: torch.device) -> dict[str, Any]:
    state: dict[str, Any] = {"cpu": torch.get_rng_state()}
    if device.type == "cuda":
        state["cuda"] = torch.cuda.get_rng_state_all()
    return state


def _set_rng_state(state: dict[str, Any], device: torch.device) -> None:
    torch.set_rng_state(state["cpu"])
    if device.type == "cuda" and "cuda" in state:
        torch.cuda.set_rng_state_all(state["cuda"])


def _write_json(path: Path, value: object) -> None:
    temporary = path.with_name(path.name + ".part")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temporary.replace(path)


def _save_checkpoint(
    out: Path,
    model: nn.Module,
    optimizer: torch.optim.Optimizer,
    scheduler: Any,
    scaler: torch.amp.GradScaler,
    progress: Progress,
    run: RunConfig,
    device: torch.device,
) -> Path:
    folder = out / "checkpoints"
    folder.mkdir(parents=True, exist_ok=True)
    final = folder / f"step-{progress.global_step:07d}-e{progress.epoch}-m{progress.next_micro}"
    staging = final.with_name(final.name + ".part")
    shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir()
    save_file(
        {k: v.detach().cpu().contiguous() for k, v in model.state_dict().items()},
        str(staging / "model.safetensors"),
    )
    torch.save(
        {
            "optimizer": optimizer.state_dict(),
            "scheduler": scheduler.state_dict(),
            "scaler": scaler.state_dict(),
            "rng": _rng_state(device),
            "progress": asdict(progress),
            "run": asdict(run),
        },
        staging / "trainer_state.pt",
    )
    shutil.rmtree(final, ignore_errors=True)
    staging.replace(final)
    pointer = folder / "latest"
    temporary = folder / "latest.part"
    temporary.write_text(final.name, encoding="utf-8")
    temporary.replace(pointer)
    kept = sorted(p for p in folder.iterdir() if p.is_dir() and not p.name.endswith(".part"))
    for old in kept[:-KEEP_CHECKPOINTS]:
        shutil.rmtree(old)
    return final


def _load_checkpoint(
    out: Path,
    model: nn.Module,
    optimizer: torch.optim.Optimizer,
    scheduler: Any,
    scaler: torch.amp.GradScaler,
    run: RunConfig,
    device: torch.device,
) -> Progress | None:
    pointer = out / "checkpoints" / "latest"
    if not pointer.is_file():
        return None
    folder = out / "checkpoints" / pointer.read_text(encoding="utf-8").strip()
    state = torch.load(folder / "trainer_state.pt", map_location="cpu", weights_only=True)
    if state["run"] != asdict(run):
        raise TrainError("RESUME_CONFIG_MISMATCH", checkpoint=folder.name)
    model.load_state_dict(load_file(str(folder / "model.safetensors"), device="cpu"))
    model.to(device)
    optimizer.load_state_dict(state["optimizer"])
    scheduler.load_state_dict(state["scheduler"])
    if scaler.is_enabled():
        scaler.load_state_dict(state["scaler"])
    _set_rng_state(state["rng"], device)
    progress = Progress(**state["progress"])
    print(f"resumed from {folder.name} (step {progress.global_step})", flush=True)
    return progress


# ───────────────────────── training ─────────────────────────


def _epoch_end(
    args: argparse.Namespace,
    model: RobertaForSequenceClassification,
    valid: cbd.TokenSplit,
    progress: Progress,
    device: torch.device,
    fp16: bool,
    seconds: float,
) -> None:
    probabilities = _predict(model, valid, device, args.eval_batch, fp16)
    metrics = _metrics.scores(valid.labels.astype(np.int8), probabilities)
    entry = {"epoch": float(progress.epoch), "seconds": round(seconds, 2), **metrics}
    progress.history.append(entry)
    f1 = metrics["f1_at_0.5"]
    print(
        f"epoch {progress.epoch}: valid f1@0.5 {f1:.4f} pr_auc {metrics['pr_auc']:.4f} "
        f"roc_auc {metrics['roc_auc']:.4f} ({seconds:.0f}s)",
        flush=True,
    )
    if f1 > progress.best_f1:
        progress.best_f1, progress.best_epoch, progress.bad_epochs = f1, progress.epoch, 0
        best = args.out / "best"
        staging = args.out / "best.part"
        shutil.rmtree(staging, ignore_errors=True)
        model.save_pretrained(str(staging), safe_serialization=True)
        shutil.rmtree(best, ignore_errors=True)
        staging.replace(best)
    else:
        progress.bad_epochs += 1
    progress.epoch += 1
    progress.next_micro = 0
    if progress.bad_epochs >= PATIENCE or progress.epoch >= args.epochs:
        progress.done = True


def train(args: argparse.Namespace) -> int:
    started = time.monotonic()
    commit, dirty = cbd.git_state(REPO_ROOT)
    if dirty and not args.allow_dirty:
        raise TrainError("DIRTY_TREE", hint="commit or stash tracked changes first (R-2)")
    if args.threads:
        torch.set_num_threads(args.threads)
    device = _device(args)
    fp16 = device.type == "cuda"
    manifest_dir = args.manifest_dir or args.data
    manifest = cbd.load_manifest(manifest_dir, args.data_version)
    cbd.refuse_test_files(args.data)
    train_split = cbd.load_tokens(args.data, "train", manifest).head(args.subset)
    valid = cbd.load_tokens(args.data, "valid", manifest).head(args.subset)

    _seed_everything(SEED, device)
    vocab = 1 + max(max(r) for r in [*train_split.ids, *valid.ids])
    model, model_id = _build_model(args, vocab)
    model.to(device)
    run = RunConfig(
        setup=args.setup,
        data_version=args.data_version,
        fingerprints=dict(manifest["tokens"]["fingerprints"]),
        model=model_id,
        lr=args.lr,
        weight_decay=args.weight_decay,
        epochs=args.epochs,
        batch=args.batch,
        accumulation=args.accumulation,
        class_weights=args.class_weights,
        subset=args.subset,
        seed=SEED,
        fp16=fp16,
    )
    plan = cbd.make_plan(len(train_split), args.batch, args.accumulation, args.epochs)
    no_decay = ("bias", "LayerNorm.weight")
    groups = [
        {
            "params": [p for n, p in model.named_parameters() if not n.endswith(no_decay)],
            "weight_decay": args.weight_decay,
        },
        {
            "params": [p for n, p in model.named_parameters() if n.endswith(no_decay)],
            "weight_decay": 0.0,
        },
    ]
    optimizer = torch.optim.AdamW(groups, lr=args.lr, betas=(0.9, 0.999), eps=1e-8)
    scheduler = get_linear_schedule_with_warmup(  # type: ignore[no-untyped-call]
        optimizer, plan.warmup_steps, plan.total_steps
    )
    scaler = torch.amp.GradScaler("cuda", enabled=fp16)
    weights = cbd.class_weights(train_split.labels, args.class_weights)
    loss_fn = nn.CrossEntropyLoss(
        weight=None if weights is None else torch.tensor(weights, device=device)
    )
    args.out.mkdir(parents=True, exist_ok=True)
    progress = _load_checkpoint(args.out, model, optimizer, scheduler, scaler, run, device)
    progress = progress or Progress()
    print(
        f"rows train {len(train_split)} valid {len(valid)}, {plan.steps_per_epoch} steps per "
        f"epoch, {plan.total_steps} max steps, warm-up {plan.warmup_steps}, device {device.type}",
        flush=True,
    )

    model.train()
    eta_from = time.monotonic()
    eta_steps = 0
    while not progress.done:
        epoch_started = time.monotonic()
        order = cbd.epoch_order(len(train_split), SEED, progress.epoch)
        steps = cbd.step_groups(order, plan)
        for index in range(progress.next_micro // plan.accumulation, len(steps)):
            group = steps[index]
            optimizer.zero_grad(set_to_none=True)
            step_loss = 0.0
            for rows in group:
                ids, mask, labels = _collate(train_split, rows, device)
                with _autocast(device, fp16):
                    logits = model(input_ids=ids, attention_mask=mask).logits
                loss = loss_fn(logits.float(), labels) / len(group)
                scaler.scale(loss).backward()
                step_loss += float(loss.detach())
            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(model.parameters(), MAX_GRAD_NORM)
            scaler.step(optimizer)
            scaler.update()
            scheduler.step()
            progress.global_step += 1
            progress.next_micro = (index + 1) * plan.accumulation
            eta_steps += 1
            if progress.global_step % args.log_every == 0:
                print(
                    f"step {progress.global_step} loss {step_loss:.4f} "
                    f"lr {scheduler.get_last_lr()[0]:.2e}",
                    flush=True,
                )
            if eta_steps == ETA_AFTER_STEPS:
                per_step = (time.monotonic() - eta_from) / ETA_AFTER_STEPS
                print(
                    f"estimated time per epoch: {per_step * plan.steps_per_epoch / 60:.1f} min "
                    f"({plan.steps_per_epoch} steps at {per_step:.2f} s, plus validation)",
                    flush=True,
                )
            if args.stop_after_steps and progress.global_step >= args.stop_after_steps:
                print("stopped without saving (crash drill)", flush=True)
                return EXIT_INTERRUPTED
            if progress.global_step % args.checkpoint_every == 0:
                _save_checkpoint(
                    args.out, model, optimizer, scheduler, scaler, progress, run, device
                )
        _epoch_end(args, model, valid, progress, device, fp16, time.monotonic() - epoch_started)
        _save_checkpoint(args.out, model, optimizer, scheduler, scaler, progress, run, device)

    _finish(args, valid, progress, run, device, fp16, commit, dirty, started)
    return 0


def _finish(
    args: argparse.Namespace,
    valid: cbd.TokenSplit,
    progress: Progress,
    run: RunConfig,
    device: torch.device,
    fp16: bool,
    commit: str | None,
    dirty: bool,
    started: float,
) -> None:
    best = RobertaForSequenceClassification.from_pretrained(str(args.out / "best"))
    best.to(device)
    probabilities = _predict(best, valid, device, args.eval_batch, fp16)
    metrics = _metrics.scores(valid.labels.astype(np.int8), probabilities)
    pq.write_table(
        pa.table(
            {
                "uid": valid.uids,
                "label": pa.array(valid.labels.astype(np.int8), pa.int8()),
                "p_raw": pa.array(probabilities, pa.float64()),
            }
        ),
        args.out / "valid_pred.parquet",
    )
    _write_json(args.out / "history.json", progress.history)
    _write_json(
        args.out / "metrics.json",
        {"valid": metrics, "best_epoch": progress.best_epoch, "note": _metrics.VALID_NOTE},
    )
    stage = {
        "commit": commit,
        "dirty_tree": dirty,
        "run": asdict(run),
        "steps": progress.global_step,
        "epochs_trained": progress.epoch,
        "device": torch.cuda.get_device_name(0) if device.type == "cuda" else "cpu",
        "python": platform.python_version(),
        "libraries": {
            "torch": torch.__version__,
            "transformers": transformers.__version__,
            "numpy": np.__version__,
            "pyarrow": pa.__version__,
            "scikit-learn": sklearn.__version__,
        },
        "timings_seconds": {"this_session": round(time.monotonic() - started, 2)},
    }
    _write_json(args.out / "stage.json", stage)
    if not args.no_mlflow:
        _track(args.out, run, progress, metrics, stage)
    print(f"best epoch {progress.best_epoch}: valid f1@0.5 {metrics['f1_at_0.5']:.4f}", flush=True)


def _track(
    out: Path, run: RunConfig, progress: Progress, metrics: dict[str, float], stage: dict[str, Any]
) -> None:
    """One MLflow run per finished training, in `out/mlruns`, zipped for the owner to download."""
    os.environ.setdefault("MLFLOW_ALLOW_FILE_STORE", "true")
    os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
    import mlflow

    mlflow.set_tracking_uri((out / "mlruns").resolve().as_uri())
    mlflow.set_experiment("codesentinel/codebert")
    with mlflow.start_run(run_name=f"codebert-{run.setup}"):
        mlflow.log_params({k: v for k, v in asdict(run).items() if k != "fingerprints"})
        for entry in progress.history:
            step = int(entry["epoch"])
            mlflow.log_metrics({k: v for k, v in entry.items() if k != "epoch"}, step=step)
        mlflow.log_metrics({f"best_{k}": v for k, v in metrics.items()})
        mlflow.set_tags({"commit": str(stage["commit"]), "note": _metrics.VALID_NOTE})
    with zipfile.ZipFile(out / "mlruns.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted((out / "mlruns").rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(out))


def main(argv: Sequence[str] | None = None) -> int:
    args = _args(argv)
    try:
        return train(args)
    except TrainError as error:
        print(f"codebert failed: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
