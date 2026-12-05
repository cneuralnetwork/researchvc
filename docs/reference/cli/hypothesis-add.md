---
template: cli.html
title: "rvc hypothesis add"
kicker: "CLI · HYPOTHESIS"
---

# rvc hypothesis add

<p class="lead">Record a hypothesis (status starts as proposed).</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc hypothesis add [OPTIONS] STATEMENT</div></div>

## Arguments

<div class="params">
<div class="param"><span class="p-name">STATEMENT <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">—</span></div>
</div>

## Options

<div class="params">
<div class="param"><span class="p-name">--title</span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--rationale</span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--status</span><span class="p-type">str</span><span class="p-help"><span class="p-default">Default: proposed.</span></span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

## Example

```console
$ rvc hypothesis add "Reward normalization improves accuracy"
```

## Related

<div class="chips">
<a class="chip mono" href="../hypothesis/">rvc hypothesis</a>
<a class="chip mono" href="../hypothesis-link/">rvc hypothesis link</a>
<a class="chip mono" href="../hypothesis-list/">rvc hypothesis list</a>
<a class="chip mono" href="../hypothesis-status/">rvc hypothesis status</a>
</div>

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
