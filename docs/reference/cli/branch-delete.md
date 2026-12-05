---
template: cli.html
title: "rvc branch delete"
kicker: "CLI · BRANCH"
---

# rvc branch delete

<p class="lead">Delete a branch; unmerged branches need --force (history stays recoverable).</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc branch delete [OPTIONS] NAME</div></div>

## Arguments

<div class="params">
<div class="param"><span class="p-name">NAME <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">—</span></div>
</div>

## Options

<div class="params">
<div class="param"><span class="p-name">--force, -D</span><span class="p-type">flag</span><span class="p-help">—</span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

## Related

<div class="chips">
<a class="chip mono" href="../branch/">rvc branch</a>
<a class="chip mono" href="../branch-compare/">rvc branch compare</a>
<a class="chip mono" href="../branch-create/">rvc branch create</a>
<a class="chip mono" href="../branch-list/">rvc branch list</a>
<a class="chip mono" href="../branch-rename/">rvc branch rename</a>
</div>

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
