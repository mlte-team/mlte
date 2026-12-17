"""Module handling connection to the API backend."""

import asyncio
import time

from fastmcp.server.dependencies import get_http_request
from httpx2 import AsyncClient

from mlte.mcp.config import settings

API_TOKEN_PATH = "api/token"


class TokenClient:
    """Class to store and handle a token to access backend."""

    # In-memory cache for the token to access the backend.
    _cached_token: str | None = None
    _token_expires_at: float = 0.0
    _token_lock = asyncio.Lock()

    user: str | None = None
    password: str | None = None
    backend_url: str = ""

    def set_properties(
        self, user: str | None, password: str | None, backend_url: str
    ):
        """Inits the class with the user, password and URL to use to get tokens."""
        self.user = user
        self.password = password
        self.backend_url = backend_url

    async def get_service_token(self) -> str | None:
        """Fetches and caches a JWT from the MLTE backend using service credentials."""
        if self.user is None or self.password is None:
            return None

        # Return cached token if it has more than 30 seconds of validity left
        if self._cached_token and time.time() < (self._token_expires_at - 30):
            return self._cached_token

        async with self._token_lock:
            # Re-check inside the lock in case another concurrent request just refreshed it
            if self._cached_token and time.time() < (
                self._token_expires_at - 30
            ):
                return self._cached_token

            async with AsyncClient(base_url=self.backend_url) as client:
                response = await client.post(
                    API_TOKEN_PATH,
                    data={
                        "grant_type": "password",
                        "username": self.user,
                        "password": self.password,
                    },
                )
                response.raise_for_status()
                token_data = response.json()

                self._cached_token = token_data["access_token"]
                expires_in = token_data.get("expires_in", 3600)
                self._token_expires_at = time.time() + expires_in
                return self._cached_token


# The exported token object
token_client = TokenClient()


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
        service_token = await token_client.get_service_token()
        if service_token:
            headers["Authorization"] = f"Bearer {service_token}"

    return AsyncClient(base_url=settings.BACKEND_URI, headers=headers)
