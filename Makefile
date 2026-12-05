.PHONY: setup dev up down migrate seed test test-pg lint typecheck build benchmark web-test e2e clean docs docs-serve docs-gen

setup:            ## install Python workspace + web dependencies
	uv sync
	cd apps/web && npm ci

dev:              ## full stack in Docker (postgres, redis, minio, api, worker, web)
	docker compose up --build

dev-local:        ## API + worker on the host with SQLite (no Docker)
	RVC_DATABASE_URL=sqlite:///$(PWD)/var/dev/rvc.db RVC_STORAGE_PATH=$(PWD)/var/dev/storage RVC_INLINE_JOBS=true \
	  uv run uvicorn rvc_api.main:app --reload --port 8000

migrate:
	uv run alembic upgrade head

seed:             ## build the synthetic demo; pushes to $(SERVER) if set
	uv run python scripts/seed_demo.py --force $(if $(SERVER),--server $(SERVER),)

test:
	uv run pytest -q

test-pg:          ## run the suite against PostgreSQL (needs a running pgvector container on :55432)
	RVC_TEST_DATABASE_URL=postgresql+psycopg://rvc:rvc@localhost:55432/rvc uv run pytest -q tests/integration tests/e2e tests/security

lint:
	uv run ruff check packages apps/api apps/worker scripts tests
	cd apps/web && npm run lint

typecheck:
	uv run mypy
	cd apps/web && npm run typecheck

build:
	uv build --all-packages -o dist
	cd apps/web && npm run build
	docker build -f infrastructure/docker/api.Dockerfile -t researchvc-api .

benchmark:
	uv run python scripts/benchmark.py

web-test:
	cd apps/web && npm test

e2e:              ## browser tests against a running stack (make dev-local + seed + web dev server)
	cd apps/web && npm run test:e2e

clean:
	rm -rf var dist .pytest_cache

docs:             ## build the documentation website (strict) into var/docs-site
	NO_MKDOCS_2_WARNING=1 uv run --with mkdocs --with pymdown-extensions mkdocs build -f apps/docs/mkdocs.yml

docs-serve:       ## live-reloading docs site on http://localhost:8001
	NO_MKDOCS_2_WARNING=1 uv run --with mkdocs --with pymdown-extensions mkdocs serve -f apps/docs/mkdocs.yml -a 127.0.0.1:8001

docs-gen:         ## regenerate the OpenAPI and per-command CLI reference pages
	uv run python scripts/gen_docs.py
