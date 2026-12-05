---
template: cli.html
title: "CLI reference"
kicker: "REFERENCE · CLI"
---

# CLI reference

<p class="lead">Every <code>rvc</code> command, generated from the CLI definition. Every command accepts <code>--json</code> anywhere on the line for machine-readable output.</p>

## Commands

<div class="params">
<a class="param param-link" href="add/"><span class="p-name">rvc add</span><span class="p-type"></span><span class="p-help">Stage files (content is hashed and stored immediately).</span></a>
<a class="param param-link" href="artifact/"><span class="p-name">rvc artifact</span><span class="p-type">group</span><span class="p-help">Register and link research artifacts (figures, tables, models, results, code).</span></a>
<a class="param param-link" href="ask/"><span class="p-name">rvc ask</span><span class="p-type"></span><span class="p-help">Ask about your research history (answers cite internal records).</span></a>
<a class="param param-link" href="audit/"><span class="p-name">rvc audit</span><span class="p-type"></span><span class="p-help">Check research integrity: stale numbers, missing evidence, outdated data, leakage, …</span></a>
<a class="param param-link" href="branch/"><span class="p-name">rvc branch</span><span class="p-type">group</span><span class="p-help">List, create, delete, rename and compare research branches.</span></a>
<a class="param param-link" href="checkout/"><span class="p-name">rvc checkout</span><span class="p-type"></span><span class="p-help">Restore a historical research state (branch → attached, other revisions → detached HEAD).</span></a>
<a class="param param-link" href="claim/"><span class="p-name">rvc claim</span><span class="p-type">group</span><span class="p-help">Scientific claim registry with evidence links.</span></a>
<a class="param param-link" href="clone/"><span class="p-name">rvc clone</span><span class="p-type"></span><span class="p-help">Clone a remote research repository into a new directory.</span></a>
<a class="param param-link" href="commit/"><span class="p-name">rvc commit</span><span class="p-type"></span><span class="p-help">Record the staged research state as an immutable commit.</span></a>
<a class="param param-link" href="config/"><span class="p-name">rvc config</span><span class="p-type">group</span><span class="p-help">Read and write repository configuration (.rvc/config.toml).</span></a>
<a class="param param-link" href="dataset/"><span class="p-name">rvc dataset</span><span class="p-type">group</span><span class="p-help">Version datasets and inspect their differences.</span></a>
<a class="param param-link" href="decision/"><span class="p-name">rvc decision</span><span class="p-type">group</span><span class="p-help">Research decisions and the decision timeline.</span></a>
<a class="param param-link" href="diff/"><span class="p-name">rvc diff</span><span class="p-type"></span><span class="p-help">Compare research states. No args: working tree vs index. One arg: rev vs working tree/index.</span></a>
<a class="param param-link" href="doctor/"><span class="p-name">rvc doctor</span><span class="p-type"></span><span class="p-help">Diagnose the environment and repository.</span></a>
<a class="param param-link" href="experiments/"><span class="p-name">rvc experiments</span><span class="p-type">group</span><span class="p-help">Inspect, compare, import and recover experiment runs.</span></a>
<a class="param param-link" href="export/"><span class="p-name">rvc export</span><span class="p-type"></span><span class="p-help">Export the repository (objects + refs) to a portable bundle (.rvcbundle, tar).</span></a>
<a class="param param-link" href="fetch/"><span class="p-name">rvc fetch</span><span class="p-type"></span><span class="p-help">Download new objects and update remote-tracking branches.</span></a>
<a class="param param-link" href="fsck/"><span class="p-name">rvc fsck</span><span class="p-type"></span><span class="p-help">Verify integrity of every reachable object.</span></a>
<a class="param param-link" href="gc/"><span class="p-name">rvc gc</span><span class="p-type"></span><span class="p-help">Remove unreachable objects older than the grace period (default 14 days).</span></a>
<a class="param param-link" href="graph/"><span class="p-name">rvc graph</span><span class="p-type">group</span><span class="p-help">Explore the research knowledge graph.</span></a>
<a class="param param-link" href="hypothesis/"><span class="p-name">rvc hypothesis</span><span class="p-type">group</span><span class="p-help">Track hypotheses and their evolving status.</span></a>
<a class="param param-link" href="import/"><span class="p-name">rvc import</span><span class="p-type"></span><span class="p-help">Import a bundle into the current repository (refs land under refs/remotes/bundle/) or a new one.</span></a>
<a class="param param-link" href="init/"><span class="p-name">rvc init</span><span class="p-type"></span><span class="p-help">Initialize a research repository (works alongside an existing Git repo).</span></a>
<a class="param param-link" href="log/"><span class="p-name">rvc log</span><span class="p-type"></span><span class="p-help">Show commit history.</span></a>
<a class="param param-link" href="login/"><span class="p-name">rvc login</span><span class="p-type"></span><span class="p-help">Store an API token for a server (0600 file in ~/.config/rvc).</span></a>
<a class="param param-link" href="manuscript/"><span class="p-name">rvc manuscript</span><span class="p-type">group</span><span class="p-help">Manuscripts as versioned research objects.</span></a>
<a class="param param-link" href="merge/"><span class="p-name">rvc merge</span><span class="p-type"></span><span class="p-help">Three-way merge of research branches (files, entities, relationships).</span></a>
<a class="param param-link" href="note/"><span class="p-name">rvc note</span><span class="p-type">group</span><span class="p-help">Research notes.</span></a>
<a class="param param-link" href="pull/"><span class="p-name">rvc pull</span><span class="p-type"></span><span class="p-help">Fetch from a remote and merge its branch into the current one.</span></a>
<a class="param param-link" href="push/"><span class="p-name">rvc push</span><span class="p-type"></span><span class="p-help">Upload missing objects and atomically update remote refs.</span></a>
<a class="param param-link" href="release/"><span class="p-name">rvc release</span><span class="p-type">group</span><span class="p-help">Immutable research releases (submissions, rebuttals, camera-ready).</span></a>
<a class="param param-link" href="remote/"><span class="p-name">rvc remote</span><span class="p-type">group</span><span class="p-help">Manage remotes (cloud or self-hosted ResearchVC servers).</span></a>
<a class="param param-link" href="reproduce/"><span class="p-name">rvc reproduce</span><span class="p-type"></span><span class="p-help">Reproducibility report for a run; optionally re-execute it and compare results.</span></a>
<a class="param param-link" href="restore/"><span class="p-name">rvc restore</span><span class="p-type"></span><span class="p-help">Restore files (manuscript versions, configs, …) from a historical state.</span></a>
<a class="param param-link" href="review/"><span class="p-name">rvc review</span><span class="p-type">group</span><span class="p-help">Reviewer comments and rebuttal responses.</span></a>
<a class="param param-link" href="rm/"><span class="p-name">rvc rm</span><span class="p-type"></span><span class="p-help">Remove files from tracking (and from disk unless --cached).</span></a>
<a class="param param-link" href="run/"><span class="p-name">rvc run</span><span class="p-type"></span><span class="p-help">Run a command as a tracked experiment:  rvc run --name baseline -- python train.py</span></a>
<a class="param param-link" href="show/"><span class="p-name">rvc show</span><span class="p-type"></span><span class="p-help">Show a commit, research entity, or raw object.</span></a>
<a class="param param-link" href="status/"><span class="p-name">rvc status</span><span class="p-type"></span><span class="p-help">Show staged, modified and untracked files plus staged research changes.</span></a>
<a class="param param-link" href="switch/"><span class="p-name">rvc switch</span><span class="p-type"></span><span class="p-help">Switch research branch (``-c`` creates it).</span></a>
<a class="param param-link" href="tag/"><span class="p-name">rvc tag</span><span class="p-type">group</span><span class="p-help">Immutable named pointers to commits.</span></a>
<a class="param param-link" href="watch/"><span class="p-name">rvc watch</span><span class="p-type"></span><span class="p-help">Watch tracked files and report (optionally stage) changes. Polling-based, Ctrl-C to stop.</span></a>
</div>

