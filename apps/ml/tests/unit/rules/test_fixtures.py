"""MLT-05: every rule fires on every positive fixture and on no negative fixture."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.pipeline import prepare
from app.pipeline.rules import Rule, default_packs, load_pack, run_rules
from app.pipeline.rules.lint import FIXTURES_DIR, LANGUAGE_BY_SUFFIX, lint
from app.pipeline.rules.loader import PACKS_DIR, read_manifest

FIXTURES = Path(__file__).parent / "fixtures"
_RULES: list[Rule] = [rule for pack in read_manifest().languages for rule in load_pack(pack)]


def _cases(label: str) -> list[tuple[str, Path]]:
    cases = []
    for rule in _RULES:
        patterns = rule.file.tests.positive if label == "pos" else rule.file.tests.negative
        for path in sorted({p for pattern in patterns for p in FIXTURES.glob(pattern)}):
            cases.append((rule.id, path))
    return cases


def _hits(rule_id: str, path: Path) -> list[str]:
    rule = next(r for r in _RULES if r.id == rule_id)
    language = LANGUAGE_BY_SUFFIX[path.suffix]
    prepared = prepare(path.read_text(encoding="utf-8"), language, path.name)
    run = run_rules(prepared, rules=(rule,))
    assert not run.skipped
    return [hit.rule_id for hit in run.hits]


@pytest.mark.parametrize(("rule_id", "path"), _cases("pos"), ids=lambda v: getattr(v, "name", v))
def test_mlt_05_rule_fires_on_its_positive_fixture(rule_id: str, path: Path) -> None:
    assert rule_id in _hits(rule_id, path)


@pytest.mark.parametrize(("rule_id", "path"), _cases("neg"), ids=lambda v: getattr(v, "name", v))
def test_mlt_05_rule_stays_silent_on_its_negative_fixture(rule_id: str, path: Path) -> None:
    assert rule_id not in _hits(rule_id, path)


def test_mlt_05_the_shipped_packs_pass_lint_with_fixtures() -> None:
    assert lint(PACKS_DIR, None, FIXTURES, check_predicates=True) == []


def test_the_default_lint_fixture_path_is_the_one_the_tests_use() -> None:
    assert (Path(__file__).parents[3] / FIXTURES_DIR).resolve() == FIXTURES.resolve()


def test_every_language_has_a_default_pack() -> None:
    for language in ("c", "cpp", "python"):
        assert default_packs(language)  # type: ignore[arg-type]
