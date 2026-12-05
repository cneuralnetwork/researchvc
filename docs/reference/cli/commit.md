---
template: cli.html
title: "rvc commit"
kicker: "CLI · COMMAND"
---

# rvc commit

<p class="lead">Record the staged research state as an immutable commit.</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc commit [OPTIONS]</div></div>

## Options

<div class="params">
<div class="param"><span class="p-name">--message, -m</span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--suggest</span><span class="p-type">flag</span><span class="p-help">Generate a research-oriented message</span></div>
<div class="param"><span class="p-name">--ai</span><span class="p-type">flag</span><span class="p-help">Let the configured model phrase the suggestion</span></div>
<div class="param"><span class="p-name">--yes, -y</span><span class="p-type">flag</span><span class="p-help">Accept the suggested message without editing</span></div>
<div class="param"><span class="p-name">--all, -a</span><span class="p-type">flag</span><span class="p-help">Stage modifications to tracked files first</span></div>
<div class="param"><span class="p-name">--allow-empty</span><span class="p-type">flag</span><span class="p-help">—</span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

## Example

```console
$ rvc commit -m "Baseline on eval"
$ rvc commit --suggest        # research-oriented message from the staged facts
```

## Related

<div class="chips">
<a class="chip mono" href="../status/">rvc status</a>
<a class="chip mono" href="../log/">rvc log</a>
<a class="chip mono" href="../diff/">rvc diff</a>
</div>

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
