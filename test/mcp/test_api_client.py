"""Unit tests for the MCP API client"""

import asyncio
import time
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pydantic import SecretStr

from mlte.mcp import api_client
from mlte.mcp.api_client import token_client
from mlte.mcp.config import settings


@pytest.fixture(autouse=True)
def reset_token_cache():
    """Reset the module-level token cache before and after every test."""
    token_client._cached_token = None
    token_client._token_expires_at = 0.0
    token_client.set_properties(None, None, "")
    yield
    token_client._cached_token = None
    token_client._token_expires_at = 0.0
    token_client.set_properties(None, None, "")


def _make_mock_token_response(
    access_token: str = "service-jwt-token",
    expires_in: int = 3600,
) -> MagicMock:
    """Create a mock HTTP response for the /token endpoint."""
    response = MagicMock()
    response.raise_for_status = MagicMock()
    response.json.return_value = {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": expires_in,
    }
    return response


def _set_test_settings(monkeypatch: pytest.MonkeyPatch):
    """Set common test settings, as well as token info based on those settings."""
    monkeypatch.setattr(settings, "BACKEND_URI", "http://test-backend:8000")
    monkeypatch.setattr(settings, "MCP_API_USER", "svc_user")
    monkeypatch.setattr(settings, "MCP_API_PASSWORD", SecretStr("svc_pass"))

    token_client.set_properties(
        settings.MCP_API_USER,
        settings.MCP_API_PASSWORD.get_secret_value()
        if settings.MCP_API_PASSWORD
        else None,
        settings.BACKEND_URI,
    )


# --- Tests for get_service_token ---


def test_get_service_token_fetches_and_caches(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Fetches a new token via OAuth2 password grant and caches it."""
    _set_test_settings(monkeypatch)

    mock_http = AsyncMock()
    mock_http.post.return_value = _make_mock_token_response(
        "fresh-token", expires_in=3600
    )
    mock_http.__aenter__.return_value = mock_http
    mock_http.__aexit__.return_value = None

    with patch.object(api_client, "AsyncClient", return_value=mock_http):
        token1 = asyncio.run(api_client.token_client.get_service_token())
        token2 = asyncio.run(api_client.token_client.get_service_token())

    # Check that we get the token both times, but the method was called only once due to caching.
    assert token1 == "fresh-token"
    assert token2 == "fresh-token"
    mock_http.post.assert_awaited_once_with(
        api_client.API_TOKEN_PATH,
        data={
            "grant_type": "password",
            "username": "svc_user",
            "password": "svc_pass",
        },
    )


def test_get_service_token_refreshes_near_expiry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Refreshes the token when remaining lifetime is under the 30-second buffer."""
    _set_test_settings(monkeypatch)

    api_client.token_client._cached_token = "expiring-token"
    api_client.token_client._token_expires_at = time.time() + 10

    mock_http = AsyncMock()
    mock_http.post.return_value = _make_mock_token_response(
        "renewed-token", expires_in=3600
    )
    mock_http.__aenter__.return_value = mock_http
    mock_http.__aexit__.return_value = None

    with patch.object(api_client, "AsyncClient", return_value=mock_http):
        token = asyncio.run(api_client.token_client.get_service_token())

    assert token == "renewed-token"
    mock_http.post.assert_awaited_once()


def test_get_service_token_concurrent_calls_single_fetch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Ensures asyncio.Lock prevents duplicate token requests under concurrency."""
    _set_test_settings(monkeypatch)

    async def slow_post(*args, **kwargs):
        await asyncio.sleep(0.02)
        return _make_mock_token_response("concurrent-token")

    mock_http = AsyncMock()
    mock_http.post.side_effect = slow_post
    mock_http.__aenter__.return_value = mock_http
    mock_http.__aexit__.return_value = None

    async def _run() -> None:
        with patch.object(api_client, "AsyncClient", return_value=mock_http):
            results = list(
                await asyncio.gather(
                    api_client.token_client.get_service_token(),
                    api_client.token_client.get_service_token(),
                    api_client.token_client.get_service_token(),
                )
            )
            assert results == [
                "concurrent-token",
                "concurrent-token",
                "concurrent-token",
            ]

    asyncio.run(_run())


# --- Tests for get_backend_client ---


def test_get_backend_client_forwards_incoming_header_without_service_call(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Forwards incoming Authorization header and skips service token lookup."""
    _set_test_settings(monkeypatch)

    mock_request = MagicMock()
    mock_request.headers = {"authorization": "Bearer user-incoming-token"}
    mock_service_token = AsyncMock(return_value="svc-token")

    async def _run() -> None:
        with (
            patch.object(
                api_client, "get_http_request", return_value=mock_request
            ),
            patch.object(
                api_client.token_client,
                "get_service_token",
                new=mock_service_token,
            ),
        ):
            client = await api_client.get_backend_client()

        async with client:
            assert str(client.base_url) == "http://test-backend:8000"
            assert (
                client.headers["Authorization"] == "Bearer user-incoming-token"
            )

    asyncio.run(_run())
    mock_service_token.assert_not_awaited()


def test_get_backend_client_get_token_when_header_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Uses service token when HTTP request has no Authorization header."""
    _set_test_settings(monkeypatch)

    mock_request = MagicMock()
    mock_request.headers = {}

    async def _run() -> None:
        with (
            patch.object(
                api_client, "get_http_request", return_value=mock_request
            ),
            patch.object(
                api_client.token_client,
                "get_service_token",
                new=AsyncMock(return_value="svc-token"),
            ),
        ):
            client = await api_client.get_backend_client()

        async with client:
            assert client.headers["Authorization"] == "Bearer svc-token"

    asyncio.run(_run())
