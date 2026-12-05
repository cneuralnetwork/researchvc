# CLI reference

Generated from the CLI's own help (`scripts/gen_docs.py`). Every command accepts `--json` anywhere on the line for machine-readable output. Errors are reported as `{"error": <code>, "message": ..., "hint": ...}` with a stable exit code:

| Exit code | Error |
|---|---|
| 1 | `rvc_error` |
| 2 | `not_a_repository` |
| 3 | `object_not_found` |
| 4 | `corrupt_object` |
| 5 | `invalid_revision` |
| 6 | `ref_conflict` |
| 7 | `locked` |
| 8 | `dirty_working_tree` |
| 9 | `merge_conflict` |
| 10 | `validation_error` |
| 11 | `nothing_to_commit` |
| 12 | `remote_error` |
| 13 | `immutable` |
| 14 | `policy_blocked` |

## `rvc add`

```text
Usage: rvc add [OPTIONS] {paths}...

 Stage files (content is hashed and stored immediately).

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    paths...      <list[str]>  Files or directories [required]              │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --force  -f      <bool>  Add ignored files                                   │
│ --large          <bool>  Allow files above core.large_file_threshold         │
│ --help           <bool>  Show this message and exit.                         │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc artifact`

```text
Usage: rvc artifact [OPTIONS] COMMAND [ARGS]...

 Register and link research artifacts (figures, tables, models, results, code).

╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Commands ───────────────────────────────────────────────────────────────────╮
│ add                                                                          │
│ add-external  Track a large artifact (checkpoint, dataset shard) by URI +    │
│               immutable digest without storing bytes.                        │
│ list                                                                         │
│ link          Declare a typed relationship:  rvc artifact link               │
│               table:tab-main PRODUCED_BY run:baseline-1a2b                   │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc artifact add`

```text
Usage: rvc artifact add [OPTIONS] {path}

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    path      <str>  [required]                                             │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --kind               <str>   figure|table|model|result|code|config           │
│                              [default: result]                               │
│ --title              <str>                                                   │
│ --produced-by        <str>                                                   │
│ --label              <str>   Manuscript label, e.g. tab:main                 │
│ --large              <bool>                                                  │
│ --help               <bool>  Show this message and exit.                     │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc artifact add-external`

```text
Usage: rvc artifact add-external [OPTIONS] {path}

 Track a large artifact (checkpoint, dataset shard) by URI + immutable digest
 without storing bytes.

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    path      <str>  [required]                                             │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ *  --uri           <str>   [required]                                        │
│ *  --digest        <str>   <algo>:<value> [required]                         │
│    --kind          <str>   [default: model]                                  │
│    --size          <int>                                                     │
│    --help          <bool>  Show this message and exit.                       │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc artifact link`

```text
Usage: rvc artifact link [OPTIONS] {source} {edge_type} {target}

 Declare a typed relationship:  rvc artifact link table:tab-main PRODUCED_BY
 run:baseline-1a2b

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    source         <str>  [required]                                        │
│ *    edge_type      <str>  [required]                                        │
│ *    target         <str>  [required]                                        │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --note        <str>                                                          │
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc artifact list`

```text
Usage: rvc artifact list [OPTIONS]

╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --kind        <str>                                                          │
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc ask`

```text
Usage: rvc ask [OPTIONS] {question}

 Ask about your research history (answers cite internal records).

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    question      <str>  [required]                                         │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --rev                <str>   Commit/branch/release to query; 'staged' for    │
│                              index                                           │
│                              [default: HEAD]                                 │
│ --ai      --no-ai    <bool>  [default: ai]                                   │
│ --help               <bool>  Show this message and exit.                     │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc audit`

```text
Usage: rvc audit [OPTIONS]

 Check research integrity: stale numbers, missing evidence, outdated data,
 leakage, …

╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --rev             <str>   Audit a commit instead of the staged state         │
│ --ai              <bool>  Add AI-generated observations (needs AI enabled)   │
│ --severity        <str>   error|warning|info                                 │
│ --resolve         <str>   Finding id to mark resolved                        │
│ --dismiss         <str>   Finding id to dismiss                              │
│ --note            <str>                                                      │
│ --all             <bool>  Include resolved/dismissed                         │
│ --help            <bool>  Show this message and exit.                        │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc branch`

