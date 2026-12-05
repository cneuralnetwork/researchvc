---
template: cli.html
title: "rvc release"
kicker: "CLI · COMMAND"
---

# rvc release

<p class="lead">Immutable research releases (submissions, rebuttals, camera-ready).</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc release [OPTIONS] COMMAND [ARGS]…</div></div>

## Options

<div class="params">
<div class="param"><span class="p-name">--name</span><span class="p-type">str</span><span class="p-help">Create a release with this name</span></div>
<div class="param"><span class="p-name">--kind</span><span class="p-type">str</span><span class="p-help">submission | revision | rebuttal | camera-ready | published | preprint | milestone <span class="p-default">Default: submission.</span></span></div>
<div class="param"><span class="p-name">-m</span><span class="p-type">str</span><span class="p-help">—</span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

## Subcommands

<div class="params">
<a class="param param-link" href="../release-create/"><span class="p-name">rvc release create</span><span class="p-type">→</span><span class="p-help">Create an immutable release (submission, revision, camera-ready, …) of a commit.</span></a>
<a class="param param-link" href="../release-diff/"><span class="p-name">rvc release diff</span><span class="p-type">→</span><span class="p-help">What changed between two releases (e.g. submission → revision).</span></a>
<a class="param param-link" href="../release-list/"><span class="p-name">rvc release list</span><span class="p-type">→</span><span class="p-help">List releases.</span></a>
<a class="param param-link" href="../release-show/"><span class="p-name">rvc release show</span><span class="p-type">→</span><span class="p-help">Show everything a release captured.</span></a>
</div>

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
