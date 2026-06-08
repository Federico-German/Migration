"""Tests for `tableau-migrate serve` subcommand (task 7.1)."""
import pytest
from typer.testing import CliRunner
from unittest.mock import patch

from tableau_migrate.cli import app

runner = CliRunner()


@pytest.mark.unit
def test_serve_missing_output_dir_exits_nonzero(tmp_path):
    missing = tmp_path / "nonexistent"
    result = runner.invoke(app, ["serve", "--output-dir", str(missing)])
    assert result.exit_code != 0


@pytest.mark.unit
def test_serve_starts_uvicorn(tmp_path):
    with patch("tableau_migrate.cli.uvicorn") as mock_uvicorn:
        mock_uvicorn.run.return_value = None
        result = runner.invoke(
            app, ["serve", "--output-dir", str(tmp_path)]
        )
    mock_uvicorn.run.assert_called_once()
    assert result.exit_code == 0


@pytest.mark.unit
def test_serve_custom_port(tmp_path):
    with patch("tableau_migrate.cli.uvicorn") as mock_uvicorn:
        mock_uvicorn.run.return_value = None
        runner.invoke(
            app,
            ["serve", "--output-dir", str(tmp_path), "--port", "9000"],
        )
    call_kwargs = mock_uvicorn.run.call_args
    assert call_kwargs.kwargs.get("port") == 9000 or (
        len(call_kwargs.args) > 1 and call_kwargs.args[1] == 9000
    )


@pytest.mark.unit
def test_serve_open_flag_opens_browser(tmp_path):
    with patch("tableau_migrate.cli.uvicorn") as mock_uvicorn, \
         patch("tableau_migrate.cli.webbrowser") as mock_browser:
        mock_uvicorn.run.return_value = None
        runner.invoke(
            app,
            ["serve", "--output-dir", str(tmp_path), "--open"],
        )
    mock_browser.open.assert_called_once()
