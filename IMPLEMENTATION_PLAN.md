# ResearchVC — Implementation Plan

This file is the plan of record. Progress is tracked in `PROGRESS.md`; invariants and
conventions live in `CLAUDE.md`; decisions live in `docs/adr/`.

## Guiding constraints

1. The version-control engine is deterministic and works offline with no AI.
2. History objects are immutable and content addressed (SHA-256 over canonical bytes).
3. AI output is stored as *annotations* that are distinguishable from verified data.
4. The cloud database is an index over immutable objects plus collaboration state.
5. Smaller complete slices over wide partial ones.

## Package boundaries

| Package | Import name | Depends on | Purpose |
|---|---|---|---|
| `packages/core` | `rvc_core` | stdlib, `tomli-w`, `httpx` | Object store, refs, index, commits, merge, research objects, graph, runs, datasets, releases, sync client |
| `packages/parsers` | `rvc_parsers` | `rvc_core` | LaTeX / Markdown / notebook / dataset parsers (deterministic) |
| `packages/intelligence` | `rvc_intel` | core, parsers, `httpx`, `pydantic` | AI providers, semantic diffs, claim extraction, audit, impact analysis, assistant retrieval |
| `packages/integrations` | `rvc_integrations` | core, `httpx` | GitHub, Hugging Face, W&B, MLflow, DVC, Jupyter, Lattedit adapters |
| `packages/cli` | `rvc_cli` | all of the above, `typer`, `rich` | `rvc` command line |
| `packages/sdk` | `researchvc` | `rvc_core` | Python SDK (`import researchvc as rvc`) |
| `apps/api` | `rvc_api` | core, parsers, intel, `fastapi`, `sqlalchemy`, `alembic` | REST API, sync server, ingestion, jobs |
| `apps/worker` | `rvc_worker` | `rvc_api` | Background job runner (Postgres-backed queue) |
| `apps/web` | — | Node | Next.js research workspace |

The open-source boundary is `core + parsers + cli + sdk` (plus `intelligence` with AI
disabled). `apps/*` form the hosted collaboration product.

## Phases and acceptance criteria

### Phase 0 — Architecture
- [x] Plan, CLAUDE.md, ADRs, architecture/protocol/graph/security docs.

### Phase 1 — Local core engine
- [x] Canonical serialization + object hashing (identical canonical objects → identical ids)
- [x] Content-addressed store: streaming hash, atomic writes, dedup, integrity verify
- [x] `.rvcignore`, index (SQLite), status with stat cache
- [x] Commits (root, merge parents), refs with lock + CAS, reflogs, tags, detached HEAD
- [x] Revision syntax (`HEAD~2`, `main^2`, prefixes, tags)
- [x] Safe checkout / switch / restore with dirty detection
- [x] Diff (manifest + text), three-way merge with typed conflicts
- [x] fsck, gc (reachability-based, grace period)
- Tests: serialization, hashing, integrity, dedup, ancestry, branches, merge, checkout,
  dirty state, concurrent ref updates, interrupted writes, gc, corruption detection.

### Phase 2 — Research objects
- [x] Entity identity vs immutable entity versions
- [x] Hypotheses, claims, notes, decisions, datasets, runs, reviews, releases
- [x] Graph snapshot object per commit; typed edges with provenance
- [x] Graph ops: ancestors, descendants, paths, impact, evidence, orphans, stale
- [x] Research-aware merge (union of runs, claim conflicts never auto-resolved)

### Phase 3 — CLI + SDK
- [x] All CLI commands listed in the spec with `--json` output and exit codes
- [x] `rvc run` provenance capture (allowlisted env, git, deps, GPU, rusage, seeds)
- [x] SDK: `start_run`, metrics, artifacts, datasets, claims, notes, offline buffer
- [x] Demo seed (`scripts/seed_demo.py`) — synthetic multilingual QA project

### Phase 4 — Backend
- [x] SQLAlchemy models + Alembic migrations, Postgres (SQLite for unit tests)
- [x] Local auth (password + session), scoped API tokens, optional external JWT
- [x] Orgs/projects/memberships/roles, object-level authorization
- [x] Sync protocol server (negotiate, packs, resumable uploads, CAS refs)
- [x] Ingestion of pushed commits into relational index
- [x] Postgres-backed job queue + worker

### Phase 5 — Intelligence
- [x] LaTeX parser with source maps, markdown, notebooks
- [x] Semantic diff (deterministic facts + optional narration)
- [x] Claim extraction (heuristic + LLM), evidence linking
- [x] Audit (deterministic + heuristic + AI tiers)
- [x] Impact analysis
- [x] Assistant with hybrid retrieval and citation validation
- [x] Provider-agnostic model interface, caching, usage accounting, privacy gate

### Phase 6 — Frontend
- [x] Shell, navigation, command palette, theming
- [x] Every page in spec §20.2 backed by real API data

### Phase 7 — Integrations + collaboration
- [x] Integration framework + GitHub/HF/W&B/MLflow/DVC/Jupyter/Lattedit adapters
- [x] Comments, invitations, branch protection, activity logs

### Phase 8 — Hardening
- [x] Security tests, benchmarks, Docker, CI, docs

### Phase 9 — Final validation (partial: see PROGRESS.md)
- [ ] Clean-install Docker stack demonstration (not run; see PROGRESS.md)
- [x] Final report
