# Common tasks. Run `make help` for the list.
.PHONY: help up down install db-test migrate seed api web test lint typecheck build openapi e2e

help: ## Show this help
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "} {printf "  %-12s %s\n", $$1, $$2}'

up: ## Run everything with Docker (http://localhost:8080)
	docker compose up --build

down: ## Stop the Docker stack
	docker compose down

install: ## Install API and web dependencies
	cd api && uv sync
	cd web && npm ci

migrate: ## Apply database migrations
	cd api && uv run alembic upgrade head

seed: ## Reload the demo workspace
	cd api && uv run python -m app.seed --reset

api: ## Run the API with reload on :8000
	cd api && uv run uvicorn app.main:app --reload --port 8000

web: ## Run the web app with hot reload on :5173
	cd web && npm run dev

test: ## Run API and web tests
	cd api && uv run pytest
	cd web && npm test

lint: ## Lint and check formatting
	cd api && uv run ruff check . && uv run ruff format --check .
	cd web && npm run lint && npm run format:check

typecheck: ## Static type checks
	cd api && uv run mypy .
	cd web && npm run typecheck

build: ## Production build of the web app
	cd web && npm run build

openapi: ## Regenerate docs/openapi.yaml from the app
	cd api && uv run python -m app.openapi > ../docs/openapi.yaml

e2e: ## Run Playwright tests (API on :8000 and web preview on :4173 must be running)
	cd e2e && npx playwright test
