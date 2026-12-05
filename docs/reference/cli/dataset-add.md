---
template: cli.html
title: "rvc dataset add"
kicker: "CLI · DATASET"
---

# rvc dataset add

<p class="lead">Register a new dataset version from local files.</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc dataset add [OPTIONS] PATHS…</div></div>

## Arguments

<div class="params">
<div class="param"><span class="p-name">PATHS <span class="req">required</span></span><span class="p-type">str …</span><span class="p-help">—</span></div>
</div>

## Options

<div class="params">
<div class="param"><span class="p-name">--name, -n <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--key</span><span class="p-type">str</span><span class="p-help">Stable record id field</span></div>
<div class="param"><span class="p-name">--label</span><span class="p-type">str</span><span class="p-help">Label field for distribution stats</span></div>
<div class="param"><span class="p-name">--split</span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--source</span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--license</span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--description</span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--derived-from</span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--large</span><span class="p-type">flag</span><span class="p-help">—</span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

## Example

```console
$ rvc dataset add data/eval.jsonl --name eval --key id --label label
```

## Related

<div class="chips">
<a class="chip mono" href="../dataset/">rvc dataset</a>
<a class="chip mono" href="../dataset-add-external/">rvc dataset add-external</a>
<a class="chip mono" href="../dataset-diff/">rvc dataset diff</a>
<a class="chip mono" href="../dataset-list/">rvc dataset list</a>
<a class="chip mono" href="../dataset-overlap/">rvc dataset overlap</a>
<a class="chip mono" href="../dataset-show/">rvc dataset show</a>
</div>

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
