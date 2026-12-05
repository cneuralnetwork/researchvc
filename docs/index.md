---
hide:
  - navigation
  - toc
---

<div class="rvc-hero" markdown>

<div class="rvc-kicker">ResearchVC</div>

# Version control for scientific research

<p class="lead">Git tracks files. ResearchVC tracks the research: experiments and their provenance,
dataset versions, manuscripts, scientific claims, hypotheses and decisions, and the evidence
that connects them, as immutable, branchable history that works offline.</p>

[Get started](quickstart.md){ .md-button .md-button--primary }
[Core concepts](concepts.md){ .md-button }
[CLI reference](cli-reference.md){ .md-button }

</div>

```bash
uv sync && source .venv/bin/activate
rvc init
rvc run --name baseline -d eval -- python train.py
rvc commit -m "Baseline on eval"
rvc audit        # catches the number in your paper that no longer matches its evidence
```

<div class="grid cards" markdown>

-   :material-flask-outline:{ .lg } **Experiments with provenance**

    ---

    `rvc run` captures the command, Git state, data versions, seeds, environment, hardware,
    metrics and logs (secrets redacted). Failed runs are kept as negative results.

    [:octicons-arrow-right-24: Python SDK](sdk.md)

-   :material-link-variant:{ .lg } **Claims linked to evidence**

    ---

    Bind each number in your manuscript to the run and metric that produced it. The audit
    flags stale numbers, outdated datasets, missing evidence and train/test leakage.

    [:octicons-arrow-right-24: Core concepts](concepts.md)

-   :material-graph-outline:{ .lg } **A versioned knowledge graph**

    ---

    Datasets → runs → results → claims → manuscripts, with typed, provenance-tracked edges.
    Ask what depends on a dataset before you change it.

    [:octicons-arrow-right-24: Graph specification](protocol/graph.md)

-   :material-source-branch:{ .lg } **Branch and merge research directions**

    ---

    Explore alternatives on branches. Three-way merges understand configs, datasets and
    claims. Runs are never lost, and conflicting claims are never auto-resolved.

    [:octicons-arrow-right-24: Branch & merge](protocol/branch-merge.md)

-   :material-file-document-multiple-outline:{ .lg } **Submissions and peer review**

    ---

    Immutable releases for each submission, reviewer comments linked to rebuttals and changes,
    and a semantic comparison of what changed between submissions.

    [:octicons-arrow-right-24: CLI: release & review](cli-reference.md)

-   :material-shield-lock-outline:{ .lg } **Local-first. AI optional.**

    ---

    The engine is deterministic and offline. AI features are off by default, need explicit
    opt-in for external providers, and are always labelled.

    [:octicons-arrow-right-24: AI privacy model](ai-privacy.md)

</div>

## How it fits together

```mermaid
flowchart LR
  A[Your code<br/>in Git] -. code_refs .-> C
  B[rvc CLI / SDK] --> C[(Local research<br/>repository .rvc)]
  C <-- rvc push / pull --> S[ResearchVC server<br/>API + worker]
  S --> W[Web workspace]
  S --> E[Editors via<br/>editor API]
```

Everything works locally without a server. The [server](deployment.md) adds sync, collaboration,
a web workspace and background audits. Self-hosting needs no paid services.

!!! note "Status"
    ResearchVC is early software. What is implemented, tested and known to be missing is listed
    honestly in each page and in `PROGRESS.md` in the repository. Demo data is synthetic.
