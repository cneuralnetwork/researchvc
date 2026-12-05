# CLAUDE.md — working notes for agents on this repository

Read `PROGRESS.md` first (state, test results, open work), then this file.

## Commands
* Python: `uv sync`; tests `uv run pytest -q`; Postgres variant: start
  `docker run -d --name rvc-test-pg -e POSTGRES_PASSWORD=rvc -e POSTGRES_USER=rvc -e POSTGRES_DB=rvc -p 55432:5432 pgvector/pgvector:pg16`
  then `make test-pg`. Lint `uv run ruff check packages apps/api apps/worker scripts tests`; types `uv run mypy`.
* S3 backend test: `RVC_TEST_S3_ENDPOINT=http://localhost:58333 uv run pytest tests/integration/test_s3_backend.py`
  with `docker run -d --name rvc-test-s3 -p 58333:8333 chrislusf/seaweedfs server -s3`.
* Web: `cd apps/web && npm run lint && npm run typecheck && npm test && npm run build`;
  e2e needs API on :8000 seeded (`scripts/seed_demo.py --server`) and `npm start`, then `npm run test:e2e`.
* Docs site: `make docs-serve` (:8001; restart it after editing `apps/docs/hooks.py`), `make docs` (strict), `make docs-gen` after CLI/API changes.
* Never `pkill -f` patterns that match your own shell command line.

## Critical invariants (do not break)
1. Object id = sha256 of stored canonical bytes; blobs = raw bytes; structured objects =
   canonical JSON envelope. Readers reject non-canonical bytes. Changing canonicalization or a
   schema requires a schema-version bump and a migration.
2. History is immutable: never rewrite an object; corrections are new versions/commits.
3. Objects are written before refs; refs change only via CAS under a lock (local) or a
   transactional CAS with closure verification (server).
4. No AI in `rvc_core`. AI output goes through `ModelGateway` (privacy gate, redaction,
   schema validation, cache, usage) and is stored separately/labelled; inferred edges are
   `proposed` and must record model/heuristic + prompt version.
5. Runs are append-only through merges; claims changed on both sides always conflict.
6. Server: every query scoped by authorized project/repo; unknown/forbidden projects → 404.
   Per-repository object namespaces (ADR 0002).
7. Secrets: env capture is allowlisted; captured text is redacted; API keys never in repo config.
8. Numeric comparisons are deterministic (quoted value vs metric × scale at printed precision).

## Conventions
* Python ≥ 3.11, line length 110, ruff + mypy clean. Errors subclass `RvcError` (stable code +
  exit code). CLI commands use `@handle` and `emit()` (supports global `--json`).
* Entity ids `<type>:<slug>`; edge keys `TYPE|source|target`; timestamps UTC `…Z`
  (`RVC_FIXED_TIME` pins them for tests/seeds).
* Server routers depend on `read_ctx`/`write_ctx`/`comment_ctx`/`admin_ctx`/`owner_ctx`.
* Tests: unit (engine), integration (API via TestClient + real sync client), e2e (real CLI
  processes vs real uvicorn), security, web unit (vitest) and browser (Playwright).
