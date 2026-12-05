---
template: cli.html
title: "rvc reproduce"
kicker: "CLI · COMMAND"
---

# rvc reproduce

<p class="lead">Reproducibility report for a run; optionally re-execute it and compare results.</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc reproduce [OPTIONS] RUN_ID</div></div>

## Arguments

<div class="params">
<div class="param"><span class="p-name">RUN_ID <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">—</span></div>
</div>

## Options

<div class="params">
<div class="param"><span class="p-name">--execute</span><span class="p-type">flag</span><span class="p-help">Re-run the original command</span></div>
<div class="param"><span class="p-name">--yes, -y</span><span class="p-type">flag</span><span class="p-help">Authorize executing repository code</span></div>
<div class="param"><span class="p-name">--rev</span><span class="p-type">str</span><span class="p-help">—</span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

## Example

```console
$ rvc reproduce run:baseline-7e6a84
$ rvc reproduce run:baseline-7e6a84 --execute
```

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
