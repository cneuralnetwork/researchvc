---
template: cli.html
title: "rvc hypothesis link"
kicker: "CLI · HYPOTHESIS"
---

# rvc hypothesis link

<p class="lead">Link a run to a hypothesis as a test, support or contradiction.</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc hypothesis link [OPTIONS] HYPOTHESIS RUN_ID</div></div>

## Arguments

<div class="params">
<div class="param"><span class="p-name">HYPOTHESIS <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">RUN_ID <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">—</span></div>
</div>

## Options

<div class="params">
<div class="param"><span class="p-name">--outcome</span><span class="p-type">str</span><span class="p-help">tests|supports|contradicts <span class="p-default">Default: tests.</span></span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

## Related

<div class="chips">
<a class="chip mono" href="../hypothesis/">rvc hypothesis</a>
<a class="chip mono" href="../hypothesis-add/">rvc hypothesis add</a>
<a class="chip mono" href="../hypothesis-list/">rvc hypothesis list</a>
<a class="chip mono" href="../hypothesis-status/">rvc hypothesis status</a>
</div>

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
