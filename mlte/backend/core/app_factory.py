"""Web application factory."""

from __future__ import annotations

from fastapi import FastAPI

from mlte._private import origins
from mlte.backend.api.api import api_router
from mlte.backend.api.auth.http_auth_exception import (
    HTTPTokenException,
    json_content_exception_handler,
)
from mlte.backend.core.config import settings


def create(allowed_origins: list[str] | None = None) -> FastAPI:
    """
    Create an instance of the application.
    :return: The app
    """
    app = FastAPI(
        title="MLTE Artifact Store",
        docs_url=f"{settings.API_PREFIX}/docs",
        redoc_url=f"{settings.API_PREFIX}/redoc",
        openapi_url=f"{settings.API_PREFIX}/openapi.json",
    )

    # Inject routes and origin handling.
    app.include_router(api_router, prefix=settings.API_PREFIX)
    app = origins.add_origins(app, allowed_origins)

    # Add proper exception handling for Token responses, to be OAuth compliant.
    app.add_exception_handler(
        HTTPTokenException,
        json_content_exception_handler,  # type: ignore
    )

    return app
