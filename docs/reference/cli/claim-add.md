---
template: cli.html
title: "rvc claim add"
kicker: "CLI · CLAIM"
---

# rvc claim add

<p class="lead">Register a scientific claim, optionally binding its number to the run and metric that produced it.</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc claim add [OPTIONS] TEXT</div></div>

## Arguments

<div class="params">
<div class="param"><span class="p-name">TEXT <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">—</span></div>
</div>

## Options

<div class="params">
<div class="param"><span class="p-name">--category</span><span class="p-type">str</span><span class="p-help"><span class="p-default">Default: other.</span></span></div>
<div class="param"><span class="p-name">--source</span><span class="p-type">str</span><span class="p-help">path:line in the manuscript</span></div>
<div class="param"><span class="p-name">--evidence</span><span class="p-type">str</span><span class="p-help">run/result id supporting it</span></div>
<div class="param"><span class="p-name">--metric</span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--value</span><span class="p-type">float</span><span class="p-help">Number as written</span></div>
<div class="param"><span class="p-name">--scale</span><span class="p-type">float</span><span class="p-help">100 if the text shows a percentage of a 0–1 metric</span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

## Example

```console
$ rvc claim add "Our method reaches 71.2% accuracy." \
    --category quantitative --source paper/main.tex:2 \
    --evidence run:baseline-7e6a84 --metric accuracy --value 71.2
```

<div class="compare"><div class="cmp"><div class="cmp-label">QUOTED</div><div class="cmp-val">71.2</div></div><div class="cmp cmp-accent"><div class="cmp-label">EVIDENCE</div><div class="cmp-val">73.8</div></div></div>

The run reports accuracy 0.738. At the paper’s printed precision that is 73.8, so `rvc audit` flags the claim. Comparisons are deterministic.

## Related

<div class="chips">
<a class="chip mono" href="../claim/">rvc claim</a>
<a class="chip mono" href="../claim-extract/">rvc claim extract</a>
<a class="chip mono" href="../claim-link/">rvc claim link</a>
<a class="chip mono" href="../claim-list/">rvc claim list</a>
<a class="chip mono" href="../claim-show/">rvc claim show</a>
<a class="chip mono" href="../audit/">rvc audit</a>
</div>

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
