---
template: cli.html
title: "rvc artifact add-external"
kicker: "CLI · ARTIFACT"
---

# rvc artifact add-external

<p class="lead">Track a large artifact (checkpoint, dataset shard) by URI + immutable digest without storing bytes.</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc artifact add-external [OPTIONS] PATH</div></div>

## Arguments

<div class="params">
<div class="param"><span class="p-name">PATH <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">—</span></div>
</div>

## Options

<div class="params">
<div class="param"><span class="p-name">--uri <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--digest <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">&lt;algo&gt;:&lt;value&gt;</span></div>
<div class="param"><span class="p-name">--kind</span><span class="p-type">str</span><span class="p-help"><span class="p-default">Default: model.</span></span></div>
<div class="param"><span class="p-name">--size</span><span class="p-type">int</span><span class="p-help">—</span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

## Related

<div class="chips">
<a class="chip mono" href="../artifact/">rvc artifact</a>
<a class="chip mono" href="../artifact-add/">rvc artifact add</a>
<a class="chip mono" href="../artifact-link/">rvc artifact link</a>
<a class="chip mono" href="../artifact-list/">rvc artifact list</a>
</div>

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
