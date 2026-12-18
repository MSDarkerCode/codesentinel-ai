"""FI-1 / MLT-04: the spec file, the extractors and FEATURE_ENGINEERING §2 agree, in this order."""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import pytest

from app.pipeline.features import (
    EXTRACTORS,
    FEATURE_SPEC,
    Extractor,
    FeatureError,
    load_spec,
    validate_spec,
)
from app.pipeline.features import _api as api_module

#: FEATURE_ENGINEERING §2, row 1 to 49. The order is part of the contract (v2 to change it).
EXPECTED_NAMES = [
    "loc",
    "sloc",
    "comment_ratio",
    "n_params",
    "n_statements",
    "n_tokens",
    "cyclomatic",
    "max_nesting",
    "n_branches",
    "n_loops",
    "halstead_volume",
    "halstead_difficulty",
    "halstead_effort",
    "n_returns",
    "n_goto",
    "n_early_returns",
    "n_unchecked_calls",
    "switch_no_default",
    "is_recursive",
    "n_ptr_arith",
    "n_array_index",
    "n_index_unchecked",
    "n_alloc",
    "n_free",
    "alloc_free_delta",
    "n_sizeof_ptr",
    "n_casts",
    "api_copy",
    "api_format",
    "api_exec",
    "api_deserialize",
    "api_sql_concat",
    "api_file",
    "api_random",
    "api_html_sink",
    "n_unique_ids",
    "avg_id_len",
    "literal_ratio",
    "n_string_literals",
    "n_numeric_literals",
    "n_magic_numbers",
    "rule_low",
    "rule_medium",
    "rule_high",
    "rule_critical",
    "lang_c",
    "lang_cpp",
    "lang_python",
    "lang_javascript",
]
GROUP_SIZES = {
    "Size": 6,
    "Complexity": 8,
    "Control flow": 5,
    "Memory": 8,
    "Risky API": 8,
    "Lexical": 6,
    "Rule signal": 4,
    "Language": 4,
}


def test_mlt_04_names_and_order_match_the_documented_catalogue() -> None:
    assert [f.name for f in FEATURE_SPEC] == EXPECTED_NAMES
    assert len(FEATURE_SPEC) == 49


def test_indexes_are_the_table_row_numbers() -> None:
    assert [f.index for f in FEATURE_SPEC] == list(range(1, 50))


def test_groups_have_the_documented_sizes_and_are_contiguous() -> None:
    sizes: dict[str, int] = {}
    order: list[str] = []
    for feature in FEATURE_SPEC:
        sizes[feature.group] = sizes.get(feature.group, 0) + 1
        if not order or order[-1] != feature.group:
            order.append(feature.group)
    assert sizes == GROUP_SIZES
    assert len(order) == len(GROUP_SIZES)


def test_every_feature_is_float32_with_a_short_unique_label() -> None:
    labels = [f.label for f in FEATURE_SPEC]
    assert {f.dtype for f in FEATURE_SPEC} == {"float32"}
    assert all(0 < len(label) <= 40 for label in labels)
    assert len(set(labels)) == len(labels)


@pytest.mark.parametrize(
    ("name", "languages"),
    [
        ("loc", {"c", "cpp", "python", "javascript"}),
        ("n_goto", {"c", "cpp"}),
        ("switch_no_default", {"c", "cpp", "javascript"}),
        ("api_deserialize", {"python", "javascript"}),
        ("api_html_sink", {"javascript"}),
        ("n_array_index", {"c", "cpp", "python", "javascript"}),
    ],
)
def test_language_applicability_follows_the_catalogue(name: str, languages: set[str]) -> None:
    feature = next(f for f in FEATURE_SPEC if f.name == name)
    assert set(feature.languages) == languages


def test_the_extractors_cover_the_spec_exactly() -> None:
    produced = [name for extractor in EXTRACTORS for name in extractor.features]
    assert produced == EXPECTED_NAMES


def test_fi_1_a_renamed_column_fails_startup_validation() -> None:
    renamed = list(FEATURE_SPEC)
    renamed[0] = dataclasses.replace(renamed[0], name="lines")
    with pytest.raises(FeatureError, match="SPEC_MISMATCH"):
        validate_spec(renamed, EXTRACTORS)


def test_fi_1_a_reordered_column_fails_startup_validation() -> None:
    swapped = list(FEATURE_SPEC)
    swapped[0], swapped[1] = (
        dataclasses.replace(swapped[1], index=1),
        dataclasses.replace(swapped[0], index=2),
    )
    with pytest.raises(FeatureError, match="SPEC_MISMATCH"):
        validate_spec(swapped, EXTRACTORS)


def test_fi_1_an_extractor_with_an_unlisted_feature_fails_startup_validation() -> None:
    first = EXTRACTORS[0]
    extra = Extractor(first.name, (*first.features, "bonus"), first.compute)
    with pytest.raises(FeatureError, match="SPEC_MISMATCH"):
        validate_spec(FEATURE_SPEC, (extra, *EXTRACTORS[1:]))


def test_fi_1_a_missing_extractor_fails_startup_validation() -> None:
    with pytest.raises(FeatureError, match="SPEC_MISMATCH"):
        validate_spec(FEATURE_SPEC, EXTRACTORS[:-1])


def test_spec_file_round_trips(tmp_path: Path) -> None:
    raw = json.loads(Path(api_module.__file__).with_name("v1.json").read_text())
    copy = tmp_path / "v1.json"
    copy.write_text(json.dumps(raw))
    assert load_spec(copy) == FEATURE_SPEC


def test_api_lists_are_version_v1_and_consistent() -> None:
    raw = json.loads(Path(api_module.__file__).with_name("api_lists.v1.json").read_text())
    assert raw["version"] == "v1"
    assert set(raw["format"]) == set(raw["format_arg_index"])
    assert api_module.API.version == "v1"
