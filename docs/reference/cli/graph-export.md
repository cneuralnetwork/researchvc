---
template: cli.html
title: "rvc graph export"
kicker: "CLI · GRAPH"
---

# rvc graph export

<p class="lead">Export the research graph as JSON, Graphviz DOT or GraphML.</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc graph export [OPTIONS]</div></div>

## Options

<div class="params">
<div class="param"><span class="p-name">--format</span><span class="p-type">str</span><span class="p-help">json | dot | graphml <span class="p-default">Default: json.</span></span></div>
<div class="param"><span class="p-name">--rev</span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--out</span><span class="p-type">Path</span><span class="p-help">—</span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

## Related

<div class="chips">
<a class="chip mono" href="../graph/">rvc graph</a>
<a class="chip mono" href="../graph-ancestors/">rvc graph ancestors</a>
<a class="chip mono" href="../graph-descendants/">rvc graph descendants</a>
<a class="chip mono" href="../graph-impact/">rvc graph impact</a>
<a class="chip mono" href="../graph-orphans/">rvc graph orphans</a>
<a class="chip mono" href="../graph-path/">rvc graph path</a>
<a class="chip mono" href="../graph-review/">rvc graph review</a>
<a class="chip mono" href="../graph-show/">rvc graph show</a>
</div>

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