```text
Usage: rvc branch [OPTIONS] COMMAND [ARGS]...

 List, create, delete, rename and compare research branches.

╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Commands ───────────────────────────────────────────────────────────────────╮
│ list                                                                         │
│ create                                                                       │
│ delete                                                                       │
│ rename                                                                       │
│ compare  Compare two research directions (ahead/behind + semantic summary).  │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc branch compare`

```text
Usage: rvc branch compare [OPTIONS] {a} {b}

 Compare two research directions (ahead/behind + semantic summary).

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    a      <str>  [required]                                                │
│ *    b      <str>  [required]                                                │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc branch create`

```text
Usage: rvc branch create [OPTIONS] {name} [start]

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    name       <str>  [required]                                            │
│      start      <str>  [default: HEAD]                                       │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --switch  -s      <bool>  Switch to the new branch                           │
│ --help            <bool>  Show this message and exit.                        │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc branch delete`

```text
Usage: rvc branch delete [OPTIONS] {name}

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    name      <str>  [required]                                             │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --force  -D      <bool>                                                      │
│ --help           <bool>  Show this message and exit.                         │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc branch list`

```text
Usage: rvc branch list [OPTIONS]

╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc branch rename`

```text
Usage: rvc branch rename [OPTIONS] {old} {new}

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    old      <str>  [required]                                              │
│ *    new      <str>  [required]                                              │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc checkout`

```text
Usage: rvc checkout [OPTIONS] {target}

 Restore a historical research state (branch → attached, other revisions →
 detached HEAD).

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    target      <str>  [required]                                           │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --force   -f      <bool>  Discard local changes                              │
│ --detach          <bool>                                                     │
│ --help            <bool>  Show this message and exit.                        │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc claim`

```text
Usage: rvc claim [OPTIONS] COMMAND [ARGS]...

 Scientific claim registry with evidence links.

╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Commands ───────────────────────────────────────────────────────────────────╮
│ add                                                                          │
│ list                                                                         │
│ show     Claim with its full evidence chain.                                 │
│ link                                                                         │
│ extract  Extract candidate claims from the staged manuscript (heuristic, or  │
│          model with --ai).                                                   │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc claim add`

```text
Usage: rvc claim add [OPTIONS] {text}

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    text      <str>  [required]                                             │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --category        <str>    [default: other]                                  │
│ --source          <str>    path:line in the manuscript                       │
│ --evidence        <str>    run/result id supporting it                       │
│ --metric          <str>                                                      │
│ --value           <float>  Number as written                                 │
│ --scale           <float>  100 if the text shows a percentage of a 0–1       │
│                            metric                                            │
│ --help            <bool>   Show this message and exit.                       │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc claim extract`

```text
Usage: rvc claim extract [OPTIONS]

 Extract candidate claims from the staged manuscript (heuristic, or model with
 --ai).

╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --manuscript            <str>                                                │
│ --ai                    <bool>                                               │
│ --accept                <bool>   Register all new candidates (+suggested     │
│                                  evidence as proposed edges)                 │
│ --min-confidence        <float>  [default: 0.6]                              │
│ --help                  <bool>   Show this message and exit.                 │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc claim link`

```text
Usage: rvc claim link [OPTIONS] {claim} {evidence}

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    claim         <str>  [required]                                         │
│ *    evidence      <str>  [required]                                         │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --metric             <str>                                                   │
│ --value              <float>                                                 │
│ --scale              <float>  [default: 1.0]                                 │
│ --decimals           <int>                                                   │
│ --contradicts        <bool>                                                  │
│ --help               <bool>   Show this message and exit.                    │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc claim list`

```text
Usage: rvc claim list [OPTIONS]

╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --category        <str>                                                      │
│ --evidence        <str>   none|supported|contradicted                        │
│ --help            <bool>  Show this message and exit.                        │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc claim show`

