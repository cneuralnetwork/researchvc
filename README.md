<div align="center">

# ResearchVC

**Version control for scientific research.**

*Your paper says 71.2. Your run says 73.8. ResearchVC notices.*

[Website](https://researchvc.xyz) ·
[Quickstart](docs/quickstart.md) ·
[Concepts](docs/concepts.md) ·
[CLI reference](docs/reference/cli/index.md) ·
[Architecture](docs/architecture/overview.md) ·
[Progress](PROGRESS.md)

![Python](https://img.shields.io/badge/python-%E2%89%A53.11-3776ab)
![Local-first](https://img.shields.io/badge/local--first-no%20server%20needed-b4f000)
![Git-compatible](https://img.shields.io/badge/git-compatible-f05032)
![Status](https://img.shields.io/badge/status-early%20software-orange)

</div>

---

Git tracks files. ResearchVC tracks the **research**: experiment runs and their provenance, datasets,
manuscripts, scientific claims, hypotheses, decisions and reviews, plus the typed links between them.
All of it is stored as immutable, content-addressed, branchable history. When the pieces stop agreeing,
for example a number in the paper that no run supports, a claim built on an outdated dataset, or test
data leaking into training, `rvc audit` tells you.

- **Local-first.** The engine and CLI run on your machine. No server, no account, no AI required.
- **Git-compatible.** Use it inside an existing Git repository; it records the commit each run used.
- **Deterministic.** Audits compare numbers exactly (quoted value vs. metric × scale at the printed
  precision). AI features only *interpret* history; they never decide what goes into it.

## A 30-second example

```console
$ rvc run --name baseline -d eval -- python train.py      # captures command, git state, env, metrics
$ rvc claim add "Our method reaches 71.2% accuracy." \
      --source paper/main.tex:2 --evidence <run> --metric accuracy --value 71.2
$ rvc audit
Deterministic validation (1)
error   2bf56a5ccef7 Manuscript number does not match its evidence
        The claim states 71.2 but run:baseline-337023 reports accuracy = 0.738
        (→ 73.8 at the manuscript's precision).
        → Update the manuscript to 73.8 or link the run that produced 71.2.
```

The full walkthrough, which takes about 5 minutes and was verified end to end, is in [docs/quickstart.md](docs/quickstart.md).

## Install

Requires Python ≥ 3.11 and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/cneuralnetwork/researchvc && cd researchvc
uv sync
source .venv/bin/activate        # puts `rvc` and the `researchvc` SDK on PATH
rvc init                         # in any project directory, inside a Git repo or not
```

Want to look around first? Generate a synthetic research history:

```bash
uv run python scripts/seed_demo.py --force
cd var/demo/multilingual-qa && rvc log --oneline && rvc audit
```

## What it does

| | |
|---|---|
| **Runs** | `rvc run -- python train.py` records the command, Git state, allowlisted environment, hardware/GPU, dependencies, seeds, metrics, logs (secrets redacted) and outputs. Or use the SDK: `with researchvc.start_run(...)`. |
| **Datasets** | `rvc dataset add` versions data with record-level diffs, schema/label/split statistics and train/test overlap detection. |
| **Claims & evidence** | Bind every number in the manuscript to the run that produced it. LaTeX, Markdown, notebooks and BibTeX are parsed with source positions. |
| **Audit** | `rvc audit` flags stale numbers, outdated data, missing evidence, leakage, dangling references and unresolved reviews, in deterministic, heuristic and AI tiers. |
| **Branch & merge** | Explore research directions on branches. Runs are append-only through merges, and claims changed on both sides always conflict instead of auto-merging. |
| **Research graph** | `rvc graph impact dataset:x` answers what depends on something. `rvc diff A B --semantic` shows what changed scientifically, not just textually. |
| **Reproduce & release** | `rvc reproduce <run>` re-runs and compares. `rvc release create acl-submission` freezes a verified snapshot. |
| **Ask** | `rvc ask "Which experiments failed?"`. Model calls go through a gateway with a privacy gate, redaction and schema validation; inferred links stay `proposed` until a person accepts them. |
| **Integrations** | GitHub, Hugging Face, Weights & Biases, MLflow, DVC, Jupyter. |

## Collaborating through a server

Working alone needs nothing but the CLI. To share a repository, push it to a ResearchVC server, which
plays the same role GitHub plays for Git. It stores accounts, permissions, branch pointers and comments,
and gives you a web workspace: history graph, research-graph explorer, experiment comparison, an
evidence-linked manuscript viewer, audits, reviews and releases.

A hosted instance runs at **[researchvc.xyz](https://researchvc.xyz)** (API: `https://api.researchvc.xyz`).
Create a project in the web app, make an API token under Settings, then:

```bash
rvc remote add origin https://api.researchvc.xyz/api/v1/sync/<org>/<project>
rvc login https://api.researchvc.xyz/api/v1/sync/<org>/<project> --token <API token>
rvc push
```

> The hosted instance is on free-tier infrastructure. Treat it as a demo, not as the only copy of your
> work: it sleeps when idle (first request can take ~50 s) and its storage is not durable. For real use,
> [self-host](docs/deployment.md).

### Self-hosting

```bash
docker compose up        # API + worker + web + PostgreSQL + S3-compatible storage
```

There is also a one-click [Render blueprint](render.yaml) (API + PostgreSQL), and the Next.js workspace
deploys to Vercel from `apps/web`. See [docs/deployment.md](docs/deployment.md) for configuration,
backups and production checks.

## How it works

```mermaid
flowchart LR
    subgraph local["Your machine (no server, no AI)"]
        CLI["rvc CLI / Python SDK"] --> Core["rvc_core<br/>objects · refs · commits · merge · graph"]
        Core --> Store[(".rvc/ object store<br/>sha256-addressed")]
        Intel["rvc_intel<br/>semantic diff · claims · audit"] --> Core
    end
    subgraph server["Optional server"]
        API["FastAPI<br/>REST v1 + sync protocol"] --> DB[(PostgreSQL)]
        API --> Blob[(FS / S3 objects)]
        Web["Next.js workspace"] --> API
    end
    Core <-- "push / pull / clone" --> API
```

Every object's id is the SHA-256 of its canonical bytes. History is immutable: corrections are new
versions, never rewrites. Refs move only by compare-and-swap. The details are in the protocol docs:
[object model](docs/protocol/object-model.md), [repository format](docs/protocol/repository-format.md),
[sync](docs/protocol/sync.md), [research graph](docs/protocol/graph.md),
[branch & merge](docs/protocol/branch-merge.md).

## Repository layout

| Path | Contents |
|---|---|
| `packages/core` (`rvc_core`) | object store, refs, index, commits, merge, research objects, graph, runs, datasets, releases, sync client, bundles |
| `packages/parsers` | LaTeX (source-mapped), Markdown, notebooks, BibTeX, PDF |
| `packages/intelligence` (`rvc_intel`) | semantic diff, claims, audit, impact, assistant, model gateway |
| `packages/integrations` | GitHub, Hugging Face, W&B, MLflow, DVC, Jupyter, editor client |
| `packages/cli`, `packages/sdk` | `rvc` command line; `import researchvc as rvc` |
| `apps/api`, `apps/worker` | FastAPI server (REST v1 + sync protocol), background jobs |
| `apps/web` | Next.js research workspace and landing page |
| `apps/docs` | documentation website (MkDocs, custom theme) |
| `infrastructure/` | Dockerfiles, Alembic migrations |
| `docs/` | architecture, protocols, API/CLI reference, security, AI privacy, deployment, ADRs |

## Development

```bash
make setup          # uv sync + npm ci
make test           # Python tests (SQLite)
make test-pg        # integration/e2e/security tests on PostgreSQL (pgvector container on :55432)
make lint typecheck
make dev-local      # API on :8000 with SQLite; then `make seed SERVER=http://localhost:8000`
make docs-serve     # documentation site on :8001
```

Web: `cd apps/web && npm run lint && npm run typecheck && npm test && npm run build`.
Contributor notes are in [CONTRIBUTING.md](CONTRIBUTING.md); report vulnerabilities as described in [SECURITY.md](SECURITY.md).

## Status

Early software. What works, what's tested and what's missing is written down honestly in
[PROGRESS.md](PROGRESS.md), with the exact commands and results.

## Documentation

[Quickstart](docs/quickstart.md) · [Concepts](docs/concepts.md) · [CLI reference](docs/reference/cli/index.md) ·
[SDK](docs/sdk.md) · [REST API](docs/api/README.md) · [Architecture](docs/architecture/overview.md) ·
[Database](docs/architecture/database.md) · [Security](docs/security.md) · [AI privacy](docs/ai-privacy.md) ·
[Integrations](docs/integrations.md) · [Deployment](docs/deployment.md) · [Performance](docs/performance.md) ·
[Troubleshooting](docs/troubleshooting.md) · [ADRs](docs/adr/)

## License

Intended license: Apache-2.0 for all packages (see [ADR 0001](docs/adr/0001-architecture-baseline.md)).
This is **not yet final**: whether the hosted components (`apps/*`) should use a different license is
still an open decision.
