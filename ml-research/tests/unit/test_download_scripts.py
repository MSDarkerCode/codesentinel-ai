"""The download entry points refuse cleanly while the shipped sources are unapproved (LIC-1)."""

import download_bigvul
import download_devign
import pytest


@pytest.mark.parametrize("module", [download_devign, download_bigvul])
def test_entry_point_refuses_unapproved_source(
    module: object, capsys: pytest.CaptureFixture[str]
) -> None:
    exit_code = module.main([])  # type: ignore[attr-defined]
    captured = capsys.readouterr()
    assert exit_code == 2
    assert "not approved" in captured.err


@pytest.mark.parametrize("module", [download_devign, download_bigvul])
def test_entry_point_accepts_yes_and_record_flags(
    module: object, capsys: pytest.CaptureFixture[str]
) -> None:
    exit_code = module.main(["--yes", "--record"])  # type: ignore[attr-defined]
    assert exit_code == 2
    assert "not approved" in capsys.readouterr().err