```text
Usage: rvc claim show [OPTIONS] {claim}

 Claim with its full evidence chain.

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    claim      <str>  [required]                                            │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc clone`

```text
Usage: rvc clone [OPTIONS] {url} [dest]

 Clone a remote research repository into a new directory.

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    url       <str>   [required]                                            │
│      dest      <path>                                                        │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --token        <str>                                                         │
│ --help         <bool>  Show this message and exit.                           │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc commit`

```text
Usage: rvc commit [OPTIONS]

 Record the staged research state as an immutable commit.

╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --message      -m      <str>                                                 │
│ --suggest              <bool>  Generate a research-oriented message          │
│ --ai                   <bool>  Let the configured model phrase the           │
│                                suggestion                                    │
│ --yes          -y      <bool>  Accept the suggested message without editing  │
│ --all          -a      <bool>  Stage modifications to tracked files first    │
│ --allow-empty          <bool>                                                │
│ --help                 <bool>  Show this message and exit.                   │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc config`

```text
Usage: rvc config [OPTIONS] COMMAND [ARGS]...

 Read and write repository configuration (.rvc/config.toml).

╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Commands ───────────────────────────────────────────────────────────────────╮
│ get                                                                          │
│ set                                                                          │
│ unset                                                                        │
│ list                                                                         │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc config get`

```text
Usage: rvc config get [OPTIONS] {key}

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    key      <str>  [required]                                              │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc config list`

```text
Usage: rvc config list [OPTIONS]

╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc config set`

```text
Usage: rvc config set [OPTIONS] {key} {value}

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    key        <str>  [required]                                            │
│ *    value      <str>  [required]                                            │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc config unset`

```text
Usage: rvc config unset [OPTIONS] {key}

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    key      <str>  [required]                                              │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc dataset`

```text
Usage: rvc dataset [OPTIONS] COMMAND [ARGS]...

 Version datasets and inspect their differences.

╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Commands ───────────────────────────────────────────────────────────────────╮
│ add           Register a new dataset version from local files.               │
│ add-external  Register an external dataset by immutable reference (e.g. a    │
│               Hugging Face commit).                                          │
│ list                                                                         │
│ show                                                                         │
│ diff          Semantic dataset diff (records added/removed/modified, schema, │
│               labels, splits).                                               │
│ overlap       Detect identical examples shared between splits (potential     │
│               leakage).                                                      │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc dataset add`

```text
Usage: rvc dataset add [OPTIONS] {paths}...

 Register a new dataset version from local files.

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    paths...      <list[str]>  [required]                                   │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ *  --name          -n      <str>   [required]                                │
│    --key                   <str>   Stable record id field                    │
│    --label                 <str>   Label field for distribution stats        │
│    --split                 <str>                                             │
│    --source                <str>                                             │
│    --license               <str>                                             │
│    --description           <str>                                             │
│    --derived-from          <str>                                             │
│    --large                 <bool>                                            │
│    --help                  <bool>  Show this message and exit.               │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc dataset add-external`

```text
Usage: rvc dataset add-external [OPTIONS]

 Register an external dataset by immutable reference (e.g. a Hugging Face
 commit).

╭─ Options ────────────────────────────────────────────────────────────────────╮
│ *  --name            <str>   [required]                                      │
│ *  --uri             <str>   [required]                                      │
│    --revision        <str>   Immutable commit/revision id                    │
│    --digest          <str>   <algo>:<value>                                  │
│    --records         <int>                                                   │
│    --license         <str>                                                   │
│    --help            <bool>  Show this message and exit.                     │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc dataset diff`

```text
Usage: rvc dataset diff [OPTIONS] {dataset} [old] [new]

 Semantic dataset diff (records added/removed/modified, schema, labels,
 splits).

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    dataset      <str>  [required]                                          │
│      old          <str>  Version label (v1) or version id                    │
│      new          <str>                                                      │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc dataset list`

```text
Usage: rvc dataset list [OPTIONS]

╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --rev         <str>                                                          │
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc dataset overlap`

