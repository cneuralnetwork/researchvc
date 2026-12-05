---
template: cli.html
title: "rvc manuscript diff"
kicker: "CLI · MANUSCRIPT"
---

# rvc manuscript diff

<p class="lead">Section/claim/citation/table/number-level manuscript comparison.</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc manuscript diff [OPTIONS] A [B]</div></div>

## Arguments

<div class="params">
<div class="param"><span class="p-name">A <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">B</span><span class="p-type">str</span><span class="p-help">—</span></div>
</div>

## Options

<div class="params">
<div class="param"><span class="p-name">--manuscript</span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--source</span><span class="p-type">flag</span><span class="p-help">Show raw source diff too</span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

## Example

```console
$ rvc manuscript diff initial-submission revised-submission
```

## Related

<div class="chips">
<a class="chip mono" href="../manuscript/">rvc manuscript</a>
<a class="chip mono" href="../manuscript-add/">rvc manuscript add</a>
<a class="chip mono" href="../manuscript-history/">rvc manuscript history</a>
<a class="chip mono" href="../manuscript-sections/">rvc manuscript sections</a>
</div>

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
