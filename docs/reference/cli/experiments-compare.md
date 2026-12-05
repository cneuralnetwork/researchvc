---
template: cli.html
title: "rvc experiments compare"
kicker: "CLI · EXPERIMENTS"
---

# rvc experiments compare

<p class="lead">Side-by-side configs, metrics, datasets, environment and seeds; group stats (mean ± sd).</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc experiments compare [OPTIONS] RUNS…</div></div>

## Arguments

<div class="params">
<div class="param"><span class="p-name">RUNS <span class="req">required</span></span><span class="p-type">str …</span><span class="p-help">Run ids, or group names prefixed with &#x27;group:&#x27;</span></div>
</div>

## Example

```console
$ rvc experiments compare group:baseline group:normalized
```

## Related

<div class="chips">
<a class="chip mono" href="../experiments/">rvc experiments</a>
<a class="chip mono" href="../experiments-import/">rvc experiments import</a>
<a class="chip mono" href="../experiments-list/">rvc experiments list</a>
<a class="chip mono" href="../experiments-recover/">rvc experiments recover</a>
<a class="chip mono" href="../experiments-show/">rvc experiments show</a>
</div>

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
