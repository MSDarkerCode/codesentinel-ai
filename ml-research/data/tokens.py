"""CodeBERT token files for the training splits (T-MLD-005, DATASET_SPECIFICATION §5.7).

Usage (from `ml-research/`):
    uv run python data/download_codebert_tokenizer.py --record     # once, after the licence gate
    uv run python data/tokens.py --setup S-A

Writes `processed/{setup}/{train,valid}.tokens.arrow`: one row per row the features stage kept, with
`<s>` + the first 510 tokens of the model text + `</s>` (training uses the first window only;
windowing is for inference). The model text, the unit and the exclusion rule are the serving ones
(`_tokens.py`). A row whose text is empty after cleaning is excluded and counted. The **test split
is never tokenized here**, so no test file can reach the GPU notebook. Output is deterministic.
Manifest and report hold counts, hashes, versions and timings only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import _acquire
import _tokens
import features
import numpy as np
import prepare
import pyarrow as pa
import pyarrow.parquet as pq
from _acquire import AcquisitionError
from _report import write_manifest, write_report
from _schema import DataError, Split, read_devign_split
from app.pipeline.tokenize import CLS_ID, PAD_ID, SEP_ID, WINDOW_SIZE
from prepare import Config
from tokenizers import Tokenizer

#: Training and validation only. Test tokens are made by T-MLD-006 on the laptop when it needs them.
SPLITS: tuple[Split, ...] = ("train", "valid")
SOURCE = "codebert_base"
BATCH = 256


@dataclass(frozen=True)
class TokenResult:
    manifest: dict[str, Any]
    outputs: list[Path] = field(default_factory=list)


def tokens_path(processed: Path, setup: str, split: str) -> Path:
    return processed / setup / f"{split}.tokens.arrow"


def _tokenizer_dir(config: Config) -> tuple[Path, str, dict[str, str]]:
    """LIC-3 gate and checksums of the pinned tokenizer files; returns the folder and the facts."""
    source = _acquire.load_source(config.sources_path, SOURCE)
    _acquire.check_gate(source)
    recorded = _acquire.load_checksums(config.checksums_path)
    folder = config.raw_dir / source.id
    hashes: dict[str, str] = {}
    for file in source.files:
        entry = recorded.get(f"{source.id}/{file.name}")
        if entry is None:
            raise DataError("NO_CHECKSUM", source=source.id, file=file.name)
        path = folder / file.name
        if not path.is_file():
            raise DataError("MISSING_FILE", source=source.id, file=file.name)
        if _acquire.sha256_file(path) != entry["sha256"]:
            raise DataError("CHECKSUM_MISMATCH", source=source.id, file=file.name)
        hashes[file.name] = str(entry["sha256"])
    return folder, str(source.revision), hashes


#: Runs in a child process: transformers imports torch, whose OpenMP runtime must never share a
#: process with xgboost's (macOS segfault). The child saves the fast tokenizer's own backend, so
#: `tokenizers` gives exactly the ids `transformers` would, and prints the special token ids.
_EXPORT = (
    "import json, sys\n"
    "from transformers import AutoTokenizer\n"
    "t = AutoTokenizer.from_pretrained(sys.argv[1], local_files_only=True)\n"
    "t.backend_tokenizer.save(sys.argv[2])\n"
    "print(json.dumps([t.cls_token_id, t.pad_token_id, t.sep_token_id]))\n"
)
TOKENIZER_JSON = "tokenizer.json"
_STAMP = ".tokenizer.json.stamp"


def _source_hashes(folder: Path) -> dict[str, str]:
    return {
        p.name: _acquire.sha256_file(p)
        for p in sorted(folder.iterdir())
        if p.is_file() and p.name != TOKENIZER_JSON and not p.name.startswith(".")
    }


def export_tokenizer_json(folder: Path) -> tuple[Path, list[int]]:
    """`folder/tokenizer.json` and the special ids, rebuilt whenever the pinned files change."""
    target = folder / TOKENIZER_JSON
    stamp = folder / _STAMP
    sources = _source_hashes(folder)
    if target.is_file() and stamp.is_file():
        recorded = json.loads(stamp.read_text(encoding="utf-8"))
        if recorded["sources"] == sources and recorded["json"] == _acquire.sha256_file(target):
            return target, list(recorded["special"])
    temporary = folder / (TOKENIZER_JSON + ".part")
    child = subprocess.run(  # noqa: S603 - fixed interpreter and script, paths as arguments
        [sys.executable, "-I", "-c", _EXPORT, str(folder), str(temporary)],
        check=True,
        capture_output=True,
        text=True,
        timeout=300,
    )
    special = [int(i) for i in json.loads(child.stdout.strip().splitlines()[-1])]
    temporary.replace(target)
    record = {"sources": sources, "json": _acquire.sha256_file(target), "special": special}
    stamp.write_text(json.dumps(record, sort_keys=True), encoding="utf-8")
    return target, special


def _load_tokenizer(folder: Path) -> Tokenizer:
    path, special = export_tokenizer_json(folder)
    if tuple(special) != (CLS_ID, PAD_ID, SEP_ID):
        raise DataError("TOKENIZER_SPECIAL_IDS")
    return Tokenizer.from_file(str(path))


def _kept_rows(path: Path) -> dict[str, tuple[int, str]]:
    table = pq.read_table(path, columns=["uid", "label", "commit_id"])
    return {
        uid: (int(label), commit)
        for uid, label, commit in zip(
            table.column("uid").to_pylist(),
            table.column("label").to_pylist(),
            table.column("commit_id").to_pylist(),
            strict=True,
        )
    }


def _write_tokens(
    path: Path, rows: list[tuple[str, int, str]], ids: list[list[int]], lengths: list[int]
) -> None:
    table = pa.table(
        {
            "uid": [r[0] for r in rows],
            "label": pa.array([r[1] for r in rows], pa.int8()),
            "commit_id": [r[2] for r in rows],
            "input_ids": pa.array(ids, pa.list_(pa.int32())),
            "n_tokens": pa.array(lengths, pa.int32()),
        }
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".part")
    with pa.OSFile(str(temporary), "wb") as sink, pa.ipc.new_file(sink, table.schema) as writer:
        writer.write_table(table)
    temporary.replace(path)


def _fingerprint(rows: list[tuple[str, int, str]], ids: list[list[int]]) -> str:
    digest = hashlib.sha256()
    for (uid, label, _), row in zip(rows, ids, strict=True):
        digest.update(f"{uid}\n{label}\n".encode() + np.asarray(row, dtype="<i4").tobytes())
    return digest.hexdigest()


def _digest(hashes: dict[str, str]) -> str:
    """One sha256 over the pinned files' names and hashes (empty for a test tokenizer)."""
    if not hashes:
        return "none"
    lines = "".join(f"{name} {digest}\n" for name, digest in sorted(hashes.items()))
    return hashlib.sha256(lines.encode()).hexdigest()


