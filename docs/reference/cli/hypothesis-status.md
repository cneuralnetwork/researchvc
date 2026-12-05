---
template: cli.html
title: "rvc hypothesis status"
kicker: "CLI · HYPOTHESIS"
---

# rvc hypothesis status

<p class="lead">Change a hypothesis&#x27; status, keeping the full status history.</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc hypothesis status [OPTIONS] HYPOTHESIS STATUS</div></div>

## Arguments

<div class="params">
<div class="param"><span class="p-name">HYPOTHESIS <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">STATUS <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">proposed | investigating | supported | contradicted | inconclusive | abandoned | superseded</span></div>
</div>

## Options

<div class="params">
<div class="param"><span class="p-name">--reason, -r</span><span class="p-type">str</span><span class="p-help">—</span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

## Example

```console
$ rvc hypothesis status hypothesis:2c1c189c0e abandoned -r "contradicted by 3 seeds"
```

## Related

<div class="chips">
<a class="chip mono" href="../hypothesis/">rvc hypothesis</a>
<a class="chip mono" href="../hypothesis-add/">rvc hypothesis add</a>
<a class="chip mono" href="../hypothesis-link/">rvc hypothesis link</a>
<a class="chip mono" href="../hypothesis-list/">rvc hypothesis list</a>
</div>

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