```text
Usage: rvc dataset overlap [OPTIONS] {dataset}

 Detect identical examples shared between splits (potential leakage).

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    dataset      <str>  [required]                                          │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc dataset show`

```text
Usage: rvc dataset show [OPTIONS] {dataset}

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    dataset      <str>  [required]                                          │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc decision`

```text
Usage: rvc decision [OPTIONS] COMMAND [ARGS]...

 Research decisions and the decision timeline.

╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Commands ───────────────────────────────────────────────────────────────────╮
│ add                                                                          │
│ timeline  Intellectual history: hypotheses, decisions, claims, reviews over  │
│           time.                                                              │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc decision add`

```text
Usage: rvc decision add [OPTIONS] {title}

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    title      <str>  [required]                                            │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --context            <str>                                                   │
│ --alternative        <list[str]>                                             │
│ --rationale          <str>                                                   │
│ --evidence           <list[str]>                                             │
│ --supersedes         <str>                                                   │
│ --status             <str>        [default: accepted]                        │
│ --help               <bool>       Show this message and exit.                │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc decision timeline`

```text
Usage: rvc decision timeline [OPTIONS]

 Intellectual history: hypotheses, decisions, claims, reviews over time.

╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --rev         <str>                                                          │
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc diff`

```text
Usage: rvc diff [OPTIONS] [a] [b]

 Compare research states. No args: working tree vs index. One arg: rev vs
 working tree/index.

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│   a      <str>                                                               │
│   b      <str>                                                               │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --semantic                 <bool>       Research-level diff (datasets, runs, │
│                                         claims, …)                           │
│ --ai                       <bool>       Add an AI-generated interpretation   │
│                                         of the semantic facts                │
│ --staged,--cached          <bool>                                            │
│ --stat                     <bool>                                            │
│ --path             -p      <list[str]>                                       │
│ --help                     <bool>       Show this message and exit.          │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc doctor`

```text
Usage: rvc doctor [OPTIONS]

 Diagnose the environment and repository.

╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc experiments`

```text
Usage: rvc experiments [OPTIONS] COMMAND [ARGS]...

 Inspect, compare, import and recover experiment runs.

╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Commands ───────────────────────────────────────────────────────────────────╮
│ list                                                                         │
│ show                                                                         │
│ compare  Side-by-side configs, metrics, datasets, environment and seeds;     │
│          group stats (mean ± sd).                                            │
│ recover  Finalize run buffers left by crashed processes as 'interrupted'.    │
│ import   Import offline SDK buffers (directories containing events.jsonl).   │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc experiments compare`

```text
Usage: rvc experiments compare [OPTIONS] {runs}...

 Side-by-side configs, metrics, datasets, environment and seeds; group stats
 (mean ± sd).

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    runs...      <list[str]>  Run ids, or group names prefixed with         │
│                                'group:'                                      │
│                                [required]                                    │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc experiments import`

```text
Usage: rvc experiments import [OPTIONS] {path}

 Import offline SDK buffers (directories containing events.jsonl).

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    path      <path>  [required]                                            │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --status        <str>                                                        │
│ --help          <bool>  Show this message and exit.                          │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc experiments list`

```text
Usage: rvc experiments list [OPTIONS]

╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --status        <str>                                                        │
│ --group         <str>                                                        │
│ --rev           <str>                                                        │
│ --help          <bool>  Show this message and exit.                          │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc experiments recover`

```text
Usage: rvc experiments recover [OPTIONS]

 Finalize run buffers left by crashed processes as 'interrupted'.

╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc experiments show`

```text
Usage: rvc experiments show [OPTIONS] {run_id}

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    run_id      <str>  [required]                                           │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --logs        <bool>                                                         │
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc export`

```text
Usage: rvc export [OPTIONS] {out}

 Export the repository (objects + refs) to a portable bundle (.rvcbundle, tar).

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    out      <path>  [required]                                             │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --rev                          <str>   [default: HEAD]                       │
│ --all-history    --snapshot    <bool>  [default: all-history]                │
│ --help                         <bool>  Show this message and exit.           │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc fetch`