def _percentile(values: list[int], q: float) -> int:
    return int(np.percentile(values, q)) if values else 0


def run(config: Config, tokenizer_dir: Path | None = None) -> TokenResult:
    """Tokenize the kept rows of train and valid. Raises `DataError`; never echoes content."""
    started = config.clock()
    sources = prepare.check_licences(config)
    verified = {s.id: prepare.verify_files(s, config) for s in sources}
    if "devign" not in verified:
        raise DataError("NO_DEVIGN")
    paths = prepare._devign_files(sources[0], config)
    if tokenizer_dir is None:
        tokenizer_dir, revision, hashes = _tokenizer_dir(config)
    else:  # tests bring their own tokenizer folder
        revision, hashes = "test", {}
    tokenizer = _load_tokenizer(tokenizer_dir)
    tokenizer_json = _acquire.sha256_file(tokenizer_dir / TOKENIZER_JSON)
    previous_path, previous = features._latest_manifest(config.manifest_dir, config.setup)
    if "features" not in previous:
        raise DataError("NO_FEATURES_STAGE", version=previous_path.stem)

    summary: dict[str, Any] = {}
    fingerprints: dict[str, str] = {}
    outputs: list[Path] = []
    for split in SPLITS:
        kept = _kept_rows(features.features_path(config.processed_dir, config.setup, split))
        expected = previous["features"]["splits"][split]["devign"]["rows_out"]
        if len(kept) != expected:
            raise DataError("FEATURES_MANIFEST_MISMATCH", split=split)
        rows: list[tuple[str, int, str]] = []
        texts: list[str] = []
        excluded: Counter[str] = Counter()
        seen = 0
        for record in read_devign_split(paths[split], split):
            if record.uid not in kept:
                continue
            seen += 1
            row = _tokens.row_text(record.code, record.language)
            if row.text is None:
                if row.reason != "EMPTY_AFTER_CLEANING":  # the features stage kept this row
                    raise DataError("FEATURES_TOKENS_MISMATCH", split=split)
                excluded[row.reason] += 1
                continue
            label, commit = kept[record.uid]
            rows.append((record.uid, label, commit))
            texts.append(row.text)
            if seen % 2_000 == 0:
                config.progress(f"{split}: {seen}/{len(kept)} rows")
        if seen != len(kept) or len(rows) + sum(excluded.values()) != seen:
            raise DataError("ROWS_LOST", split=split)

        ids: list[list[int]] = []
        lengths: list[int] = []
        for start in range(0, len(texts), BATCH):
            encoded = tokenizer.encode_batch(texts[start : start + BATCH], add_special_tokens=False)
            for item in encoded:
                full = item.ids
                lengths.append(len(full))
                ids.append([CLS_ID, *full[:WINDOW_SIZE], SEP_ID])
        fingerprints[split] = _fingerprint(rows, ids)
        summary[split] = {
            "devign": {
                "rows_in": seen,
                "rows_out": len(rows),
                "excluded": dict(sorted(excluded.items())),
                "excluded_total": sum(excluded.values()),
                "rows_cut_to_first_window": sum(1 for n in lengths if n > WINDOW_SIZE),
                "n_tokens_p50": _percentile(lengths, 50),
                "n_tokens_p95": _percentile(lengths, 95),
                "n_tokens_max": max(lengths, default=0),
            }
        }
        if config.write_outputs:
            file = tokens_path(config.processed_dir, config.setup, split)
            _write_tokens(file, rows, ids, lengths)
            outputs.append(file)

    today = config.today or date.today()
    version = features._next_version(config.manifest_dir, today)
    manifest = {k: v for k, v in previous.items() if k != "tokens"}
    timings = dict(previous.get("timings_seconds", {}))
    timings["tokens_stage"] = round(config.clock() - started, 2)
    manifest.update(
        {
            "version": version,
            "created": today.isoformat(),
            "derived_from": previous_path.stem,
            "timings_seconds": timings,
            "tokens": {
                # Neutral key names and one combined digest: per-file hashes are in checksums.json,
                # and hex values under keys that contain "token" look like API keys to gitleaks.
                "base_source": SOURCE,
                "base_revision": revision,
                "base_files_digest": _digest(hashes),
                "bpe_json_sha256": tokenizer_json,
                "window_tokens": WINDOW_SIZE,
                "splits_written": list(SPLITS),
                "splits": summary,
                "fingerprints": fingerprints,
            },
        }
    )
    if config.write_outputs:
        manifest_path = config.manifest_dir / f"{version}.json"
        report_path = config.report_dir / f"{version}.md"
        write_manifest(manifest_path, manifest)
        write_report(report_path, manifest)
        outputs += [manifest_path, report_path]
    return TokenResult(manifest, outputs)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Write the CodeBERT token files (train, valid).")
    parser.add_argument("--setup", choices=("S-A", "S-B"), required=True)
    args = parser.parse_args(argv)
    config = Config(setup=args.setup, progress=lambda m: print(m, file=sys.stderr))
    started = time.monotonic()
    try:
        result = run(config)
    except (DataError, AcquisitionError) as error:
        print(f"tokens failed: {error}", file=sys.stderr)
        return 2
    for split, entry in result.manifest["tokens"]["splits"].items():
        row = entry["devign"]
        print(
            f"{split}: in {row['rows_in']} out {row['rows_out']} "
            f"excluded {row['excluded_total']} cut {row['rows_cut_to_first_window']} "
            f"p50 {row['n_tokens_p50']} p95 {row['n_tokens_p95']}"
        )
    print(f"version {result.manifest['version']} in {time.monotonic() - started:.0f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
