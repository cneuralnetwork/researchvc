---
template: cli.html
title: "rvc review add"
kicker: "CLI · REVIEW"
---

# rvc review add

<p class="lead">Record a reviewer comment on a submission.</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc review add [OPTIONS] TEXT</div></div>

## Arguments

<div class="params">
<div class="param"><span class="p-name">TEXT <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">—</span></div>
</div>

## Options

<div class="params">
<div class="param"><span class="p-name">--reviewer <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--release</span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--section</span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--about</span><span class="p-type">str …</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--severity</span><span class="p-type">str</span><span class="p-help"><span class="p-default">Default: major.</span></span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

## Related

<div class="chips">
<a class="chip mono" href="../review/">rvc review</a>
<a class="chip mono" href="../review-respond/">rvc review respond</a>
</div>

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
