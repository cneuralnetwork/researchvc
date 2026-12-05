---
template: cli.html
title: "rvc dataset add-external"
kicker: "CLI · DATASET"
---

# rvc dataset add-external

<p class="lead">Register an external dataset by immutable reference (e.g. a Hugging Face commit).</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc dataset add-external [OPTIONS]</div></div>

## Options

<div class="params">
<div class="param"><span class="p-name">--name <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--uri <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--revision</span><span class="p-type">str</span><span class="p-help">Immutable commit/revision id</span></div>
<div class="param"><span class="p-name">--digest</span><span class="p-type">str</span><span class="p-help">&lt;algo&gt;:&lt;value&gt;</span></div>
<div class="param"><span class="p-name">--records</span><span class="p-type">int</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--license</span><span class="p-type">str</span><span class="p-help">—</span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

## Related

<div class="chips">
<a class="chip mono" href="../dataset/">rvc dataset</a>
<a class="chip mono" href="../dataset-add/">rvc dataset add</a>
<a class="chip mono" href="../dataset-diff/">rvc dataset diff</a>
<a class="chip mono" href="../dataset-list/">rvc dataset list</a>
<a class="chip mono" href="../dataset-overlap/">rvc dataset overlap</a>
<a class="chip mono" href="../dataset-show/">rvc dataset show</a>
</div>

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
