.PHONY: install test lint check

install:
	python -m pip install -e ".[dev,mcp]"

test:
	pytest

lint:
	ruff check .

check: test lint
