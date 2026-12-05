---
template: cli.html
title: "rvc add"
kicker: "CLI · COMMAND"
---

# rvc add

<p class="lead">Stage files (content is hashed and stored immediately).</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc add [OPTIONS] PATHS…</div></div>

## Arguments

<div class="params">
<div class="param"><span class="p-name">PATHS <span class="req">required</span></span><span class="p-type">str …</span><span class="p-help">Files or directories</span></div>
</div>

## Options

<div class="params">
<div class="param"><span class="p-name">--force, -f</span><span class="p-type">flag</span><span class="p-help">Add ignored files</span></div>
<div class="param"><span class="p-name">--large</span><span class="p-type">flag</span><span class="p-help">Allow files above core.large_file_threshold</span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

## Example

```console
$ rvc add paper/ configs/
```

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
