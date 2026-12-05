---
template: cli.html
title: "rvc manuscript add"
kicker: "CLI · MANUSCRIPT"
---

# rvc manuscript add

<p class="lead">Register a manuscript (LaTeX, Markdown, notebook, text or PDF) by its root file.</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc manuscript add [OPTIONS] ROOT</div></div>

## Arguments

<div class="params">
<div class="param"><span class="p-name">ROOT <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">—</span></div>
</div>

## Options

<div class="params">
<div class="param"><span class="p-name">--title</span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--venue</span><span class="p-type">str</span><span class="p-help">—</span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

## Example

```console
$ rvc manuscript add paper/main.tex
```

## Related

<div class="chips">
<a class="chip mono" href="../manuscript/">rvc manuscript</a>
<a class="chip mono" href="../manuscript-diff/">rvc manuscript diff</a>
<a class="chip mono" href="../manuscript-history/">rvc manuscript history</a>
<a class="chip mono" href="../manuscript-sections/">rvc manuscript sections</a>
</div>

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
