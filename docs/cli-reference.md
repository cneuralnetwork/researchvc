# `rvc` command reference

Generated from the CLI help (`scripts/gen_docs.py`). Every command accepts `--json` anywhere on the line for machine-readable output. Errors are reported as `{"error": <code>, "message": ..., "hint": ...}` with a stable exit code:

| exit | error code |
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
                                                                                                              
╭─ Arguments ────────────────────────────────────────────────────────────────────────────────────────────────╮
│ *    paths...      <list[str]>  Files or directories [required]                                            │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --force  -f      <bool>  Add ignored files                                                                 │
│ --large          <bool>  Allow files above core.large_file_threshold                                       │
│ --help           <bool>  Show this message and exit.                                                       │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc artifact`

```text
Usage: rvc artifact [OPTIONS] COMMAND [ARGS]...                                                              
                                                                                                              
 Register and link research artifacts (figures, tables, models, results, code).                               
                                                                                                              
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                                                          │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Commands ─────────────────────────────────────────────────────────────────────────────────────────────────╮
│ add                                                                                                        │
│ add-external  Track a large artifact (checkpoint, dataset shard) by URI + immutable digest without storing │
│               bytes.                                                                                       │
│ list                                                                                                       │
│ link          Declare a typed relationship:  rvc artifact link table:tab-main PRODUCED_BY                  │
│               run:baseline-1a2b                                                                            │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc ask`

```text
Usage: rvc ask [OPTIONS] {question}                                                                          
                                                                                                              
 Ask about your research history (answers cite internal records).                                             
                                                                                                              
╭─ Arguments ────────────────────────────────────────────────────────────────────────────────────────────────╮
│ *    question      <str>  [required]                                                                       │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --rev                <str>   Commit/branch/release to query; 'staged' for index [default: HEAD]            │
│ --ai      --no-ai    <bool>  [default: ai]                                                                 │
│ --help               <bool>  Show this message and exit.                                                   │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc audit`

```text
Usage: rvc audit [OPTIONS]                                                                                   
                                                                                                              
 Check research integrity: stale numbers, missing evidence, outdated data, leakage, …                         
                                                                                                              
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --rev             <str>   Audit a commit instead of the staged state                                       │
│ --ai              <bool>  Add AI-generated observations (needs AI enabled)                                 │
│ --severity        <str>   error|warning|info                                                               │
│ --resolve         <str>   Finding id to mark resolved                                                      │
│ --dismiss         <str>   Finding id to dismiss                                                            │
│ --note            <str>                                                                                    │
│ --all             <bool>  Include resolved/dismissed                                                       │
│ --help            <bool>  Show this message and exit.                                                      │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc branch`

```text
Usage: rvc branch [OPTIONS] COMMAND [ARGS]...                                                                
                                                                                                              
 List, create, delete, rename and compare research branches.                                                  
                                                                                                              
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                                                          │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Commands ─────────────────────────────────────────────────────────────────────────────────────────────────╮
│ list                                                                                                       │
│ create                                                                                                     │
│ delete                                                                                                     │
│ rename                                                                                                     │
│ compare  Compare two research directions (ahead/behind + semantic summary).                                │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc checkout`

```text
Usage: rvc checkout [OPTIONS] {target}                                                                       
                                                                                                              
 Restore a historical research state (branch → attached, other revisions → detached HEAD).                    
                                                                                                              
╭─ Arguments ────────────────────────────────────────────────────────────────────────────────────────────────╮
│ *    target      <str>  [required]                                                                         │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --force   -f      <bool>  Discard local changes                                                            │
│ --detach          <bool>                                                                                   │
│ --help            <bool>  Show this message and exit.                                                      │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc claim`

```text
Usage: rvc claim [OPTIONS] COMMAND [ARGS]...                                                                 
                                                                                                              
 Scientific claim registry with evidence links.                                                               
                                                                                                              
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                                                          │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Commands ─────────────────────────────────────────────────────────────────────────────────────────────────╮
│ add                                                                                                        │
│ list                                                                                                       │
│ show     Claim with its full evidence chain.                                                               │
│ link                                                                                                       │
│ extract  Extract candidate claims from the staged manuscript (heuristic, or model with --ai).              │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc clone`

```text
Usage: rvc clone [OPTIONS] {url} [dest]                                                                      
                                                                                                              
 Clone a remote research repository into a new directory.                                                     
                                                                                                              
