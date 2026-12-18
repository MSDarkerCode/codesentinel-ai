"""Digest, MinHash and near-duplicate search (ADR-0011, DATASET_SPECIFICATION §5.4)."""

from __future__ import annotations

import numpy as np
import pytest
from _dedup import NearIndex, exhaustive_pairs
from _digest import PERMUTATIONS, digest, gram_hashes, jaccard, minhash
from _schema import Record
from synth import make_function, near_duplicate


def _record(code: str, uid: str = "devign:0", label: int = 0) -> Record:
    return Record(uid, "devign", "p", "c" * 40, None, "c", code, label, "train")


def test_digest_is_deterministic_and_keeps_no_code() -> None:
    first = digest(_record(make_function(1)))
    second = digest(_record(make_function(1)))
    assert first.unit_hash == second.unit_hash
    assert np.array_equal(first.signature, second.signature)
    assert first.signature.shape == (PERMUTATIONS,)
    assert not hasattr(first, "code")


def test_digest_rename_and_comments_keep_the_hash() -> None:
    plain = make_function(7, name="alpha")
    renamed = make_function(7, name="beta").replace("acc", "total")
    commented = "/* hello */\n" + plain.replace("{\n", "{ // note\n", 1)
    assert digest(_record(plain)).unit_hash == digest(_record(renamed)).unit_hash
    assert digest(_record(plain)).unit_hash == digest(_record(commented)).unit_hash
    assert digest(_record(make_function(8))).unit_hash != digest(_record(plain)).unit_hash


def test_digest_takes_the_first_function_and_flags_text_without_one() -> None:
    two = make_function(1) + make_function(2)
    assert digest(_record(two)).unit_hash == digest(_record(make_function(1))).unit_hash
    bare = digest(_record("int x = 1; int y = 2;"))
    assert "UNSEGMENTED" in bare.flags


def test_digest_unparseable_input_falls_back_and_is_flagged() -> None:
    result = digest(_record("int f(void) { return 1; }\x00"))
    assert any(flag.startswith("UNPARSED:") for flag in result.flags)
    assert result.error_coverage == 1.0
    assert len(result.unit_hash) == 64


def test_tiny_functions_still_have_one_gram() -> None:
    assert gram_hashes(["a", "b"]).size == 1


def test_minhash_estimates_jaccard() -> None:
    a = digest(_record(make_function(3, statements=60)))
    b = digest(_record(near_duplicate(make_function(3, statements=60))))
    c = digest(_record(make_function(4, statements=60)))
    exact_ab = jaccard(a.grams, b.grams)
    assert exact_ab >= 0.9
    assert abs(float(np.mean(a.signature == b.signature)) - exact_ab) < 0.12
    # Templated functions share shapes once names and numbers are abstracted, so "different"
    # means clearly under the 0.9 duplicate threshold, not unrelated.
    assert jaccard(a.grams, c.grams) < 0.8
    assert float(np.mean(a.signature == c.signature)) < 0.8
    assert np.array_equal(minhash(a.grams), a.signature)


def test_near_index_finds_planted_pairs_and_reports_no_false_pairs() -> None:
    base = [digest(_record(make_function(s, statements=50), f"devign:{s}")) for s in range(40)]
    index = NearIndex()
    for item in base:
        index.add(item)
    found = 0
    for s in range(40):
        variant = digest(_record(near_duplicate(make_function(s, statements=50)), f"x:{s}"))
        hits = index.query(variant)
        assert all(jaccard(variant.grams, base[h].grams) >= 0.9 for h in hits)
        found += s in hits
    assert found == 40
    stranger = digest(_record(make_function(999, statements=50), "x:stranger"))
    assert index.query(stranger) == []


def test_exhaustive_pairs_match_a_brute_force_scan() -> None:
    left = [digest(_record(make_function(s, statements=40), f"l:{s}")) for s in range(12)]
    right = [
        digest(_record(near_duplicate(make_function(s, statements=40)), f"r:{s}"))
        for s in range(0, 12, 2)
    ] + [digest(_record(make_function(500 + s, statements=40), f"r:o{s}")) for s in range(4)]
    brute = sorted(
        (i, j)
        for i, a in enumerate(left)
        for j, b in enumerate(right)
        if jaccard(a.grams, b.grams) >= 0.9
    )
    assert exhaustive_pairs(left, right) == brute
    assert len(brute) == 6


def test_exhaustive_pairs_handle_empty_input() -> None:
    assert exhaustive_pairs([], []) == []


@pytest.mark.parametrize("threshold", [0.9])
def test_near_index_threshold_is_applied(threshold: float) -> None:
    a = digest(_record(make_function(1, statements=30), "a"))
    different = digest(_record(make_function(2, statements=30), "b"))
    index = NearIndex(threshold)
    index.add(a)
    assert index.query(different) == []
