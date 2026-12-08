"""Methods defining the MCP tools that will be available."""

from fastmcp import FastMCP

from mlte.mcp.api_client import get_backend_client

API_PREFIX = "/api"
MODEL_URL = f"{API_PREFIX}/model"
VERSION_PATH = "version"
ARTIFACT_PATH = "artifact"
"""URLs for API."""

####################################################################################
# Tools
####################################################################################


async def list_models() -> str:
    """Retrieves a list of all models."""
    async with await get_backend_client() as client:
        response = await client.get(MODEL_URL)
        return response.text


async def list_model_versions(model_id: str) -> str:
    """Retrieves the list of versions for a model."""
    async with await get_backend_client() as client:
        response = await client.get(f"{MODEL_URL}/{model_id}")
        return response.text


async def fetch_artifacts(model_id: str, version_id: str) -> str:
    """Retrieves details of the artifacts inside a specific model and version."""
    async with await get_backend_client() as client:
        response = await client.get(
            f"{MODEL_URL}/{model_id}/{VERSION_PATH}/{version_id}/{ARTIFACT_PATH}"
        )
        return response.text


async def fetch_artifact_details(
    model_id: str, version_id: str, artifact_id: str
) -> str:
    """Retrieves details of the artifacts inside a specific model and version."""
    async with await get_backend_client() as client:
        response = await client.get(
            f"{MODEL_URL}/{model_id}/{VERSION_PATH}/{version_id}/{ARTIFACT_PATH}/{artifact_id}"
        )
        return response.text


####################################################################################
# Registry
####################################################################################


def register_tools(mcp_instance: FastMCP) -> None:
    """Explicitly binds the standalone functions to the fastmcp instance."""
    mcp_instance.tool()(list_models)
    mcp_instance.tool()(list_model_versions)
    mcp_instance.tool()(fetch_artifacts)
    mcp_instance.tool()(fetch_artifact_details)
