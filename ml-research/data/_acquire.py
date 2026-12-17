"""Shared download-and-verify logic for the public training datasets (DATASET_SPECIFICATION §5.1).

Rules enforced here:
- LIC-1/LIC-3: a source is downloaded only when ``sources.yaml`` marks it ``approved``.
- Checksums: every file is verified against ``checksums.json`` (sha256); a mismatch deletes the
  partial file and fails. ``--record`` stores the hash of a first approved download, and never
  overwrites an existing entry.
- Size: the expected size is printed first; more than 1 GiB (or an unknown size) needs ``--yes``.
- Downloaded content is only hashed and written to disk. It is never parsed or executed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections.abc import Callable, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, Protocol
from urllib.parse import urlparse
from urllib.request import Request, urlopen

DATA_DIR = Path(__file__).resolve().parent
SIZE_LIMIT_BYTES = 1024**3
CHUNK_BYTES = 1024 * 1024
_COMMIT_SHA = re.compile(r"[0-9a-f]{40}")
_PLAIN_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


class AcquisitionError(Exception):
    """A download was refused or failed verification."""


@dataclass(frozen=True)
class SourceFile:
    name: str
    url: str


@dataclass(frozen=True)
class Source:
    id: str
    title: str
    licence_id: str
    approved: bool
    pinning: str
    revision: str | None
    files: tuple[SourceFile, ...]


class Transport(Protocol):
    def head_size(self, url: str) -> int | None: ...

    def open(self, url: str) -> AbstractContextManager[BinaryIO]: ...


class HttpsTransport:
    """Stdlib HTTPS transport (no extra dependency)."""

    def head_size(self, url: str) -> int | None:
        request = Request(url, method="HEAD")  # noqa: S310  # https enforced in load_source
        with urlopen(request, timeout=30) as response:  # noqa: S310
            length = response.headers.get("Content-Length")
        return int(length) if length is not None and length.isdigit() else None

    def open(self, url: str) -> AbstractContextManager[BinaryIO]:
        return urlopen(Request(url), timeout=60)  # type: ignore[no-any-return]  # noqa: S310


def load_source(sources_path: Path, source_id: str) -> Source:
    document = json.loads(sources_path.read_text(encoding="utf-8"))
    entry = document["sources"].get(source_id)
    if entry is None:
        raise AcquisitionError(f"unknown source '{source_id}' in {sources_path.name}")
    files = tuple(SourceFile(name=f["name"], url=f["url"]) for f in entry["files"])
    for file in files:
        if not _PLAIN_NAME.fullmatch(file.name):
            raise AcquisitionError(f"unsafe file name '{file.name}' for {source_id}")
        if urlparse(file.url).scheme != "https":
            raise AcquisitionError(f"{source_id}/{file.name}: only https URLs are allowed")
    return Source(
        id=source_id,
        title=entry["title"],
        licence_id=entry["licence_id"],
        approved=entry["approved"] is True,
        pinning=entry["pinning"],
        revision=entry["revision"],
        files=files,
    )


def check_gate(source: Source) -> None:
    if not source.approved:
        raise AcquisitionError(
            f"{source.id} ({source.licence_id}) is not approved in sources.yaml: "
            "the licence memo must be approved by the owner first (LIC-1, T-HUM-004)"
        )
    if not source.files:
        raise AcquisitionError(f"{source.id}: sources.yaml lists no files to download")
    if source.pinning == "revision":
        if source.revision is None or not _COMMIT_SHA.fullmatch(source.revision):
            raise AcquisitionError(f"{source.id}: needs a 40-character commit revision")
        for file in source.files:
            if source.revision not in file.url:
                raise AcquisitionError(
                    f"{source.id}/{file.name}: URL is not pinned to the revision"
                )


def load_checksums(path: Path) -> dict[str, dict[str, object]]:
    document = json.loads(path.read_text(encoding="utf-8"))
    files: dict[str, dict[str, object]] = document["files"]
    return files


def save_checksums(path: Path, files: dict[str, dict[str, object]]) -> None:
    document = {"schema": 1, "files": dict(sorted(files.items()))}
    path.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(CHUNK_BYTES):
            digest.update(chunk)
    return digest.hexdigest()


def _format_size(size: int | None) -> str:
    return "unknown size" if size is None else f"{size / 1024**2:.1f} MiB ({size} bytes)"


def _expected_size(
    file: SourceFile, recorded: dict[str, object] | None, transport: Transport
) -> int | None:
    recorded_size = None if recorded is None else recorded.get("size")
    if isinstance(recorded_size, int):
        return recorded_size
    return transport.head_size(file.url)


def _download(
    transport: Transport, file: SourceFile, destination: Path, *, assume_yes: bool
) -> tuple[str, int]:
    part = destination.with_name(destination.name + ".part")
    digest = hashlib.sha256()
    received = 0
    try:
        with transport.open(file.url) as response, part.open("wb") as out:
            while chunk := response.read(CHUNK_BYTES):
                received += len(chunk)
                if not assume_yes and received > SIZE_LIMIT_BYTES:
                    raise AcquisitionError(f"{file.name}: exceeded 1 GiB; re-run with --yes")
                digest.update(chunk)
                out.write(chunk)
    except BaseException:
        part.unlink(missing_ok=True)
        raise
    part.replace(destination)
    return digest.hexdigest(), received


def acquire(
    source_id: str,
    *,
    assume_yes: bool = False,
    record: bool = False,
    sources_path: Path = DATA_DIR / "sources.yaml",
    checksums_path: Path = DATA_DIR / "checksums.json",
    raw_dir: Path = DATA_DIR / "raw",
    transport: Transport | None = None,
    log: Callable[[str], None] = print,
) -> None:
    source = load_source(sources_path, source_id)
    check_gate(source)
    transport = transport or HttpsTransport()
    checksums = load_checksums(checksums_path)

    plan: list[tuple[SourceFile, dict[str, object] | None, int | None]] = []
    for file in source.files:
        recorded = checksums.get(f"{source.id}/{file.name}")
        if recorded is None and not record:
            raise AcquisitionError(
                f"{source.id}/{file.name}: no recorded checksum; "
                "run once with --record after the licence is approved"
            )
        plan.append((file, recorded, _expected_size(file, recorded, transport)))

    log(f"{source.title} [{source.licence_id}]")
    for file, _, size in plan:
        log(f"  expected: {file.name}: {_format_size(size)}")
    sizes = [size for _, _, size in plan]
    total = None if any(s is None for s in sizes) else sum(s for s in sizes if s is not None)
    log(f"  total expected: {_format_size(total)}")
    if not assume_yes and (total is None or total > SIZE_LIMIT_BYTES):
        raise AcquisitionError("download is over 1 GiB or of unknown size; re-run with --yes")

    target_dir = raw_dir / source.id
    target_dir.mkdir(parents=True, exist_ok=True)
    new_entries: dict[str, dict[str, object]] = {}
    for file, recorded, _ in plan:
        destination = target_dir / file.name
        expected_hash = None if recorded is None else str(recorded["sha256"])
        if (
            expected_hash is not None
            and destination.exists()
            and sha256_file(destination) == expected_hash
        ):
            log(f"  ok (already verified): {file.name}")
            continue
        actual_hash, received = _download(transport, file, destination, assume_yes=assume_yes)
        if expected_hash is not None and actual_hash != expected_hash:
            destination.unlink(missing_ok=True)
            raise AcquisitionError(
                f"{file.name}: sha256 mismatch (expected {expected_hash}, got {actual_hash})"
            )
        if expected_hash is None:
            new_entries[f"{source.id}/{file.name}"] = {"sha256": actual_hash, "size": received}
            log(f"  recorded: {file.name} sha256={actual_hash}")
        else:
            log(f"  ok (downloaded, checksum matches): {file.name}")
    if new_entries:
        save_checksums(checksums_path, {**checksums, **new_entries})


def cli(source_id: str, description: str | None, argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--yes", action="store_true", help="allow downloads over 1 GiB")
    parser.add_argument(
        "--record",
        action="store_true",
        help="store sha256 of files without a recorded checksum (first approved download only)",
    )
    args = parser.parse_args(argv)
    try:
        acquire(source_id, assume_yes=args.yes, record=args.record)
    except AcquisitionError as error:
        print(f"refused: {error}", file=sys.stderr)
        return 2
    return 0
