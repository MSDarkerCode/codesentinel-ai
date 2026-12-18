"""prepare.py end to end on synthetic datasets: MLT-20..23, LIC-3, ADR-0011, public safety."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from datetime import date
from pathlib import Path
from typing import Any

import _digest
import prepare
import pyarrow.parquet as pq
import pytest
from _acquire import AcquisitionError
from _schema import DataError
from prepare import Config, run
from synth import make_function, near_duplicate, write_bigvul, write_devign

REVISION = "a" * 40
FILES = [
    "train-00000-of-00001.parquet",
    "validation-00000-of-00001.parquet",
    "test-00000-of-00001.parquet",
]
DATA_DIR = Path(prepare.__file__).resolve().parent
Rows = list[tuple[str, int]]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def workspace(
    root: Path,
    train: Rows,
    valid: Rows,
    test: Rows,
    bigvul: list[tuple[str, int, str]] | None = None,
    *,
    approve_bigvul: bool = True,
    approve_devign: bool = True,
    sizes: tuple[int, int, int] | None = None,
    today: date = date(2026, 12, 18),
) -> Config:
    """Raw files, sources.yaml and checksums.json for a synthetic dataset, and a Config."""
    raw = root / "raw"
    paths = write_devign(raw / "devign", train, valid, test)
    checksums = {
        f"devign/{p.name}": {"sha256": _sha(p), "size": p.stat().st_size} for p in paths.values()
    }
    bigvul_files: list[dict[str, str]] = []
    if bigvul is not None:
        csv_path = write_bigvul(_mkdir(raw / "bigvul") / "bigvul.csv", bigvul)
        checksums["bigvul/bigvul.csv"] = {"sha256": _sha(csv_path), "size": csv_path.stat().st_size}
        bigvul_files = [{"name": "bigvul.csv", "url": "https://example.invalid/bigvul.csv"}]
    sources = {
        "sources": {
            "devign": {
                "title": "synthetic",
                "licence_id": "L-01",
                "approved": approve_devign,
                "pinning": "revision",
                "revision": REVISION,
                "files": [
                    {"name": name, "url": f"https://example.invalid/{REVISION}/{name}"}
                    for name in FILES
                ],
            },
            "bigvul": {
                "title": "synthetic",
                "licence_id": "L-02",
                "approved": approve_bigvul,
                "pinning": "sha256",
                "revision": None,
                "files": bigvul_files,
            },
        }
    }
    (root / "sources.yaml").write_text(json.dumps(sources), encoding="utf-8")
    (root / "checksums.json").write_text(
        json.dumps({"schema": 1, "files": checksums}), encoding="utf-8"
    )
    return Config(
        setup="S-B" if bigvul is not None else "S-A",
        raw_dir=raw,
        processed_dir=root / "processed",
        manifest_dir=root / "manifests",
        report_dir=root / "reports",
        sources_path=root / "sources.yaml",
        checksums_path=root / "checksums.json",
        devign_sizes=sizes,
        today=today,
        pipeline_commit="b" * 40,
    )


def _mkdir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def fn(seed: int) -> str:
    return make_function(seed, statements=40)


def _uids(result: Any, split: str) -> list[str]:
    return [uid for uid, _ in result.kept[split]]


# ───────────── S-A: Devign only ─────────────


def test_s_a_drops_conflicts_and_exact_duplicates_in_train_only(tmp_path: Path) -> None:
    a, b, c = fn(1), fn(2), fn(3)
    train = [(a, 1), (a, 1), (b, 0), (b, 1), (c, 0)]  # a: duplicate; b: label conflict
    valid = [(fn(10), 0), (fn(10), 0)]  # never filtered, even duplicated
    test = [(fn(20), 1)]
    result = run(workspace(tmp_path, train, valid, test))
    assert _uids(result, "train") == ["devign:0", "devign:4"]
    assert _uids(result, "valid") == ["devign:5", "devign:6"]
    assert _uids(result, "test") == ["devign:7"]
    counts = result.manifest["counts"]
    assert counts["devign_train_dropped_exact_duplicates"] == 1
    assert counts["devign_train_dropped_label_conflict_rows"] == 2


def test_s_a_reports_but_does_not_remove_official_split_overlap(tmp_path: Path) -> None:
    """Owner decision Q1: Devign train-vs-valid/test overlap is reported, never removed."""
    shared_test, near_base = fn(1), fn(2)
    train = [(shared_test, 1), (near_base, 0), (fn(3), 1)]
    valid = [(near_duplicate(near_base), 0), (fn(11), 1)]
    test = [(shared_test, 1), (fn(21), 0)]
    result = run(workspace(tmp_path, train, valid, test))
    assert _uids(result, "train") == ["devign:0", "devign:1", "devign:2"]  # nothing removed
    overlap = result.manifest["overlap"]
    assert overlap["train_vs_test"] == {"exact_rows": 1, "near_rows": 0}
    assert overlap["train_vs_valid"] == {"exact_rows": 0, "near_rows": 1}
    assert overlap["valid_vs_test"] == {"exact_rows": 0, "near_rows": 0}


def test_s_a_writes_split_files_manifest_and_report(tmp_path: Path) -> None:
    config = workspace(tmp_path, [(fn(1), 1), (fn(2), 0)], [(fn(3), 0)], [(fn(4), 1)])
    result = run(config)
    train = pq.read_table(config.processed_dir / "S-A" / "train.meta.parquet").to_pydict()
    assert train["uid"] == ["devign:0", "devign:1"]
    assert train["label"] == [1, 0]
    assert train["official_split"] == ["train", "train"]
    assert "code" not in train
    manifest = json.loads((config.manifest_dir / "data-2026.12.1.json").read_text(encoding="utf-8"))
    assert manifest["splits"]["train"] == {"rows": 2, "positive_rate": 0.5}
    assert manifest["sources"]["devign"]["revision"] == REVISION
    assert manifest["pipeline"]["commit"] == "b" * 40
    assert manifest["outputs_fingerprint"] == result.fingerprint
    assert (
        (config.report_dir / "data-2026.12.1.md")
        .read_text(encoding="utf-8")
        .startswith("# Data report")
    )


def test_data_version_increments_and_positive_rate_drift_warns(tmp_path: Path) -> None:
    first = workspace(tmp_path, [(fn(1), 1), (fn(2), 1)], [(fn(3), 0)], [(fn(4), 0)])
    run(first)
    again = run(first)
    assert again.manifest["version"] == "data-2026.12.2"
    assert again.manifest["warnings"] == []
    drift = workspace(tmp_path, [(fn(1), 0), (fn(2), 0)], [(fn(3), 0)], [(fn(4), 0)])
    warned = run(drift)
    assert any("positive rate of train moved" in w for w in warned.manifest["warnings"])


# ───────────── MLT-20 / MLT-21 / LIC-3 ─────────────


def test_mlt_21_devign_split_sizes_are_enforced(tmp_path: Path) -> None:
    config = workspace(tmp_path, [(fn(1), 0)], [(fn(2), 0)], [(fn(3), 0)])
    wrong = Config(**{**config.__dict__, "devign_sizes": (21_854, 2_732, 2_732)})
    with pytest.raises(DataError) as info:
        run(wrong)
    assert info.value.code == "DEVIGN_SPLIT_SIZES"
    ok = Config(**{**config.__dict__, "devign_sizes": (1, 1, 1)})
    assert run(ok).manifest["assertions"]["devign_split_sizes"] == "pass"


def test_mlt_20_checksum_mismatch_missing_file_and_missing_entry(tmp_path: Path) -> None:
    config = workspace(tmp_path, [(fn(1), 0)], [(fn(2), 0)], [(fn(3), 0)])
    train = config.raw_dir / "devign" / FILES[0]
    original = train.read_bytes()
    train.write_bytes(original + b"x")
    with pytest.raises(DataError) as mismatch:
        run(config)
    assert mismatch.value.code == "CHECKSUM_MISMATCH"
    train.unlink()
    with pytest.raises(DataError) as missing:
        run(config)
    assert missing.value.code == "MISSING_FILE"
    train.write_bytes(original)
    checks = json.loads(config.checksums_path.read_text(encoding="utf-8"))
    del checks["files"][f"devign/{FILES[0]}"]
    config.checksums_path.write_text(json.dumps(checks), encoding="utf-8")
    with pytest.raises(DataError) as unrecorded:
        run(config)
    assert unrecorded.value.code == "NO_CHECKSUM"


def test_lic_3_unapproved_sources_are_refused(tmp_path: Path) -> None:
    devign_off = workspace(
        tmp_path / "a", [(fn(1), 0)], [(fn(2), 0)], [(fn(3), 0)], approve_devign=False
    )
    with pytest.raises(AcquisitionError, match="not approved"):
        run(devign_off)
    bigvul_off = workspace(
        tmp_path / "b",
        [(fn(1), 0)],
        [(fn(2), 0)],
        [(fn(3), 0)],
        [(fn(9), 0, "a.c")],
        approve_bigvul=False,
    )
    with pytest.raises(AcquisitionError, match="not approved"):
        run(bigvul_off)
    assert not bigvul_off.processed_dir.exists()


def test_shipped_config_gate_s_a_passes_and_s_b_is_refused() -> None:
    """D-013: Devign is approved, Big-Vul stays refused until a new decision entry exists."""
    assert prepare.main(["--setup", "S-A", "--check-licences"]) == 0
    assert prepare.main(["--setup", "S-B", "--check-licences"]) == 2
    assert prepare.main(["--setup", "S-B"]) == 2


# ───────────── S-B: Devign + Big-Vul ─────────────


def _s_b_workspace(root: Path) -> tuple[Config, dict[str, str]]:
    """Devign plus a Big-Vul file with one example of every filter."""
    devign_train, devign_valid, devign_test = fn(1), fn(2), fn(3)
    train = [(devign_train, 1), (fn(4), 0)]
    valid = [(devign_valid, 0), (fn(5), 1)]
    test = [(devign_test, 1), (fn(6), 0)]
    trivial = "int tiny(void) { return 1; }\n"
    bigvul = [
        (fn(100), 1, "good.c"),  # kept
        (fn(101), 0, "good.cpp"),  # kept
        (devign_test, 1, "x.c"),  # exact copy of a Devign test function
        (near_duplicate(devign_valid), 1, "x.c"),  # near copy of a Devign valid function
        (near_duplicate(devign_train), 0, "x.c"),  # near copy of a Devign train function
        (fn(100), 1, "dup.c"),  # exact internal duplicate
        (near_duplicate(fn(101)), 1, "near.c"),  # near internal duplicate
        (fn(102), 1, "conflict.c"),  # same hash, both labels: all copies dropped
        (fn(102), 0, "conflict.c"),
        (trivial, 1, "trivial.c"),  # fewer than 3 statements
        ("}}} (((( ]]] int ;;;\n" * 5, 1, "broken.c"),  # does not parse
        ("int f(void) { return 1; }\x00\n", 0, "nul.c"),  # NUL byte
    ]
    return workspace(root, train, valid, test, bigvul), {"devign_test": devign_test}


def test_s_b_applies_every_big_vul_rule_and_keeps_devign_eval_untouched(tmp_path: Path) -> None:
    config, _ = _s_b_workspace(tmp_path)
    result = run(config)
    counts = result.manifest["counts"]
    assert counts["bigvul_dropped_exact_in_devign"] == 1
    assert counts["bigvul_dropped_near_in_devign"] == 2
    assert counts["bigvul_dropped_exact_duplicates"] == 1
    assert counts["bigvul_dropped_near_internal"] == 1
    assert counts["bigvul_dropped_label_conflict_rows"] == 2
    assert counts["bigvul_dropped_trivial"] == 1
    assert counts["bigvul_dropped_parse"] + counts["bigvul_dropped_encoding"] == 2
    assert _uids(result, "train") == ["devign:0", "devign:1", "bigvul:0", "bigvul:1"]
    assert _uids(result, "valid") == ["devign:2", "devign:3"]
    assert _uids(result, "test") == ["devign:4", "devign:5"]
    assert result.manifest["assertions"]["bigvul_leakage_units_checked"] == 2
    assert result.manifest["assertions"]["bigvul_leakage_violations"] == 0


def test_mlt_22_leakage_assertion_fails_when_a_big_vul_unit_duplicates_devign_eval(
    tmp_path: Path,
) -> None:
    config, _ = _s_b_workspace(tmp_path)
    result = run(config)
    assert result.manifest["splits"]["train"]["rows"] == 4

    def keep_everything(items: Any, devign: Any, counts: Any) -> Any:
        return list(items)

    original = prepare._filter_bigvul
    prepare._filter_bigvul = keep_everything
    try:
        with pytest.raises(DataError) as info:
            run(config)
    finally:
        prepare._filter_bigvul = original
    assert info.value.code == "LEAKAGE"


def test_mlt_22_the_assertion_sees_near_duplicates_without_lsh() -> None:
    from _schema import Record

    def d(code: str, uid: str, split: Any) -> Any:
        return _digest.digest(Record(uid, "devign", "p", "c" * 40, None, "c", code, 0, split))

    eval_unit = d(fn(7), "devign:1", "test")
    exact = d(fn(7), "bigvul:1", None)
    near = d(near_duplicate(fn(7)), "bigvul:2", None)
    unrelated = d(fn(8), "bigvul:3", None)
    with pytest.raises(DataError) as exact_error:
        prepare.assert_no_leakage([exact], [eval_unit])
    assert exact_error.value.details["kind"] == "exact"
    with pytest.raises(DataError) as near_error:
        prepare.assert_no_leakage([near], [eval_unit])
    assert near_error.value.details["kind"] == "near"
    assert prepare.assert_no_leakage([unrelated], [eval_unit]) == 1


# ───────────── determinism (PYTHONHASHSEED) ─────────────

_CHILD = """
import json, sys
from datetime import date
from pathlib import Path
from prepare import Config, run
root = Path(sys.argv[1])
config = Config(
    setup="S-B", raw_dir=root / "raw", processed_dir=root / "processed",
    manifest_dir=root / "manifests", report_dir=root / "reports",
    sources_path=root / "sources.yaml", checksums_path=root / "checksums.json",
    devign_sizes=None, today=date(2026, 12, 18), pipeline_commit="b" * 40, write_outputs=False,
)
result = run(config)
out = {
    "fingerprint": result.fingerprint,
    "signatures": result.signature_fingerprint,
    "counts": result.manifest["counts"],
    "overlap": result.manifest["overlap"],
    "kept": result.kept,
}
print(json.dumps(out, sort_keys=True))
"""


def test_dedup_is_identical_across_processes_with_different_pythonhashseed(tmp_path: Path) -> None:
    """Every hash is hashlib or a fixed seed, never the built-in `hash()`."""
    _s_b_workspace(tmp_path)
    outputs = []
    for hash_seed in ("0", "1", "4242"):
        env = {**os.environ, "PYTHONHASHSEED": hash_seed, "PYTHONPATH": str(DATA_DIR)}
        done = subprocess.run(  # noqa: S603 - fixed arguments, own interpreter and script
            [sys.executable, "-c", _CHILD, str(tmp_path)],
            capture_output=True,
            text=True,
            env=env,
            timeout=120,
            check=False,
        )
        assert done.returncode == 0, done.stderr[-500:]
        outputs.append(done.stdout)
    assert outputs[0] == outputs[1] == outputs[2]
    assert json.loads(outputs[0])["counts"]["bigvul_dropped_near_in_devign"] == 2


def test_two_runs_in_one_process_are_identical(tmp_path: Path) -> None:
    config, _ = _s_b_workspace(tmp_path)
    assert run(config).fingerprint == run(config).fingerprint


# ───────────── untrusted content and public safety ─────────────


def test_hostile_functions_are_flagged_and_do_not_stop_the_run(tmp_path: Path) -> None:
    hostile: Rows = [
        ("int f(void) { return 1; }\x00", 0),  # NUL byte
        ("int g(void) { return " + "(" * 3000 + "1" + ")" * 3000 + "; }\n", 1),  # deep nesting
        ("int h(void) { /* " + "x" * 120_000 + " */ return 2; }\n", 0),  # one huge line
        ("‮ int bidi(void) { return 3; }\n", 1),  # bidi control
        (fn(1), 1),
    ]
    result = run(workspace(tmp_path, hostile, [(fn(2), 0)], [(fn(3), 0)]))
    assert result.manifest["splits"]["train"]["rows"] == 5  # Devign is never filtered
    assert result.manifest["counts"]["devign_unparsed"] >= 1


def test_public_outputs_and_streams_hold_no_dataset_content(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], caplog: pytest.LogCaptureFixture
) -> None:
    marker = "CODE_MARKER_c0de5afe"
    secret_fn = fn(1).replace("acc", marker).replace("{\n", "{ /* " + marker + " */\n", 1)
    messages: list[str] = []
    config = workspace(
        tmp_path,
        [(secret_fn, 1), (fn(2), 0)],
        [(fn(3), 0)],
        [(fn(4), 1)],
        [(secret_fn.replace("{\n", "{ // " + marker + "\n", 1), 1, "a.c"), (fn(50), 0, "b.c")],
    )
    config = Config(**{**config.__dict__, "progress": messages.append})
    result = run(config)
    published = [p for p in result.outputs if p.suffix in {".json", ".md"}]
    assert len(published) == 2
    for path in published:
        assert marker not in path.read_text(encoding="utf-8")
    captured = capsys.readouterr()
    assert marker not in captured.out + captured.err + caplog.text + "".join(messages)
    broken = Config(**{**config.__dict__, "devign_sizes": (9, 9, 9)})
    with pytest.raises(DataError) as info:
        run(broken)
    assert marker not in str(info.value) + repr(info.value.details)


def test_nothing_under_raw_interim_or_processed_can_be_committed() -> None:
    ignore = (DATA_DIR / ".gitignore").read_text(encoding="utf-8").split()
    assert {"raw/", "interim/", "processed/"} <= set(ignore)
