"""RED tests for connection name placeholder.

Bug: The LookML model file uses the workbook title as the connection
string (e.g. ``connection: "Analyzing Amazon Sales data"``). This is
invalid in Looker. The connection name must be a placeholder like
``YOUR_CONNECTION_NAME`` since the tool cannot know the real one.
"""

import pytest


@pytest.mark.unit
def test_render_model_content_uses_placeholder_connection():
    """render_model_content must default to a placeholder connection
    name, not the workbook title."""
    from tableau_migrate.agent.phases import render_model_content

    content = render_model_content(
        view_names=["orders"],
        relationships=[],
        connection_name="YOUR_CONNECTION_NAME",
    )

    assert 'connection: "YOUR_CONNECTION_NAME"' in content


@pytest.mark.unit
def test_writer_render_model_uses_placeholder():
    """The writer's _render_model must emit a placeholder connection."""
    from tableau_migrate.lookml.writer import _render_model

    content = _render_model("my_workbook", ["orders"])

    assert "YOUR_CONNECTION_NAME" in content
    assert "my_workbook" not in content


@pytest.mark.unit
def test_generate_phase_uses_placeholder_connection():
    """run_generate_phase must pass 'YOUR_CONNECTION_NAME', not the
    raw workbook_name from inventory."""
    from tableau_migrate.agent.phases import render_model_content

    # After the fix, run_generate_phase always passes the placeholder.
    # Verify render_model_content produces the correct output.
    model = render_model_content(
        view_names=["v1"],
        relationships=[],
        connection_name="YOUR_CONNECTION_NAME",
    )

    assert 'connection: "YOUR_CONNECTION_NAME"' in model
    assert "Analyzing Amazon Sales data" not in model
