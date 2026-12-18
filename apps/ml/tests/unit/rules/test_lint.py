"""Rule files and packs that must be refused (STATIC_ANALYSIS_DESIGN §2, §6)."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from app.pipeline.rules.lint import lint
from app.pipeline.rules.loader import PACKS_DIR, RuleLoadError, load_pack, read_rule_file

GOOD = yaml.safe_load((PACKS_DIR / "c-core" / "c.gets.yaml").read_text())


def _pack(tmp_path: Path, rule: dict[str, object], name: str | None = None) -> Path:
    packs = tmp_path / "packs"
    (packs / "c-core").mkdir(parents=True)
    (packs / "pack.yaml").write_text('version: "2026.12"\npacks:\n  c-core: [c, cpp]\n')
    (packs / "c-core" / f"{name or rule['id']}.yaml").write_text(yaml.safe_dump(rule))
    return packs


def _fixtures(
    tmp_path: Path, rule_id: str = "c.gets", positives: int = 2, negatives: int = 2
) -> Path:
    root = tmp_path / "fixtures" / rule_id
    root.mkdir(parents=True)
    for i in range(positives):
        (root / f"pos_{i}.c").write_text("int main(void) { return 0; }\n")
    for i in range(negatives):
        (root / f"neg_{i}.c").write_text("int main(void) { return 1; }\n")
    return tmp_path / "fixtures"


def _problems(tmp_path: Path, **changes: object) -> str:
    rule = {**GOOD, **changes}
    return "\n".join(lint(_pack(tmp_path, rule), None, _fixtures(tmp_path)))


def test_a_valid_rule_passes(tmp_path: Path) -> None:
    assert lint(_pack(tmp_path, dict(GOOD)), None, _fixtures(tmp_path)) == []


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"id": "gets"}, "id"),
        ({"cwe": "242"}, "cwe"),
        ({"severity": "urgent"}, "severity"),
        ({"confidence": 1.5}, "confidence"),
        ({"confidence_basis": "guess"}, "confidence_basis"),
        ({"origin": "semgrep-registry"}, "origin"),
        ({"message": "x" * 141}, "message"),
        ({"remediation": ""}, "remediation"),
        ({"category": "correctness"}, "category"),
        ({"languages": ["python"]}, "languages"),
        ({"languages": []}, "languages"),
        ({"cwe": None}, "needs a CWE"),
        ({"surprise": 1}, "surprise"),
    ],
)
def test_a_bad_field_is_named(tmp_path: Path, changes: dict[str, object], field: str) -> None:
    assert field in _problems(tmp_path, **changes)


def test_a_query_that_does_not_compile_is_refused(tmp_path: Path) -> None:
    assert "does not compile" in _problems(tmp_path, query="(call_expression (bogus_node) @match)")


def test_an_anchor_that_is_not_captured_is_refused(tmp_path: Path) -> None:
    assert "anchor" in _problems(tmp_path, anchor="nothing")


def test_a_message_placeholder_without_a_capture_is_refused(tmp_path: Path) -> None:
    assert "uncaptured" in _problems(tmp_path, message="Value {nothing} is risky.")


def test_an_unknown_predicate_is_refused(tmp_path: Path) -> None:
    assert "unknown predicate" in _problems(tmp_path, predicate="no-such-predicate")


def test_the_file_name_must_be_the_rule_id(tmp_path: Path) -> None:
    packs = _pack(tmp_path, dict(GOOD), name="c.other")
    with pytest.raises(RuleLoadError, match="file name"):
        read_rule_file(packs / "c-core" / "c.other.yaml")


def test_load_pack_names_the_file_not_the_content(tmp_path: Path) -> None:
    packs = _pack(tmp_path, {**GOOD, "severity": "urgent"})
    with pytest.raises(RuleLoadError) as error:
        load_pack("c-core", packs)
    assert "c.gets.yaml" in str(error.value)
    assert "urgent" not in str(error.value)


def test_a_rule_with_too_few_fixtures_is_refused(tmp_path: Path) -> None:
    packs = _pack(tmp_path, dict(GOOD))
    problems = lint(packs, None, _fixtures(tmp_path, positives=1, negatives=2))
    assert any("needs 2 positive fixtures" in problem for problem in problems)


def test_a_fixture_that_belongs_to_no_rule_is_refused(tmp_path: Path) -> None:
    packs = _pack(tmp_path, dict(GOOD))
    fixtures = _fixtures(tmp_path)
    (fixtures / "c.gets" / "stray.c").write_text("int x;\n")
    assert any("belongs to no rule" in problem for problem in lint(packs, None, fixtures))


def test_a_missing_rule_doc_is_refused_only_when_docs_are_given(tmp_path: Path) -> None:
    packs = _pack(tmp_path, dict(GOOD))
    fixtures = _fixtures(tmp_path)
    docs = tmp_path / "docs"
    docs.mkdir()
    assert any("c.gets.md is missing" in p for p in lint(packs, docs, fixtures))
    assert lint(packs, None, fixtures) == []


def test_the_same_rule_in_two_packs_is_refused(tmp_path: Path) -> None:
    packs = _pack(tmp_path, dict(GOOD))
    (packs / "pack.yaml").write_text(
        'version: "2026.12"\npacks:\n  c-core: [c, cpp]\n  other: [c, cpp]\n'
    )
    (packs / "other").mkdir()
    (packs / "other" / "c.gets.yaml").write_text(yaml.safe_dump(GOOD))
    assert any("defined in" in problem for problem in lint(packs, None, _fixtures(tmp_path)))
