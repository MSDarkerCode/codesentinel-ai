"""Rule-signal features 42-45: fast-rule hits inside the unit, by severity.

Only `security` and `bug` hits count, never `quality` hits (FEATURE_ENGINEERING §2), and only the
fast rule pack that runs on every request, so training and serving see the same signal.
"""

from __future__ import annotations

from app.pipeline.features._view import UnitView

NAME = "rule_signal"
FEATURES = ("rule_low", "rule_medium", "rule_high", "rule_critical")


def compute(view: UnitView) -> dict[str, float]:
    counts = dict.fromkeys(("low", "medium", "high", "critical"), 0)
    for hit in view.rule_hits:
        if (
            hit.kind != "quality"
            and hit.start_byte >= view.start_byte
            and hit.end_byte <= view.end_byte
        ):
            counts[hit.severity] += 1
    return {f"rule_{severity}": float(count) for severity, count in counts.items()}
