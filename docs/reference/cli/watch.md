---
template: cli.html
title: "rvc watch"
kicker: "CLI · COMMAND"
---

# rvc watch

<p class="lead">Watch tracked files and report (optionally stage) changes. Polling-based, Ctrl-C to stop.</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc watch [OPTIONS] [PATHS]</div></div>

## Arguments

<div class="params">
<div class="param"><span class="p-name">PATHS</span><span class="p-type">str …</span><span class="p-help">—</span></div>
</div>

## Options

<div class="params">
<div class="param"><span class="p-name">--interval</span><span class="p-type">float</span><span class="p-help"><span class="p-default">Default: 2.0.</span></span></div>
<div class="param"><span class="p-name">--add</span><span class="p-type">flag</span><span class="p-help">Automatically stage changed tracked files</span></div>
<div class="param"><span class="p-name">--once</span><span class="p-type">flag</span><span class="p-help">Poll once (for scripts/tests)</span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
