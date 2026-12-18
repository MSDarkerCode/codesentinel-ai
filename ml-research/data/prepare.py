"""Dedup + split pipeline for the public datasets (T-MLD-002, ADR-0011, DATASET_SPECIFICATION §5).

Usage (from `ml-research/`):
    uv run python data/prepare.py --setup S-A
    uv run python data/prepare.py --setup S-B        # refused until Big-Vul is approved (D-013)
    uv run python data/prepare.py --setup S-A --check-licences

Stages: licence gate and checksums (LIC-3, MLT-20) → read and digest every function → Devign train
conflict and exact dedup → Devign official-split overlap report → Big-Vul filters, exact and
near-duplicate removal against Devign and itself (S-B only) → leakage assertion (MLT-22) → split
files → manifest and report. Dataset content is untrusted: nothing is executed, no code is logged,
and the committed manifest and report hold counts, rates, hashes, versions and timings only.
Everything is deterministic: seed 42, hashlib hashes, files processed in a fixed order.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
from collections import defaultdict
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, Literal

import _acquire
import pyarrow as pa
import pyarrow.parquet as pq
from _acquire import AcquisitionError, Source
from _dedup import PREFILTER, THRESHOLD, NearIndex, exhaustive_pairs
from _digest import GRAM_SIZE, PERMUTATIONS, SEED, Digest, digest
from _report import write_manifest, write_report
from _schema import DataError, Split, read_bigvul, read_devign
from app.pipeline.parse import grammar_versions

Setup = Literal["S-A", "S-B"]

DATA_DIR = Path(__file__).resolve().parent
REPO_ROOT = DATA_DIR.parents[1]
DEVIGN_SIZES = (21_854, 2_732, 2_732)
BIGVUL_MAX_ERROR_COVERAGE = 0.10
BIGVUL_MIN_STATEMENTS = 3
DRIFT_WARNING_POINTS = 0.02
_SPLITS: tuple[Split, ...] = ("train", "valid", "test")
_BIGVUL_COUNTS = (
    "bigvul_dropped_encoding",
    "bigvul_dropped_parse",
    "bigvul_dropped_trivial",
    "bigvul_dropped_label_conflict_rows",
    "bigvul_dropped_exact_duplicates",
    "bigvul_dropped_exact_in_devign",
    "bigvul_dropped_near_in_devign",
    "bigvul_dropped_near_internal",
)
_VERSION = re.compile(r"^data-(\d{4}\.\d{2})\.(\d+)\.json$")


def _quiet(_message: str) -> None:
    return None


@dataclass(frozen=True)
class Config:
    setup: Setup
    raw_dir: Path = DATA_DIR / "raw"
    processed_dir: Path = DATA_DIR / "processed"
    manifest_dir: Path = DATA_DIR / "manifests"
    report_dir: Path = DATA_DIR.parent / "reports"
    sources_path: Path = DATA_DIR / "sources.yaml"
    checksums_path: Path = DATA_DIR / "checksums.json"
    #: Exact Devign split sizes (MLT-21). `None` skips the check; only tests do that.
    devign_sizes: tuple[int, int, int] | None = DEVIGN_SIZES
    today: date | None = None
    pipeline_commit: str | None = None
    clock: Callable[[], float] = time.monotonic
    progress: Callable[[str], None] = _quiet
    write_outputs: bool = True


@dataclass(frozen=True)
class Result:
    manifest: dict[str, Any]
    #: Split name to `(uid, unit_hash)` of every row kept, in output order.
    kept: dict[str, list[tuple[str, str]]]
    #: sha256 over `kept`: identical across processes, machines and `PYTHONHASHSEED` values.
    fingerprint: str
    #: sha256 over every gram set and MinHash signature: proves the hashing itself is stable.
    signature_fingerprint: str = ""
    outputs: list[Path] = field(default_factory=list)


# ───────────────────────── gate and checksums ─────────────────────────


def required_sources(setup: Setup) -> tuple[str, ...]:
    return ("devign",) if setup == "S-A" else ("devign", "bigvul")


def check_licences(config: Config) -> list[Source]:
    """LIC-3: every source the setup needs must be approved, pinned and listed."""
    sources = []
    for source_id in required_sources(config.setup):
        source = _acquire.load_source(config.sources_path, source_id)
        _acquire.check_gate(source)
        sources.append(source)
    return sources


def verify_files(source: Source, config: Config) -> dict[str, dict[str, object]]:
    """MLT-20: every raw file exists and matches the recorded size and sha256."""
    recorded = _acquire.load_checksums(config.checksums_path)
    verified: dict[str, dict[str, object]] = {}
    for file in source.files:
        entry = recorded.get(f"{source.id}/{file.name}")
        if entry is None:
            raise DataError("NO_CHECKSUM", source=source.id, file=file.name)
        path = config.raw_dir / source.id / file.name
        if not path.is_file():
            raise DataError("MISSING_FILE", source=source.id, file=file.name)
        if path.stat().st_size != entry["size"] or _acquire.sha256_file(path) != entry["sha256"]:
            raise DataError("CHECKSUM_MISMATCH", source=source.id, file=file.name)
        verified[file.name] = {"sha256": entry["sha256"], "size": entry["size"]}
    return verified


def _devign_files(source: Source, config: Config) -> dict[Split, Path]:
    prefixes: dict[str, Split] = {"train": "train", "validation": "valid", "test": "test"}
    mapped: dict[Split, Path] = {}
    for file in source.files:
        for prefix, split in prefixes.items():
            if file.name.startswith(prefix):
                mapped[split] = config.raw_dir / source.id / file.name
    if set(mapped) != set(_SPLITS):
        raise DataError("BAD_SOURCE_FILES", source=source.id)
    return mapped


# ───────────────────────── stages ─────────────────────────


@contextmanager
def _timed(timings: dict[str, float], name: str, clock: Callable[[], float]) -> Iterator[None]:
    start = clock()
    try:
        yield
    finally:
        timings[name] = round(clock() - start, 2)


def _positive_rate(items: Sequence[Digest]) -> float | None:
    return round(sum(d.label for d in items) / len(items), 6) if items else None


def _group_by_hash(items: Sequence[Digest]) -> dict[str, list[Digest]]:
    groups: dict[str, list[Digest]] = defaultdict(list)
    for item in items:
        groups[item.unit_hash].append(item)
    return groups


def _drop_conflicts_and_duplicates(items: Sequence[Digest]) -> tuple[list[Digest], int, int]:
    """Drop every copy of a hash seen with both labels, then keep one copy of the rest."""
    groups = _group_by_hash(items)
    conflicting = {h for h, group in groups.items() if len({d.label for d in group}) > 1}
    kept: list[Digest] = []
    seen: set[str] = set()
    conflict_rows = duplicate_rows = 0
    for item in items:
        if item.unit_hash in conflicting:
            conflict_rows += 1
        elif item.unit_hash in seen:
            duplicate_rows += 1
        else:
            seen.add(item.unit_hash)
            kept.append(item)
    return kept, conflict_rows, duplicate_rows


def _overlap(left: Sequence[Digest], right: Sequence[Digest]) -> dict[str, int]:
    """Rows of `left` with an exact copy in `right`, and with a near (not exact) copy."""
    right_hashes = {d.unit_hash for d in right}
    exact = sum(d.unit_hash in right_hashes for d in left)
    near_rows = {
        i for i, j in exhaustive_pairs(left, right) if left[i].unit_hash != right[j].unit_hash
    }
    return {"exact_rows": exact, "near_rows": len(near_rows)}


def _bigvul_drop_reason(item: Digest) -> str | None:
    """DATASET_SPECIFICATION §5.3 for Big-Vul only (Devign is never filtered)."""
    unparsed = sorted(flag for flag in item.flags if flag.startswith("UNPARSED:"))
    if unparsed:
        return "encoding" if unparsed[0].endswith("BINARY_OR_ENCODING") else "parse"
    if item.error_coverage > BIGVUL_MAX_ERROR_COVERAGE:
        return "parse"
    if "UNSEGMENTED" in item.flags or item.statements < BIGVUL_MIN_STATEMENTS:
        return "trivial"
    return None


def _filter_bigvul(
    items: Sequence[Digest], devign: Sequence[Digest], counts: dict[str, int]
) -> list[Digest]:
    """Clean, conflict-drop, dedup, and remove everything that matches Devign or itself."""
    cleaned: list[Digest] = []
    for item in items:
        reason = _bigvul_drop_reason(item)
        if reason is None:
            cleaned.append(item)
        else:
            counts[f"bigvul_dropped_{reason}"] += 1
    unique, conflicts, duplicates = _drop_conflicts_and_duplicates(cleaned)
    counts["bigvul_dropped_label_conflict_rows"] = conflicts
    counts["bigvul_dropped_exact_duplicates"] = duplicates

    devign_hashes = {d.unit_hash for d in devign}
    devign_index = NearIndex()
    for item in devign:
        devign_index.add(item)
    internal = NearIndex()
    kept: list[Digest] = []
    for item in unique:
        if item.unit_hash in devign_hashes:
            counts["bigvul_dropped_exact_in_devign"] += 1
        elif devign_index.query(item):
            counts["bigvul_dropped_near_in_devign"] += 1
        elif internal.query(item):
            counts["bigvul_dropped_near_internal"] += 1
        else:
            internal.add(item)
            kept.append(item)
    return kept


def assert_no_leakage(bigvul_train: Sequence[Digest], devign_eval: Sequence[Digest]) -> int:
    """MLT-22: no Big-Vul training unit duplicates a Devign valid/test unit (exact or near).

    Independent of the removal code: exact hashes by set, near duplicates by an exhaustive scan
    that does not use LSH banding, so a banding miss cannot hide a leak. Returns units checked.
    """
    eval_hashes = {d.unit_hash for d in devign_eval}
    if any(d.unit_hash in eval_hashes for d in bigvul_train):
        raise DataError("LEAKAGE", kind="exact")
    if exhaustive_pairs(bigvul_train, devign_eval):
        raise DataError("LEAKAGE", kind="near")
    return len(bigvul_train)


# ───────────────────────── outputs ─────────────────────────


def _write_meta(path: Path, items: Sequence[Digest]) -> None:
    table = pa.table(
        {
            "uid": [d.uid for d in items],
            "source": [d.source for d in items],
            "project": [d.project for d in items],
            "commit_id": [d.commit_id for d in items],
            "cwe": pa.array([d.cwe for d in items], pa.string()),
            "language": [d.language for d in items],
            "label": pa.array([d.label for d in items], pa.int8()),
            "official_split": pa.array([d.official_split for d in items], pa.string()),
            "unit_hash": [d.unit_hash for d in items],
            "token_count": pa.array([d.token_count for d in items], pa.int32()),
            "statements": pa.array([d.statements for d in items], pa.int32()),
            "flags": [",".join(sorted(d.flags)) for d in items],
        }
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".part")
    pq.write_table(table, temporary)
    temporary.replace(path)


def _git_commit() -> str:
    git = shutil.which("git")
    if git is None:
        return "unknown"
    try:
        done = subprocess.run(  # noqa: S603 - fixed arguments, no shell, no user input
            [git, "log", "-1", "--format=%H", "--", "apps/ml/app/pipeline"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    value = done.stdout.strip()
    return value if re.fullmatch(r"[0-9a-f]{40}", value) else "unknown"


def _next_version(manifest_dir: Path, today: date) -> str:
    prefix = f"{today:%Y.%m}"
    numbers = [
        int(match.group(2))
        for path in manifest_dir.glob("data-*.json")
        if (match := _VERSION.match(path.name)) and match.group(1) == prefix
    ]
    return f"data-{prefix}.{max(numbers, default=0) + 1}"


def _drift_warnings(manifest_dir: Path, setup: str, splits: dict[str, Any]) -> list[str]:
    """MLT-23 (warning only): positive rate moved by more than 2 points since the last version."""
    previous: dict[str, Any] | None = None
    for path in sorted(manifest_dir.glob("data-*.json")):
        loaded = json.loads(path.read_text(encoding="utf-8"))
        if loaded.get("setup") == setup:
            previous = loaded
    if previous is None:
        return []
    warnings = []
    for split, entry in sorted(splits.items()):
        before = previous["splits"].get(split, {}).get("positive_rate")
        now = entry["positive_rate"]
        if before is not None and now is not None and abs(now - before) > DRIFT_WARNING_POINTS:
            warnings.append(
                f"positive rate of {split} moved by {abs(now - before) * 100:.2f} points "
                f"since {previous['version']}"
            )
    return warnings


def _signature_fingerprint(items: Sequence[Digest]) -> str:
    h = hashlib.sha256()
    for item in items:
        h.update(item.uid.encode())
        h.update(item.grams.tobytes())
        h.update(item.signature.tobytes())
    return h.hexdigest()


def _fingerprint(kept: dict[str, list[tuple[str, str]]]) -> str:
    payload = json.dumps(kept, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode()).hexdigest()


# ───────────────────────── the run ─────────────────────────


def run(config: Config) -> Result:
    """Run the pipeline. Raises `DataError` or `AcquisitionError`; never echoes dataset content."""
    timings: dict[str, float] = {}
    started = config.clock()
    say = config.progress

    with _timed(timings, "gate_and_checksums", config.clock):
        sources = check_licences(config)
        verified = {source.id: verify_files(source, config) for source in sources}
    devign_source = sources[0]

    counts: dict[str, int] = defaultdict(int)
    if config.setup == "S-B":
        counts.update(dict.fromkeys(_BIGVUL_COUNTS, 0))
    with _timed(timings, "read_and_digest_devign", config.clock):
        devign: list[Digest] = []
        for record in read_devign(_devign_files(devign_source, config)):
            devign.append(digest(record))
            if len(devign) % 5_000 == 0:
                say(f"devign: {len(devign)} functions digested")
    by_split: dict[Split, list[Digest]] = {
        s: [d for d in devign if d.official_split == s] for s in _SPLITS
    }
    sizes = tuple(len(by_split[s]) for s in _SPLITS)
    if config.devign_sizes is not None and sizes != config.devign_sizes:  # MLT-21
        raise DataError("DEVIGN_SPLIT_SIZES", train=sizes[0], valid=sizes[1], test=sizes[2])
    for flag, name in (("UNSEGMENTED", "devign_unsegmented"), ("UNPARSED:", "devign_unparsed")):
        counts[name] = sum(any(f.startswith(flag) for f in d.flags) for d in devign)
    counts["devign_partial_parse"] = sum(
        d.error_coverage > BIGVUL_MAX_ERROR_COVERAGE for d in devign
    )

    with _timed(timings, "devign_overlap_report", config.clock):
        overlap = {
            "train_vs_valid": _overlap(by_split["train"], by_split["valid"]),
            "train_vs_test": _overlap(by_split["train"], by_split["test"]),
            "valid_vs_test": _overlap(by_split["valid"], by_split["test"]),
        }

    with _timed(timings, "devign_train_dedup", config.clock):
        train, conflicts, duplicates = _drop_conflicts_and_duplicates(by_split["train"])
    counts["devign_train_dropped_label_conflict_rows"] = conflicts
    counts["devign_train_dropped_exact_duplicates"] = duplicates

    bigvul_kept: list[Digest] = []
    bigvul_all: list[Digest] = []
    bigvul_rows = 0
    if config.setup == "S-B":
        bigvul_source = sources[1]
        with _timed(timings, "read_and_digest_bigvul", config.clock):
            bigvul: list[Digest] = []
            for path in (config.raw_dir / bigvul_source.id / f.name for f in bigvul_source.files):
                for record in read_bigvul(path):
                    bigvul.append(digest(record))
                    if len(bigvul) % 10_000 == 0:
                        say(f"bigvul: {len(bigvul)} functions digested")
            bigvul_rows = len(bigvul)
            bigvul_all = bigvul
        with _timed(timings, "bigvul_filter_and_dedup", config.clock):
            bigvul_kept = _filter_bigvul(bigvul, devign, counts)

    with _timed(timings, "leakage_assertion", config.clock):
        checked = assert_no_leakage(bigvul_kept, by_split["valid"] + by_split["test"])

    splits_out: dict[str, list[Digest]] = {
        "train": train + bigvul_kept,
        "valid": by_split["valid"],
        "test": by_split["test"],
    }
    kept = {name: [(d.uid, d.unit_hash) for d in items] for name, items in splits_out.items()}
    fingerprint = _fingerprint(kept)
    signature_fingerprint = _signature_fingerprint(devign + bigvul_all)
    split_summary = {
        name: {"rows": len(items), "positive_rate": _positive_rate(items)}
        for name, items in splits_out.items()
    }

    today = config.today or date.today()
    manifest_dir = config.manifest_dir
    version = _next_version(manifest_dir, today)
    timings["total"] = round(config.clock() - started, 2)
    source_info: dict[str, Any] = {
        source.id: {
            "licence_id": source.licence_id,
            "revision": source.revision,
            "files": verified[source.id],
            "rows_read": sum(sizes) if source.id == "devign" else bigvul_rows,
        }
        for source in sources
    }
    manifest: dict[str, Any] = {
        "version": version,
        "setup": config.setup,
        "created": today.isoformat(),
        "seed": SEED,
        "outputs_fingerprint": fingerprint,
        "signature_fingerprint": signature_fingerprint,
        "sources": source_info,
        "splits": split_summary,
        "counts": dict(sorted(counts.items())),
        "overlap": overlap,
        "assertions": {
            "checksums": "pass",
            "devign_split_sizes": "pass" if config.devign_sizes is not None else "skipped",
            "labels_are_0_or_1": "pass",
            "bigvul_leakage_units_checked": checked,
            "bigvul_leakage_violations": 0,
        },
        "warnings": _drift_warnings(manifest_dir, config.setup, split_summary),
        "pipeline": {
            "commit": config.pipeline_commit or _git_commit(),
            "grammars": grammar_versions(),
            "minhash": {
                "permutations": PERMUTATIONS,
                "gram": GRAM_SIZE,
                "threshold": THRESHOLD,
                "prefilter": PREFILTER,
            },
        },
        "timings_seconds": timings,
    }

    outputs: list[Path] = []
    if config.write_outputs:
        for name, items in splits_out.items():
            path = config.processed_dir / config.setup / f"{name}.meta.parquet"
            _write_meta(path, items)
            outputs.append(path)
        manifest_path = manifest_dir / f"{version}.json"
        write_manifest(manifest_path, manifest)
        report_path = config.report_dir / f"{version}.md"
        write_report(report_path, manifest)
        outputs += [manifest_path, report_path]
    return Result(manifest, kept, fingerprint, signature_fingerprint, outputs)


# ───────────────────────── CLI ─────────────────────────


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Dedup and split the public datasets.")
    parser.add_argument("--setup", choices=("S-A", "S-B"), required=True)
    parser.add_argument(
        "--check-licences", action="store_true", help="only check the licence gate (LIC-3)"
    )
    args = parser.parse_args(argv)
    config = Config(setup=args.setup, progress=lambda m: print(m, file=sys.stderr))
    try:
        if args.check_licences:
            check_licences(config)
            print("licences ok:", ", ".join(required_sources(config.setup)))
            return 0
        result = run(config)
    except (AcquisitionError, DataError) as error:
        print(f"refused: {error}", file=sys.stderr)
        return 2
    print(f"wrote {result.manifest['version']} ({result.manifest['setup']})")
    print(f"fingerprint {result.fingerprint}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
