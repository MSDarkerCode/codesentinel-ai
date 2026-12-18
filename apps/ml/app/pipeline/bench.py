"""Local timing of sanitize + detect + parse + segment on a ~200-line snippet.

`uv run python -m app.pipeline.bench`. Numbers are for the machine that runs it, not for the
2-vCPU deployment target, and are not a quality metric.
"""

from __future__ import annotations

import statistics
import time

from app.pipeline import prepare
from app.pipeline.parse import Language, warm_up

RUNS = 200

_C_LIKE = (
    "int f{i}(int a, int b) {{",
    "    int s = a + b;",
    "    if (s > {i}) {{",
    "        s -= 1;",
)
_BLOCKS: dict[Language, str] = {
    "c": "\n".join((*_C_LIKE, "    }}", "    return s;", "}}", "", "")),
    "cpp": "\n".join((*_C_LIKE, "    }}", "    return s;", "}}", "", "")),
    "python": "\n".join(
        (
            "def f{i}(a, b):",
            "    s = a + b",
            "    if s > {i}:",
            "        s -= 1",
            "    return s",
            "",
            "",
        )
    ),
    "javascript": "\n".join(
        (
            "function f{i}(a, b) {{",
            "  let s = a + b;",
            "  if (s > {i}) {{",
            "    s -= 1;",
            "  }}",
            "  return s;",
            "}}",
            "",
            "",
        )
    ),
}


def snippet(language: Language, lines: int = 200) -> str:
    out = ""
    i = 0
    while out.count("\n") < lines:
        out += _BLOCKS[language].format(i=i)
        i += 1
    return "\n".join(out.split("\n")[:lines]) + "\n"


def measure(language: Language, hint: bool) -> list[float]:
    text = snippet(language)
    samples = []
    for _ in range(RUNS):
        start = time.perf_counter()
        prepare(text, language if hint else None)
        samples.append((time.perf_counter() - start) * 1000)
    return samples


def p95(samples: list[float]) -> float:
    return statistics.quantiles(samples, n=20)[-1]


def main() -> None:
    warm_up()
    for language in _BLOCKS:
        for hint in (True, False):
            samples = measure(language, hint)
            label = "hint" if hint else "auto-detect"
            p50 = statistics.median(samples)
            print(f"{language:<11} {label:<11} p50 {p50:7.2f} ms  p95 {p95(samples):7.2f} ms")


if __name__ == "__main__":
    main()
