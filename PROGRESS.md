# Progress

Last updated: 2026-12-05. Current phase: **9 (final validation) — partially complete**.

## Test results (as actually run in this environment)
| Suite | Command | Result |
|---|---|---|
| Python, SQLite (unit, integration, e2e, security) | `uv run pytest -q` | **96 passed, 1 skipped** (S3 test is opt-in) |
| API integration + e2e + security on PostgreSQL 16/pgvector | `make test-pg` | passed earlier in the session (integration 8/8, e2e 1/1); the full combined re-run after the last fixes was **not** repeated |
| S3 backend vs SeaweedFS (push, cold-cache clone) | see CLAUDE.md | 1 passed (before the final lint-only change) |
| Alembic | `alembic upgrade head` / `check` / `downgrade base` on PostgreSQL | upgrade + downgrade OK; `check` reports no drift |
| Lint / types | `ruff check …`, `mypy` (core, parsers, intelligence, sdk) | clean |
| Web | `npm run lint`, `typecheck`, `test`, `build` | clean; 6 vitest tests pass; production build succeeds |
| Browser e2e | `npm run test:e2e` (Playwright, Chromium) against API :8000 + seeded demo | **23 passed** |
| Acceptance workflow (spec §32) | `tests/e2e/test_workflow.py` (real `rvc` processes + real uvicorn) | passes on SQLite and PostgreSQL |
| Quickstart | `docs/quickstart.md` executed verbatim | works; produces the documented stale-metric finding |
| Benchmarks | `scripts/benchmark.py` | recorded in `docs/performance.md` |

Not run: the API Docker image after the wheel-install fix, the web Docker image, and the full
`docker compose` stack. CI workflow (`.github/workflows/ci.yml`) has not been executed on GitHub.

## Completed
* Phase 0: plan, ADRs 0001–0005, architecture/protocol/graph/security/AI-privacy docs.
* Phase 1: canonical objects, content-addressed store (streaming, atomic, dedup, verify,
  incompressible detection), ignore rules, SQLite index with stat cache, commits, refs with
  CAS + locks + reflogs, revision syntax, branches, tags, safe checkout/switch/restore,
  diff, diff3 + JSON key-level merge with typed conflicts, fsck, gc.
* Phase 2: entities/versions, hypotheses, claims (+value bindings), notes, decisions, reviews,
  rebuttals, datasets (profiles, record index, keyed diffs, split overlap), runs (wrapper,
  provenance, redaction, buffers, recovery), graph ops, research-aware merge, releases,
  reproducibility reports and re-run comparison.
* Phase 3: CLI (all spec commands incl. run/experiments/artifact/dataset/hypothesis/claim/note/
  decision/graph/audit/ask/reproduce/release/review/manuscript/export/import/watch/remote/
  push/pull/fetch/clone/login), `--json`, exit codes; SDK (standalone/wrapped/offline,
  thread-safe); synthetic demo seed.
* Phase 4: FastAPI API v1, models + migrations, local auth + API tokens + JWT, roles,
  CSRF, rate limiting, security log, sync protocol (packs, resumable uploads, closure,
  transactional CAS refs, branch protection), FS and S3 storage, ingestion, durable jobs,
  web commits (preview/apply), editor API, GitHub webhooks.
* Phase 5: LaTeX/Markdown/notebook/BibTeX/PDF parsers, semantic diff, manuscript diff,
  claim extraction (heuristic + model), evidence suggestion, tiered audit, impact analysis,
  assistant (hybrid retrieval, citation validation, SSE), provider-agnostic model gateway
  (Anthropic SDK, OpenAI/OpenRouter/compatible, Gemini, Ollama, mock).
* Phase 6: Next.js workspace — all 14 sections, assistant, command palette, inspector,
  themes, graph explorer, manuscript viewer with claim/stale markers.
  Public landing page at `/` (`components/landing/`); docs/source links via
  `NEXT_PUBLIC_RVC_DOCS_URL` / `NEXT_PUBLIC_RVC_REPO_URL` at build time.
* Phase 7: integration adapters (GitHub, HF, W&B, MLflow, DVC, Jupyter, editor), comments,
  invitations, review requests, branch protection, activity feed.
* Phase 8: security tests, benchmarks (two perf bugs fixed), Docker/Compose/Makefile/CI, docs.

## Known limitations / technical debt
* Flat manifests (O(files) per commit); symlinks not tracked; millions-of-files scale unmeasured.
* No live-model evaluation; all AI paths tested with a mock provider. Third-party integrations
  tested only with mocked HTTP.
* Embeddings table + pgvector index exist, but server retrieval uses the offline hash embedder
  in memory; vector search via pgvector is not wired up.
* Not implemented: outbound webhooks, data-retention enforcement, MFA/SSO, billing/entitlements
  beyond usage records, org-level admin UI beyond members, notifications UI.
* Server ingestion indexes graph snapshots per distinct snapshot (storage grows with history).

## Next concrete steps
1. Rebuild and smoke-test the API image; build the web image; run `docker compose up`.
2. Re-run `make test-pg` and the S3 test after the final changes; run CI on GitHub.
3. Wire pgvector-backed retrieval; add outbound editor webhooks; retention purge job.
4. Sharded manifests (format v2) with a migration, then measure ≥1M files.
