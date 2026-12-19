"""The CodeBERT notebook wrapper (T-MLD-005): structure, the owner's rules, and the trainer flags.

The notebook is checked as data (JSON); nothing in it is executed here.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

RESEARCH = Path(__file__).resolve().parents[2]
NOTEBOOK = RESEARCH / "notebooks" / "codebert_finetune.ipynb"
TRAINER = RESEARCH / "train" / "codebert.py"


def _cells() -> list[dict[str, object]]:
    document = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    assert document["nbformat"] == 4
    cells: list[dict[str, object]] = document["cells"]
    return cells


def _source(cell: dict[str, object]) -> str:
    source = cell["source"]
    assert isinstance(source, list)
    return "".join(source)


def test_the_first_cell_states_the_licence_rule_and_stops_without_a_gpu() -> None:
    first = _cells()[0]
    text = _source(first)
    assert first["cell_type"] == "code"
    assert "C-UDA" in text and "computational use only" in text
    assert "private Google Drive" in text and "private Kaggle dataset" in text
    assert "Test tokens are never uploaded" in text
    assert "torch.cuda.is_available()" in text and "raise SystemExit" in text


def test_settings_have_colab_and_kaggle_defaults_at_the_top() -> None:
    text = _source(_cells()[0])
    for name in ("DATA_DIR", "CHECKPOINT_DIR", "DATA_VERSION", "RUN_NAME", "REPO_COMMIT"):
        assert re.search(rf"^\s*{name} = ", text, re.MULTILINE), name
    assert "/content/drive/MyDrive/" in text
    assert "/kaggle/input/" in text and "/kaggle/working" in text


def test_a_test_file_in_the_data_folder_stops_the_notebook() -> None:
    text = "".join(_source(c) for c in _cells())
    assert 'n.startswith("test")' in text


def test_the_notebook_stores_no_outputs() -> None:
    for cell in _cells():
        if cell["cell_type"] == "code":
            assert cell["outputs"] == [] and cell["execution_count"] is None


def test_every_trainer_flag_the_notebook_uses_exists() -> None:
    call = next(_source(c) for c in _cells() if "train/codebert.py" in _source(c))
    used = set(re.findall(r"(--[a-z0-9-]+)", call))
    defined = set(re.findall(r'add_argument\(\s*"(--[a-z0-9-]+)"', TRAINER.read_text()))
    assert used and used <= defined, used - defined


def test_pinned_library_versions_match_the_lockfile() -> None:
    text = "".join(_source(c) for c in _cells())
    lock = (RESEARCH / "uv.lock").read_text(encoding="utf-8")
    for name, version in re.findall(r'"([a-z-]+)==([0-9.]+)"', text):
        assert f'name = "{name}"\nversion = "{version}"' in lock, name


def test_the_base_weights_are_checked_against_the_pinned_sha256() -> None:
    text = "".join(_source(c) for c in _cells())
    assert 'sources["weights_file"]' in text and "does not match its pinned sha256" in text
    assert "--base-sha256" in text
