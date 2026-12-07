"""Configuration management for FastAPI application."""

from pydantic_settings import SettingsConfigDict

from mlte.config.common_config import CommonSettings
from mlte.store.base import StoreType, StoreURI

# Default address for Frontend.
DEFAULT_FRONTEND_ADDRESS = "http://localhost:8000"
DEFAULT_DEV_FRONTEND_ADDRESS = "http://localhost:3000"


class Settings(CommonSettings):
    """
    The BaseSettings class from pydantic automatically manages
    reading environment variables from the environment or a
    .env file if configured properly.
    """

    API_PREFIX: str = "/api"
    """The global API prefix."""

    BACKEND_HOST: str = "localhost"
    """The host to which the server binds."""

    BACKEND_PORT: str = "8080"
    """The port to which the server binds."""

    STORE_URI: str = StoreURI.create_uri_string(StoreType.LOCAL_MEMORY)
    """The store URI string; defaults to in-memory store."""

    CATALOG_URIS: dict[str, str] = {}
    """The dict of catalog URI strings."""

    ALLOWED_ORIGINS: list[str] = [
        DEFAULT_FRONTEND_ADDRESS,
        DEFAULT_DEV_FRONTEND_ADDRESS,
    ]
    """A list of allowed CORS origins."""

    JWT_SECRET_KEY: str = (
        "399fd92f61c99e35d7f2f6fdb9d65293c4047f9ac500af1886b8868b495f20b3"
    )
    """The secret key used to encode/decode JWT tokens."""

    model_config = SettingsConfigDict(
        case_sensitive=True, env_file=".env.backend"
    )


# The exported settings object
settings = Settings()