```text
Usage: rvc fetch [OPTIONS] [remote]

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│   remote      <str>  [default: origin]                                       │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc fsck`

```text
Usage: rvc fsck [OPTIONS]

 Verify integrity of every reachable object.

╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --full        <bool>  Also verify unreachable objects                        │
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc gc`

```text
Usage: rvc gc [OPTIONS]

 Remove unreachable objects older than the grace period (default 14 days).

╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --dry-run           <bool>                                                   │
│ --prune-days        <int>   [default: 14]                                    │
│ --help              <bool>  Show this message and exit.                      │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc graph`

```text
Usage: rvc graph [OPTIONS] COMMAND [ARGS]...

 Explore the research knowledge graph.

╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Commands ───────────────────────────────────────────────────────────────────╮
│ show                                                                         │
│ ancestors    Everything an entity depends on (provenance).                   │
│ descendants  Everything that depends on an entity.                           │
│ path                                                                         │
│ impact                                                                       │
│ orphans                                                                      │
│ stale                                                                        │
│ review       List proposed (AI/heuristic-inferred) relationships, or         │
│              accept/reject one.                                              │
│ export                                                                       │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc graph ancestors`

```text
Usage: rvc graph ancestors [OPTIONS] {entity}

 Everything an entity depends on (provenance).

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    entity      <str>  [required]                                           │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --depth        <int>                                                         │
│ --help         <bool>  Show this message and exit.                           │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc graph descendants`

```text
Usage: rvc graph descendants [OPTIONS] {entity}

 Everything that depends on an entity.

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    entity      <str>  [required]                                           │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --depth        <int>                                                         │
│ --help         <bool>  Show this message and exit.                           │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc graph export`

```text
Usage: rvc graph export [OPTIONS]

╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --format        <str>   json | dot | graphml [default: json]                 │
│ --rev           <str>                                                        │
│ --out           <path>                                                       │
│ --help          <bool>  Show this message and exit.                          │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc graph impact`

```text
Usage: rvc graph impact [OPTIONS] {entity}

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    entity      <str>  [required]                                           │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc graph orphans`

```text
Usage: rvc graph orphans [OPTIONS]

╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --type        <list[str]>                                                    │
│ --help        <bool>       Show this message and exit.                       │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc graph path`

```text
Usage: rvc graph path [OPTIONS] {src} {dst}

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    src      <str>  [required]                                              │
│ *    dst      <str>  [required]                                              │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc graph review`

```text
Usage: rvc graph review [OPTIONS] [edge]

 List proposed (AI/heuristic-inferred) relationships, or accept/reject one.

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│   edge      <str>                                                            │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --accept        <bool>                                                       │
│ --reject        <bool>                                                       │
│ --help          <bool>  Show this message and exit.                          │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc graph show`

```text
Usage: rvc graph show [OPTIONS] [entity]

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│   entity      <str>                                                          │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --depth        <int>        [default: 1]                                     │
│ --rev          <str>                                                         │
│ --type         <list[str]>                                                   │
│ --help         <bool>       Show this message and exit.                      │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc graph stale`

```text
Usage: rvc graph stale [OPTIONS]

╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc hypothesis`

```text
Usage: rvc hypothesis [OPTIONS] COMMAND [ARGS]...

 Track hypotheses and their evolving status.

╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Commands ───────────────────────────────────────────────────────────────────╮
│ add                                                                          │
│ list                                                                         │
│ status                                                                       │
│ link                                                                         │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc hypothesis add`

```text
Usage: rvc hypothesis add [OPTIONS] {statement}

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    statement      <str>  [required]                                        │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --title            <str>                                                     │
│ --rationale        <str>                                                     │
│ --status           <str>   [default: proposed]                               │
│ --help             <bool>  Show this message and exit.                       │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc hypothesis link`

