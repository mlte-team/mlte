"""Methods defining the MCP tools that will be available."""

import httpx
from fastmcp import FastMCP
from fastmcp.server.dependencies import get_http_request

from mlte.mcp.config import settings


def get_backend_client() -> httpx.AsyncClient:
    """
    Helper tool to construct an authorized HTTP client targeting the backend, to access tools.
    :return: An initialized asynchronous HTTP client.
    """
    headers: dict[str, str] = {}
    try:
        request = get_http_request()
        if "authorization" in request.headers:
            headers["Authorization"] = request.headers["authorization"]
    except RuntimeError:
        # Raised when called outside an HTTP context (e.g., unit tests or stdio).
        pass

    return httpx.AsyncClient(base_url=settings.BACKEND_URI, headers=headers)


####################################################################################
# Tools
####################################################################################


async def fetch_model_details(model_id: str) -> str:
    """Retrieves high-level metadata for a model."""
    async with get_backend_client() as client:
        response = await client.get(f"/models/{model_id}")
        return response.text


####################################################################################
# Registry
####################################################################################


def register_tools(mcp_instance: FastMCP) -> None:
    """Explicitly binds the standalone functions to the fastmcp instance."""
    mcp_instance.tool()(fetch_model_details)
    # mcp_instance.tool()(another_function)