╭─ Arguments ────────────────────────────────────────────────────────────────────────────────────────────────╮
│ *    url       <str>   [required]                                                                          │
│      dest      <path>                                                                                      │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --token        <str>                                                                                       │
│ --help         <bool>  Show this message and exit.                                                         │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc commit`

```text
Usage: rvc commit [OPTIONS]                                                                                  
                                                                                                              
 Record the staged research state as an immutable commit.                                                     
                                                                                                              
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --message      -m      <str>                                                                               │
│ --suggest              <bool>  Generate a research-oriented message                                        │
│ --ai                   <bool>  Let the configured model phrase the suggestion                              │
│ --yes          -y      <bool>  Accept the suggested message without editing                                │
│ --all          -a      <bool>  Stage modifications to tracked files first                                  │
│ --allow-empty          <bool>                                                                              │
│ --help                 <bool>  Show this message and exit.                                                 │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc config`

```text
Usage: rvc config [OPTIONS] COMMAND [ARGS]...                                                                
                                                                                                              
 Read and write repository configuration (.rvc/config.toml).                                                  
                                                                                                              
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                                                          │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Commands ─────────────────────────────────────────────────────────────────────────────────────────────────╮
│ get                                                                                                        │
│ set                                                                                                        │
│ unset                                                                                                      │
│ list                                                                                                       │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc dataset`

```text
Usage: rvc dataset [OPTIONS] COMMAND [ARGS]...                                                               
                                                                                                              
 Version datasets and inspect their differences.                                                              
                                                                                                              
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                                                          │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Commands ─────────────────────────────────────────────────────────────────────────────────────────────────╮
│ add           Register a new dataset version from local files.                                             │
│ add-external  Register an external dataset by immutable reference (e.g. a Hugging Face commit).            │
│ list                                                                                                       │
│ show                                                                                                       │
│ diff          Semantic dataset diff (records added/removed/modified, schema, labels, splits).              │
│ overlap       Detect identical examples shared between splits (potential leakage).                         │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc decision`

```text
Usage: rvc decision [OPTIONS] COMMAND [ARGS]...                                                              
                                                                                                              
 Research decisions and the decision timeline.                                                                
                                                                                                              
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                                                          │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Commands ─────────────────────────────────────────────────────────────────────────────────────────────────╮
│ add                                                                                                        │
│ timeline  Intellectual history: hypotheses, decisions, claims, reviews over time.                          │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc diff`

```text
Usage: rvc diff [OPTIONS] [a] [b]                                                                            
                                                                                                              
 Compare research states. No args: working tree vs index. One arg: rev vs working tree/index.                 
                                                                                                              
╭─ Arguments ────────────────────────────────────────────────────────────────────────────────────────────────╮
│   a      <str>                                                                                             │
│   b      <str>                                                                                             │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --semantic                 <bool>       Research-level diff (datasets, runs, claims, …)                    │
│ --ai                       <bool>       Add an AI-generated interpretation of the semantic facts           │
│ --staged,--cached          <bool>                                                                          │
│ --stat                     <bool>                                                                          │
│ --path             -p      <list[str]>                                                                     │
│ --help                     <bool>       Show this message and exit.                                        │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc doctor`

```text
Usage: rvc doctor [OPTIONS]                                                                                  
                                                                                                              
 Diagnose the environment and repository.                                                                     
                                                                                                              
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                                                          │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc experiments`

```text
Usage: rvc experiments [OPTIONS] COMMAND [ARGS]...                                                           
                                                                                                              
 Inspect, compare, import and recover experiment runs.                                                        
                                                                                                              
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                                                          │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Commands ─────────────────────────────────────────────────────────────────────────────────────────────────╮
│ list                                                                                                       │
│ show                                                                                                       │
│ compare  Side-by-side configs, metrics, datasets, environment and seeds; group stats (mean ± sd).          │
│ recover  Finalize run buffers left by crashed processes as 'interrupted'.                                  │
│ import   Import offline SDK buffers (directories containing events.jsonl).                                 │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc export`

```text
Usage: rvc export [OPTIONS] {out}                                                                            
                                                                                                              
 Export the repository (objects + refs) to a portable bundle (.rvcbundle, tar).                               
                                                                                                              
