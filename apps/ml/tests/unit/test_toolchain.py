import sys

import app


def test_runs_on_python_313() -> None:
    assert sys.version_info[:2] == (3, 13)


def test_app_package_is_importable() -> None:
    assert app.__name__ == "app"
