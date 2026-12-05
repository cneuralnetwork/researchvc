---
accent: ", in one page."
---
# Core concepts

The handful of ideas everything else builds on: research states, entities and versions, typed relationships,
claims and evidence, and the audit.

## Research state and commits
A **commit** records a complete research state: the tracked files (a *manifest*), the research
graph (a *graph snapshot*), the Git commits of your code at that moment (`code_refs`), the author,
time and message. Commits are content-addressed (SHA-256) and immutable. Branches, tags and
**releases** are names pointing at commits. See the [object model](protocol/object-model.md).

Like Git, you **stage** changes first. `rvc add` stages files; recording a run, registering a
dataset or adding a claim stages research objects. `rvc status` shows both, and `rvc commit`
records them together.

## Entities and versions
Research objects are **entities** with a stable id such as `dataset:mlqa-indic` or
`claim:03cc737bb2`. Every change creates a new immutable **version** (v1, v2, …) linked to the
previous one, so a dataset keeps its identity while its contents evolve, and old commits keep
showing the versions they recorded.

| Entity | Created by | Holds |
|---|---|---|
| `run` | `rvc run`, SDK | command, status, config, seeds, metrics, logs, outputs, Git state, environment, limitations |
| `dataset` | `rvc dataset add` | files and hashes, record count, schema, splits, label distribution, record index |
| `manuscript` | `rvc manuscript add` | root file and format; structure is parsed from the tracked files |
| `claim` | `rvc claim add`, `rvc claim extract --accept`, SDK | text, category, source location, numbers bound to evidence |
| `hypothesis` | `rvc hypothesis add` | statement, status and status history |
| `decision` | `rvc decision add` | context, alternatives, rationale, status |
| `review_comment`, `rebuttal` | `rvc review add / respond` | reviewer text, status, responses and changes |
| `figure`, `table`, `result`, `model`, … | runs, `rvc artifact add` | path and blob or an immutable external reference |

## Relationships (edges)
Entities are connected by typed edges: a run **USES** a dataset version, a result is
**PRODUCED_BY** a run, a run **SUPPORTS** or **CONTRADICTS** a claim, a run **TESTS** a hypothesis,
a rebuttal **RESPONDS_TO** a review comment. Each edge pins the exact versions it was declared
against and records who or what created it. Relationships inferred by heuristics or AI start
as `proposed` and only count once a researcher accepts them. See the [graph specification](protocol/graph.md).

Because edges pin versions, ResearchVC can tell when something depends on an **out-of-date
version**, for example a run that used dataset v1 after v2 was registered. That changes the
result's *current applicability*, not its *historical validity*.

## Claims and evidence
A claim is what the authors **assert**, never a verified fact. When you link a claim to
evidence with a metric and the value as printed in the paper
(`--evidence run:… --metric accuracy --value 71.2`), ResearchVC stores the binding and the
printed precision. The audit then recomputes the comparison deterministically:

```text
error   Manuscript number does not match its evidence
        The claim states 71.2 but run:normalized-7e6a84 reports accuracy = 0.738
        (→ 73.8 at the manuscript's precision).
```

## Audit tiers
`rvc audit` (and the server after every push) reports findings in three separate tiers:

* **Deterministic validation**: exact checks on structured data, such as stale or inconsistent
  numbers, dangling `\ref`s, missing figure files, outdated datasets, split leakage, missing
  seeds or configs, and unresolved reviews.
* **Heuristic warnings**: rule-of-thumb flags such as universal wording backed by little evidence.
* **AI-generated observations**: opt-in and always labelled with the model.

Each finding has evidence, a suggestion and a status (open, acknowledged, resolved, dismissed).
Findings mark places to check. They are not judgments about research integrity.

## Experiments and reproducibility
`rvc reproduce <run>` reports what is available to rerun an experiment: code version, data
bytes, dependencies, environment, seeds, missing artifacts and known nondeterminism.
`--execute` reruns it after explicit confirmation and compares the metrics. ResearchVC never
claims exact reproducibility unless a rerun demonstrates it.

## Local-first, cloud optional
The CLI, SDK, engine and audit work offline with no account and no AI. A server adds sync
(`rvc push/pull/clone`), shared projects with roles, the web workspace and background jobs.
History pushed to a server is verified object by object and is identical to the local copy.
