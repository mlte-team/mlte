"""Unit tests for main MCP entry module."""

from unittest.mock import MagicMock, patch

import pytest
import uvicorn
from fastapi import FastAPI
from fastapi.testclient import TestClient

from mlte.mcp import mcp_main, tools
from mlte.mcp.config import settings


def test_create_app_returns_fastapi_with_registered_tools() -> None:
    """Verifies create_app() returns a FastAPI app and registers tools."""
    with patch.object(tools, "register_tools") as mock_register:
        app = mcp_main.create_app()

    assert isinstance(app, FastAPI)
    assert app.title == "MLTE MCP Server"
    mock_register.assert_called_once()


def test_create_app_lifespan_and_mcp_initialize() -> None:
    """Verifies the mounted FastMCP sub-app initializes and answers MCP requests."""
    app = mcp_main.create_app()

    # Using TestClient as a context manager triggers FastAPI + FastMCP lifespan startup
    with TestClient(app) as client:
        response = client.post(
            "/",
            headers={"Accept": "application/json, text/event-stream"},
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "pytest-client", "version": "1.0.0"},
                },
            },
        )

    assert response.status_code == 200
    assert "mcp-session-id" in response.headers
    assert "MLTE MCP Agent Bridge" in response.text


def test_run_starts_uvicorn_and_returns_success() -> None:
    """Verifies run() builds the app, calls uvicorn.run(), and returns EXIT_SUCCESS."""
    mock_app = MagicMock(spec=FastAPI)

    with (
        patch.object(
            mcp_main, "create_app", return_value=mock_app
        ) as mock_create,
        patch.object(uvicorn, "run") as mock_uvicorn_run,
    ):
        exit_code = mcp_main.run(
            host="127.0.0.1",
            port=8090,
            backend="http://localhost:8000",
            user=None,
            password=None,
        )

    assert exit_code == mcp_main.EXIT_SUCCESS
    mock_create.assert_called_once()
    mock_uvicorn_run.assert_called_once_with(
        mock_app, host="127.0.0.1", port=8090
    )


def test_main_passes_settings_to_run(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verifies main() reads settings and delegates to run()."""
    monkeypatch.setattr(settings, "MCP_HOST", "0.0.0.0")
    monkeypatch.setattr(settings, "MCP_PORT", "9000")
    monkeypatch.setattr(settings, "BACKEND_URI", "http://backend:8080")

    with patch.object(
        mcp_main, "run", return_value=mcp_main.EXIT_SUCCESS
    ) as mock_run:
        exit_code = mcp_main.main()

    assert exit_code == mcp_main.EXIT_SUCCESS
    mock_run.assert_called_once_with(
        "0.0.0.0", 9000, "http://backend:8080", None, None
    )
