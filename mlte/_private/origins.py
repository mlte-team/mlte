"""Functions for handling FastAPI origins."""

import logging
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic.networks import HttpUrl

from mlte._private import hosts

# Wildcard for any URL, method or header.
WILDCARD = "*"


def _validate_origins(allowed_origins: list[str]) -> list[Any]:
    """
    Validate allowed origins.
    :param allowed_origins: The collection of allowed origins, as strings.
    :raises ValidationError: If validation fails.
    :return: The parsed allowed origins.
    """
    return [HttpUrl(url) if url != WILDCARD else url for url in allowed_origins]


def load_and_validate_origins(allowed_origins: list[str]) -> list[str]:
    """
    Loads origins and validates them.
    :param allowed_origins: The collection of possibly unresolved allowed origins, as strings.
    :return: The resolved allowed origins.
    """
    # Resolve hosts and validate resolved origins.
    allowed_origins = hosts.resolve_hosts(allowed_origins)
    _ = _validate_origins(allowed_origins)
    logging.info(f"Allowed origins: {allowed_origins}")
    return allowed_origins


def add_origins(
    app: FastAPI, allowed_origins: list[str] | None = None
) -> FastAPI:
    """
    Adds middleware to handle origins. Has to be called AFTER routes have been injected into app.
    :param app: The FastAPI app.
    :param allowed_origins: The resolved list of origins.
    :return: The updated FastAPI app with the middleware to handle origins.
    """
    if allowed_origins and len(allowed_origins) > 0:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=allowed_origins,
            allow_credentials=True,
            allow_methods=[WILDCARD],
            allow_headers=[WILDCARD],
        )

    return app
