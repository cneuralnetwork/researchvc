---
template: cli.html
title: "rvc review respond"
kicker: "CLI · REVIEW"
---

# rvc review respond

<p class="lead">Record a rebuttal response to a reviewer comment.</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc review respond [OPTIONS] COMMENT TEXT</div></div>

## Arguments

<div class="params">
<div class="param"><span class="p-name">COMMENT <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">TEXT <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">—</span></div>
</div>

## Options

<div class="params">
<div class="param"><span class="p-name">--status</span><span class="p-type">str</span><span class="p-help"><span class="p-default">Default: addressed.</span></span></div>
<div class="param"><span class="p-name">--change</span><span class="p-type">str …</span><span class="p-help">Entity changed in response</span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

## Related

<div class="chips">
<a class="chip mono" href="../review/">rvc review</a>
<a class="chip mono" href="../review-add/">rvc review add</a>
</div>

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
