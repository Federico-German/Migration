"""Configuration loading and validation for tableau-migrate."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Literal, Optional

import yaml
from pydantic import BaseModel, field_validator, model_validator, ValidationError


# --------------------------------------------------------------------------- #
# Exceptions
# --------------------------------------------------------------------------- #

class ConfigValidationError(Exception):
    """Raised when configuration values are invalid."""


class MissingCredentialsError(Exception):
    """Raised when required credentials (e.g. OPENAI_API_KEY) are absent."""


# --------------------------------------------------------------------------- #
# Defaults — single source of truth
# --------------------------------------------------------------------------- #

_DEFAULTS = {
    "mode": "auto",
    "target": "lookml",
    "confidence_threshold": 0.75,
    "naming": {
        "case": "snake_case",
        "preserve_labels": True,
    },
    "defaults": {
        "unsupported_behavior": "document_only",
        "ambiguous_field_behavior": "mark_needs_review",
        "divide_by_zero_behavior": "nullif",
    },
    "lookml": {
        "model_name": "migrated",
        "connection_name": "placeholder_connection",
    },
    "llm": {
        "provider": "openai",
        "model": None,
        "temperature": 0,
        "max_retries": 3,
        "timeout_seconds": 60,
    },
}

_PROVIDER_DEFAULTS: dict[str, str] = {
    "openai": "gpt-4.1",
    "anthropic": "claude-sonnet-4-20250514",
}

_SUPPORTED_PROVIDERS = frozenset(_PROVIDER_DEFAULTS)


# --------------------------------------------------------------------------- #
# Sub-models
# --------------------------------------------------------------------------- #

class NamingConfig(BaseModel):
    case: str = _DEFAULTS["naming"]["case"]
    preserve_labels: bool = _DEFAULTS["naming"]["preserve_labels"]


class DefaultBehaviorsConfig(BaseModel):
    unsupported_behavior: str = _DEFAULTS["defaults"]["unsupported_behavior"]
    ambiguous_field_behavior: str = _DEFAULTS["defaults"]["ambiguous_field_behavior"]
    divide_by_zero_behavior: str = _DEFAULTS["defaults"]["divide_by_zero_behavior"]


class LookMLConfig(BaseModel):
    model_name: str = _DEFAULTS["lookml"]["model_name"]
    connection_name: str = _DEFAULTS["lookml"]["connection_name"]


class LLMConfig(BaseModel):
    provider: str = _DEFAULTS["llm"]["provider"]
    model: Optional[str] = _DEFAULTS["llm"]["model"]
    temperature: int = _DEFAULTS["llm"]["temperature"]
    max_retries: int = _DEFAULTS["llm"]["max_retries"]
    timeout_seconds: int = _DEFAULTS["llm"]["timeout_seconds"]

    @field_validator("provider")
    @classmethod
    def _validate_provider(cls, v: str) -> str:
        if v not in _SUPPORTED_PROVIDERS:
            supported = "', '".join(sorted(_SUPPORTED_PROVIDERS))
            raise ValueError(
                f"llm.provider '{v}' is not supported; accepted values: '{supported}'"
            )
        return v

    @model_validator(mode="after")
    def _resolve_model_default(self) -> "LLMConfig":
        if not self.model:
            self.model = _PROVIDER_DEFAULTS[self.provider]
        return self


# --------------------------------------------------------------------------- #
# Root config model
# --------------------------------------------------------------------------- #

class MigrationConfig(BaseModel):
    mode: Literal["auto", "assisted"] = _DEFAULTS["mode"]
    target: str = _DEFAULTS["target"]
    confidence_threshold: float = _DEFAULTS["confidence_threshold"]
    naming: NamingConfig = NamingConfig()
    defaults: DefaultBehaviorsConfig = DefaultBehaviorsConfig()
    lookml: LookMLConfig = LookMLConfig()
    llm: LLMConfig = LLMConfig()

    @field_validator("confidence_threshold")
    @classmethod
    def _validate_threshold(cls, v: float) -> float:
        if not (0.0 <= v <= 1.0):
            raise ValueError(
                f"confidence_threshold must be in [0.0, 1.0], got {v}"
            )
        return v

    def validate_credentials(self, requires_llm: bool) -> None:
        """Raise MissingCredentialsError if LLM is required but the provider API key is unset."""
        if not requires_llm:
            return
        provider = self.llm.provider
        if provider == "anthropic":
            if not os.environ.get("ANTHROPIC_API_KEY"):
                raise MissingCredentialsError(
                    "ANTHROPIC_API_KEY environment variable is not set but LLM features are required. "
                    "Set the variable or run with LLM features disabled."
                )
        else:
            if not os.environ.get("OPENAI_API_KEY"):
                raise MissingCredentialsError(
                    "OPENAI_API_KEY environment variable is not set but LLM features are required. "
                    "Set the variable or run with LLM features disabled."
                )


# --------------------------------------------------------------------------- #
# Loader
# --------------------------------------------------------------------------- #

# Placeholder hook used in tests to detect any accidental OpenAI instantiation.
_openai_provider_factory = None


def load_config(path: Optional[Path]) -> MigrationConfig:
    """Load configuration from a YAML file, applying documented defaults for any missing keys.

    Args:
        path: Path to a YAML config file, or None to use all defaults.

    Returns:
        A validated MigrationConfig instance.

    Raises:
        ConfigValidationError: If any configuration value is invalid.
    """
    raw: dict = {}

    if path is not None:
        with open(path) as fh:
            loaded = yaml.safe_load(fh)
        if loaded:
            raw = loaded

    try:
        return MigrationConfig.model_validate(raw)
    except ValidationError as exc:
        # Translate Pydantic's ValidationError into our typed error with a readable message.
        messages = []
        for err in exc.errors():
            loc = ".".join(str(part) for part in err["loc"])
            messages.append(f"{loc}: {err['msg']}")
        raise ConfigValidationError("; ".join(messages)) from exc
