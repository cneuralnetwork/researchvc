---
template: cli.html
title: "rvc artifact link"
kicker: "CLI · ARTIFACT"
---

# rvc artifact link

<p class="lead">Declare a typed relationship:  rvc artifact link table:tab-main PRODUCED_BY run:baseline-1a2b</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc artifact link [OPTIONS] SOURCE EDGE_TYPE TARGET</div></div>

## Arguments

<div class="params">
<div class="param"><span class="p-name">SOURCE <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">EDGE_TYPE <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">TARGET <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">—</span></div>
</div>

## Options

<div class="params">
<div class="param"><span class="p-name">--note</span><span class="p-type">str</span><span class="p-help">—</span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

## Related

<div class="chips">
<a class="chip mono" href="../artifact/">rvc artifact</a>
<a class="chip mono" href="../artifact-add/">rvc artifact add</a>
<a class="chip mono" href="../artifact-add-external/">rvc artifact add-external</a>
<a class="chip mono" href="../artifact-list/">rvc artifact list</a>
</div>

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
