"""Features stage: `processed/{setup}/{split}.features.parquet` (T-MLD-004, MODEL_TRAINING §3).

    uv run python data/features.py --setup S-A

Reads the rows kept by `prepare.py` (their `meta.parquet`), computes the serving-path vector of each
(`_features.featurize`), writes the feature matrix and the uids of the rows that have none (reason
per row, git-ignored), and records counts only in a new data version: rows in, rows out and
exclusions per split, source and reason (DATASET_SPECIFICATION §5.3). Nothing is dropped silently:
`rows_in = rows_out + sum(excluded)` for every split and source, and the run fails if that is false.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import _features
import numpy as np
import prepare
import pyarrow as pa
import pyarrow.parquet as pq
from _acquire import AcquisitionError
from _report import write_manifest, write_report
from _schema import DataError, Record, Split, read_devign_split
from app.pipeline.features import FEATURE_SPEC
from app.pipeline.rules import pack_version
from prepare import Config

SPLITS: tuple[Split, ...] = ("train", "valid", "test")
#: More exclusions than this share of a split stops the run before training (owner rule).
MAX_EXCLUDED_SHARE = 0.10
FEATURE_COLUMNS = tuple(f.name for f in FEATURE_SPEC)
_VERSION = re.compile(r"^data-(\d{4}\.\d{2})\.(\d+)\.json$")


@dataclass(frozen=True)
class FeatureResult:
    manifest: dict[str, Any]
    outputs: list[Path] = field(default_factory=list)


def features_path(processed: Path, setup: str, split: str) -> Path:
    return processed / setup / f"{split}.features.parquet"


def excluded_path(processed: Path, setup: str, split: str) -> Path:
    return processed / setup / f"{split}.excluded.parquet"


def _latest_manifest(manifest_dir: Path, setup: str) -> tuple[Path, dict[str, Any]]:
    candidates = sorted(
        (
            (int(m.group(2)), p)
            for p in manifest_dir.glob("data-*.json")
            if (m := _VERSION.match(p.name))
        ),
        key=lambda item: (item[1].name[5:12], item[0]),
    )
    for _, path in reversed(candidates):
        manifest: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        if manifest.get("setup") == setup:
            return path, manifest
    raise DataError("NO_DATA_MANIFEST", setup=setup)


def _next_version(manifest_dir: Path, today: date) -> str:
    prefix = f"{today:%Y.%m}"
    numbers = [
        int(m.group(2))
        for p in manifest_dir.glob("data-*.json")
        if (m := _VERSION.match(p.name)) and m.group(1) == prefix
    ]
    return f"data-{prefix}.{max(numbers, default=0) + 1}"


def _meta_rows(path: Path) -> dict[str, tuple[int, str]]:
    table = pq.read_table(path, columns=["uid", "label", "commit_id"])
    uids = table.column("uid").to_pylist()
    labels = table.column("label").to_pylist()
    commits = table.column("commit_id").to_pylist()
    return {u: (int(label), c) for u, label, c in zip(uids, labels, commits, strict=True)}


def _write_features(path: Path, rows: list[tuple[str, int, str, str]], matrix: np.ndarray) -> None:
    columns: dict[str, Any] = {
        "uid": [r[0] for r in rows],
        "label": pa.array([r[1] for r in rows], pa.int8()),
        "commit_id": [r[2] for r in rows],
        "language": [r[3] for r in rows],
    }
    for index, name in enumerate(FEATURE_COLUMNS):
        columns[name] = pa.array(matrix[:, index], pa.float32())
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".part")
    pq.write_table(pa.table(columns), temporary)
    temporary.replace(path)


def _write_excluded(path: Path, rows: list[tuple[str, str]]) -> None:
    table = pa.table({"uid": [r[0] for r in rows], "reason": [r[1] for r in rows]})
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".part")
    pq.write_table(table, temporary)
    temporary.replace(path)


def _fingerprint(uids: Sequence[str], matrix: np.ndarray) -> str:
    digest = hashlib.sha256()
    for uid in uids:
        digest.update(uid.encode() + b"\n")
    digest.update(np.ascontiguousarray(matrix, dtype=np.float32).tobytes())
    return digest.hexdigest()


def constant_features(matrix: np.ndarray) -> list[str]:
    """Names of feature columns with one single value over all rows (needs at least one row)."""
    if matrix.shape[0] == 0:
        return []
    flat = np.all(matrix == matrix[0], axis=0)
    return [name for name, is_flat in zip(FEATURE_COLUMNS, flat, strict=True) if is_flat]


def run(config: Config) -> FeatureResult:
    """Build the features of every kept row. Raises `DataError`; never echoes dataset content."""
    started = config.clock()
    sources = prepare.check_licences(config)
    verified = {s.id: prepare.verify_files(s, config) for s in sources}
    if "devign" not in verified:
        raise DataError("NO_DEVIGN")
    paths = prepare._devign_files(sources[0], config)
    previous_path, previous = _latest_manifest(config.manifest_dir, config.setup)
    today = config.today or date.today()

    split_summary: dict[str, Any] = {}
    fingerprints: dict[str, str] = {}
    warnings: list[str] = list(previous.get("warnings", []))
    outputs: list[Path] = []
    languages: Counter[str] = Counter()

    for split in SPLITS:
        meta = _meta_rows(config.processed_dir / config.setup / f"{split}.meta.parquet")
        kept: list[tuple[str, int, str, str]] = []
        vectors: list[np.ndarray] = []
        excluded: list[tuple[str, str]] = []
        seen = 0
        for record in read_devign_split(paths[split], split):
            if record.uid not in meta:
                continue
            seen += 1
            _score(record, kept, vectors, excluded, languages)
            if seen % 2_000 == 0:
                config.progress(f"{split}: {seen}/{len(meta)} rows")
        if seen != len(meta):
            raise DataError("META_ROW_MISSING", split=split, expected=len(meta), found=seen)
        matrix = (
            np.vstack(vectors).astype(np.float32)
            if vectors
            else np.zeros((0, len(FEATURE_COLUMNS)), np.float32)
        )
        reasons = Counter(reason for _, reason in excluded)
        if len(kept) + len(excluded) != seen:
            raise DataError("ROWS_LOST", split=split)
        share = len(excluded) / seen if seen else 0.0
        split_summary[split] = {
            "devign": {
                "rows_in": seen,
                "rows_out": len(kept),
                "excluded": dict(sorted(reasons.items())),
                "excluded_total": len(excluded),
                "excluded_share": round(share, 4),
            }
        }
        if share > MAX_EXCLUDED_SHARE:
            warnings.append(
                f"{split}: excluded share {share * 100:.2f} percent is over the 10 percent limit"
            )
        fingerprints[split] = _fingerprint([r[0] for r in kept], matrix)
        constant = constant_features(matrix)
        split_summary[split]["devign"]["constant_features"] = constant
        if split == "train" and constant:
            warnings.append(f"train: {len(constant)} features are constant over the kept rows")
        if config.write_outputs:
            features_file = features_path(config.processed_dir, config.setup, split)
            excluded_file = excluded_path(config.processed_dir, config.setup, split)
            _write_features(features_file, kept, matrix)
            _write_excluded(excluded_file, excluded)
            outputs += [features_file, excluded_file]

    version = _next_version(config.manifest_dir, today)
    manifest = {k: v for k, v in previous.items() if k not in {"features", "warnings"}}
    timings = dict(previous.get("timings_seconds", {}))
    timings["features_stage"] = round(config.clock() - started, 2)
    manifest.update(
        {
            "version": version,
            "created": today.isoformat(),
            "derived_from": previous_path.stem,
            "warnings": warnings,
            "timings_seconds": timings,
            "features": {
                "feature_spec": "v1",
                "feature_count": len(FEATURE_COLUMNS),
                "rule_pack": pack_version(),
                "language_hint": "record language",
                "unit_rule": "first non-module unit then module unit else excluded",
                "max_excluded_share": MAX_EXCLUDED_SHARE,
                "serving_languages": dict(sorted(languages.items())),
                "splits": split_summary,
                "fingerprints": fingerprints,
                "pipeline_commit": config.pipeline_commit or prepare._git_commit(),
            },
        }
    )
    if config.write_outputs:
        manifest_path = config.manifest_dir / f"{version}.json"
        report_path = config.report_dir / f"{version}.md"
        write_manifest(manifest_path, manifest)
        write_report(report_path, manifest)
        outputs += [manifest_path, report_path]
    return FeatureResult(manifest, outputs)


def _score(
    record: Record,
    kept: list[tuple[str, int, str, str]],
    vectors: list[np.ndarray],
    excluded: list[tuple[str, str]],
    languages: Counter[str],
) -> None:
    row = _features.featurize(record.code, record.language)
    if row.vector is None or row.reason is not None:
        excluded.append((record.uid, row.reason or "UNKNOWN"))
        return
    languages[row.language or "unknown"] += 1
    kept.append((record.uid, record.label, record.commit_id, row.language or ""))
    vectors.append(row.vector)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Write the feature matrices of the kept rows.")
    parser.add_argument("--setup", choices=("S-A", "S-B"), required=True)
    args = parser.parse_args(argv)
    config = Config(setup=args.setup, progress=lambda m: print(m, file=sys.stderr))
    started = time.monotonic()
    try:
        result = run(config)
    except (DataError, AcquisitionError) as error:
        print(f"features failed: {error}", file=sys.stderr)
        return 2
    info = result.manifest["features"]
    for split, entry in info["splits"].items():
        row = entry["devign"]
        print(
            f"{split}: in {row['rows_in']} out {row['rows_out']} "
            f"excluded {row['excluded_total']} ({row['excluded_share'] * 100:.2f}%)"
        )
    print(f"version {result.manifest['version']} in {time.monotonic() - started:.0f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
