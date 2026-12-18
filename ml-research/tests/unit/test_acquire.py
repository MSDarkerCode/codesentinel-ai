"""Offline tests for data/_acquire.py (MLT-20 checksums; LIC-1/LIC-3 gate). Synthetic bytes only."""

import hashlib
import json
from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager
from io import BytesIO
from pathlib import Path
from typing import BinaryIO

import _acquire
import pytest
from _acquire import AcquisitionError, acquire

SHA = "a" * 40
PAYLOAD = b"synthetic-bytes"
PAYLOAD_SHA = hashlib.sha256(PAYLOAD).hexdigest()
URL = f"https://example.invalid/resolve/{SHA}/train.parquet"


class FakeTransport:
    def __init__(self, blobs: dict[str, bytes], sizes: dict[str, int | None] | None = None) -> None:
        self.blobs = blobs
        self.sizes = sizes or {}
        self.opened: list[str] = []

    def head_size(self, url: str) -> int | None:
        return self.sizes.get(url, len(self.blobs[url]))

    def open(self, url: str) -> AbstractContextManager[BinaryIO]:
        self.opened.append(url)

        @contextmanager
        def stream() -> Iterator[BinaryIO]:
            yield BytesIO(self.blobs[url])

        return stream()


class Env:
    def __init__(self, tmp_path: Path, *, approved: bool = True, pinning: str = "revision") -> None:
        self.sources = tmp_path / "sources.yaml"
        self.checksums = tmp_path / "checksums.json"
        self.raw = tmp_path / "raw"
        self.set_source(approved=approved, pinning=pinning)
        self.checksums.write_text(json.dumps({"schema": 1, "files": {}}), encoding="utf-8")

    def set_source(
        self,
        *,
        approved: bool = True,
        pinning: str = "revision",
        revision: str | None = SHA,
        files: list[dict[str, str]] | None = None,
    ) -> None:
        entry = {
            "title": "Test set",
            "licence_id": "L-01",
            "approved": approved,
            "pinning": pinning,
            "revision": revision,
            "files": [{"name": "train.parquet", "url": URL}] if files is None else files,
        }
        self.sources.write_text(json.dumps({"sources": {"devign": entry}}), encoding="utf-8")

    def record_checksum(self, sha256: str = PAYLOAD_SHA, size: int = len(PAYLOAD)) -> None:
        entry = {"sha256": sha256, "size": size}
        self.checksums.write_text(
            json.dumps({"schema": 1, "files": {"devign/train.parquet": entry}}), encoding="utf-8"
        )

    def run(self, transport: FakeTransport, **kwargs: bool) -> list[str]:
        lines: list[str] = []
        acquire(
            "devign",
            sources_path=self.sources,
            checksums_path=self.checksums,
            raw_dir=self.raw,
            transport=transport,
            log=lines.append,
            **kwargs,
        )
        return lines

    @property
    def downloaded(self) -> Path:
        return self.raw / "devign" / "train.parquet"


def test_mlt20_matching_checksum_downloads_file(tmp_path: Path) -> None:
    env = Env(tmp_path)
    env.record_checksum()
    env.run(FakeTransport({URL: PAYLOAD}))
    assert env.downloaded.read_bytes() == PAYLOAD
    assert not list(env.raw.rglob("*.part"))


def test_mlt20_mismatching_checksum_fails_and_leaves_no_file(tmp_path: Path) -> None:
    env = Env(tmp_path)
    env.record_checksum()
    with pytest.raises(AcquisitionError, match="sha256 mismatch"):
        env.run(FakeTransport({URL: b"tampered"}))
    assert not env.downloaded.exists()
    assert not list(env.raw.rglob("*.part"))


def test_mlt20_rerun_with_verified_file_does_not_download_again(tmp_path: Path) -> None:
    env = Env(tmp_path)
    env.record_checksum()
    transport = FakeTransport({URL: PAYLOAD})
    env.run(transport)
    env.run(transport)
    assert transport.opened == [URL]


def test_mlt20_corrupted_local_file_is_replaced(tmp_path: Path) -> None:
    env = Env(tmp_path)
    env.record_checksum()
    env.downloaded.parent.mkdir(parents=True)
    env.downloaded.write_bytes(b"corrupt")
    env.run(FakeTransport({URL: PAYLOAD}))
    assert env.downloaded.read_bytes() == PAYLOAD


def test_unapproved_source_is_refused_before_any_network_call(tmp_path: Path) -> None:
    env = Env(tmp_path, approved=False)
    transport = FakeTransport({URL: PAYLOAD})
    with pytest.raises(AcquisitionError, match="not approved"):
        env.run(transport)
    assert transport.opened == []
    assert not env.raw.exists()


def test_shipped_bigvul_is_unapproved_and_not_downloadable() -> None:
    """D-013 / LIC-6: Big-Vul stays off until a new decision entry exists."""
    source = _acquire.load_source(_acquire.DATA_DIR / "sources.yaml", "bigvul")
    assert source.approved is False
    with pytest.raises(AcquisitionError):
        _acquire.check_gate(source)


def test_shipped_devign_is_approved_pinned_and_fully_checksummed() -> None:
    """L-01 approved (T-HUM-004): pinned 40-char revision, https URLs, every file has a hash."""
    source = _acquire.load_source(_acquire.DATA_DIR / "sources.yaml", "devign")
    assert source.approved is True
    _acquire.check_gate(source)  # raises unless the revision is pinned in every URL
    recorded = _acquire.load_checksums(_acquire.DATA_DIR / "checksums.json")
    assert [f.name for f in source.files] == [
        "train-00000-of-00001.parquet",
        "validation-00000-of-00001.parquet",
        "test-00000-of-00001.parquet",
    ]
    for file in source.files:
        assert file.url.startswith("https://huggingface.co/datasets/")
        assert f"devign/{file.name}" in recorded


