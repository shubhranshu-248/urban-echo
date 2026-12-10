# Common tasks. Run from the repository root.
.PHONY: setup db migrate seed api web dev test lint typecheck gen-api check

setup:            ## Install backend and frontend dependencies
	cd apps/api && uv sync
	cd apps/web && pnpm install

db:               ## Start local PostGIS in Docker
	docker compose up -d db

migrate:          ## Apply database migrations
	cd apps/api && uv run alembic upgrade head

seed:             ## Load categories and the Nagpur demo area
	cd apps/api && uv run python scripts/seed.py

api:              ## Run the API on :8000 with auto-reload
	cd apps/api && uv run uvicorn urban_echo.main:app --reload --app-dir src

web:              ## Run the web app on :5173 (proxies /api to :8000)
	cd apps/web && pnpm dev

test:             ## Run all tests
	cd apps/api && uv run pytest -q
	cd apps/web && pnpm test

lint:
	cd apps/api && uv run ruff check . && uv run ruff format --check .
	cd apps/web && pnpm lint

typecheck:
	cd apps/api && uv run mypy src scripts
	cd apps/web && pnpm typecheck

gen-api:          ## Regenerate frontend API types from the backend's OpenAPI schema
	cd apps/api && uv run python -c "import json; from urban_echo.main import app; print(json.dumps(app.openapi(), indent=1))" > ../web/openapi.json
	cd apps/web && pnpm gen:api

check: lint typecheck test
