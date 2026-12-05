---
template: cli.html
title: "rvc log"
kicker: "CLI · COMMAND"
---

# rvc log

<p class="lead">Show commit history.</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc log [OPTIONS] [REV]</div></div>

## Arguments

<div class="params">
<div class="param"><span class="p-name">REV</span><span class="p-type">str</span><span class="p-help">—</span></div>
</div>

## Options

<div class="params">
<div class="param"><span class="p-name">--max-count, -n</span><span class="p-type">int</span><span class="p-help"><span class="p-default">Default: 20.</span></span></div>
<div class="param"><span class="p-name">--oneline</span><span class="p-type">flag</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--first-parent</span><span class="p-type">flag</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--research</span><span class="p-type">flag</span><span class="p-help">Show research objects changed per commit</span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

## Example

```console
$ rvc log --oneline --research
```

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
