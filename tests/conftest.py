"""Shared test fixtures and configuration."""

import pytest
from pathlib import Path

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture
def fixtures_dir() -> Path:
    return FIXTURES_DIR


@pytest.fixture
def simple_workbook_path() -> Path:
    return FIXTURES_DIR / "simple_workbook.twb"


@pytest.fixture
def simple_packaged_workbook_path() -> Path:
    return FIXTURES_DIR / "simple_packaged_workbook.twbx"


@pytest.fixture
def workbook_with_calculations_path() -> Path:
    return FIXTURES_DIR / "workbook_with_calculations.twb"


@pytest.fixture
def workbook_with_unsupported_features_path() -> Path:
    return FIXTURES_DIR / "workbook_with_unsupported_features.twb"


@pytest.fixture
def workbook_with_relation_path() -> Path:
    return FIXTURES_DIR / "workbook_with_relation.twb"


@pytest.fixture
def workbook_with_drill_paths_path() -> Path:
    return FIXTURES_DIR / "workbook_with_drill_paths.twb"


class _FailOnCall:
    """Sentinel that raises if any attribute is accessed — used to catch LLM calls from deterministic stages."""

    def __getattr__(self, name: str):
        raise AssertionError(
            f"Deterministic stage attempted to call OpenAI provider method '{name}'. "
            "LLM calls are only permitted from classification, calculations (ambiguous), "
            "decisions (assisted mode), and reporting (narrative summaries)."
        )

    def __call__(self, *args, **kwargs):
        raise AssertionError(
            "Deterministic stage attempted to call OpenAI provider directly."
        )


@pytest.fixture
def openai_mock_that_fails():
    """Returns a mock OpenAI provider that raises AssertionError if called.

    Use this fixture in deterministic-stage tests to verify no LLM calls occur.
    """
    return _FailOnCall()
