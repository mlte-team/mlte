"""Module handling connection to the API backend."""

import asyncio
import time

from fastmcp.server.dependencies import get_http_request
from httpx2 import AsyncClient

from mlte.mcp.config import settings

API_TOKEN_PATH = "api/token"


# In-memory cache for the token to access the backend.
_cached_token: str | None = None
_token_expires_at: float = 0.0
_token_lock = asyncio.Lock()


async def _get_service_token() -> str | None:
    """Fetches and caches a JWT from the MLTE backend using service credentials."""
    global _cached_token, _token_expires_at

    if not settings.MCP_API_USER or not settings.MCP_API_PASSWORD:
        return None

    # Return cached token if it has more than 30 seconds of validity left
    if _cached_token and time.time() < (_token_expires_at - 30):
        return _cached_token

    async with _token_lock:
        # Re-check inside the lock in case another concurrent request just refreshed it
        if _cached_token and time.time() < (_token_expires_at - 30):
            return _cached_token

        async with AsyncClient(base_url=settings.BACKEND_URI) as client:
            response = await client.post(
                API_TOKEN_PATH,
                data={
                    "grant_type": "password",
                    "username": settings.MCP_API_USER,
                    "password": settings.MCP_API_PASSWORD.get_secret_value(),
                },
            )
            response.raise_for_status()
            token_data = response.json()

            _cached_token = token_data["access_token"]
            expires_in = token_data.get("expires_in", 3600)
            _token_expires_at = time.time() + expires_in
            return _cached_token


async def get_backend_client() -> AsyncClient:
    """
    Helper tool to construct an authorized HTTP client targeting the backend, to access tools.
    :return: An initialized asynchronous HTTP client.
    """
    headers: dict[str, str] = {}

    # Try first if token comes with request.
    try:
        request = get_http_request()
        if request and "authorization" in request.headers:
            headers["Authorization"] = request.headers["authorization"]
    except RuntimeError:
        # Raised when called outside an HTTP context (e.g., unit tests or stdio).
        pass

    if "Authorization" not in headers:
        # If no token was manually sent, get one.
        service_token = await _get_service_token()
        if service_token:
            headers["Authorization"] = f"Bearer {service_token}"

    return AsyncClient(base_url=settings.BACKEND_URI, headers=headers)
