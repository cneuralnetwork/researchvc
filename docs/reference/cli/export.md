---
template: cli.html
title: "rvc export"
kicker: "CLI · COMMAND"
---

# rvc export

<p class="lead">Export the repository (objects + refs) to a portable bundle (.rvcbundle, tar).</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc export [OPTIONS] OUT</div></div>

## Arguments

<div class="params">
<div class="param"><span class="p-name">OUT <span class="req">required</span></span><span class="p-type">Path</span><span class="p-help">—</span></div>
</div>

## Options

<div class="params">
<div class="param"><span class="p-name">--rev</span><span class="p-type">str</span><span class="p-help"><span class="p-default">Default: HEAD.</span></span></div>
<div class="param"><span class="p-name">--all-history, --snapshot</span><span class="p-type">flag</span><span class="p-help">—</span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

## Example

```console
$ rvc export study.rvcbundle
```

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
