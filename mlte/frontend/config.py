"""Configuration management for the frontend."""

from pydantic_settings import SettingsConfigDict

from mlte.config.common_config import CommonSettings, PortStr


class Settings(CommonSettings):
    """
    The BaseSettings class from pydantic automatically manages
    reading environment variables from the environment or a
    .env file if configured properly.
    """

    FRONTEND_HOST: str = "localhost"
    """The host to which the frontend server binds."""

    FRONTEND_PORT: PortStr = "8000"
    """The port to which the frontend server binds."""

    model_config = SettingsConfigDict(
        case_sensitive=True, env_file=".env.frontend"
    )


# The exported settings object
settings = Settings()
