---
template: cli.html
title: "rvc audit"
kicker: "CLI · COMMAND"
---

# rvc audit

<p class="lead">Check research integrity: stale numbers, missing evidence, outdated data, leakage, …</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc audit [OPTIONS]</div></div>

## Options

<div class="params">
<div class="param"><span class="p-name">--rev</span><span class="p-type">str</span><span class="p-help">Audit a commit instead of the staged state</span></div>
<div class="param"><span class="p-name">--ai</span><span class="p-type">flag</span><span class="p-help">Add AI-generated observations (needs AI enabled)</span></div>
<div class="param"><span class="p-name">--severity</span><span class="p-type">str</span><span class="p-help">error|warning|info</span></div>
<div class="param"><span class="p-name">--resolve</span><span class="p-type">str</span><span class="p-help">Finding id to mark resolved</span></div>
<div class="param"><span class="p-name">--dismiss</span><span class="p-type">str</span><span class="p-help">Finding id to dismiss</span></div>
<div class="param"><span class="p-name">--note</span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--all</span><span class="p-type">flag</span><span class="p-help">Include resolved/dismissed</span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

## Example

```console
$ rvc audit
$ rvc audit --severity error
$ rvc audit --resolve 5448328f042e --note "fixed in 3f2a"
```

## Related

<div class="chips">
<a class="chip mono" href="../claim-add/">rvc claim add</a>
<a class="chip mono" href="../graph-stale/">rvc graph stale</a>
<a class="chip mono" href="../dataset-add/">rvc dataset add</a>
</div>

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
