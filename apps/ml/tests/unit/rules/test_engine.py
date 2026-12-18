"""Fast engine behaviour (STATIC_ANALYSIS_DESIGN §3): attach, dedupe, caps, time cap, isolation."""

from __future__ import annotations

import dataclasses

import pytest
import structlog

from app.pipeline import prepare
from app.pipeline.errors import PipelineError
from app.pipeline.features import contexts_for, extract
from app.pipeline.parse import Deadline
from app.pipeline.rules import fast, rules_for, run_rules
from app.pipeline.rules.model import Rule, RuleFile
from app.pipeline.rules.predicates import PREDICATES

C = """\
#include <string.h>

void first(char *out, const char *in)
{
    strcpy(out, in);
    out[0] = 0;
}

void second(char *out, const char *in)
{
    gets(out);
    strcpy(out, in);
}
"""


def _rule(rule_id: str) -> Rule:
    return next(r for r in rules_for("c") if r.id == rule_id)


def test_hits_attach_to_the_innermost_unit_with_one_based_positions() -> None:
    run = run_rules(prepare(C, "c"))
    by_rule = {(h.rule_id, h.unit_id): h for h in run.hits}
    strcpy_first = by_rule[("c.unsafe-strcpy", "u_3-7")]
    assert (strcpy_first.start_line, strcpy_first.start_col) == (5, 5)
    assert (strcpy_first.end_line, strcpy_first.end_col) == (5, 20)
    assert by_rule[("c.gets", "u_9-13")].start_line == 11
    assert by_rule[("c.unsafe-strcpy", "u_9-13")].start_line == 12


def test_hits_are_ordered_by_position_and_repeat_exactly() -> None:
    first = run_rules(prepare(C, "c"))
    second = run_rules(prepare(C, "c"))
    assert first == second
    starts = [hit.start_byte for hit in first.hits]
    assert starts == sorted(starts)


def test_a_hit_outside_every_unit_has_no_unit_id() -> None:
    run = run_rules(prepare("gets(buffer);\n", "c"))
    assert [(h.rule_id, h.unit_id) for h in run.hits] == [("c.gets", None)]


def test_the_columns_count_characters_not_bytes() -> None:
    source = "void f(void)\n{\n    /* ééé */ gets(b);\n}\n"
    hit = run_rules(prepare(source, "c")).hits[0]
    assert (hit.start_line, hit.start_col) == (3, 15)


def test_overlapping_matches_of_one_rule_in_one_unit_become_one_hit() -> None:
    source = (
        "void f(char *a, char *b, char *c)\n{\n    strcpy(a, b);\n    strcpy(a, strcpy(b, c));\n}\n"
    )
    hits = [h for h in run_rules(prepare(source, "c")).hits if h.rule_id == "c.unsafe-strcpy"]
    assert len(hits) == 2


def test_message_copies_only_identifiers_and_caps_their_length() -> None:
    source = (
        "void f(char *a, char *b)\n{\n    strcpy(a[0], b->name);\n"
        f"    strcpy({'x' * 60}, b);\n}}\n"
    )
    messages = [h.message for h in run_rules(prepare(source, "c")).hits]
    assert messages == [
        "strcpy copies 'b->name' into '…' without checking its length.",
        "strcpy copies 'b' into '…' without checking its length.",
    ]


def test_hits_become_the_rule_signal_features() -> None:
    prepared = prepare(C, "c")
    run = run_rules(prepared)
    hits = [h.to_rule_hit() for h in run.hits]
    contexts = contexts_for(prepared, hits)
    matrix = extract(contexts)
    names = {c.name: row for c, row in zip(contexts, matrix, strict=True)}
    # Rows 42-45 are columns 41-44. `first`: one high hit; `second`: a critical (gets) and a high.
    low_to_critical = slice(41, 45)
    assert tuple(names["first"][low_to_critical]) == (0, 0, 1, 0)
    assert tuple(names["second"][low_to_critical]) == (0, 0, 1, 1)


def test_an_expired_deadline_raises_the_typed_timeout() -> None:
    times = iter([0.0, 0.0, 10.0, 10.0, 10.0, 10.0, 10.0])
    deadline = Deadline(1.0, clock=lambda: next(times, 10.0))
    with pytest.raises(PipelineError) as error:
        run_rules(prepare(C, "c"), deadline=deadline)
    assert (error.value.code, error.value.reason) == ("PARSE_ERROR", "TIMEOUT")
    assert error.value.details == {"stage": "rules"}


def test_a_raising_predicate_skips_only_its_rule_and_logs_the_rule_id() -> None:
    broken = _rule("c.unsafe-strcpy")
    file = dataclasses.replace  # keep the import used by type checkers honest
    assert file is dataclasses.replace
    patched = Rule(
        RuleFile.model_validate({**broken.file.model_dump(), "predicate": "boom"}),
        broken.pack,
        broken.queries,
    )

    def boom(_context: object) -> bool:
        raise RuntimeError("secret-looking source text must not be logged")

    PREDICATES["boom"] = boom  # type: ignore[assignment]
    try:
        with structlog.testing.capture_logs() as logs:
            run = run_rules(prepare(C, "c"), rules=(patched, _rule("c.gets")))
    finally:
        del PREDICATES["boom"]
    assert run.skipped == ("c.unsafe-strcpy",)
    assert [h.rule_id for h in run.hits] == ["c.gets"]
    assert logs == [
        {
            "rule_id": "c.unsafe-strcpy",
            "error": "RuntimeError",
            "event": "rule_skipped",
            "log_level": "warning",
        }
    ]


def test_hits_per_rule_are_capped_and_flagged(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(fast, "MAX_HITS_PER_RULE", 3)
    body = "".join(f"    gets(b{i});\n" for i in range(10))
    run = run_rules(prepare(f"void f(void)\n{{\n{body}}}\n", "c"), rules=(_rule("c.gets"),))
    assert len(run.hits) == 3
    assert run.truncated


def test_hits_per_file_are_capped_and_flagged(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(fast, "MAX_HITS_PER_FILE", 4)
    body = "".join(f"    gets(b{i});\n    strcpy(a, b{i});\n" for i in range(5))
    run = run_rules(prepare(f"void f(char *a)\n{{\n{body}}}\n", "c"))
    assert len(run.hits) == 4
    assert run.truncated


def test_a_pack_selection_restricts_the_rules() -> None:
    assert run_rules(prepare(C, "c"), packs=()).hits == ()


@pytest.mark.parametrize("language", ["c", "cpp", "python", "javascript"])
def test_rules_for_returns_only_rules_that_list_the_language(language: str) -> None:
    rules = rules_for(language)  # type: ignore[arg-type]
    assert rules
    assert all(language in rule.file.languages for rule in rules)
    prefixes = {"c": {"c"}, "cpp": {"c", "cpp"}, "python": {"py"}, "javascript": {"js"}}
    assert {rule.id.split(".")[0] for rule in rules} == prefixes[language]
