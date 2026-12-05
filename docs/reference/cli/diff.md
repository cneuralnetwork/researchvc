---
template: cli.html
title: "rvc diff"
kicker: "CLI · COMMAND"
---

# rvc diff

<p class="lead">Compare research states. No args: working tree vs index. One arg: rev vs working tree/index.</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc diff [OPTIONS] [A] [B]</div></div>

## Arguments

<div class="params">
<div class="param"><span class="p-name">A</span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">B</span><span class="p-type">str</span><span class="p-help">—</span></div>
</div>

## Options

<div class="params">
<div class="param"><span class="p-name">--semantic</span><span class="p-type">flag</span><span class="p-help">Research-level diff (datasets, runs, claims, …)</span></div>
<div class="param"><span class="p-name">--ai</span><span class="p-type">flag</span><span class="p-help">Add an AI-generated interpretation of the semantic facts</span></div>
<div class="param"><span class="p-name">--cached, --staged</span><span class="p-type">flag</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--stat</span><span class="p-type">flag</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--path, -p</span><span class="p-type">str …</span><span class="p-help">—</span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

## Example

```console
$ rvc diff HEAD~1 HEAD --semantic
$ rvc diff --staged
```

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
