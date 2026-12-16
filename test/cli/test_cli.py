"""Unit tests for the MLTE command line interface."""

import builtins
import os
import subprocess
import sys
from importlib.metadata import PackageNotFoundError
from pathlib import Path
from types import ModuleType
from unittest.mock import MagicMock, patch

import pytest
from pydantic import SecretStr

from mlte.cli import cli


def python() -> Path:
    """Return the path to the current interpreter."""
    return Path(sys.executable)


def script() -> Path:
    """Return the path to the CLI script."""
    path = Path(os.path.dirname(__file__))
    path = path.parent.parent / "mlte" / "cli" / "cli.py"
    return path.resolve()


def execute_cli() -> int:
    """Execute the CLI script."""
    command = [str(python()), str(script())]
    p = subprocess.run(command)
    return p.returncode


def test_cli():
    assert execute_cli() == 0


def _block_import(blocked_prefix: str):
    """Return an __import__ replacement that raises ImportError for a given prefix."""
    real_import = builtins.__import__

    def _mock_import(name, globals=None, locals=None, fromlist=(), level=0):
        if name == blocked_prefix or name.startswith(f"{blocked_prefix}."):
            raise ImportError(f"Simulated missing extra: {name}")
        return real_import(name, globals, locals, fromlist, level)

    return _mock_import


# --- Version Tests ---


def test_get_version_installed() -> None:
    """Returns the package version string when mlte is installed."""
    with patch.object(cli, "version", return_value="1.2.3"):
        assert cli._get_version() == "1.2.3"


def test_get_version_not_installed() -> None:
    """Returns fallback message when package metadata is missing."""
    with patch.object(cli, "version", side_effect=PackageNotFoundError):
        assert cli._get_version() == "<mlte is not installed as a package.>"


# --- Lazy Runner Tests ---


def test_run_backend_success(monkeypatch: pytest.MonkeyPatch) -> None:
    """Forwards kwargs to mlte.backend.main.run when backend extra is installed."""
    import mlte.backend

    mock_backend_main = ModuleType("mlte.backend.main")
    mock_run = MagicMock(return_value=cli.EXIT_SUCCESS)
    mock_backend_main.run = mock_run  # type: ignore[attr-defined]

    monkeypatch.setitem(sys.modules, "mlte.backend.main", mock_backend_main)
    monkeypatch.setattr(mlte.backend, "main", mock_backend_main, raising=False)

    result = cli._run_backend(host="0.0.0.0", port=8000)

    assert result == cli.EXIT_SUCCESS
    mock_run.assert_called_once_with(host="0.0.0.0", port=8000)


