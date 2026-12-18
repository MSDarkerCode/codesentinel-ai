"""Run fast rules on one file: `uv run python -m app.pipeline.rules.run --file sample.c`."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

from app.pipeline import prepare
from app.pipeline.parse import SUPPORTED_LANGUAGES
from app.pipeline.rules.fast import run_rules
from app.pipeline.rules.loader import rules_for


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Print the fast-rule hits of a file as JSON lines."
    )
    parser.add_argument("--file", type=Path, required=True)
    parser.add_argument("--language", choices=SUPPORTED_LANGUAGES, default=None)
    parser.add_argument("--rule", default=None, help="run only this rule id")
    args = parser.parse_args(argv)
    prepared = prepare(args.file.read_text(encoding="utf-8"), args.language, args.file.name)
    rules = rules_for(prepared.parsed.language)
    if args.rule is not None:
        rules = tuple(rule for rule in rules if rule.id == args.rule)
    run = run_rules(prepared, rules=rules)
    for hit in run.hits:
        print(json.dumps(asdict(hit)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
