---
template: cli.html
title: "rvc remote add"
kicker: "CLI · REMOTE"
---

# rvc remote add

<p class="lead">Add a remote server to sync with.</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc remote add [OPTIONS] NAME URL</div></div>

## Arguments

<div class="params">
<div class="param"><span class="p-name">NAME <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">URL <span class="req">required</span></span><span class="p-type">str</span><span class="p-help">—</span></div>
</div>

## Example

```console
$ rvc remote add origin https://rvc.example.org/api/v1/sync/lab/study
```

## Related

<div class="chips">
<a class="chip mono" href="../remote/">rvc remote</a>
<a class="chip mono" href="../remote-remove/">rvc remote remove</a>
</div>

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
