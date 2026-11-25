"""Shared pytest fixtures."""

import pytest


@pytest.fixture
def anyio_backend() -> str:
    """Use asyncio for async HTTPX tests."""
    return "asyncio"
