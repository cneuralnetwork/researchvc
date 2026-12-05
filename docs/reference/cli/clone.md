---
template: cli.html
title: "rvc clone"
kicker: "CLI · COMMAND"
---

# rvc clone

<p class="lead">Clone a remote research repository into a new directory.</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc clone [OPTIONS] URL [DEST]</div></div>

## Arguments

<div class="params">
<div class="param"><span class="p-name">URL <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">DEST</span><span class="p-type">Path</span><span class="p-help">—</span></div>
</div>

## Options

<div class="params">
<div class="param"><span class="p-name">--token</span><span class="p-type">str</span><span class="p-help">—</span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

## Example

```console
$ rvc clone https://rvc.example.org/api/v1/sync/lab/study study --token $RVC_TOKEN
```

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
