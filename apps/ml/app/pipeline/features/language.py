"""Language features 46-49: one-hot of the detected language."""

from __future__ import annotations

from app.pipeline.features._view import UnitView

NAME = "language"
FEATURES = ("lang_c", "lang_cpp", "lang_python", "lang_javascript")


def compute(view: UnitView) -> dict[str, float]:
    return {name: float(name == f"lang_{view.language}") for name in FEATURES}
