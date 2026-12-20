"""Pytest configuration and shared fixtures.

Provides asyncio mode and any shared test fixtures.
"""

from __future__ import annotations

import pytest


@pytest.fixture
def anyio_backend() -> str:
    """Default asyncio backend for pytest-asyncio."""
    return "asyncio"