```text
Usage: rvc hypothesis link [OPTIONS] {hypothesis} {run_id}

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    hypothesis      <str>  [required]                                       │
│ *    run_id          <str>  [required]                                       │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --outcome        <str>   tests|supports|contradicts [default: tests]         │
│ --help           <bool>  Show this message and exit.                         │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc hypothesis list`

```text
Usage: rvc hypothesis list [OPTIONS]

╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --status        <str>                                                        │
│ --help          <bool>  Show this message and exit.                          │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc hypothesis status`

```text
Usage: rvc hypothesis status [OPTIONS] {hypothesis} {status}

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    hypothesis      <str>  [required]                                       │
│ *    status          <str>  proposed | investigating | supported |           │
│                             contradicted | inconclusive | abandoned |        │
│                             superseded                                       │
│                             [required]                                       │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --reason  -r      <str>                                                      │
│ --help            <bool>  Show this message and exit.                        │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc import`

```text
Usage: rvc import [OPTIONS] {bundle}

 Import a bundle into the current repository (refs land under
 refs/remotes/bundle/) or a new one.

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    bundle      <path>  [required]                                          │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --into        <path>  Create a new repository here                           │
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc init`

```text
Usage: rvc init [OPTIONS] [path]

 Initialize a research repository (works alongside an existing Git repo).

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│   path      <path>  Directory to initialize [default: .]                     │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --name          <str>   Project name                                         │
│ --branch        <str>   Initial branch [default: main]                       │
│ --help          <bool>  Show this message and exit.                          │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc log`

```text
Usage: rvc log [OPTIONS] [rev]

 Show commit history.

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│   rev      <str>  [default: HEAD]                                            │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --max-count     -n      <int>   [default: 20]                                │
│ --oneline               <bool>                                               │
│ --first-parent          <bool>                                               │
│ --research              <bool>  Show research objects changed per commit     │
│ --help                  <bool>  Show this message and exit.                  │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc login`

```text
Usage: rvc login [OPTIONS] {url}

 Store an API token for a server (0600 file in ~/.config/rvc).

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    url      <str>  [required]                                              │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --token        <str>   API token (prompted if omitted)                       │
│ --help         <bool>  Show this message and exit.                           │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc manuscript`

```text
Usage: rvc manuscript [OPTIONS] COMMAND [ARGS]...

 Manuscripts as versioned research objects.

╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Commands ───────────────────────────────────────────────────────────────────╮
│ add                                                                          │
│ sections                                                                     │
│ history                                                                      │
│ diff      Section/claim/citation/table/number-level manuscript comparison.   │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc manuscript add`

```text
Usage: rvc manuscript add [OPTIONS] {root}

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    root      <str>  [required]                                             │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --title        <str>                                                         │
│ --venue        <str>                                                         │
│ --help         <bool>  Show this message and exit.                           │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc manuscript diff`

```text
Usage: rvc manuscript diff [OPTIONS] {a} [b]

 Section/claim/citation/table/number-level manuscript comparison.

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    a      <str>  [required]                                                │
│      b      <str>                                                            │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --manuscript        <str>                                                    │
│ --source            <bool>  Show raw source diff too                         │
│ --help              <bool>  Show this message and exit.                      │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc manuscript history`

```text
Usage: rvc manuscript history [OPTIONS] [manuscript]

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│   manuscript      <str>                                                      │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc manuscript sections`

```text
Usage: rvc manuscript sections [OPTIONS] [manuscript]

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│   manuscript      <str>                                                      │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --rev         <str>                                                          │
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc merge`

```text
Usage: rvc merge [OPTIONS] [branch]

 Three-way merge of research branches (files, entities, relationships).

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│   branch      <str>                                                          │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│              -m      <str>                                                   │
│ --no-ff              <bool>                                                  │
│ --no-commit          <bool>                                                  │
│ --abort              <bool>                                                  │
│ --status             <bool>                                                  │
│ --resolve            <str>   Path, entity id or edge key to resolve          │
│ --ours               <bool>                                                  │
│ --theirs             <bool>                                                  │
│ --manual             <bool>                                                  │
│ --explain            <bool>  AI explanation of conflicts                     │
│ --help               <bool>  Show this message and exit.                     │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc note`