## Exit codes

Errors print as `{"error", "message", "hint"}` with `--json`, and every error class has a stable exit code for scripting:

<div class="params">
<div class="param"><span class="p-name code-num">1</span><span class="p-type"></span><span class="p-help mono-help">rvc_error</span></div>
<div class="param"><span class="p-name code-num">2</span><span class="p-type"></span><span class="p-help mono-help">not_a_repository</span></div>
<div class="param"><span class="p-name code-num">3</span><span class="p-type"></span><span class="p-help mono-help">object_not_found</span></div>
<div class="param"><span class="p-name code-num">4</span><span class="p-type"></span><span class="p-help mono-help">corrupt_object</span></div>
<div class="param"><span class="p-name code-num">5</span><span class="p-type"></span><span class="p-help mono-help">invalid_revision</span></div>
<div class="param"><span class="p-name code-num">6</span><span class="p-type"></span><span class="p-help mono-help">ref_conflict</span></div>
<div class="param"><span class="p-name code-num">7</span><span class="p-type"></span><span class="p-help mono-help">locked</span></div>
<div class="param"><span class="p-name code-num">8</span><span class="p-type"></span><span class="p-help mono-help">dirty_working_tree</span></div>
<div class="param"><span class="p-name code-num">9</span><span class="p-type"></span><span class="p-help mono-help">merge_conflict</span></div>
<div class="param"><span class="p-name code-num">10</span><span class="p-type"></span><span class="p-help mono-help">validation_error</span></div>
<div class="param"><span class="p-name code-num">11</span><span class="p-type"></span><span class="p-help mono-help">nothing_to_commit</span></div>
<div class="param"><span class="p-name code-num">12</span><span class="p-type"></span><span class="p-help mono-help">remote_error</span></div>
<div class="param"><span class="p-name code-num">13</span><span class="p-type"></span><span class="p-help mono-help">immutable</span></div>
<div class="param"><span class="p-name code-num">14</span><span class="p-type"></span><span class="p-help mono-help">policy_blocked</span></div>
</div>

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
