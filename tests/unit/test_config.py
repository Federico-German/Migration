"""RED tests for configuration loading (tasks 2.1-2.8)."""

import os
import pytest
import tempfile
from pathlib import Path


@pytest.mark.unit
def test_defaults_when_no_config_supplied():
    """2.1 Loading no config yields all documented defaults."""
    from tableau_migrate.config import load_config

    cfg = load_config(None)

    assert cfg.mode == "auto"
    assert cfg.target == "lookml"
    assert cfg.confidence_threshold == 0.75
    assert cfg.naming.case == "snake_case"
    assert cfg.naming.preserve_labels is True
    assert cfg.defaults.unsupported_behavior == "document_only"
    assert cfg.defaults.ambiguous_field_behavior == "mark_needs_review"
    assert cfg.defaults.divide_by_zero_behavior == "nullif"
    assert cfg.lookml.model_name == "migrated"
    assert cfg.lookml.connection_name == "placeholder_connection"
    assert cfg.llm.provider == "openai"
    assert cfg.llm.model == "gpt-4.1"
    assert cfg.llm.temperature == 0
    assert cfg.llm.max_retries == 3
    assert cfg.llm.timeout_seconds == 60


@pytest.mark.unit
def test_yaml_overrides_defaults_partial(tmp_path):
    """2.2 YAML config overrides supplied values, leaves rest at defaults."""
    from tableau_migrate.config import load_config

    config_file = tmp_path / "config.yaml"
    config_file.write_text(
        "confidence_threshold: 0.9\n"
        "lookml:\n"
        "  model_name: my_model\n"
    )

    cfg = load_config(config_file)

    assert cfg.confidence_threshold == 0.9
    assert cfg.lookml.model_name == "my_model"
    # Unspecified values stay at defaults
    assert cfg.mode == "auto"
    assert cfg.lookml.connection_name == "placeholder_connection"
    assert cfg.llm.provider == "openai"


@pytest.mark.unit
def test_invalid_type_returns_structured_error(tmp_path):
    """2.3 Invalid type for confidence_threshold returns a structured error."""
    from tableau_migrate.config import load_config, ConfigValidationError

    config_file = tmp_path / "config.yaml"
    config_file.write_text("confidence_threshold: high\n")

    with pytest.raises(ConfigValidationError) as exc_info:
        load_config(config_file)

    assert "confidence_threshold" in str(exc_info.value).lower()


@pytest.mark.unit
def test_out_of_range_confidence_threshold_returns_error(tmp_path):
    """2.4 confidence_threshold outside [0.0, 1.0] returns a structured error."""
    from tableau_migrate.config import load_config, ConfigValidationError

    for bad_value in ["1.5", "-0.1"]:
        config_file = tmp_path / f"config_{bad_value}.yaml"
        config_file.write_text(f"confidence_threshold: {bad_value}\n")
        with pytest.raises(ConfigValidationError) as exc_info:
            load_config(config_file)
        assert "confidence_threshold" in str(exc_info.value).lower()


@pytest.mark.unit
def test_unknown_llm_provider_rejected(tmp_path):
    """2.5 llm.provider other than 'openai' is rejected with a structured error."""
    from tableau_migrate.config import load_config, ConfigValidationError

    config_file = tmp_path / "config.yaml"
    config_file.write_text("llm:\n  provider: anthropic\n")

    with pytest.raises(ConfigValidationError) as exc_info:
        load_config(config_file)

    error_msg = str(exc_info.value).lower()
    assert "provider" in error_msg or "openai" in error_msg


@pytest.mark.unit
def test_missing_api_key_when_llm_required(monkeypatch):
    """2.6 Missing OPENAI_API_KEY when LLM required returns MissingCredentialsError."""
    from tableau_migrate.config import load_config, MissingCredentialsError

    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    cfg = load_config(None)
    with pytest.raises(MissingCredentialsError) as exc_info:
        cfg.validate_credentials(requires_llm=True)

    assert "OPENAI_API_KEY" in str(exc_info.value)


@pytest.mark.unit
def test_deterministic_only_succeeds_without_api_key(monkeypatch):
    """2.7 Deterministic-only runs succeed without OPENAI_API_KEY."""
    from tableau_migrate.config import load_config

    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    cfg = load_config(None)
    # Should not raise
    cfg.validate_credentials(requires_llm=False)


@pytest.mark.unit
def test_config_loading_does_not_call_openai(openai_mock_that_fails, monkeypatch):
    """2.8 Configuration loading never invokes any OpenAI provider method."""
    from tableau_migrate import config as config_module

    # Patch the llm module to use the failing mock so any instantiation would raise
    monkeypatch.setattr(config_module, "_openai_provider_factory", openai_mock_that_fails, raising=False)

    from tableau_migrate.config import load_config

    # Must not raise AssertionError from the mock
    cfg = load_config(None)
    assert cfg is not None
