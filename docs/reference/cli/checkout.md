---
template: cli.html
title: "rvc checkout"
kicker: "CLI · COMMAND"
---

# rvc checkout

<p class="lead">Restore a historical research state (branch → attached, other revisions → detached HEAD).</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc checkout [OPTIONS] TARGET</div></div>

## Arguments

<div class="params">
<div class="param"><span class="p-name">TARGET <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">—</span></div>
</div>

## Options

<div class="params">
<div class="param"><span class="p-name">--force, -f</span><span class="p-type">flag</span><span class="p-help">Discard local changes</span></div>
<div class="param"><span class="p-name">--detach</span><span class="p-type">flag</span><span class="p-help">—</span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
