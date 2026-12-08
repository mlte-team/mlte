"""Methods defining the MCP tools that will be available."""

from fastmcp import FastMCP

from mlte.mcp.api_client import get_backend_client

####################################################################################
# Tools
####################################################################################


async def fetch_model_details(model_id: str) -> str:
    """Retrieves high-level metadata for a model."""
    async with await get_backend_client() as client:
        response = await client.get(f"/api/model/{model_id}")
        return response.text


####################################################################################
# Registry
####################################################################################


def register_tools(mcp_instance: FastMCP) -> None:
    """Explicitly binds the standalone functions to the fastmcp instance."""
    mcp_instance.tool()(fetch_model_details)
    # mcp_instance.tool()(another_function)
