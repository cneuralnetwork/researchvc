---
template: cli.html
title: "rvc dataset diff"
kicker: "CLI · DATASET"
---

# rvc dataset diff

<p class="lead">Semantic dataset diff (records added/removed/modified, schema, labels, splits).</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc dataset diff [OPTIONS] DATASET [OLD] [NEW]</div></div>

## Arguments

<div class="params">
<div class="param"><span class="p-name">DATASET <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">OLD</span><span class="p-type">str</span><span class="p-help">Version label (v1) or version id</span></div>
<div class="param"><span class="p-name">NEW</span><span class="p-type">str</span><span class="p-help">—</span></div>
</div>

## Example

```console
$ rvc dataset diff eval v1 v2
```

## Related

<div class="chips">
<a class="chip mono" href="../dataset/">rvc dataset</a>
<a class="chip mono" href="../dataset-add/">rvc dataset add</a>
<a class="chip mono" href="../dataset-add-external/">rvc dataset add-external</a>
<a class="chip mono" href="../dataset-list/">rvc dataset list</a>
<a class="chip mono" href="../dataset-overlap/">rvc dataset overlap</a>
<a class="chip mono" href="../dataset-show/">rvc dataset show</a>
</div>

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