╭─ Arguments ────────────────────────────────────────────────────────────────────────────────────────────────╮
│ *    out      <path>  [required]                                                                           │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --rev                          <str>   [default: HEAD]                                                     │
│ --all-history    --snapshot    <bool>  [default: all-history]                                              │
│ --help                         <bool>  Show this message and exit.                                         │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc fetch`

```text
Usage: rvc fetch [OPTIONS] [remote]                                                                          
                                                                                                              
╭─ Arguments ────────────────────────────────────────────────────────────────────────────────────────────────╮
│   remote      <str>  [default: origin]                                                                     │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                                                          │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc fsck`

```text
Usage: rvc fsck [OPTIONS]                                                                                    
                                                                                                              
 Verify integrity of every reachable object.                                                                  
                                                                                                              
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --full        <bool>  Also verify unreachable objects                                                      │
│ --help        <bool>  Show this message and exit.                                                          │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc gc`

```text
Usage: rvc gc [OPTIONS]                                                                                      
                                                                                                              
 Remove unreachable objects older than the grace period (default 14 days).                                    
                                                                                                              
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --dry-run           <bool>                                                                                 │
│ --prune-days        <int>   [default: 14]                                                                  │
│ --help              <bool>  Show this message and exit.                                                    │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc graph`

```text
Usage: rvc graph [OPTIONS] COMMAND [ARGS]...                                                                 
                                                                                                              
 Explore the research knowledge graph.                                                                        
                                                                                                              
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                                                          │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Commands ─────────────────────────────────────────────────────────────────────────────────────────────────╮
│ show                                                                                                       │
│ ancestors    Everything an entity depends on (provenance).                                                 │
│ descendants  Everything that depends on an entity.                                                         │
│ path                                                                                                       │
│ impact                                                                                                     │
│ orphans                                                                                                    │
│ stale                                                                                                      │
│ review       List proposed (AI/heuristic-inferred) relationships, or accept/reject one.                    │
│ export                                                                                                     │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc hypothesis`

```text
Usage: rvc hypothesis [OPTIONS] COMMAND [ARGS]...                                                            
                                                                                                              
 Track hypotheses and their evolving status.                                                                  
                                                                                                              
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                                                          │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Commands ─────────────────────────────────────────────────────────────────────────────────────────────────╮
│ add                                                                                                        │
│ list                                                                                                       │
│ status                                                                                                     │
│ link                                                                                                       │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc import`

```text
Usage: rvc import [OPTIONS] {bundle}                                                                         
                                                                                                              
 Import a bundle into the current repository (refs land under refs/remotes/bundle/) or a new one.             
                                                                                                              
╭─ Arguments ────────────────────────────────────────────────────────────────────────────────────────────────╮
│ *    bundle      <path>  [required]                                                                        │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --into        <path>  Create a new repository here                                                         │
│ --help        <bool>  Show this message and exit.                                                          │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc init`

```text
Usage: rvc init [OPTIONS] [path]                                                                             
                                                                                                              
 Initialize a research repository (works alongside an existing Git repo).                                     
                                                                                                              
╭─ Arguments ────────────────────────────────────────────────────────────────────────────────────────────────╮
│   path      <path>  Directory to initialize [default: .]                                                   │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --name          <str>   Project name                                                                       │
│ --branch        <str>   Initial branch [default: main]                                                     │
│ --help          <bool>  Show this message and exit.                                                        │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc log`

```text
Usage: rvc log [OPTIONS] [rev]                                                                               
                                                                                                              
 Show commit history.                                                                                         
                                                                                                              
╭─ Arguments ────────────────────────────────────────────────────────────────────────────────────────────────╮
│   rev      <str>  [default: HEAD]                                                                          │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --max-count     -n      <int>   [default: 20]                                                              │
│ --oneline               <bool>                                                                             │
│ --first-parent          <bool>                                                                             │
│ --research              <bool>  Show research objects changed per commit                                   │
│ --help                  <bool>  Show this message and exit.                                                │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc login`

```text
Usage: rvc login [OPTIONS] {url}                                                                             
                                                                                                              
 Store an API token for a server (0600 file in ~/.config/rvc).                                                
                                                                                                              
