"""Configuration management for FastMCP application."""

from pydantic import SecretStr
from pydantic_settings import SettingsConfigDict

from mlte.config.common_config import CommonSettings, PortStr

# Default backend address.
DEFAULT_BACKEND_ADDRESS = "http://localhost:8080"


class Settings(CommonSettings):
    """
    The BaseSettings class from pydantic automatically manages
    reading environment variables from the environment or a
    .env file if configured properly.
    """

    MCP_HOST: str = "localhost"
    """The host to which the server binds."""

    MCP_PORT: PortStr = "8090"
    """The port to which the server binds."""

    BACKEND_URI: str = DEFAULT_BACKEND_ADDRESS
    """The URI for the backend."""

    MCP_API_USER: str | None = None
    """Optional user to connect to API."""

    MCP_API_PASSWORD: SecretStr | None = None
    """Optional password to connect to API."""

    model_config = SettingsConfigDict(case_sensitive=True, env_file=".env.mcp")


# The exported settings object
settings = Settings()
