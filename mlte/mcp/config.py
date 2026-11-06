"""Configuration management for FastMCP application."""

from __future__ import annotations

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


# An enumeration of supported log levels
_LOG_LEVELS = ["DEBUG", "WARNING", "INFO", "ERROR", "CRITICAL"]

# Default backend address.
DEFAULT_BACKEND_ADDRESS = "http://localhost:8080"


class Settings(BaseSettings):
    """
    The BaseSettings class from pydantic automatically manages
    reading environment variables from the environment or a
    .env file if configured properly.
    """

    ENVIRONMENT: str = "default"
    """Used to check the type of settings being used."""

    MCP_HOST: str = "localhost"
    """The host to which the server binds."""

    MCP_PORT: str = "8090"
    """The port to which the server binds."""

    @field_validator("MCP_PORT", mode="before")
    @classmethod
    def validate_app_port(cls, v: str) -> str:
        try:
            int(v)
        except ValueError:
            raise ValueError(
                f"Failed to parse int from MCP_PORT: {v}."
            ) from None
        return v

    BACKEND_URI: str = DEFAULT_BACKEND_ADDRESS
    """The URI for the backend."""

    LOG_LEVEL: str = "ERROR"
    """The application log level; defaults to ERROR."""

    @field_validator("LOG_LEVEL", mode="before")
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        if v not in _LOG_LEVELS:
            raise ValueError(f"Unsupported log level: {v}.")
        return v

    ALLOWED_ORIGINS: list[str] = [
        DEFAULT_BACKEND_ADDRESS,
    ]
    """A list of allowed CORS origins."""

    model_config = SettingsConfigDict(
        case_sensitive=True, env_file=".env.mcp"
    )


# The exported settings object
settings = Settings()
