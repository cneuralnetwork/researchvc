---
template: cli.html
title: "rvc release diff"
kicker: "CLI · RELEASE"
---

# rvc release diff

<p class="lead">What changed between two releases (e.g. submission → revision).</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc release diff [OPTIONS] A B</div></div>

## Arguments

<div class="params">
<div class="param"><span class="p-name">A <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">B <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">—</span></div>
</div>

## Options

<div class="params">
<div class="param"><span class="p-name">--report</span><span class="p-type">Path</span><span class="p-help">Write a Markdown revision report</span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

## Example

```console
$ rvc release diff initial-submission revised-submission --report revision.md
```

## Related

<div class="chips">
<a class="chip mono" href="../release/">rvc release</a>
<a class="chip mono" href="../release-create/">rvc release create</a>
<a class="chip mono" href="../release-list/">rvc release list</a>
<a class="chip mono" href="../release-show/">rvc release show</a>
</div>

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
