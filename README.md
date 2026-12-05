# ResearchVC

Version control for scientific research. ResearchVC versions the *research state* — code
references, datasets, experiment runs and their provenance, manuscripts, scientific claims,
hypotheses, decisions, reviews and releases — and the typed, versioned relationships between
them. It is local-first (the CLI and engine need no server and no AI), Git-compatible, and
deterministic: AI only interprets; it never decides what history contains.

> Product name is configurable (`rvc_core/branding.py`, `RVC_PRODUCT_NAME`).

## What you can do
* `rvc run -- python train.py` — capture command, Git state, environment (allowlisted),
  hardware/GPU, dependencies, seeds, metrics, logs (secrets redacted), outputs.
* `rvc dataset add` — version datasets with record-level diffs, schema/label/split stats and
  train/test overlap detection.
* `rvc claim add … --evidence <run> --metric accuracy --value 71.2` — bind manuscript numbers to
  evidence; `rvc audit` flags stale numbers, outdated data, missing evidence, leakage, dangling
  references, unresolved reviews, and more (deterministic / heuristic / AI tiers).
* Branch research directions and merge them (runs are append-only; claims never auto-merge).
* `rvc diff A B --semantic`, `rvc graph impact dataset:x`, `rvc reproduce <run>`,
  `rvc release create acl-submission`, `rvc ask "Which experiments failed?"`.
* Push to a self-hosted server and explore everything in the web workspace (history graph,
  research graph explorer, experiment comparison, evidence-linked manuscript viewer, audit,
  releases/reviews, assistant).

## Quickstart
See [docs/quickstart.md](docs/quickstart.md) (verified end to end). In short:
```bash
uv sync && source .venv/bin/activate
rvc init && rvc --help
uv run python scripts/seed_demo.py --force        # synthetic demo research history
```

## Repository layout
| Path | Contents |
|---|---|
| `packages/core` (`rvc_core`) | object store, refs, index, commits, merge, research objects, graph, runs, datasets, releases, sync client, bundles |
| `packages/parsers` | LaTeX (source-mapped tokenizer/walker), Markdown, notebooks, BibTeX, PDF |
| `packages/intelligence` (`rvc_intel`) | semantic diff, claims, audit, impact, assistant, model gateway |
| `packages/integrations` | GitHub, Hugging Face, W&B, MLflow, DVC, Jupyter, editor client |
| `packages/cli`, `packages/sdk` | `rvc` command line; `import researchvc as rvc` |
| `apps/api`, `apps/worker` | FastAPI server (REST v1 + sync protocol), background jobs |
| `apps/web` | Next.js research workspace |
| `infrastructure/` | Dockerfile, Alembic migrations |
| `examples/nlp-benchmark` | templates for the synthetic multilingual QA demo |
| `docs/` | architecture, protocols, API/CLI reference, security, AI privacy, deployment, ADRs |

## Development
```bash
make setup          # uv sync + npm ci
make test           # Python tests (SQLite)
make test-pg        # integration/e2e/security tests on PostgreSQL (pgvector container on :55432)
make lint typecheck
make dev-local      # API on :8000 with SQLite; then `make seed SERVER=http://localhost:8000`
make benchmark
```
Status, test results and known limitations: [PROGRESS.md](PROGRESS.md).

## Documentation
Browse it as a website: `make docs-serve` → http://localhost:8001 (static build: `make docs`).

[Quickstart](docs/quickstart.md) · [CLI reference](docs/reference/cli/index.md) · [SDK](docs/sdk.md) ·
[REST API](docs/api/README.md) · [Object model](docs/protocol/object-model.md) ·
[Repository format](docs/protocol/repository-format.md) · [Sync protocol](docs/protocol/sync.md) ·
[Research graph](docs/protocol/graph.md) · [Branch & merge](docs/protocol/branch-merge.md) ·
[Architecture](docs/architecture/overview.md) · [Database](docs/architecture/database.md) ·
[Security](docs/security.md) · [AI privacy](docs/ai-privacy.md) · [Integrations](docs/integrations.md) ·
[Deployment](docs/deployment.md) · [Performance](docs/performance.md) ·
[Troubleshooting](docs/troubleshooting.md) · [ADRs](docs/adr/)

## License
Intended license: Apache-2.0 for all packages (see ADR 0001). **This is not yet a final
decision**: whether hosted components (`apps/*`) should use a different license is an open
business question that has deliberately not been decided here.
