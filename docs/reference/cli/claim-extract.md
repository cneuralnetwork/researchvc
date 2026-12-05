---
template: cli.html
title: "rvc claim extract"
kicker: "CLI · CLAIM"
---

# rvc claim extract

<p class="lead">Extract candidate claims from the staged manuscript (heuristic, or model with --ai).</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc claim extract [OPTIONS]</div></div>

## Options

<div class="params">
<div class="param"><span class="p-name">--manuscript</span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--ai</span><span class="p-type">flag</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--accept</span><span class="p-type">flag</span><span class="p-help">Register all new candidates (+suggested evidence as proposed edges)</span></div>
<div class="param"><span class="p-name">--min-confidence</span><span class="p-type">float</span><span class="p-help"><span class="p-default">Default: 0.6.</span></span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

## Example

```console
$ rvc claim extract              # heuristic, offline
$ rvc claim extract --ai --accept # model extraction; links start as 'proposed'
```

## Related

<div class="chips">
<a class="chip mono" href="../claim/">rvc claim</a>
<a class="chip mono" href="../claim-add/">rvc claim add</a>
<a class="chip mono" href="../claim-link/">rvc claim link</a>
<a class="chip mono" href="../claim-list/">rvc claim list</a>
<a class="chip mono" href="../claim-show/">rvc claim show</a>
</div>

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
