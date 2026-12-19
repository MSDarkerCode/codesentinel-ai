"""The exact set of files to upload to the GPU notebook's private storage (T-MLD-005, T-HUM-007).

Usage (from `ml-research/`):
    uv run python data/upload_bundle.py --setup S-A [--version data-2026.12.5]

Copies `train.tokens.arrow`, `valid.tokens.arrow` and the data manifest into
`data/processed/{setup}/upload-{version}/` (git-ignored) after checking each token file against the
manifest fingerprint. Nothing from the test split is ever copied. Upload that folder's three files
to a private Google Drive folder or a private Kaggle dataset only (Devign C-UDA: no redistribution).
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import features
import pyarrow as pa
import tokens
from _schema import DataError
from prepare import Config

UPLOAD_SPLITS = ("train", "valid")


def _manifest(config: Config, version: str | None) -> tuple[Path, dict[str, Any]]:
    if version is None:
        path, manifest = features._latest_manifest(config.manifest_dir, config.setup)
    else:
        path = config.manifest_dir / f"{version}.json"
        if not path.is_file():
            raise DataError("NO_DATA_MANIFEST", version=version)
        manifest = json.loads(path.read_text(encoding="utf-8"))
    if "tokens" not in manifest:
        raise DataError("NO_TOKENS_STAGE", version=path.stem)
    return path, manifest


def _check(path: Path, expected: str, split: str) -> None:
    with pa.memory_map(str(path)) as source:
        table = pa.ipc.open_file(source).read_all()
    rows = list(
        zip(
            table.column("uid").to_pylist(),
            table.column("label").to_pylist(),
            table.column("commit_id").to_pylist(),
            strict=True,
        )
    )
    if tokens._fingerprint(rows, table.column("input_ids").to_pylist()) != expected:
        raise DataError("FINGERPRINT_MISMATCH", split=split)


def build(config: Config, version: str | None = None) -> Path:
    manifest_path, manifest = _manifest(config, version)
    folder = config.processed_dir / config.setup / f"upload-{manifest_path.stem}"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    for split in UPLOAD_SPLITS:
        source = tokens.tokens_path(config.processed_dir, config.setup, split)
        if not source.is_file():
            raise DataError("MISSING_TOKENS", split=split)
        _check(source, manifest["tokens"]["fingerprints"][split], split)
        shutil.copy2(source, folder / source.name)
    shutil.copy2(manifest_path, folder / manifest_path.name)
    return folder


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Collect the files to upload (never test).")
    parser.add_argument("--setup", choices=("S-A", "S-B"), required=True)
    parser.add_argument("--version")
    args = parser.parse_args(argv)
    try:
        folder = build(Config(setup=args.setup), args.version)
    except DataError as error:
        print(f"upload bundle failed: {error}", file=sys.stderr)
        return 2
    for path in sorted(folder.iterdir()):
        print(f"{path.name}  {path.stat().st_size / 1024**2:.1f} MiB")
    print(f"upload these files to private storage only: {folder}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
