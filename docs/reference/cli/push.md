---
template: cli.html
title: "rvc push"
kicker: "CLI · COMMAND"
---

# rvc push

<p class="lead">Upload missing objects and atomically update remote refs.</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc push [OPTIONS] [REMOTE] [BRANCH]</div></div>

## Arguments

<div class="params">
<div class="param"><span class="p-name">REMOTE</span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">BRANCH</span><span class="p-type">str …</span><span class="p-help">—</span></div>
</div>

## Options

<div class="params">
<div class="param"><span class="p-name">--force</span><span class="p-type">flag</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--no-tags</span><span class="p-type">flag</span><span class="p-help">—</span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

## Example

```console
$ rvc push origin main
```

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
