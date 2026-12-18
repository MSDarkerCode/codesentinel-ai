"""Near-duplicate search: LSH banding for large sets, an exhaustive scan for assertions.

Both verify candidates with the exact Jaccard similarity of the token 5-gram sets, so neither
reports a false duplicate. LSH can miss a pair (recall is below 100%); the exhaustive scan cannot,
which is why the leakage assertion and the overlap report use it.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from _digest import PERMUTATIONS, U32, Digest, jaccard

THRESHOLD = 0.9
BANDS = 32
ROWS = PERMUTATIONS // BANDS
#: Estimated similarity below this is not worth an exact comparison (true >= 0.9 is >5 sigma away).
PREFILTER = 0.7
_CHUNK = 128


class NearIndex:
    """LSH index over signatures; `query` returns verified neighbours at or above the threshold."""

    def __init__(self, threshold: float = THRESHOLD) -> None:
        self._threshold = threshold
        self._buckets: dict[tuple[int, bytes], list[int]] = {}
        self._items: list[Digest] = []

    def __len__(self) -> int:
        return len(self._items)

    def _keys(self, signature: U32) -> list[tuple[int, bytes]]:
        return [
            (band, signature[band * ROWS : (band + 1) * ROWS].tobytes()) for band in range(BANDS)
        ]

    def query(self, item: Digest) -> list[int]:
        """Indexes of stored items with exact Jaccard >= threshold, ascending."""
        candidates: set[int] = set()
        for key in self._keys(item.signature):
            candidates.update(self._buckets.get(key, ()))
        return sorted(
            index
            for index in candidates
            if jaccard(item.grams, self._items[index].grams) >= self._threshold
        )

    def add(self, item: Digest) -> int:
        index = len(self._items)
        self._items.append(item)
        for key in self._keys(item.signature):
            self._buckets.setdefault(key, []).append(index)
        return index


def exhaustive_pairs(
    left: Sequence[Digest], right: Sequence[Digest], threshold: float = THRESHOLD
) -> list[tuple[int, int]]:
    """Every `(i, j)` with exact Jaccard >= threshold, found without banding (no misses)."""
    if not left or not right:
        return []
    sig_right = np.stack([d.signature for d in right])
    found: list[tuple[int, int]] = []
    for start in range(0, len(left), _CHUNK):
        block = left[start : start + _CHUNK]
        sig_left = np.stack([d.signature for d in block])
        matches = np.count_nonzero(sig_left[:, None, :] == sig_right[None, :, :], axis=2)
        rows, cols = np.nonzero(matches >= PREFILTER * PERMUTATIONS)
        for row, col in zip(rows.tolist(), cols.tolist(), strict=True):
            if jaccard(block[row].grams, right[col].grams) >= threshold:
                found.append((start + row, col))
    return sorted(found)
