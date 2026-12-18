"""Local timing of `extract` (FE-4: p95 ≤ 20 ms per typical unit).

`uv run python -m app.pipeline.features.bench`. Two unit sizes per language, extraction only (the
unit is already parsed): one small function from the snippet of `app.pipeline.bench`, and the whole
200-line snippet as one unit. Numbers are for the machine that runs it, not for the 2-vCPU
deployment target, and are not a quality metric.
"""

from __future__ import annotations

import statistics
import time

from app.pipeline import prepare
from app.pipeline.bench import snippet
from app.pipeline.features import UnitContext, contexts_for, extract, whole_text_context
from app.pipeline.parse import SUPPORTED_LANGUAGES, Language, warm_up

RUNS = 200


def _samples(unit: UnitContext) -> list[float]:
    samples = []
    for _ in range(RUNS):
        start = time.perf_counter()
        extract([unit])
        samples.append((time.perf_counter() - start) * 1000)
    return samples


def _report(label: str, language: Language, unit: UnitContext) -> None:
    samples = _samples(unit)
    p50 = statistics.median(samples)
    p95 = statistics.quantiles(samples, n=20)[-1]
    size = unit.end_byte - unit.start_byte
    print(f"{language:<11} {label:<14} {size:6d} bytes  p50 {p50:7.2f} ms  p95 {p95:7.2f} ms")


def main() -> None:
    warm_up()
    for language in SUPPORTED_LANGUAGES:
        prepared = prepare(snippet(language), language)
        _report("small function", language, contexts_for(prepared, scored_only=False)[0])
        _report("200-line unit", language, whole_text_context(prepared.parsed))


if __name__ == "__main__":
    main()
