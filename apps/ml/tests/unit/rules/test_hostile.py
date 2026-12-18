"""Hostile input and UCH-3 (STATIC_ANALYSIS_DESIGN §3, UNTRUSTED_CODE_HANDLING UCH-3 / UCH-7)."""

from __future__ import annotations

import pytest
import structlog

from app.pipeline import prepare
from app.pipeline.errors import PipelineError
from app.pipeline.features import contexts_for, extract
from app.pipeline.rules import fast, run_rules

MARKER = "ZZ_SECRET_MARKER_91c7"

# The marker sits in string literals and comments: messages copy identifier-shaped captures only
# (STATIC_ANALYSIS_DESIGN §2), never literals or comments.
_SNIPPETS = {
    "c": (f'void f(char *b)\n{{\n    gets(b);  /* {MARKER} */\n    system("{MARKER}" + b);\n}}\n'),
    "python": (
        f'def f(x):\n    eval("{MARKER}" + x)  # {MARKER}\n    password = "{MARKER}{MARKER}"\n'
    ),
    "javascript": (
        f'function f(x) {{\n  eval("{MARKER}" + x);\n'
        f'  el.innerHTML = "{MARKER}" + x; // {MARKER}\n}}\n'
    ),
}


@pytest.mark.parametrize("language", sorted(_SNIPPETS))
def test_uch_3_no_submitted_code_in_logs_messages_or_reprs(language: str) -> None:
    with structlog.testing.capture_logs() as logs:
        run = run_rules(prepare(_SNIPPETS[language], language))
    assert run.hits
    assert MARKER not in repr(logs)
    for hit in run.hits:
        assert MARKER not in hit.message
        assert MARKER not in repr(hit)
    assert MARKER not in repr(run.skipped)


def test_uch_3_the_timeout_error_carries_no_code() -> None:
    times = iter([0.0, 0.0, 10.0])
    deadline = fast.Deadline(1.0, clock=lambda: next(times, 10.0))
    with pytest.raises(PipelineError) as error:
        run_rules(prepare(_SNIPPETS["c"], "c"), deadline=deadline)
    assert MARKER not in str(error.value) + repr(error.value) + repr(error.value.details)


def test_uch_7_deeply_nested_input_gives_a_result_or_a_typed_error() -> None:
    source = "void f(void)\n{\n    gets(" + "(" * 10_000 + "x" + ")" * 10_000 + ");\n}\n"
    try:
        run_rules(prepare(source, "c"))
    except PipelineError as error:
        assert error.code  # a typed refusal is fine; a RecursionError is not


def test_uch_7_a_very_long_line_stays_bounded() -> None:
    source = "void f(char *b)\n{\n    gets(b); " + "x = 1; " * 20_000 + "\n}\n"
    try:
        run = run_rules(prepare(source, "c"))
    except PipelineError:
        return
    assert len(run.hits) <= fast.MAX_HITS_PER_FILE


def test_uch_7_many_matches_are_capped_and_flagged() -> None:
    source = "void f(char *b)\n{\n" + ("    gets(b); " * 100 + "\n") * 40 + "}\n"
    run = run_rules(prepare(source, "c"))
    assert run.truncated
    assert len([h for h in run.hits if h.rule_id == "c.gets"]) <= fast.MAX_HITS_PER_RULE


def test_rule_signal_features_come_from_every_pack() -> None:
    for language in sorted(_SNIPPETS):
        prepared = prepare(_SNIPPETS[language], language)
        run = run_rules(prepared)
        contexts = contexts_for(prepared, [h.to_rule_hit() for h in run.hits])
        matrix = extract(contexts)
        assert any(row[41:45].sum() > 0 for row in matrix), language
