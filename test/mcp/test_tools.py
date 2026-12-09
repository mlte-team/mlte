"""Unit tests for the MCP tools module."""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from fastmcp import FastMCP

from mlte.mcp import tools


def _make_mock_client(routes: dict[str, str]) -> AsyncMock:
    """Create a mock async HTTP client mapping request URLs to response text."""

    async def _mock_get(url: str) -> MagicMock:
        if url not in routes:
            raise AssertionError(f"Unexpected URL requested: {url}")
        mock_response = MagicMock()
        mock_response.text = routes[url]
        return mock_response

    mock_client = AsyncMock()
    mock_client.get.side_effect = _mock_get
    mock_client.__aenter__.return_value = mock_client
    mock_client.__aexit__.return_value = None
    return mock_client


# --- Tool Function Tests ---


def test_list_models() -> None:
    """Fetches all models from the /api/model endpoint."""
    expected_payload = '["model_a", "model_b"]'
    mock_client = _make_mock_client({"/api/model": expected_payload})

    async def _run() -> None:
        with patch.object(
            tools, "get_backend_client", new=AsyncMock(return_value=mock_client)
        ):
            result = await tools.list_models()

        assert result == expected_payload

    asyncio.run(_run())
    mock_client.get.assert_awaited_once_with("/api/model")


def test_list_model_versions() -> None:
    """Fetches versions for a given model ID."""
    expected_payload = '["identifier": "model_a", "versions": [{"identifier": "v1"}, {"identifier": "v2"}]]'
    mock_client = _make_mock_client({"/api/model/model_a": expected_payload})

    async def _run() -> None:
        with patch.object(
            tools, "get_backend_client", new=AsyncMock(return_value=mock_client)
        ):
            result = await tools.list_model_versions("model_a")

        assert result == expected_payload

    asyncio.run(_run())
    mock_client.get.assert_awaited_once_with("/api/model/model_a")


def test_fetch_artifacts() -> None:
    """Fetches all artifacts for a given model ID and version ID."""
    expected_payload = '[{"header": "header1", "body": "body1"}, {"header": "header1", "body": "body1"}]'
    mock_client = _make_mock_client(
        {"/api/model/model_a/version/v1/artifact": expected_payload}
    )

    async def _run() -> None:
        with patch.object(
            tools, "get_backend_client", new=AsyncMock(return_value=mock_client)
        ):
            result = await tools.fetch_artifacts("model_a", "v1")

        assert result == expected_payload

    asyncio.run(_run())
    mock_client.get.assert_awaited_once_with(
        "/api/model/model_a/version/v1/artifact"
    )


def test_fetch_artifact_details() -> None:
    """Fetches details for a specific artifact ID under a model and version."""
    expected_payload = '{"header": "header_data", "body": "body_data"}'
    mock_client = _make_mock_client(
        {"/api/model/model_a/version/v1/artifact/art_1": expected_payload}
    )

    async def _run() -> None:
        with patch.object(
            tools, "get_backend_client", new=AsyncMock(return_value=mock_client)
        ):
            result = await tools.fetch_artifact_details(
                "model_a", "v1", "art_1"
            )

        assert result == expected_payload

    asyncio.run(_run())
    mock_client.get.assert_awaited_once_with(
        "/api/model/model_a/version/v1/artifact/art_1"
    )


# --- Registry Tests ---


def test_register_tools() -> None:
    """Registers all four MLTE tools onto a FastMCP server instance."""
    mcp = FastMCP(name="Test MLTE MCP")
    tools.register_tools(mcp)

    async def _run() -> None:
        registered_tools = await mcp.list_tools()
        tool_names = {tool.name for tool in registered_tools}
        assert tool_names == {
            "list_models",
            "list_model_versions",
            "fetch_artifacts",
            "fetch_artifact_details",
        }

    asyncio.run(_run())