╭─ Arguments ────────────────────────────────────────────────────────────────────────────────────────────────╮
│ *    url      <str>  [required]                                                                            │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --token        <str>   API token (prompted if omitted)                                                     │
│ --help         <bool>  Show this message and exit.                                                         │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc manuscript`

```text
Usage: rvc manuscript [OPTIONS] COMMAND [ARGS]...                                                            
                                                                                                              
 Manuscripts as versioned research objects.                                                                   
                                                                                                              
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                                                          │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Commands ─────────────────────────────────────────────────────────────────────────────────────────────────╮
│ add                                                                                                        │
│ sections                                                                                                   │
│ history                                                                                                    │
│ diff      Section/claim/citation/table/number-level manuscript comparison.                                 │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc merge`

```text
Usage: rvc merge [OPTIONS] [branch]                                                                          
                                                                                                              
 Three-way merge of research branches (files, entities, relationships).                                       
                                                                                                              
╭─ Arguments ────────────────────────────────────────────────────────────────────────────────────────────────╮
│   branch      <str>                                                                                        │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│              -m      <str>                                                                                 │
│ --no-ff              <bool>                                                                                │
│ --no-commit          <bool>                                                                                │
│ --abort              <bool>                                                                                │
│ --status             <bool>                                                                                │
│ --resolve            <str>   Path, entity id or edge key to resolve                                        │
│ --ours               <bool>                                                                                │
│ --theirs             <bool>                                                                                │
│ --manual             <bool>                                                                                │
│ --explain            <bool>  AI explanation of conflicts                                                   │
│ --help               <bool>  Show this message and exit.                                                   │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc note`

```text
Usage: rvc note [OPTIONS] COMMAND [ARGS]...                                                                  
                                                                                                              
 Research notes.                                                                                              
                                                                                                              
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                                                          │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Commands ─────────────────────────────────────────────────────────────────────────────────────────────────╮
│ add                                                                                                        │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc pull`

```text
Usage: rvc pull [OPTIONS] [remote] [branch]                                                                  
                                                                                                              
╭─ Arguments ────────────────────────────────────────────────────────────────────────────────────────────────╮
│   remote      <str>  [default: origin]                                                                     │
│   branch      <str>                                                                                        │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                                                          │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc push`

```text
Usage: rvc push [OPTIONS] [remote] [branch]...                                                               
                                                                                                              
 Upload missing objects and atomically update remote refs.                                                    
                                                                                                              
╭─ Arguments ────────────────────────────────────────────────────────────────────────────────────────────────╮
│   remote         <str>        [default: origin]                                                            │
│   branch...      <list[str]>                                                                               │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --force          <bool>                                                                                    │
│ --no-tags        <bool>                                                                                    │
│ --help           <bool>  Show this message and exit.                                                       │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc release`

```text
Usage: rvc release [OPTIONS] COMMAND [ARGS]...                                                               
                                                                                                              
 Immutable research releases (submissions, rebuttals, camera-ready).                                          
                                                                                                              
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --name          <str>   Create a release with this name                                                    │
│ --kind          <str>   submission | revision | rebuttal | camera-ready | published | preprint | milestone │
│                         [default: submission]                                                              │
│         -m      <str>                                                                                      │
│ --help          <bool>  Show this message and exit.                                                        │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Commands ─────────────────────────────────────────────────────────────────────────────────────────────────╮
│ create                                                                                                     │
│ list                                                                                                       │
│ show                                                                                                       │
│ diff    What changed between two releases (e.g. submission → revision).                                    │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc remote`

```text
Usage: rvc remote [OPTIONS] COMMAND [ARGS]...                                                                
                                                                                                              
 Manage remotes (cloud or self-hosted ResearchVC servers).                                                    
                                                                                                              
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                                                          │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Commands ─────────────────────────────────────────────────────────────────────────────────────────────────╮
│ add                                                                                                        │
│ remove                                                                                                     │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc reproduce`

```text
Usage: rvc reproduce [OPTIONS] {run_id}                                                                      
                                                                                                              
 Reproducibility report for a run; optionally re-execute it and compare results.                              
                                                                                                              
╭─ Arguments ────────────────────────────────────────────────────────────────────────────────────────────────╮
│ *    run_id      <str>  [required]                                                                         │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --execute          <bool>  Re-run the original command                                                     │
│ --yes      -y      <bool>  Authorize executing repository code                                             │
│ --rev              <str>                                                                                   │
│ --help             <bool>  Show this message and exit.                                                     │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc restore`

```text
Usage: rvc restore [OPTIONS] {paths}...                                                                      
                                                                                                              
 Restore files (manuscript versions, configs, …) from a historical state.                                     
                                                                                                              