def test_run_backend_missing_extra(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Prints install instructions and returns EXIT_FAILURE when backend extra is missing."""
    import mlte.backend

    monkeypatch.delitem(sys.modules, "mlte.backend.main", raising=False)
    monkeypatch.delattr(mlte.backend, "main", raising=False)
    monkeypatch.setattr(
        builtins, "__import__", _block_import("mlte.backend.main")
    )

    result = cli._run_backend(host="0.0.0.0", port=8000)

    assert result == cli.EXIT_FAILURE
    assert "pip install 'mlte[backend]'" in capsys.readouterr().err


def test_run_frontend_success(monkeypatch: pytest.MonkeyPatch) -> None:
    """Forwards kwargs to mlte.frontend.run_frontend when frontend extra is installed."""
    import mlte

    mock_frontend = ModuleType("mlte.frontend")
    mock_run_frontend = MagicMock(return_value=cli.EXIT_SUCCESS)
    mock_frontend.run_frontend = mock_run_frontend  # type: ignore[attr-defined]

    monkeypatch.setitem(sys.modules, "mlte.frontend", mock_frontend)
    monkeypatch.setattr(mlte, "frontend", mock_frontend, raising=False)

    result = cli._run_frontend(host="localhost", port=8501)

    assert result == cli.EXIT_SUCCESS
    mock_run_frontend.assert_called_once_with(host="localhost", port=8501)


def test_run_frontend_missing_extra(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Prints install instructions and returns EXIT_FAILURE when frontend extra is missing."""
    import mlte

    monkeypatch.delitem(sys.modules, "mlte.frontend", raising=False)
    monkeypatch.delattr(mlte, "frontend", raising=False)
    monkeypatch.setattr(builtins, "__import__", _block_import("mlte.frontend"))

    result = cli._run_frontend(host="localhost", port=8501)

    assert result == cli.EXIT_FAILURE
    assert "pip install 'mlte[frontend]'" in capsys.readouterr().err


def test_run_mcp_success(monkeypatch: pytest.MonkeyPatch) -> None:
    """Forwards kwargs to mlte.mcp.mcp_main.run when mcp extra is installed."""
    import mlte.mcp

    mock_mcp_main = ModuleType("mlte.mcp.mcp_main")
    mock_run = MagicMock(return_value=cli.EXIT_SUCCESS)
    mock_mcp_main.run = mock_run  # type: ignore[attr-defined]

    monkeypatch.setitem(sys.modules, "mlte.mcp.mcp_main", mock_mcp_main)
    monkeypatch.setattr(mlte.mcp, "mcp_main", mock_mcp_main, raising=False)

    result = cli._run_mcp(
        host="localhost", port=8090, backend="http://localhost:8000"
    )

    assert result == cli.EXIT_SUCCESS
    mock_run.assert_called_once_with(
        host="localhost", port=8090, backend="http://localhost:8000"
    )


def test_run_mcp_missing_extra(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Prints install instructions and returns EXIT_FAILURE when mcp extra is missing."""
    import mlte.mcp

    monkeypatch.delitem(sys.modules, "mlte.mcp.mcp_main", raising=False)
    monkeypatch.delattr(mlte.mcp, "mcp_main", raising=False)
    monkeypatch.setattr(
        builtins, "__import__", _block_import("mlte.mcp.mcp_main")
    )

    result = cli._run_mcp(host="localhost", port=8090)

    assert result == cli.EXIT_FAILURE
    assert "pip install 'mlte[mcp]'" in capsys.readouterr().err


# --- Parser & CLI Execution Tests ---


def test_prepare_parser_skips_missing_optional_subcommands(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Omits the mcp subparser without crashing if mlte.mcp.config cannot be imported."""
    import mlte.mcp

    monkeypatch.delitem(sys.modules, "mlte.mcp.config", raising=False)
    monkeypatch.delattr(mlte.mcp, "config", raising=False)
    monkeypatch.setattr(
        builtins, "__import__", _block_import("mlte.mcp.config")
    )

    parser = cli._prepare_parser()

    with pytest.raises(SystemExit):
        parser.parse_args(["mcp"])


def test_run_no_subcommand_prints_help(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Prints help and returns EXIT_SUCCESS when invoked with no subcommand."""
    monkeypatch.setattr(sys, "argv", ["mlte"])

    exit_code = cli.run()

    assert exit_code == cli.EXIT_SUCCESS
    assert "usage: mlte" in capsys.readouterr().out


def test_run_mcp_subcommand_parses_args_and_invokes_runner(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Parses MCP CLI flags, unwraps SecretStr default password, and calls _run_mcp."""
    import mlte.mcp

    mock_mcp_config = ModuleType("mlte.mcp.config")
    mock_settings = MagicMock()
    mock_settings.MCP_HOST = "127.0.0.1"
    mock_settings.MCP_PORT = "8090"
    mock_settings.MCP_API_USER = "default_user"
    mock_settings.MCP_API_PASSWORD = SecretStr("default_pass")
    mock_settings.BACKEND_URI = "http://localhost:8000"
    mock_mcp_config.settings = mock_settings  # type: ignore[attr-defined]

    monkeypatch.setitem(sys.modules, "mlte.mcp.config", mock_mcp_config)
    monkeypatch.setattr(mlte.mcp, "config", mock_mcp_config, raising=False)

    mock_runner = MagicMock(return_value=cli.EXIT_SUCCESS)
    monkeypatch.setattr(cli, "_run_mcp", mock_runner)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "mlte",
            "mcp",
            "--host",
            "0.0.0.0",
            "--port",
            "9090",
            "--user",
            "alice",
        ],
    )

    exit_code = cli.run()

    assert exit_code == cli.EXIT_SUCCESS
    mock_runner.assert_called_once_with(
        host="0.0.0.0",
        port=9090,
        user="alice",
        password="default_pass",
        backend="http://localhost:8000",
    )


def test_run_catches_unexpected_exception_and_returns_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Returns EXIT_FAILURE when the selected subcommand raises an exception."""
    mock_runner = MagicMock(side_effect=RuntimeError("boom"))
    monkeypatch.setattr(cli, "_run_mcp", mock_runner)
    monkeypatch.setattr(sys, "argv", ["mlte", "mcp"])

    exit_code = cli.run()

    assert exit_code == cli.EXIT_FAILURE
