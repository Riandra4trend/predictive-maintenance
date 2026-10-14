# Developer shortcuts. GNU make from the repository root (Git Bash on Windows). `make help` lists every target.
# Every target delegates to the npm script of the same purpose in the root package.json, so on a machine
# without make, `npm run <name>` is the equivalent (`make check` is `npm run check`).

.PHONY: help version setup test test-py test-web lint lint-py lint-web format typecheck check build ci demo evaluate retrain api web screenshots compose-check

help: ## List the available targets
	@grep -E '^[a-zA-Z0-9_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-16s %s\n", $$1, $$2}'

version: ## Print the product version (root package.json)
	@npm run --silent version

setup: ## Install the Python workspace (uv, Python 3.12) and the web app
	npm run setup

test: ## Every test suite: Python (simulator, pipeline, API) then the web app
	npm run test

test-py: ## Python tests
	npm run test:py

test-web: ## Web unit tests (Vitest, two workers)
	npm run test:web

lint: ## Ruff and Biome
	npm run lint

lint-py: ## Ruff check and format check
	npm run lint:py

lint-web: ## Biome check of the web app
	npm run lint:web

format: ## Apply Ruff and Biome formatting
	npm run format

typecheck: ## mypy strict and the TypeScript check
	npm run typecheck

check: ## Lint and typecheck, as the pre-push check
	npm run check

build: ## Production build of the web app (web/dist, served by the API)
	npm run build

ci: ## What CI runs: check, every test suite and the build
	npm run ci

demo: ## Simulate, ingest, train and process the synthetic plant into data/ (about 4 minutes)
	npm run demo

evaluate: ## Run the synthetic evaluation and write docs/results/evaluation-synthetic.json (about 14 minutes)
	npm run evaluate

retrain: ## Retrain one asset from its technician verdicts, for example make retrain ASSET=P-101A
	npm run retrain -- $(ASSET)

api: ## Run the API on http://127.0.0.1:8000 (serves web/dist when built)
	npm run api

web: ## Run the Vite dev server on http://127.0.0.1:5173 (proxies to the API)
	npm run web

screenshots: ## Capture docs/screenshots from a running API with Chrome
	npm run screenshots

compose-check: ## Validate docker-compose.yml without starting anything
	npm run compose:check
