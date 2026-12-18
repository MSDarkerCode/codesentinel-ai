"""The Big-Vul entry point refuses cleanly while its shipped source is unapproved (LIC-1, D-013)."""

import download_bigvul
import pytest


@pytest.mark.parametrize("module", [download_bigvul])
def test_entry_point_refuses_unapproved_source(
    module: object, capsys: pytest.CaptureFixture[str]
) -> None:
    """Only Big-Vul (D-013): calling the Devign entry point now would download for real."""
    exit_code = module.main([])  # type: ignore[attr-defined]
    captured = capsys.readouterr()
    assert exit_code == 2
    assert "not approved" in captured.err


@pytest.mark.parametrize("module", [download_bigvul])
def test_entry_point_accepts_yes_and_record_flags(
    module: object, capsys: pytest.CaptureFixture[str]
) -> None:
    exit_code = module.main(["--yes", "--record"])  # type: ignore[attr-defined]
    assert exit_code == 2
    assert "not approved" in capsys.readouterr().err
