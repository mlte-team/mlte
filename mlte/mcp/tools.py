import httpx
from fastapi import Request
from mlte.mcp.config import settings

async def fetch_model_details(model_id: str, request: Request = None) -> str:
    """Retrieves high-level metadata for a model."""
    # Hardcoded or passed URL logic here
    async with httpx.AsyncClient(base_url=settings.BACKEND_URI) as client:
        response = await client.get(f"/models/{model_id}")
        return response.text

def register_tools(mcp_instance):
    """Explicitly binds the standalone functions to the fastmcp instance."""
    mcp_instance.tool()(fetch_model_details)
    # mcp_instance.tool()(another_function)
