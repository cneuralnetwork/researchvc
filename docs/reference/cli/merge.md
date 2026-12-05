---
template: cli.html
title: "rvc merge"
kicker: "CLI · COMMAND"
---

# rvc merge

<p class="lead">Three-way merge of research branches (files, entities, relationships).</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc merge [OPTIONS] [BRANCH]</div></div>

## Arguments

<div class="params">
<div class="param"><span class="p-name">BRANCH</span><span class="p-type">str</span><span class="p-help">—</span></div>
</div>

## Options

<div class="params">
<div class="param"><span class="p-name">-m</span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--no-ff</span><span class="p-type">flag</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--no-commit</span><span class="p-type">flag</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--abort</span><span class="p-type">flag</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--status</span><span class="p-type">flag</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--resolve</span><span class="p-type">str</span><span class="p-help">Path, entity id or edge key to resolve</span></div>
<div class="param"><span class="p-name">--ours</span><span class="p-type">flag</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--theirs</span><span class="p-type">flag</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--manual</span><span class="p-type">flag</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--explain</span><span class="p-type">flag</span><span class="p-help">AI explanation of conflicts</span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

## Example

```console
$ rvc merge alternative-rewards
$ rvc merge --status
$ rvc merge --resolve claim:03cc737bb2 --theirs
```

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
