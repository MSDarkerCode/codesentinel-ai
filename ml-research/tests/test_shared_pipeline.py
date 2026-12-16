import app


def test_serving_package_is_importable_from_research() -> None:
    assert app.__name__ == "app"
