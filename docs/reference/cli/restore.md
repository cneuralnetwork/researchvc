---
template: cli.html
title: "rvc restore"
kicker: "CLI · COMMAND"
---

# rvc restore

<p class="lead">Restore files (manuscript versions, configs, …) from a historical state.</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc restore [OPTIONS] PATHS…</div></div>

## Arguments

<div class="params">
<div class="param"><span class="p-name">PATHS <span class="req">required</span></span><span class="p-type">str …</span><span class="p-help">—</span></div>
</div>

## Options

<div class="params">
<div class="param"><span class="p-name">--source, -s</span><span class="p-type">str</span><span class="p-help"><span class="p-default">Default: HEAD.</span></span></div>
<div class="param"><span class="p-name">--staged</span><span class="p-type">flag</span><span class="p-help">Unstage (reset index entries) only</span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
