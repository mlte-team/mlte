"""Base, common settings class to be reused by different servers."""

from typing import Annotated

from pydantic import BeforeValidator
from pydantic_settings import BaseSettings

_LOG_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}


def _validate_port(port: str) -> str:
    """Validates a given port."""
    try:
        int(port)
    except ValueError:
        raise ValueError(f"Failed to parse int from port: {port}.") from None
    return port


def _validate_log_level(level: str) -> str:
    """Validates log level."""
    if level not in _LOG_LEVELS:
        raise ValueError(f"Unsupported log level: {level}.")
    return level


# Reusable Pydantic annotated types for the functions above.
PortStr = Annotated[str, BeforeValidator(_validate_port)]
LogLevelStr = Annotated[str, BeforeValidator(_validate_log_level)]


class CommonSettings(BaseSettings):
    """Shared settings across MLTE services."""

    ENVIRONMENT: str = "default"
    """Used to check the type of settings being used."""

    LOG_LEVEL: LogLevelStr = "ERROR"
    """The application log level; defaults to ERROR."""
