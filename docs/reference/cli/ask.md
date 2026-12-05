---
template: cli.html
title: "rvc ask"
kicker: "CLI · COMMAND"
---

# rvc ask

<p class="lead">Ask about your research history (answers cite internal records).</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc ask [OPTIONS] QUESTION</div></div>

## Arguments

<div class="params">
<div class="param"><span class="p-name">QUESTION <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">—</span></div>
</div>

## Options

<div class="params">
<div class="param"><span class="p-name">--rev</span><span class="p-type">str</span><span class="p-help">Commit/branch/release to query; &#x27;staged&#x27; for index <span class="p-default">Default: HEAD.</span></span></div>
<div class="param"><span class="p-name">--ai, --no-ai</span><span class="p-type">flag</span><span class="p-help">—</span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

## Example

```console
$ rvc ask "Which experiments failed?"
```

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
