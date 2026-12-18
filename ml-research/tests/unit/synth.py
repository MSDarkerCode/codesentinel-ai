"""Synthetic datasets for the data-pipeline tests: generated C functions, never real data."""

from __future__ import annotations

import csv
import random
from collections.abc import Sequence
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

_FILE_PREFIX = {"train": "train", "valid": "validation", "test": "test"}
_OPS = ["+", "-", "*", "/", "%", "&", "|", "^", "<<", ">>"]
_CMP = ["<", ">", "<=", ">=", "==", "!="]


def make_function(seed: int, statements: int = 8, name: str | None = None) -> str:
    """A deterministic, structurally distinct C function (different seeds, different tokens)."""
    rng = random.Random(seed)  # noqa: S311 - synthetic test data
    lines = [f"int {name or f'fn_{seed}'}(int a, int b) {{", "    int acc = a;"]
    for index in range(statements):
        kind = rng.randrange(4)
        op, cmp = rng.choice(_OPS), rng.choice(_CMP)
        n = rng.randrange(2, 90)
        if kind == 0:
            lines.append(f"    acc = acc {op} (b {rng.choice(_OPS)} {n});")
        elif kind == 1:
            lines.append(f"    if (acc {cmp} {n}) {{ acc = acc {op} b; }}")
        elif kind == 2:
            lines.append(f"    for (int i{index} = 0; i{index} {cmp} {n}; i{index}++) acc {op}= b;")
        else:
            lines.append(f"    while (acc {cmp} {n}) {{ acc = acc {op} {n}; b = b {op} 1; }}")
    lines.append("    return acc;")
    lines.append("}")
    return "\n".join(lines) + "\n"


def near_duplicate(code: str) -> str:
    """The same function with one extra statement: a different normalized hash, Jaccard ~0.95.

    Names, numbers and comments are abstracted by normalization, so changing only those would
    give an exact duplicate, not a near one.
    """
    return code.replace("    return acc;", "    acc = acc ^ b;\n    return acc;")


def write_devign(
    directory: Path,
    train: Sequence[tuple[str, int]],
    valid: Sequence[tuple[str, int]],
    test: Sequence[tuple[str, int]],
) -> dict[str, Path]:
    """Write three Devign-shaped Parquet files; returns split name to path."""
    directory.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}
    next_id = 0
    for split, rows in (("train", train), ("valid", valid), ("test", test)):
        ids, funcs, targets, projects, commits = [], [], [], [], []
        for code, label in rows:
            ids.append(next_id)
            funcs.append(code)
            targets.append(bool(label))
            projects.append("qemu" if next_id % 2 else "FFmpeg")
            commits.append(f"{next_id:040x}")
            next_id += 1
        table = pa.table(
            {
                "id": pa.array(ids, pa.int32()),
                "func": pa.array(funcs, pa.string()),
                "target": pa.array(targets, pa.bool_()),
                "project": pa.array(projects, pa.string()),
                "commit_id": pa.array(commits, pa.string()),
            }
        )
        path = directory / f"{_FILE_PREFIX[split]}-00000-of-00001.parquet"
        pq.write_table(table, path)
        paths[split] = path
    return paths


def write_bigvul(path: Path, rows: Sequence[tuple[str, int, str]]) -> Path:
    """A Big-Vul-shaped CSV: (code, label, file name) per row."""
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["func_before", "vul", "project", "commit_id", "CWE ID", "file_name"])
        for index, (code, label, file_name) in enumerate(rows):
            writer.writerow([code, label, "proj", f"{index:040x}", "CWE-119", file_name])
    return path
