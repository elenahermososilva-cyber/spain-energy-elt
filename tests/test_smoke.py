"""Smoke test: checks that the package is installed and importable."""

import energy_pipeline


def test_package_is_importable_and_versioned() -> None:
    assert isinstance(energy_pipeline.__version__, str)
    assert energy_pipeline.__version__
