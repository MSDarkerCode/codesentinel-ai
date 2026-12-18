"""Per-function digest: parse, take the unit, normalize, hash, MinHash (DATASET_SPECIFICATION §5.3).

Everything here is deterministic and independent of `PYTHONHASHSEED`: hashes come from `hashlib`
and the MinHash parameters are derived from a fixed seed with `hashlib`, never from the built-in
`hash()` or a global random state. The digest keeps hashes and counts only, never the code.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

import numpy as np
from _schema import Language, Record, Source, Split
from app.pipeline.errors import PipelineError
from app.pipeline.normalize import hash_unit, normalized_tokens, unit_hash
from app.pipeline.parse import Deadline, parse
from app.pipeline.sanitize import Limits, sanitize
from app.pipeline.segment import segment
from numpy.typing import NDArray

SEED = 42
PERMUTATIONS = 128
GRAM_SIZE = 5
PARSE_SECONDS = 2.0
#: Generous limits: dataset functions are filtered by the data rules, not the request limits.
DATASET_LIMITS = Limits(max_lines=50_000, max_bytes=1024 * 1024, max_line_chars=50_000)

U64 = NDArray[np.uint64]
U32 = NDArray[np.uint32]


def _derive(label: str, count: int) -> list[int]:
    """`count` 64-bit integers derived from SEED and `label` with blake2b."""
    return [
        int.from_bytes(
            hashlib.blake2b(f"{label}:{SEED}:{i}".encode(), digest_size=8).digest(), "big"
        )
        for i in range(count)
    ]


_XOR = np.array(_derive("minhash-xor", PERMUTATIONS), dtype=np.uint64)
_MUL = np.array(_derive("minhash-mul", PERMUTATIONS), dtype=np.uint64) | np.uint64(1)
_MIX = np.uint64(0x9E3779B97F4A7C15)


@dataclass(frozen=True, slots=True, eq=False)
class Digest:
    uid: str
    source: Source
    project: str
    commit_id: str
    cwe: str | None
    language: Language
    label: int
    official_split: Split | None
    unit_hash: str
    token_count: int
    statements: int
    error_coverage: float
    #: Sorted unique 64-bit hashes of the token 5-grams.
    grams: U64
    #: MinHash signature, `PERMUTATIONS` values.
    signature: U32
    #: Why this function is special: `UNPARSED:<reason>`, `UNSEGMENTED`.
    flags: frozenset[str]


def gram_hashes(tokens: list[str]) -> U64:
    """Sorted unique hashes of the token 5-grams (one gram of all tokens when fewer than 5)."""
    if len(tokens) < GRAM_SIZE:
        windows = [" ".join(tokens)]
    else:
        windows = [" ".join(tokens[i : i + GRAM_SIZE]) for i in range(len(tokens) - GRAM_SIZE + 1)]
    values = {
        int.from_bytes(hashlib.blake2b(w.encode(), digest_size=8).digest(), "big") for w in windows
    }
    return np.array(sorted(values), dtype=np.uint64)


def minhash(grams: U64) -> U32:
    """MinHash signature of a gram set: `PERMUTATIONS` seeded multiply-xorshift mixes."""
    with np.errstate(over="ignore"):
        x = grams[None, :] ^ _XOR[:, None]
        x = x * _MUL[:, None]
        x ^= x >> np.uint64(32)
        x = x * _MIX
        x ^= x >> np.uint64(29)
        return np.asarray((x >> np.uint64(32)).min(axis=1), dtype=np.uint32)


def jaccard(a: U64, b: U64) -> float:
    """Exact Jaccard similarity of two sorted unique gram arrays."""
    shared = int(np.intersect1d(a, b, assume_unique=True).size)
    union = a.size + b.size - shared
    return shared / union if union else 1.0


def digest(record: Record) -> Digest:
    """Parse, take the first function as the unit, normalize and hash it."""
    flags: set[str] = set()
    tokens: list[str]
    value: str
    statements = 0
    coverage = 0.0
    try:
        clean = sanitize(record.code, limits=DATASET_LIMITS)
        parsed = parse(
            clean, record.language, deadline=Deadline(PARSE_SECONDS), max_error_coverage=None
        )
        coverage = parsed.error_coverage
        units = [u for u in segment(parsed).units if u.kind != "module"]
        if units:
            first = units[0]
            tokens = normalized_tokens(parsed, first.start_byte, first.end_byte)
            value = hash_unit(parsed, first.start_byte, first.end_byte)
            statements = first.statements
        else:
            flags.add("UNSEGMENTED")
            tokens = normalized_tokens(parsed)
            value = hash_unit(parsed)
    except PipelineError as error:
        # The function cannot be parsed: hash its whitespace-separated words instead.
        flags.add(f"UNPARSED:{error.reason}")
        tokens = record.code.split()
        value = unit_hash(record.language, " ".join(tokens))
        coverage = 1.0
    grams = gram_hashes(tokens)
    return Digest(
        uid=record.uid,
        source=record.source,
        project=record.project,
        commit_id=record.commit_id,
        cwe=record.cwe,
        language=record.language,
        label=record.label,
        official_split=record.official_split,
        unit_hash=value,
        token_count=len(tokens),
        statements=statements,
        error_coverage=coverage,
        grams=grams,
        signature=minhash(grams),
        flags=frozenset(flags),
    )