def test_missing_checksum_requires_record(tmp_path: Path) -> None:
    env = Env(tmp_path)
    transport = FakeTransport({URL: PAYLOAD})
    with pytest.raises(AcquisitionError, match="--record"):
        env.run(transport)
    assert transport.opened == []


def test_record_stores_hash_and_size_on_first_download(tmp_path: Path) -> None:
    env = Env(tmp_path)
    env.run(FakeTransport({URL: PAYLOAD}), record=True)
    files = json.loads(env.checksums.read_text(encoding="utf-8"))["files"]
    assert files == {"devign/train.parquet": {"sha256": PAYLOAD_SHA, "size": len(PAYLOAD)}}


def test_record_never_overwrites_an_existing_checksum(tmp_path: Path) -> None:
    env = Env(tmp_path)
    env.record_checksum(sha256="b" * 64)
    with pytest.raises(AcquisitionError, match="sha256 mismatch"):
        env.run(FakeTransport({URL: PAYLOAD}), record=True)
    files = json.loads(env.checksums.read_text(encoding="utf-8"))["files"]
    assert files["devign/train.parquet"]["sha256"] == "b" * 64


def test_expected_size_is_printed_before_download(tmp_path: Path) -> None:
    env = Env(tmp_path)
    env.record_checksum()
    lines = env.run(FakeTransport({URL: PAYLOAD}))
    assert any("expected: train.parquet" in line for line in lines)
    assert any("total expected" in line for line in lines)


def test_over_one_gib_is_refused_without_yes(tmp_path: Path) -> None:
    env = Env(tmp_path)
    env.record_checksum(size=_acquire.SIZE_LIMIT_BYTES + 1)
    transport = FakeTransport({URL: PAYLOAD})
    with pytest.raises(AcquisitionError, match="--yes"):
        env.run(transport)
    assert transport.opened == []


def test_over_one_gib_proceeds_with_yes(tmp_path: Path) -> None:
    env = Env(tmp_path)
    env.record_checksum(size=_acquire.SIZE_LIMIT_BYTES + 1)
    env.run(FakeTransport({URL: PAYLOAD}), assume_yes=True)
    assert env.downloaded.read_bytes() == PAYLOAD


def test_unknown_size_is_refused_without_yes(tmp_path: Path) -> None:
    env = Env(tmp_path)
    transport = FakeTransport({URL: PAYLOAD}, sizes={URL: None})
    with pytest.raises(AcquisitionError, match="unknown size"):
        env.run(transport, record=True)
    assert transport.opened == []


def test_stream_over_one_gib_is_aborted_when_header_understated(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(_acquire, "SIZE_LIMIT_BYTES", 4)
    env = Env(tmp_path)
    transport = FakeTransport({URL: PAYLOAD}, sizes={URL: 1})
    with pytest.raises(AcquisitionError, match="exceeded"):
        env.run(transport, record=True)
    assert not list(env.raw.rglob("*.part"))
    assert not env.downloaded.exists()


@pytest.mark.parametrize("revision", [None, "main", "abc123"])
def test_revision_pinned_source_needs_a_commit_sha(tmp_path: Path, revision: str | None) -> None:
    env = Env(tmp_path)
    env.set_source(revision=revision)
    with pytest.raises(AcquisitionError, match="commit revision"):
        env.run(FakeTransport({URL: PAYLOAD}))


def test_url_must_contain_the_pinned_revision(tmp_path: Path) -> None:
    env = Env(tmp_path)
    env.set_source(
        files=[{"name": "train.parquet", "url": "https://example.invalid/main/t.parquet"}]
    )
    with pytest.raises(AcquisitionError, match="not pinned"):
        env.run(FakeTransport({}))


def test_checksum_pinned_source_needs_no_revision(tmp_path: Path) -> None:
    env = Env(tmp_path)
    url = "https://example.invalid/bigvul.csv"
    env.set_source(pinning="sha256", revision=None, files=[{"name": "train.parquet", "url": url}])
    env.record_checksum()
    env.run(FakeTransport({url: PAYLOAD}))
    assert env.downloaded.read_bytes() == PAYLOAD


def test_non_https_url_is_rejected(tmp_path: Path) -> None:
    env = Env(tmp_path)
    env.set_source(files=[{"name": "train.parquet", "url": f"http://example.invalid/{SHA}/t"}])
    with pytest.raises(AcquisitionError, match="https"):
        env.run(FakeTransport({}))


@pytest.mark.parametrize("name", ["../escape.parquet", "a/b.parquet", ".hidden", ""])
def test_unsafe_file_names_are_rejected(tmp_path: Path, name: str) -> None:
    env = Env(tmp_path)
    env.set_source(files=[{"name": name, "url": URL}])
    with pytest.raises(AcquisitionError, match="unsafe file name"):
        env.run(FakeTransport({URL: PAYLOAD}))


def test_unknown_source_id_fails(tmp_path: Path) -> None:
    env = Env(tmp_path)
    with pytest.raises(AcquisitionError, match="unknown source"):
        acquire("nope", sources_path=env.sources, checksums_path=env.checksums, raw_dir=env.raw)
