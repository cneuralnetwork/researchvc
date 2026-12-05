---
template: cli.html
title: "rvc run"
kicker: "CLI · COMMAND"
---

# rvc run

<p class="lead">Run a command as a tracked experiment:  rvc run --name baseline -- python train.py</p>

<div class="usage"><div class="usage-label">USAGE</div><div class="usage-line"><span class="prompt">$</span> rvc run [OPTIONS] -- COMMAND…</div></div>

## Options

<div class="params">
<div class="param"><span class="p-name">--name, -n</span><span class="p-type">str</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--output, -o</span><span class="p-type">str …</span><span class="p-help">Output path/glob to capture</span></div>
<div class="param"><span class="p-name">--input, -i</span><span class="p-type">str …</span><span class="p-help">Input file used by the run</span></div>
<div class="param"><span class="p-name">--dataset, -d</span><span class="p-type">str …</span><span class="p-help">Registered dataset name/id used</span></div>
<div class="param"><span class="p-name">--config, -c</span><span class="p-type">str …</span><span class="p-help">Config file to record</span></div>
<div class="param"><span class="p-name">--hypothesis</span><span class="p-type">str</span><span class="p-help">Hypothesis this run tests</span></div>
<div class="param"><span class="p-name">--group, -g</span><span class="p-type">str</span><span class="p-help">Group repeated runs (e.g. seeds)</span></div>
<div class="param"><span class="p-name">--tag</span><span class="p-type">str …</span><span class="p-help">—</span></div>
<div class="param"><span class="p-name">--metrics-file</span><span class="p-type">str</span><span class="p-help">JSON file with final metrics</span></div>
<div class="param"><span class="p-name">--no-packages</span><span class="p-type">flag</span><span class="p-help">Skip installed-package capture</span></div>
<div class="param"><span class="p-name">--timeout</span><span class="p-type">float</span><span class="p-help">—</span></div>
</div>

<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>

## Example

```console
$ rvc run --name baseline -d eval -- python train.py
$ rvc run --name sweep -g lr-sweep --config configs/base.json -- python train.py --lr 3e-4
```

## Related

<div class="chips">
<a class="chip mono" href="../experiments/">rvc experiments</a>
<a class="chip mono" href="../reproduce/">rvc reproduce</a>
<a class="chip mono" href="../commit/">rvc commit</a>
</div>

<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>
