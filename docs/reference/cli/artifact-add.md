---
template: cli.html
title: "rvc artifact add"
kicker: "CLI · ARTIFACT"
---

# rvc artifact add

<p class="lead">Register a file as a research artifact (figure, table, model, result, code, config).</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc artifact add [OPTIONS] PATH</div></div>

## Arguments

<div class="params">
<div class="param"><span class="p-name">PATH <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">—</span></div>
</div>

## Options

<div class="params">
<div class="param"><span class="p-name">--kind</span><span class="p-type">str</span><span class="p-help">figure|table|model|result|code|config <span class="p-default">Default: result.</span></span></div>
<div class="param"><span class="p-name">--title</span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--produced-by</span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--label</span><span class="p-type">str</span><span class="p-help">Manuscript label, e.g. tab:main</span></div>
<div class="param"><span class="p-name">--large</span><span class="p-type">flag</span><span class="p-help">—</span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

## Related

<div class="chips">
<a class="chip mono" href="../artifact/">rvc artifact</a>
<a class="chip mono" href="../artifact-add-external/">rvc artifact add-external</a>
<a class="chip mono" href="../artifact-link/">rvc artifact link</a>
<a class="chip mono" href="../artifact-list/">rvc artifact list</a>
</div>

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
