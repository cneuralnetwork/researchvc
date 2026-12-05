---
template: cli.html
title: "rvc graph descendants"
kicker: "CLI · GRAPH"
---

# rvc graph descendants

<p class="lead">Everything that depends on an entity.</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc graph descendants [OPTIONS] ENTITY</div></div>

## Arguments

<div class="params">
<div class="param"><span class="p-name">ENTITY <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">—</span></div>
</div>

## Options

<div class="params">
<div class="param"><span class="p-name">--depth</span><span class="p-type">int</span><span class="p-help">—</span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

## Example

```console
$ rvc graph descendants dataset:eval
```

## Related

<div class="chips">
<a class="chip mono" href="../graph/">rvc graph</a>
<a class="chip mono" href="../graph-ancestors/">rvc graph ancestors</a>
<a class="chip mono" href="../graph-export/">rvc graph export</a>
<a class="chip mono" href="../graph-impact/">rvc graph impact</a>
<a class="chip mono" href="../graph-orphans/">rvc graph orphans</a>
<a class="chip mono" href="../graph-path/">rvc graph path</a>
<a class="chip mono" href="../graph-review/">rvc graph review</a>
<a class="chip mono" href="../graph-show/">rvc graph show</a>
</div>

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
