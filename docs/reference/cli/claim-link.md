---
template: cli.html
title: "rvc claim link"
kicker: "CLI · CLAIM"
---

# rvc claim link

<p class="lead">Link a claim to supporting (or contradicting) evidence, optionally binding a quoted value.</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc claim link [OPTIONS] CLAIM EVIDENCE</div></div>

## Arguments

<div class="params">
<div class="param"><span class="p-name">CLAIM <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">EVIDENCE <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">—</span></div>
</div>

## Options

<div class="params">
<div class="param"><span class="p-name">--metric</span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--value</span><span class="p-type">float</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--scale</span><span class="p-type">float</span><span class="p-help"><span class="p-default">Default: 1.0.</span></span></div>
<div class="param"><span class="p-name">--decimals</span><span class="p-type">int</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--contradicts</span><span class="p-type">flag</span><span class="p-help">—</span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

## Related

<div class="chips">
<a class="chip mono" href="../claim/">rvc claim</a>
<a class="chip mono" href="../claim-add/">rvc claim add</a>
<a class="chip mono" href="../claim-extract/">rvc claim extract</a>
<a class="chip mono" href="../claim-list/">rvc claim list</a>
<a class="chip mono" href="../claim-show/">rvc claim show</a>
</div>

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
