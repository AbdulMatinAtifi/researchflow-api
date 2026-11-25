"""Tests for the initial health and documentation endpoints."""

import httpx2
import pytest

from app.core.config import get_settings
from app.main import app


async def get_response(path: str) -> httpx2.Response:
    """Send an in-process ASGI request using HTTPX2."""
    transport = httpx2.ASGITransport(app=app)
    async with httpx2.AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        return await client.get(path)


@pytest.mark.anyio
async def test_health_returns_application_status() -> None:
    response = await get_response("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "version": get_settings().app_version,
    }


@pytest.mark.anyio
async def test_swagger_ui_is_available() -> None:
    response = await get_response("/docs")

    assert response.status_code == 200
    assert "swagger-ui" in response.text.lower()


@pytest.mark.anyio
async def test_openapi_schema_contains_health_route() -> None:
    response = await get_response("/openapi.json")

    assert response.status_code == 200
    assert "/health" in response.json()["paths"]
