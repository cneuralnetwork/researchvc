---
template: cli.html
title: "rvc decision add"
kicker: "CLI · DECISION"
---

# rvc decision add

<p class="lead">Record a research decision with context, alternatives and rationale.</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc decision add [OPTIONS] TITLE</div></div>

## Arguments

<div class="params">
<div class="param"><span class="p-name">TITLE <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">—</span></div>
</div>

## Options

<div class="params">
<div class="param"><span class="p-name">--context</span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--alternative</span><span class="p-type">str …</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--rationale</span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--evidence</span><span class="p-type">str …</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--supersedes</span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--status</span><span class="p-type">str</span><span class="p-help"><span class="p-default">Default: accepted.</span></span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

## Related

<div class="chips">
<a class="chip mono" href="../decision/">rvc decision</a>
<a class="chip mono" href="../decision-timeline/">rvc decision timeline</a>
</div>

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
