---
template: cli.html
title: "rvc init"
kicker: "CLI · COMMAND"
---

# rvc init

<p class="lead">Initialize a research repository (works alongside an existing Git repo).</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc init [OPTIONS] [PATH]</div></div>

## Arguments

<div class="params">
<div class="param"><span class="p-name">PATH</span><span class="p-type">Path</span><span class="p-help">Directory to initialize</span></div>
</div>

## Options

<div class="params">
<div class="param"><span class="p-name">--name</span><span class="p-type">str</span><span class="p-help">Project name</span></div>
<div class="param"><span class="p-name">--branch</span><span class="p-type">str</span><span class="p-help">Initial branch <span class="p-default">Default: main.</span></span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

## Example

```console
$ rvc init
Initialized empty ResearchVC repository in ~/study/.rvc
```

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
