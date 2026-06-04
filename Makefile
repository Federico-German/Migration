.PHONY: test test-ci test-unit test-integration install

install:
	pip install -e ".[dev]"

test:
	pytest

test-ci:
	pytest -m "not llm"

test-unit:
	pytest -m "unit"

test-integration:
	pytest -m "integration"