╭─ Arguments ────────────────────────────────────────────────────────────────────────────────────────────────╮
│ *    paths...      <list[str]>  [required]                                                                 │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --source  -s      <str>   [default: HEAD]                                                                  │
│ --staged          <bool>  Unstage (reset index entries) only                                               │
│ --help            <bool>  Show this message and exit.                                                      │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc review`

```text
Usage: rvc review [OPTIONS] COMMAND [ARGS]...                                                                
                                                                                                              
 Reviewer comments and rebuttal responses.                                                                    
                                                                                                              
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                                                          │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Commands ─────────────────────────────────────────────────────────────────────────────────────────────────╮
│ add                                                                                                        │
│ respond                                                                                                    │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc rm`

```text
Usage: rvc rm [OPTIONS] {paths}...                                                                           
                                                                                                              
 Remove files from tracking (and from disk unless --cached).                                                  
                                                                                                              
╭─ Arguments ────────────────────────────────────────────────────────────────────────────────────────────────╮
│ *    paths...      <list[str]>  [required]                                                                 │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --cached          <bool>  Only untrack; keep the file                                                      │
│ --force   -f      <bool>                                                                                   │
│ --help            <bool>  Show this message and exit.                                                      │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc run`

```text
Usage: rvc run [OPTIONS]                                                                                     
                                                                                                              
 Run a command as a tracked experiment:  rvc run --name baseline -- python train.py                           
                                                                                                              
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --name          -n      <str>                                                                              │
│ --output        -o      <list[str]>  Output path/glob to capture                                           │
│ --input         -i      <list[str]>  Input file used by the run                                            │
│ --dataset       -d      <list[str]>  Registered dataset name/id used                                       │
│ --config        -c      <list[str]>  Config file to record                                                 │
│ --hypothesis            <str>        Hypothesis this run tests                                             │
│ --group         -g      <str>        Group repeated runs (e.g. seeds)                                      │
│ --tag                   <list[str]>                                                                        │
│ --metrics-file          <str>        JSON file with final metrics                                          │
│ --no-packages           <bool>       Skip installed-package capture                                        │
│ --timeout               <float>                                                                            │
│ --help                  <bool>       Show this message and exit.                                           │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc show`

```text
Usage: rvc show [OPTIONS] [target]                                                                           
                                                                                                              
 Show a commit, research entity, or raw object.                                                               
                                                                                                              
╭─ Arguments ────────────────────────────────────────────────────────────────────────────────────────────────╮
│   target      <str>  Commit, tag, release, entity id, or object id [default: HEAD]                         │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                                                          │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc status`

```text
Usage: rvc status [OPTIONS]                                                                                  
                                                                                                              
 Show staged, modified and untracked files plus staged research changes.                                      
                                                                                                              
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --untracked    --no-untracked    <bool>  [default: untracked]                                              │
│ --help                           <bool>  Show this message and exit.                                       │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc switch`

```text
Usage: rvc switch [OPTIONS] {name}                                                                           
                                                                                                              
 Switch research branch (``-c`` creates it).                                                                  
                                                                                                              
╭─ Arguments ────────────────────────────────────────────────────────────────────────────────────────────────╮
│ *    name      <str>  [required]                                                                           │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --create  -c      <bool>                                                                                   │
│ --force           <bool>                                                                                   │
│ --from            <str>   [default: HEAD]                                                                  │
│ --help            <bool>  Show this message and exit.                                                      │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc tag`

```text
Usage: rvc tag [OPTIONS] COMMAND [ARGS]...                                                                   
                                                                                                              
 Immutable named pointers to commits.                                                                         
                                                                                                              
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                                                          │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Commands ─────────────────────────────────────────────────────────────────────────────────────────────────╮
│ create                                                                                                     │
│ delete                                                                                                     │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## `rvc watch`

```text
Usage: rvc watch [OPTIONS] [paths]...                                                                        
                                                                                                              
 Watch tracked files and report (optionally stage) changes. Polling-based, Ctrl-C to stop.                    
                                                                                                              
╭─ Arguments ────────────────────────────────────────────────────────────────────────────────────────────────╮
│   paths...      <list[str]>                                                                                │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --interval        <float>  [default: 2.0]                                                                  │
│ --add             <bool>   Automatically stage changed tracked files                                       │
│ --once            <bool>   Poll once (for scripts/tests)                                                   │
│ --help            <bool>   Show this message and exit.                                                     │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```
