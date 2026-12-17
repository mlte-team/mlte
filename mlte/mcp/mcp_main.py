"""Standalone FastMCP Web Server proxy for the MLTE Backend.

Runs an independent HTTP/SSE server that captures incoming client auth tokens
and provides a structure for forwarding them to the core MLTE API.

Can be tested through fastmcp client, with a command like this one:
    uv run fastmcp list http://localhost:8090/ --auth none
"""

import logging
import sys

import uvicorn
from fastapi import FastAPI
from fastmcp import FastMCP

from mlte.mcp import tools
from mlte.mcp.api_client import token_client
from mlte.mcp.config import settings

# Application exit codes
EXIT_SUCCESS = 0
EXIT_FAILURE = 1


def create_app() -> FastAPI:
    """Creates the FastMCP app."""
    # Initialize the high-level FastMCP application framework.
    mcp = FastMCP(
        "MLTE MCP Agent Bridge",
        instructions="Provides tools and resources for interacting with the MLTE backend.",
    )

    # Register tools.
    tools.register_tools(mcp)

    # Convert the FastMCP server instance into a starlette app.
    mcp_web_app = mcp.http_app(path="/")

    # Wrap inside a FastAPI instance and pass the lifespan so session management works.
    app = FastAPI(
        title="MLTE MCP Server",
        lifespan=mcp_web_app.lifespan,
    )
    app.mount("/", mcp_web_app)

    return app


def run(
    host: str, port: int, backend: str, user: str | None, password: str | None
) -> int:
    """
    Run the MCP server.
    :param host: The application host
    :param port: The application port
    :param backend: The URL to the backend
    :return: Return code.
    """
    # Setup logging configuration
    logging.basicConfig(level=logging.INFO)

    logging.info(f"Starting FastMCP Web Server at http://{host}:{port}")
    logging.info(f"Configured target backend MLTE API: {backend}")
    if user and password:
        logging.info("Backend credentials loaded")

    # Set the token class.
    token_client.set_properties(user, password, backend)

    # Create the actual app as a FastAPI app, with FastMCP inside.
    mcp_web_app = create_app()

    # Run server.
    uvicorn.run(mcp_web_app, host=host, port=port)
    return EXIT_SUCCESS


def main() -> int:
    return run(
        settings.MCP_HOST,
        int(settings.MCP_PORT),
        settings.BACKEND_URI,
        settings.MCP_API_USER,
        settings.MCP_API_PASSWORD.get_secret_value()
        if settings.MCP_API_PASSWORD
        else None,
    )


if __name__ == "__main__":
    sys.exit(main())
