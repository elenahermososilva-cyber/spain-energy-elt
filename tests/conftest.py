"""Shared fixtures."""

from collections.abc import Callable
from pathlib import Path

import pytest

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture
def api_response() -> Callable[[str], bytes]:
    """Read a recorded API response from ``tests/fixtures``."""
    return lambda name: (FIXTURES_DIR / name).read_bytes()