```text
Usage: rvc note [OPTIONS] COMMAND [ARGS]...

 Research notes.

╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Commands ───────────────────────────────────────────────────────────────────╮
│ add                                                                          │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc note add`

```text
Usage: rvc note add [OPTIONS] {body}

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    body      <str>  [required]                                             │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --title        <str>                                                         │
│ --tag          <list[str]>                                                   │
│ --about        <list[str]>                                                   │
│ --help         <bool>       Show this message and exit.                      │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc pull`

```text
Usage: rvc pull [OPTIONS] [remote] [branch]

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│   remote      <str>  [default: origin]                                       │
│   branch      <str>                                                          │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc push`

```text
Usage: rvc push [OPTIONS] [remote] [branch]...

 Upload missing objects and atomically update remote refs.

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│   remote         <str>        [default: origin]                              │
│   branch...      <list[str]>                                                 │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --force          <bool>                                                      │
│ --no-tags        <bool>                                                      │
│ --help           <bool>  Show this message and exit.                         │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc release`

```text
Usage: rvc release [OPTIONS] COMMAND [ARGS]...

 Immutable research releases (submissions, rebuttals, camera-ready).

╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --name          <str>   Create a release with this name                      │
│ --kind          <str>   submission | revision | rebuttal | camera-ready |    │
│                         published | preprint | milestone                     │
│                         [default: submission]                                │
│         -m      <str>                                                        │
│ --help          <bool>  Show this message and exit.                          │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Commands ───────────────────────────────────────────────────────────────────╮
│ create                                                                       │
│ list                                                                         │
│ show                                                                         │
│ diff    What changed between two releases (e.g. submission → revision).      │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc release create`

```text
Usage: rvc release create [OPTIONS] {name}

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    name      <str>  [required]                                             │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --kind          <str>   [default: submission]                                │
│ --rev           <str>   [default: HEAD]                                      │
│         -m      <str>                                                        │
│ --help          <bool>  Show this message and exit.                          │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc release diff`

```text
Usage: rvc release diff [OPTIONS] {a} {b}

 What changed between two releases (e.g. submission → revision).

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    a      <str>  [required]                                                │
│ *    b      <str>  [required]                                                │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --report        <path>  Write a Markdown revision report                     │
│ --help          <bool>  Show this message and exit.                          │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc release list`

```text
Usage: rvc release list [OPTIONS]

╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc release show`

```text
Usage: rvc release show [OPTIONS] {name}

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    name      <str>  [required]                                             │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc remote`

```text
Usage: rvc remote [OPTIONS] COMMAND [ARGS]...

 Manage remotes (cloud or self-hosted ResearchVC servers).

╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Commands ───────────────────────────────────────────────────────────────────╮
│ add                                                                          │
│ remove                                                                       │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc remote add`

```text
Usage: rvc remote add [OPTIONS] {name} {url}

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    name      <str>  [required]                                             │
│ *    url       <str>  [required]                                             │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc remote remove`

```text
Usage: rvc remote remove [OPTIONS] {name}

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    name      <str>  [required]                                             │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc reproduce`

```text
Usage: rvc reproduce [OPTIONS] {run_id}

 Reproducibility report for a run; optionally re-execute it and compare
 results.

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    run_id      <str>  [required]                                           │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --execute          <bool>  Re-run the original command                       │
│ --yes      -y      <bool>  Authorize executing repository code               │
│ --rev              <str>                                                     │
│ --help             <bool>  Show this message and exit.                       │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc restore`

```text
Usage: rvc restore [OPTIONS] {paths}...

 Restore files (manuscript versions, configs, …) from a historical state.

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    paths...      <list[str]>  [required]                                   │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --source  -s      <str>   [default: HEAD]                                    │
│ --staged          <bool>  Unstage (reset index entries) only                 │
│ --help            <bool>  Show this message and exit.                        │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc review`

```text
Usage: rvc review [OPTIONS] COMMAND [ARGS]...

 Reviewer comments and rebuttal responses.

╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Commands ───────────────────────────────────────────────────────────────────╮
│ add                                                                          │
│ respond                                                                      │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc review add`

