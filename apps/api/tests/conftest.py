"""Pytest configuration and shared fixtures.

Provides asyncio mode and any shared test fixtures.
Also ensures the salesagent package is importable.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

# Add the project source directory so salesagent package is importable
_src = Path(__file__).resolve().parent.parent.parent.parent / "apps" / "api" / "src" / "salesagent"
if str(_src) not in sys.path:
    sys.path.insert(0, str(_src))


@pytest.fixture
def anyio_backend() -> str:
    """Default asyncio backend for pytest-asyncio."""
    return "asyncio"