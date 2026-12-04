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
- [ ] Canonical serialization + object hashing (identical canonical objects → identical ids)
- [ ] Content-addressed store: streaming hash, atomic writes, dedup, integrity verify
- [ ] `.rvcignore`, index (SQLite), status with stat cache
- [ ] Commits (root, merge parents), refs with lock + CAS, reflogs, tags, detached HEAD
- [ ] Revision syntax (`HEAD~2`, `main^2`, prefixes, tags)
- [ ] Safe checkout / switch / restore with dirty detection
- [ ] Diff (manifest + text), three-way merge with typed conflicts
- [ ] fsck, gc (reachability-based, grace period)
- Tests: serialization, hashing, integrity, dedup, ancestry, branches, merge, checkout,
  dirty state, concurrent ref updates, interrupted writes, gc, corruption detection.

### Phase 2 — Research objects
- [ ] Entity identity vs immutable entity versions
- [ ] Hypotheses, claims, notes, decisions, datasets, runs, reviews, releases
- [ ] Graph snapshot object per commit; typed edges with provenance
- [ ] Graph ops: ancestors, descendants, paths, impact, evidence, orphans, stale
- [ ] Research-aware merge (union of runs, claim conflicts never auto-resolved)

### Phase 3 — CLI + SDK
- [ ] All CLI commands listed in the spec with `--json` output and exit codes
- [ ] `rvc run` provenance capture (allowlisted env, git, deps, GPU, rusage, seeds)
- [ ] SDK: `start_run`, metrics, artifacts, datasets, claims, notes, offline buffer
- [ ] Demo seed (`scripts/seed_demo.py`) — synthetic multilingual QA project

### Phase 4 — Backend
- [ ] SQLAlchemy models + Alembic migrations, Postgres (SQLite for unit tests)
- [ ] Local auth (password + session), scoped API tokens, optional external JWT
- [ ] Orgs/projects/memberships/roles, object-level authorization
- [ ] Sync protocol server (negotiate, packs, resumable uploads, CAS refs)
- [ ] Ingestion of pushed commits into relational index
- [ ] Postgres-backed job queue + worker

### Phase 5 — Intelligence
- [ ] LaTeX parser with source maps, markdown, notebooks
- [ ] Semantic diff (deterministic facts + optional narration)
- [ ] Claim extraction (heuristic + LLM), evidence linking
- [ ] Audit (deterministic + heuristic + AI tiers)
- [ ] Impact analysis
- [ ] Assistant with hybrid retrieval and citation validation
- [ ] Provider-agnostic model interface, caching, usage accounting, privacy gate

### Phase 6 — Frontend
- [ ] Shell, navigation, command palette, theming
- [ ] Every page in spec §20.2 backed by real API data

### Phase 7 — Integrations + collaboration
- [ ] Integration framework + GitHub/HF/W&B/MLflow/DVC/Jupyter/Lattedit adapters
- [ ] Comments, invitations, branch protection, activity logs

### Phase 8 — Hardening
- [ ] Security tests, benchmarks, Docker, CI, docs

### Phase 9 — Final validation
- [ ] Clean-install end-to-end demonstration; final report
