.PHONY: up down migrate test lint fmt install

# Prefer the local virtualenv if present, else fall back to system python.
PY ?= $(shell [ -x .venv/bin/python ] && echo .venv/bin/python || echo python)

install:            ## Install the package with dev extras into the current env
	$(PY) -m pip install -e ".[dev]"

up:                 ## Build and start api + postgres (auto-migrates on start)
	docker compose up --build -d

down:               ## Stop and remove containers
	docker compose down

migrate:            ## Apply Alembic migrations against DATABASE_URL
	$(PY) -m alembic upgrade head

test:               ## Run the test suite (SQLite in-memory)
	$(PY) -m pytest -q

lint:               ## ruff + mypy
	$(PY) -m ruff check .
	$(PY) -m mypy app

fmt:                ## Auto-fix lint + format
	$(PY) -m ruff check --fix .
	$(PY) -m ruff format .