```text
Usage: rvc review add [OPTIONS] {text}

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    text      <str>  [required]                                             │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ *  --reviewer        <str>        [required]                                 │
│    --release         <str>                                                   │
│    --section         <str>                                                   │
│    --about           <list[str]>                                             │
│    --severity        <str>        [default: major]                           │
│    --help            <bool>       Show this message and exit.                │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc review respond`

```text
Usage: rvc review respond [OPTIONS] {comment} {text}

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    comment      <str>  [required]                                          │
│ *    text         <str>  [required]                                          │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --status        <str>        [default: addressed]                            │
│ --change        <list[str]>  Entity changed in response                      │
│ --help          <bool>       Show this message and exit.                     │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc rm`

```text
Usage: rvc rm [OPTIONS] {paths}...

 Remove files from tracking (and from disk unless --cached).

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    paths...      <list[str]>  [required]                                   │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --cached          <bool>  Only untrack; keep the file                        │
│ --force   -f      <bool>                                                     │
│ --help            <bool>  Show this message and exit.                        │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc run`

```text
Usage: rvc run [OPTIONS]

 Run a command as a tracked experiment:  rvc run --name baseline -- python
 train.py

╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --name          -n      <str>                                                │
│ --output        -o      <list[str]>  Output path/glob to capture             │
│ --input         -i      <list[str]>  Input file used by the run              │
│ --dataset       -d      <list[str]>  Registered dataset name/id used         │
│ --config        -c      <list[str]>  Config file to record                   │
│ --hypothesis            <str>        Hypothesis this run tests               │
│ --group         -g      <str>        Group repeated runs (e.g. seeds)        │
│ --tag                   <list[str]>                                          │
│ --metrics-file          <str>        JSON file with final metrics            │
│ --no-packages           <bool>       Skip installed-package capture          │
│ --timeout               <float>                                              │
│ --help                  <bool>       Show this message and exit.             │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc show`

```text
Usage: rvc show [OPTIONS] [target]

 Show a commit, research entity, or raw object.

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│   target      <str>  Commit, tag, release, entity id, or object id           │
│                      [default: HEAD]                                         │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc status`

```text
Usage: rvc status [OPTIONS]

 Show staged, modified and untracked files plus staged research changes.

╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --untracked    --no-untracked    <bool>  [default: untracked]                │
│ --help                           <bool>  Show this message and exit.         │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc switch`

```text
Usage: rvc switch [OPTIONS] {name}

 Switch research branch (``-c`` creates it).

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    name      <str>  [required]                                             │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --create  -c      <bool>                                                     │
│ --force           <bool>                                                     │
│ --from            <str>   [default: HEAD]                                    │
│ --help            <bool>  Show this message and exit.                        │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc tag`

```text
Usage: rvc tag [OPTIONS] COMMAND [ARGS]...

 Immutable named pointers to commits.

╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Commands ───────────────────────────────────────────────────────────────────╮
│ create                                                                       │
│ delete                                                                       │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc tag create`

```text
Usage: rvc tag create [OPTIONS] {name} [rev]

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    name      <str>  [required]                                             │
│      rev       <str>  [default: HEAD]                                        │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│         -m      <str>                                                        │
│ --help          <bool>  Show this message and exit.                          │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc tag delete`

```text
Usage: rvc tag delete [OPTIONS] {name}

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    name      <str>  [required]                                             │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                            │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## `rvc watch`

```text
Usage: rvc watch [OPTIONS] [paths]...

 Watch tracked files and report (optionally stage) changes. Polling-based,
 Ctrl-C to stop.

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│   paths...      <list[str]>                                                  │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --interval        <float>  [default: 2.0]                                    │
│ --add             <bool>   Automatically stage changed tracked files         │
│ --once            <bool>   Poll once (for scripts/tests)                     │
│ --help            <bool>   Show this message and exit.                       │
╰──────────────────────────────────────────────────────────────────────────────╯
```
