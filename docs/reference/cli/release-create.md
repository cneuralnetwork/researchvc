---
template: cli.html
title: "rvc release create"
kicker: "CLI · RELEASE"
---

# rvc release create

<p class="lead">Create an immutable release (submission, revision, camera-ready, …) of a commit.</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc release create [OPTIONS] NAME</div></div>

## Arguments

<div class="params">
<div class="param"><span class="p-name">NAME <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">—</span></div>
</div>

## Options

<div class="params">
<div class="param"><span class="p-name">--kind</span><span class="p-type">str</span><span class="p-help"><span class="p-default">Default: submission.</span></span></div>
<div class="param"><span class="p-name">--rev</span><span class="p-type">str</span><span class="p-help"><span class="p-default">Default: HEAD.</span></span></div>
<div class="param"><span class="p-name">-m</span><span class="p-type">str</span><span class="p-help">—</span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

## Example

```console
$ rvc release create acl-submission --kind submission
```

## Related

<div class="chips">
<a class="chip mono" href="../release/">rvc release</a>
<a class="chip mono" href="../release-diff/">rvc release diff</a>
<a class="chip mono" href="../release-list/">rvc release list</a>
<a class="chip mono" href="../release-show/">rvc release show</a>
</div>

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
