"""Validate rule packs, their fixtures and (optionally) their docs (STATIC_ANALYSIS_DESIGN §6, §8).

`uv run python -m app.pipeline.rules.lint app/pipeline/rules/packs [rules/docs]` from `apps/ml`.
Prints one line per problem (file and field names only, never code) and exits 1 on any problem.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from app.pipeline.parse import Language
from app.pipeline.rules.loader import (
    PACKS_DIR,
    RuleLoadError,
    compile_rule,
    read_manifest,
    read_rule_file,
)
from app.pipeline.rules.model import Rule
from app.pipeline.rules.predicates import PREDICATES

FIXTURES_DIR = Path("tests/unit/rules/fixtures")
MIN_FIXTURES = 2
LANGUAGE_BY_SUFFIX: dict[str, Language] = {
    ".c": "c",
    ".cpp": "cpp",
    ".py": "python",
    ".js": "javascript",
}


def load_all(packs_dir: Path, problems: list[str]) -> list[Rule]:
    """Every rule of every pack; each bad file is reported and skipped."""
    rules: list[Rule] = []
    seen: dict[str, str] = {}
    try:
        manifest = read_manifest(packs_dir)
    except RuleLoadError as error:
        problems.append(str(error))
        return rules
    for pack, languages in manifest.languages.items():
        directory = packs_dir / pack
        if not directory.is_dir():
            problems.append(f"{pack}: pack directory is missing")
            continue
        for path in sorted(directory.glob("*.yaml")):
            try:
                rule_file = read_rule_file(path)
                if not set(rule_file.languages) <= set(languages):
                    raise RuleLoadError(f"{rule_file.id}: languages outside pack {pack}")
                rule = compile_rule(rule_file, pack)
            except RuleLoadError as error:
                problems.append(str(error))
                continue
            if rule.id in seen:
                problems.append(f"{rule.id}: defined in {seen[rule.id]} and {pack}")
                continue
            seen[rule.id] = pack
            rules.append(rule)
    return rules


def _check_fixtures(rules: list[Rule], fixtures: Path, problems: list[str]) -> None:
    claimed: set[Path] = set()
    for rule in rules:
        for label, patterns in (
            ("positive", rule.file.tests.positive),
            ("negative", rule.file.tests.negative),
        ):
            files = sorted({p for pattern in patterns for p in fixtures.glob(pattern)})
            if len(files) < MIN_FIXTURES:
                problems.append(
                    f"{rule.id}: needs {MIN_FIXTURES} {label} fixtures, has {len(files)}"
                )
            for path in files:
                claimed.add(path)
                language = LANGUAGE_BY_SUFFIX.get(path.suffix)
                if language is None or language not in rule.file.languages:
                    problems.append(f"{rule.id}: fixture {path.name} is not in a rule language")
    if fixtures.is_dir():
        for path in sorted(p for p in fixtures.glob("*/*") if p.is_file()):
            if path not in claimed:
                problems.append(f"{path.parent.name}/{path.name}: fixture belongs to no rule")


def _check_predicates(rules: list[Rule], problems: list[str]) -> None:
    used = {r.file.predicate for r in rules if r.file.predicate}
    for name in sorted(set(PREDICATES) - used):
        problems.append(f"predicate {name}: registered but no rule uses it")


def _check_docs(rules: list[Rule], docs: Path, problems: list[str]) -> None:
    for rule in rules:
        if not (docs / f"{rule.id}.md").is_file():
            problems.append(f"{rule.id}: rule doc {rule.id}.md is missing")


def lint(
    packs_dir: Path, docs: Path | None, fixtures: Path, *, check_predicates: bool = False
) -> list[str]:
    problems: list[str] = []
    rules = load_all(packs_dir, problems)
    _check_fixtures(rules, fixtures, problems)
    if check_predicates:
        _check_predicates(rules, problems)
    if docs is not None:
        _check_docs(rules, docs, problems)
    return problems


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate rule packs, fixtures and docs.")
    parser.add_argument("packs", type=Path, nargs="?", default=PACKS_DIR)
    parser.add_argument("docs", type=Path, nargs="?", default=None)
    parser.add_argument("--fixtures", type=Path, default=FIXTURES_DIR)
    args = parser.parse_args(argv)
    shipped = args.packs.resolve() == PACKS_DIR.resolve()
    problems = lint(args.packs, args.docs, args.fixtures, check_predicates=shipped)
    for problem in problems:
        print(f"ERROR {problem}", file=sys.stderr)
    if not problems:
        print(f"OK: pack {read_manifest(args.packs).version}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
