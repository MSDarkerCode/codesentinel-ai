"""Token stage (T-MLD-005): MLT-07 text parity, the row set, the first window, public safety."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path
from typing import Any

import _tokens
import features
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
import tokens
from _acquire import sha256_file
from _report import validate_public
from _schema import DataError
from app.pipeline import prepare as serving_prepare
from app.pipeline.tokenize import CLS_ID, SEP_ID, WINDOW_SIZE, model_text
from prepare import Config
from prepare import run as run_prepare
from synth import make_function
from test_prepare import fn, workspace
from tinytok import build_tiny_tokenizer
from tokenizers import Tokenizer

TINY = "int tiny(void)\n{\n    return 1;\n}\n"
GARBAGE = "}}}} ((( int ;; ]] ]] ))) {{{ ,, ,, ~~\n" * 20
MARKER = "zz_test_split_marker_zz"


_BUILT: dict[str, Path] = {}


def _tokenizer(tmp_path: Path) -> Path:
    """A private copy of one tiny tokenizer (its tokenizer.json export is reused, not rebuilt)."""
    if "tok" not in _BUILT:
        corpus = [fn(i) for i in range(1, 12)] + [make_function(99, statements=200)]
        built = build_tiny_tokenizer(tmp_path / "tok-original", corpus)
        tokens.export_tokenizer_json(built)
        _BUILT["tok"] = built
    return Path(shutil.copytree(_BUILT["tok"], tmp_path / "tok"))


def _ready(tmp_path: Path, train: Any, valid: Any, test: Any = None) -> Config:
    config = workspace(tmp_path, train, valid, test or valid, today=date(2026, 12, 19))
    run_prepare(config)
    features.run(config)
    return config


def _rows(config: Config, split: str) -> list[dict[str, Any]]:
    path = tokens.tokens_path(config.processed_dir, "S-A", split)
    with pa.memory_map(str(path)) as source:
        return pa.ipc.open_file(source).read_all().to_pylist()  # type: ignore[no-any-return]


def test_mlt_07_token_ids_equal_the_serving_model_text_tokenized(tmp_path: Path) -> None:
    train = [(fn(i), i % 2) for i in range(1, 7)]
    valid = [(fn(30), 0), (fn(31), 1)]
    config = _ready(tmp_path, train, valid)
    folder = _tokenizer(tmp_path)
    tokens.run(config, folder)
    tokenizer = Tokenizer.from_file(str(folder / tokens.TOKENIZER_JSON))
    rows = _rows(config, "train")
    assert len(rows) == 6
    for (code, label), row in zip(train, rows, strict=True):
        prepared = serving_prepare(code, "c")  # the service's own path
        text = model_text(
            prepared.parsed, prepared.segmentation.units[0], prepared.segmentation.units
        )
        assert text is not None
        full = tokenizer.encode(text, add_special_tokens=False).ids
        assert row["input_ids"] == [CLS_ID, *full[:WINDOW_SIZE], SEP_ID]
        assert row["label"] == label
        assert row["n_tokens"] == len(full)


def test_rows_are_the_features_kept_rows_and_every_row_is_accounted_for(tmp_path: Path) -> None:
    train = [(fn(i), i % 2) for i in range(1, 6)] + [(TINY, 1), (GARBAGE, 0)]
    valid = [(fn(30), 0), (fn(31), 1), (TINY, 0)]
    config = _ready(tmp_path, train, valid)
    result = tokens.run(config, _tokenizer(tmp_path))
    kept = {
        split: set(
            pq.read_table(features.features_path(config.processed_dir, "S-A", split))
            .column("uid")
            .to_pylist()
        )
        for split in tokens.SPLITS
    }
    for split in tokens.SPLITS:
        entry = result.manifest["tokens"]["splits"][split]["devign"]
        assert entry["rows_in"] == len(kept[split])
        assert entry["rows_in"] == entry["rows_out"] + entry["excluded_total"]
        assert {r["uid"] for r in _rows(config, split)} == kept[split]


def test_a_row_empty_after_cleaning_is_excluded_and_counted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    train = [(fn(i), i % 2) for i in range(1, 6)]
    config = _ready(tmp_path, train, [(fn(30), 0), (fn(31), 1)])
    real = model_text
    calls = {"n": 0}

    def empty_for_the_second_row(*args: Any) -> str | None:
        calls["n"] += 1
        return None if calls["n"] == 2 else real(*args)

    monkeypatch.setattr("_tokens.model_text", empty_for_the_second_row)
    result = tokens.run(config, _tokenizer(tmp_path))
    entry = result.manifest["tokens"]["splits"]["train"]["devign"]
    assert entry["excluded"] == {"EMPTY_AFTER_CLEANING": 1}
    assert (entry["rows_in"], entry["rows_out"]) == (5, 4)


def test_a_reason_other_than_empty_means_the_stages_disagree(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = _ready(tmp_path, [(fn(i), i % 2) for i in range(1, 5)], [(fn(30), 0), (fn(31), 1)])
    monkeypatch.setattr(
        _tokens, "row_text", lambda code, language: _tokens.RowText(None, "NO_UNIT")
    )
    with pytest.raises(DataError, match="FEATURES_TOKENS_MISMATCH"):
        tokens.run(config, _tokenizer(tmp_path))


def test_the_test_split_is_never_tokenized_and_its_content_never_read(tmp_path: Path) -> None:
    train = [(fn(i), i % 2) for i in range(1, 5)]
    valid = [(fn(30), 0), (fn(31), 1)]
    test = [(f"int {MARKER}(int a)\n{{\n    int b = a + 1;\n    return b * 2;\n}}\n", 1)]
    config = _ready(tmp_path, train, valid, test)
    result = tokens.run(config, _tokenizer(tmp_path))
    assert not tokens.tokens_path(config.processed_dir, "S-A", "test").exists()
    assert set(result.manifest["tokens"]["splits"]) == {"train", "valid"}
    assert result.manifest["tokens"]["splits_written"] == ["train", "valid"]
    for output in result.outputs:
        assert MARKER.encode() not in output.read_bytes()


def test_training_uses_the_first_window_only_and_counts_the_cut_rows(tmp_path: Path) -> None:
    long_code = make_function(7, statements=300)
    short = [(make_function(i, statements=6), i % 2) for i in range(1, 5)]
    config = _ready(tmp_path, [*short, (long_code, 1)], [(fn(30), 0), (fn(31), 1)])
    result = tokens.run(config, _tokenizer(tmp_path))
    rows = _rows(config, "train")
    assert max(len(r["input_ids"]) for r in rows) == WINDOW_SIZE + 2
    assert max(r["n_tokens"] for r in rows) > WINDOW_SIZE
    entry = result.manifest["tokens"]["splits"]["train"]["devign"]
    assert entry["rows_cut_to_first_window"] == 1
    assert entry["n_tokens_max"] == max(r["n_tokens"] for r in rows)


def test_the_stage_is_deterministic_and_makes_a_new_data_version(tmp_path: Path) -> None:
    train = [(fn(i), i % 2) for i in range(1, 7)]
    config = _ready(tmp_path, train, [(fn(30), 0), (fn(31), 1)])
    folder = _tokenizer(tmp_path)
    first = tokens.run(config, folder)
    second = tokens.run(config, folder)
    assert first.manifest["tokens"]["fingerprints"] == second.manifest["tokens"]["fingerprints"]
    assert second.manifest["version"] != first.manifest["version"]
    assert second.manifest["derived_from"] == first.manifest["version"]
    assert "features" in second.manifest and "tokens" in second.manifest


def test_the_manifest_has_no_hex_value_under_a_token_like_key(tmp_path: Path) -> None:
    """Gitleaks reads a hex value under a key containing "token" as an API key (T-MLD-005)."""
    config = _ready(tmp_path, [(fn(i), i % 2) for i in range(1, 5)], [(fn(30), 0), (fn(31), 1)])
    tokens.run(config, _tokenizer(tmp_path))
    version = sorted(config.manifest_dir.glob("data-*.json"))[-1]
    for line in version.read_text(encoding="utf-8").splitlines():
        if re.search(r"[0-9a-f]{20,}", line):
            key = line.split(":", 1)[0].lower()
            assert not re.search(r"token|key|secret|auth|passw|credential", key), key


def test_manifest_and_report_hold_counts_only(tmp_path: Path) -> None:
    train = [(fn(i), i % 2) for i in range(1, 6)]
    config = _ready(tmp_path, train, [(fn(30), 0), (fn(31), 1)])
    result = tokens.run(config, _tokenizer(tmp_path))
    validate_public(result.manifest)
    report = (config.report_dir / f"{result.manifest['version']}.md").read_text(encoding="utf-8")
    assert "## Tokens (CodeBERT)" in report and "test is never tokenized" in report
    for code, _ in train:
        assert "acc" not in report or code.splitlines()[1] not in report


def test_the_tokens_stage_needs_the_features_stage(tmp_path: Path) -> None:
    config = workspace(tmp_path, [(fn(1), 0), (fn(2), 1)], [(fn(3), 0)], [(fn(4), 1)])
    run_prepare(config)
    with pytest.raises(DataError):
        tokens.run(config, _tokenizer(tmp_path))


def test_a_tokenizer_with_other_special_ids_is_refused(tmp_path: Path) -> None:
    config = _ready(tmp_path, [(fn(i), i % 2) for i in range(1, 5)], [(fn(30), 0), (fn(31), 1)])
    folder = _tokenizer(tmp_path)
    mapping = json.loads((folder / "special_tokens_map.json").read_text())
    mapping["cls_token"] = "<mask>"  # noqa: S105 - a token name, not a secret
    (folder / "special_tokens_map.json").write_text(json.dumps(mapping))
    with pytest.raises(DataError, match="TOKENIZER_SPECIAL_IDS"):
        tokens.run(config, folder)


def _gate_config(tmp_path: Path, *, approved: bool, tamper: bool) -> Config:
    config = workspace(tmp_path, [(fn(1), 0), (fn(2), 1)], [(fn(3), 0)], [(fn(4), 1)])
    folder = _tokenizer(tmp_path)
    raw = config.raw_dir / "codebert_base"
    raw.mkdir(parents=True)
    names = [
        "config.json",
        "merges.txt",
        "special_tokens_map.json",
        "tokenizer_config.json",
        "vocab.json",
    ]
    revision = "a" * 40
    for name in names:
        (raw / name).write_bytes((folder / name).read_bytes())
    sources = json.loads(config.sources_path.read_text())
    sources["sources"]["codebert_base"] = {
        "title": "synthetic",
        "licence_id": "L-03",
        "approved": approved,
        "pinning": "revision",
        "revision": revision,
        "files": [{"name": n, "url": f"https://example.invalid/{revision}/{n}"} for n in names],
    }
    config.sources_path.write_text(json.dumps(sources))
    checksums = json.loads(config.checksums_path.read_text())
    for name in names:
        path = raw / name
        checksums["files"][f"codebert_base/{name}"] = {
            "sha256": sha256_file(path),
            "size": path.stat().st_size,
        }
    config.checksums_path.write_text(json.dumps(checksums))
    if tamper:
        (raw / "vocab.json").write_text("{}")
    return config


def test_lic_3_an_unapproved_tokenizer_source_is_refused(tmp_path: Path) -> None:
    config = _gate_config(tmp_path, approved=False, tamper=False)
    with pytest.raises(Exception, match="not approved"):
        tokens._tokenizer_dir(config)


def test_mlt_20_a_tampered_tokenizer_file_is_refused(tmp_path: Path) -> None:
    config = _gate_config(tmp_path, approved=True, tamper=True)
    with pytest.raises(DataError, match="CHECKSUM_MISMATCH"):
        tokens._tokenizer_dir(config)


def test_an_approved_and_verified_tokenizer_source_returns_folder_and_revision(
    tmp_path: Path,
) -> None:
    config = _gate_config(tmp_path, approved=True, tamper=False)
    folder, revision, hashes = tokens._tokenizer_dir(config)
    assert folder == config.raw_dir / "codebert_base"
    assert revision == "a" * 40 and len(hashes) == 5


PARITY = (
    "import json, sys\n"
    "from tokenizers import Tokenizer\n"
    "from transformers import AutoTokenizer\n"
    "folder, texts = sys.argv[1], json.loads(sys.argv[2])\n"
    "slow = AutoTokenizer.from_pretrained(folder, local_files_only=True)\n"
    "fast = Tokenizer.from_file(folder + '/tokenizer.json')\n"
    "a = [slow(t, add_special_tokens=False)['input_ids'] for t in texts]\n"
    "b = [e.ids for e in fast.encode_batch(texts, add_special_tokens=False)]\n"
    "print(json.dumps(a == b))\n"
)


def test_mlt_07_the_exported_tokenizer_gives_the_transformers_ids(tmp_path: Path) -> None:
    """Checked in a child process: torch must not load next to xgboost in the test process."""
    folder = _tokenizer(tmp_path)
    tokens.export_tokenizer_json(folder)
    texts = [fn(1), 'char *s = "<s> </s> <pad> <mask>";', "x  =\t\ty ;", "", "\u00e9t\u00e9 = 1;"]
    child = subprocess.run(  # noqa: S603 - fixed interpreter and script
        [sys.executable, "-I", "-c", PARITY, str(folder), json.dumps(texts)],
        check=True,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert child.stdout.strip() == "true"


def test_the_exported_tokenizer_is_reused_until_a_pinned_file_changes(tmp_path: Path) -> None:
    folder = _tokenizer(tmp_path)
    path, _ = tokens.export_tokenizer_json(folder)
    first = path.stat().st_mtime_ns
    assert tokens.export_tokenizer_json(folder)[0].stat().st_mtime_ns == first
    merges = folder / "merges.txt"
    merges.write_text(merges.read_text() + "\n")
    tokens.export_tokenizer_json(folder)
    stamp = json.loads((folder / ".tokenizer.json.stamp").read_text())
    assert stamp["sources"]["merges.txt"] == sha256_file(merges)


def test_torch_is_not_loaded_by_the_token_stage(tmp_path: Path) -> None:
    config = _ready(tmp_path, [(fn(i), i % 2) for i in range(1, 5)], [(fn(30), 0), (fn(31), 1)])
    tokens.run(config, _tokenizer(tmp_path))
    assert "torch" not in sys.modules


def test_the_upload_bundle_holds_train_valid_and_the_manifest_only(tmp_path: Path) -> None:
    import upload_bundle

    train = [(fn(i), i % 2) for i in range(1, 6)]
    valid = [(fn(30), 0), (fn(31), 1)]
    test = [(f"int {MARKER}(int a)\n{{\n    int b = a + 1;\n    return b * 2;\n}}\n", 1)]
    config = _ready(tmp_path, train, valid, test)
    result = tokens.run(config, _tokenizer(tmp_path))
    folder = upload_bundle.build(config)
    names = sorted(p.name for p in folder.iterdir())
    assert names == sorted(
        ["train.tokens.arrow", "valid.tokens.arrow", f"{result.manifest['version']}.json"]
    )
    for path in folder.iterdir():
        assert MARKER.encode() not in path.read_bytes()


def test_the_upload_bundle_refuses_a_changed_token_file(tmp_path: Path) -> None:
    import upload_bundle

    config = _ready(tmp_path, [(fn(i), i % 2) for i in range(1, 6)], [(fn(30), 0), (fn(31), 1)])
    tokens.run(config, _tokenizer(tmp_path))
    rows = [("devign:0", 1, "c")]
    tokens._write_tokens(
        tokens.tokens_path(config.processed_dir, "S-A", "valid"), rows, [[0, 5, 2]], [1]
    )
    with pytest.raises(DataError, match="FINGERPRINT_MISMATCH"):
        upload_bundle.build(config)
