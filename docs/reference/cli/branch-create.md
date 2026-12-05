---
template: cli.html
title: "rvc branch create"
kicker: "CLI · BRANCH"
---

# rvc branch create

<p class="lead">Create a research branch at a revision (optionally switching to it).</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc branch create [OPTIONS] NAME [START]</div></div>

## Arguments

<div class="params">
<div class="param"><span class="p-name">NAME <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">START</span><span class="p-type">str</span><span class="p-help">—</span></div>
</div>

## Options

<div class="params">
<div class="param"><span class="p-name">--switch, -s</span><span class="p-type">flag</span><span class="p-help">Switch to the new branch</span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

## Example

```console
$ rvc branch create alternative-rewards --switch
```

## Related

<div class="chips">
<a class="chip mono" href="../branch/">rvc branch</a>
<a class="chip mono" href="../branch-compare/">rvc branch compare</a>
<a class="chip mono" href="../branch-delete/">rvc branch delete</a>
<a class="chip mono" href="../branch-list/">rvc branch list</a>
<a class="chip mono" href="../branch-rename/">rvc branch rename</a>
</div>

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
