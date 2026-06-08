.PHONY: test test-ci test-unit test-integration install serve ui-dev ui-build

install:
	pip install -e ".[dev]"

serve:
	tableau-migrate serve --output-dir ./output

ui-dev:
	npm --prefix ui run dev

ui-build:
	npm --prefix ui run build

test:
	pytest

test-ci:
	pytest -m "not llm"

test-unit:
	pytest -m "unit"

test-integration:
	pytest -m "integration"
