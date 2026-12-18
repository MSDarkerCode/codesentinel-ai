"""Time the fast rules over a folder of source files (STATIC_ANALYSIS_DESIGN §3, MLT performance).

`uv run python -m app.pipeline.rules.bench --dir DIR --language c` prints the whole-pack p50/p95/max
per file and each rule's cost (its run minus an empty run), in milliseconds. It measures; it asserts
nothing. File contents are read, parsed and discarded, never printed.
"""

from __future__ import annotations

import argparse
import json
import statistics
import time
from collections.abc import Sequence
from pathlib import Path

from app.pipeline import Prepared, prepare
from app.pipeline.errors import PipelineError
from app.pipeline.parse import SUPPORTED_LANGUAGES
from app.pipeline.rules.fast import run_rules
from app.pipeline.rules.loader import rules_for

_SUFFIX = {".c": "c", ".h": "c", ".cc": "cpp", ".cpp": "cpp", ".py": "python", ".js": "javascript"}


def _ms(run: object) -> float:
    start = time.perf_counter()
    run()  # type: ignore[operator]
    return (time.perf_counter() - start) * 1000


def _p95(values: Sequence[float]) -> float:
    return statistics.quantiles(values, n=100)[94] if len(values) > 1 else values[0]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Time the fast rules over a folder of files.")
    parser.add_argument("--dir", type=Path, required=True)
    parser.add_argument("--language", choices=SUPPORTED_LANGUAGES, required=True)
    parser.add_argument("--limit", type=int, default=300)
    args = parser.parse_args(argv)
    files = [p for p in sorted(args.dir.rglob("*")) if _SUFFIX.get(p.suffix) == args.language]
    prepared: list[Prepared] = []
    for path in files[: args.limit]:
        try:
            prepared.append(prepare(path.read_text(encoding="utf-8"), args.language, path.name))
        except PipelineError:
            continue
    if len(prepared) < 2:
        raise SystemExit("need at least 2 parsable files")
    rules = rules_for(args.language)
    whole = [_ms(lambda p=p: run_rules(p, rules=rules)) for p in prepared]
    empty = [_ms(lambda p=p: run_rules(p, rules=())) for p in prepared]
    cost = {}
    for rule in rules:
        each = [
            _ms(lambda p=p, r=rule: run_rules(p, rules=(r,))) - base
            for p, base in zip(prepared, empty, strict=True)
        ]
        cost[rule.id] = {"mean_ms": round(statistics.mean(each), 4), "p95_ms": round(_p95(each), 4)}
    print(
        json.dumps(
            {
                "files": len(prepared),
                "rules": len(rules),
                "pack_ms": {
                    "p50": round(statistics.median(whole), 3),
                    "p95": round(_p95(whole), 3),
                    "max": round(max(whole), 3),
                },
                "rule_cost": cost,
            },
            indent=1,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
