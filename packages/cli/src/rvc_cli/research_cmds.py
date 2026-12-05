"""Research-specific CLI commands."""

from __future__ import annotations

import json
import statistics
import sys
import time
from pathlib import Path

import typer
from rich.table import Table

from rvc_core import research as R
from rvc_core.datasets import (
    diff_dataset_versions,
    register_dataset,
    register_external_dataset,
    split_overlap,
)
from rvc_core.errors import ObjectNotFound, ValidationError
from rvc_core.releases import (
    RELEASE_KINDS,
    create_release,
    get_release,
    list_releases,
    quote_cmd,
    reproducibility_report,
    rerun,
)
from rvc_core.runs import RunBuffer, execute_run, finalize_run, recover_orphans

from .main import app, repo
from .output import console, emit, handle, short


def _table(title: str, cols: list[str], rows: list[list]) -> None:
    t = Table(title=title, show_lines=False, header_style="bold")
    for c in cols:
        t.add_column(c, overflow="fold")
    for r in rows:
        t.add_row(*[str(x) if x is not None else "-" for x in r])
    console.print(t)


# =============================================================================== run / experiments


@app.command(context_settings={"allow_extra_args": True, "ignore_unknown_options": True})
@handle
def run(ctx: typer.Context, name: str = typer.Option(None, "--name", "-n"),
        output: list[str] = typer.Option(None, "--output", "-o", help="Output path/glob to capture"),
        input_: list[str] = typer.Option(None, "--input", "-i", help="Input file used by the run"),
        dataset: list[str] = typer.Option(None, "--dataset", "-d", help="Registered dataset name/id used"),
        config: list[str] = typer.Option(None, "--config", "-c", help="Config file to record"),
        hypothesis: str = typer.Option(None, "--hypothesis", help="Hypothesis this run tests"),
        group: str = typer.Option(None, "--group", "-g", help="Group repeated runs (e.g. seeds)"),
        tag: list[str] = typer.Option(None, "--tag"),
        metrics_file: str = typer.Option(None, "--metrics-file", help="JSON file with final metrics"),
        no_packages: bool = typer.Option(False, "--no-packages", help="Skip installed-package capture"),
        timeout: float = typer.Option(None, "--timeout")):
    """Run a command as a tracked experiment:  rvc run --name baseline -- python train.py"""
    argv = list(ctx.args)
    if argv and argv[0] == "--":
        argv = argv[1:]
    if not argv:
        raise ValidationError("no command given", hint="rvc run --name NAME -- python train.py ...")
    r = repo()
    res = execute_run(r, argv, name=name or Path(argv[-1] if len(argv) > 1 else argv[0]).stem, outputs=output,
                      inputs=input_, datasets=dataset, config_files=config, hypothesis=hypothesis, group=group,
                      tags=tag, metrics_file=metrics_file, capture_packages=not no_packages, timeout=timeout,
                      echo=not __import__("rvc_cli.output", fromlist=["is_json"]).is_json())
    node = r.entity_head(res["run"])
    res["metrics"] = {k: v.get("last") for k, v in (node["data"].get("metrics") or {}).items()} if node else {}
    res["limitations"] = node["data"].get("limitations", []) if node else []

    def human(d):
        color = "green" if d["status"] == "succeeded" else "red"
        console.print(f"\n[{color}]run {d['status']}[/] {d['run']} (exit {d['exit_code']}, {d['wall_seconds']}s)")
        for k, v in list(d["metrics"].items())[:12]:
            console.print(f"  {k} = {v}")
        if d["outputs"]:
            console.print(f"  outputs: {', '.join(d['outputs'][:10])}")
        for lim in d["limitations"]:
            console.print(f"  [yellow]limitation:[/] {lim}")
        console.print("[dim]staged — record it with `rvc commit`[/]")

    emit(res, human)
    if res["status"] != "succeeded":
        raise typer.Exit(1)


exp_app = typer.Typer(help="Inspect, compare, import and recover experiment runs.", invoke_without_command=True)
app.add_typer(exp_app, name="experiments")


@exp_app.callback()
def exp_default(ctx: typer.Context):
    if ctx.invoked_subcommand is None:
        exp_list(None, None, None)


@exp_app.command("list")
@handle
def exp_list(status: str = typer.Option(None), group: str = typer.Option(None), rev: str = typer.Option(None)):
    """List runs with status, group and final metrics."""
    r = repo()
    runs = r.find_entities("run", rev)
    rows = []
    for n in runs:
        d = n.data
        if status and d.get("status") != status:
            continue
        if group and d.get("group") != group:
            continue
        rows.append({"id": n.id, "name": d.get("name"), "status": d.get("status"), "group": d.get("group"),
                     "started_at": d.get("started_at"), "metrics": {k: v.get("last") for k, v in (d.get("metrics") or {}).items()},
                     "seeds": d.get("seeds")})
    emit(rows, lambda rs: _table(f"{len(rs)} run(s)", ["id", "name", "status", "group", "metrics", "started"],
                                 [[x["id"], x["name"], x["status"], x["group"],
                                   ", ".join(f"{k}={v:.4g}" for k, v in list(x["metrics"].items())[:4]
                                             if isinstance(v, (int, float))), x["started_at"]] for x in rs]))


@exp_app.command("show")
@handle
def exp_show(run_id: str, logs: bool = typer.Option(False, "--logs")):
    """Show everything recorded for a run (use --logs for stdout/stderr)."""
    r = repo()
    eid = r.resolve_entity(run_id, "run")
    d = r.entity_head(eid)["data"]
    out = {"id": eid, **d}
    if logs:
        for k in ("stdout_blob", "stderr_blob"):
            if d.get(k):
                out[k.replace("_blob", "")] = r.store.get_bytes(d[k]).decode("utf-8", "replace")
    emit(out)


@exp_app.command("compare")
@handle
def exp_compare(runs: list[str] = typer.Argument(..., help="Run ids, or group names prefixed with 'group:'")):
    """Side-by-side configs, metrics, datasets, environment and seeds; group stats (mean ± sd)."""
    r = repo()
    g = r.load_graph()
    ids: list[str] = []
    for x in runs:
        if x.startswith("group:"):
            ids += [n.id for n in g.nodes.values() if n.type == "run" and n.data.get("group") == x[6:]]
        else:
            ids.append(r.resolve_entity(x, "run"))
    nodes = [g.nodes[i] for i in ids]
    from rvc_core.diff import flatten

    cfgs = {n.id: flatten(n.data.get("config") or {}) for n in nodes}
    keys = sorted({k for c in cfgs.values() for k in c})
    config_diff = {k: {n.id: cfgs[n.id].get(k) for n in nodes} for k in keys
                   if len({json.dumps(cfgs[n.id].get(k), sort_keys=True, default=str) for n in nodes}) > 1}
    metrics = sorted({m for n in nodes for m in (n.data.get("metrics") or {})})
    mtable = {m: {n.id: (n.data.get("metrics") or {}).get(m, {}).get("last") for n in nodes} for m in metrics}
    groups: dict[str, list] = {}
    for n in nodes:
        groups.setdefault(n.data.get("group") or n.data.get("name"), []).append(n)
    gstats = {}
    for gname, ns in groups.items():
        gstats[gname] = {}
        for m in metrics:
            vals = [(x.data.get("metrics") or {}).get(m, {}).get("last") for x in ns]
            vals = [v for v in vals if isinstance(v, (int, float))]
            if vals:
                gstats[gname][m] = {"n": len(vals), "mean": statistics.fmean(vals),
                                    "std": statistics.stdev(vals) if len(vals) > 1 else None}
    datasets = {n.id: [{"dataset": e.target, "version": e.target_version} for e in g.out_edges(n.id, {"USES"})]
                for n in nodes}
    env = {n.id: {"python": (n.data.get("environment") or {}).get("python"),
                  "git": (n.data.get("git") or {}).get("commit"), "dirty": (n.data.get("git") or {}).get("dirty"),
                  "gpu": [x.get("name") for x in ((n.data.get("gpu") or {}).get("gpus") or [])],
                  "seeds": n.data.get("seeds"), "wall_s": (n.data.get("resources") or {}).get("wall_seconds")}
           for n in nodes}
    out = {"runs": ids, "config_differences": config_diff, "metrics": mtable, "group_stats": gstats,
           "datasets": datasets, "environment": env,
           "note": "Means and standard deviations are descriptive; no significance test was performed."}

    def human(d):
        _table("Metrics", ["metric", *[short(i.split(':', 1)[1], 18) for i in ids]],
               [[m, *[f"{v:.4g}" if isinstance(v, (int, float)) else "-" for v in d["metrics"][m].values()]]
                for m in metrics])
        if any(len(v) > 0 for v in gstats.values()):
            _table("Groups (mean ± sd)", ["group", "metric", "n", "mean", "sd"],
                   [[gname, m, s["n"], f"{s['mean']:.4g}", f"{s['std']:.3g}" if s["std"] is not None else "-"]
                    for gname, ms in gstats.items() for m, s in ms.items()])
        if config_diff:
            _table("Config differences", ["key", *[short(i.split(':', 1)[1], 18) for i in ids]],
                   [[k, *[json.dumps(v, default=str) for v in vals.values()]] for k, vals in config_diff.items()])
        _table("Environment", ["run", "python", "git", "seeds", "datasets"],
               [[i, e["python"], short(e["git"], 8) + ("*" if e["dirty"] else ""), json.dumps(e["seeds"]),
                 ", ".join(f"{x['dataset']}@{short(x['version'], 8)}" for x in d["datasets"][i])] for i, e in d["environment"].items()])
        console.print(f"[dim]{d['note']}[/]")

    emit(out, human)


@exp_app.command("recover")
@handle
def exp_recover():
    """Finalize run buffers left by crashed processes as 'interrupted'."""
    ids = recover_orphans(repo())
    emit({"recovered": ids}, lambda d: console.print(f"recovered {len(ids)} run(s)"))


@exp_app.command("import")
@handle
def exp_import(path: Path, status: str = typer.Option(None)):
    """Import offline SDK buffers (directories containing events.jsonl)."""
    r = repo()
    dirs = [path] if (path / "events.jsonl").exists() else [p for p in path.iterdir() if (p / "events.jsonl").exists()]
    out = []
    for d in dirs:
        meta = json.loads((d / "meta.json").read_text()) if (d / "meta.json").exists() else {}
        buf = RunBuffer.create(r, meta.get("name") or d.name)
        (buf.path / "events.jsonl").write_text((d / "events.jsonl").read_text())
        buf.write_meta({"started_at": meta.get("started_at"), "imported_from": str(d)})
        st = status or ("succeeded" if meta.get("status") in (None, "running", "succeeded") else meta["status"])
        out.append(finalize_run(r, buf, status=st, error=meta.get("error")))
    emit({"imported": out}, lambda x: console.print(f"imported {len(out)} run(s)"))


# =============================================================================== datasets / artifacts

ds_app = typer.Typer(help="Version datasets and inspect their differences.", invoke_without_command=True)
app.add_typer(ds_app, name="dataset")


@ds_app.callback()
def ds_default(ctx: typer.Context):
    if ctx.invoked_subcommand is None:
        ds_list(None)


@ds_app.command("add")
@handle
def ds_add(paths: list[str], name: str = typer.Option(..., "--name", "-n"),
           key: str = typer.Option(None, "--key", help="Stable record id field"),
           label: str = typer.Option(None, "--label", help="Label field for distribution stats"),
           split: str = typer.Option(None, "--split"), source: str = typer.Option(None, "--source"),
           license_: str = typer.Option(None, "--license"), description: str = typer.Option("", "--description"),
           derived_from: str = typer.Option(None, "--derived-from"), large: bool = typer.Option(False, "--large")):
    """Register a new dataset version from local files."""
    r = repo()
    eid, vid = register_dataset(r, paths, name=name, key=key, label=label, split=split, source=source,
                                license=license_, description=description, derived_from=derived_from,
                                allow_large=large)
    d = r.get(vid, "entity")["data"]
    from rvc_intel.impact import impact

    imp = impact(r, eid) if d["version_number"] > 1 else None
    out = {"dataset": eid, "version": vid, "version_label": d["version_label"], "records": d["records"],
           "splits": d["splits"], "impact": imp}

    def human(x):
        console.print(f"registered {name} {x['version_label']} ({x['records']} records, splits {x['splits']}) → {eid}")
        if x["impact"]:
            console.print("\nPotential downstream impact:")
            for s in x["impact"]["summary"]:
                console.print(f"  - {s}")
            console.print(f"[dim]{x['impact']['note']}[/]")

    emit(out, human)


@ds_app.command("add-external")
@handle
def ds_add_external(name: str = typer.Option(..., "--name"), uri: str = typer.Option(..., "--uri"),
                    revision: str = typer.Option(None, "--revision", help="Immutable commit/revision id"),
                    digest: str = typer.Option(None, "--digest", help="<algo>:<value>"),
                    records: int = typer.Option(None), license_: str = typer.Option(None, "--license")):
    """Register an external dataset by immutable reference (e.g. a Hugging Face commit)."""
    eid, vid = register_external_dataset(repo(), name=name, uri=uri, revision=revision, digest=digest,
                                         records=records, license=license_)
    d = repo().get(vid, "entity")["data"]
    emit({"dataset": eid, "version": vid, "immutable": d["immutable"], "limitations": d["limitations"]},
         lambda x: console.print(f"registered external {name} → {eid}" +
                                 ("" if x["immutable"] else "\n[yellow]warning:[/] " + x["limitations"][0])))


@ds_app.command("list")
@handle
def ds_list(rev: str = typer.Option(None)):
    """List datasets with their current version, record count and splits."""
    r = repo()
    rows = [{"id": n.id, "name": n.data.get("name"), "version": n.data.get("version_label"),
             "records": n.data.get("records"), "splits": n.data.get("splits"), "kind": n.data.get("kind")}
            for n in r.find_entities("dataset", rev)]
    emit(rows, lambda rs: _table("Datasets", ["id", "name", "version", "records", "splits"],
                                 [[x["id"], x["name"], x["version"], x["records"], json.dumps(x["splits"])] for x in rs]))


@ds_app.command("show")
@handle
def ds_show(dataset: str):
    """Show a dataset's current version and its version history."""
    r = repo()
    eid = r.resolve_entity(dataset, "dataset")
    hist = r.entity_history(eid)
    emit({"id": eid, "current": hist[0]["data"], "versions": [{"version_id": h["version_id"],
          "label": h["data"].get("version_label"), "records": h["data"].get("records"), "created_at": h["created_at"]}
          for h in hist]})


@ds_app.command("diff")
@handle
def ds_diff(dataset: str, old: str = typer.Argument(None, help="Version label (v1) or version id"),
            new: str = typer.Argument(None)):
    """Semantic dataset diff (records added/removed/modified, schema, labels, splits)."""
    r = repo()
    eid = r.resolve_entity(dataset, "dataset")
    hist = r.entity_history(eid)
    if len(hist) < 2 and not old:
        raise ValidationError("dataset has a single version")

    def pick(lbl, default):
        if lbl is None:
            return default
        for h in hist:
            if h["data"].get("version_label") == lbl or h["version_id"].startswith(lbl):
                return h["version_id"]
        raise ObjectNotFound(f"version {lbl} not found")

    b = pick(new, hist[0]["version_id"])
    a = pick(old, hist[1]["version_id"] if len(hist) > 1 else hist[0]["version_id"])
    d = diff_dataset_versions(r, a, b)
    emit(d)


@ds_app.command("overlap")
@handle
def ds_overlap(dataset: str):
    """Detect identical examples shared between splits (potential leakage)."""
    r = repo()
    eid = r.resolve_entity(dataset, "dataset")
    emit(split_overlap(r, r.index.entity_version(eid)))


art_app = typer.Typer(help="Register and link research artifacts (figures, tables, models, results, code).")
app.add_typer(art_app, name="artifact")


@art_app.command("add")
@handle
def art_add(path: str, kind: str = typer.Option("result", "--kind", help="figure|table|model|result|code|config"),
            title: str = typer.Option(None), produced_by: str = typer.Option(None, "--produced-by"),
            label: str = typer.Option(None, "--label", help="Manuscript label, e.g. tab:main"),
            large: bool = typer.Option(False, "--large")):
    """Register a file as a research artifact (figure, table, model, result, code, config)."""
    r = repo()
    if kind not in ("figure", "table", "model", "result", "code", "config", "preprocessing"):
        raise ValidationError("unsupported kind")
    rel = r.rel(path)
    r.add([rel], allow_large=large, force=True)
    e = r.index.get(rel)
    if not e:
        raise ValidationError(f"{path} could not be tracked (too large? use --large or add-external)")
    data = {"title": title or Path(rel).name, "path": rel, "blob": e.blob, "size": e.size}
    if label:
        data["label"] = label
    existing = [eid for eid, (t, vid) in r.index.entities().items()
                if t == kind and r.get(vid, "entity")["data"].get("path") == rel]
    eid, vid = r.stage_entity(kind, data, entity_id=existing[0] if existing else None,
                              slug=None if existing else (label or Path(rel).stem))
    if produced_by:
        r.stage_edge("PRODUCED_BY", eid, r.resolve_entity(produced_by))
    emit({"artifact": eid, "version": vid}, lambda d: console.print(f"registered {kind} {eid}"))


@art_app.command("add-external")
@handle
def art_add_external(path: str, uri: str = typer.Option(...), digest: str = typer.Option(..., help="<algo>:<value>"),
                     kind: str = typer.Option("model"), size: int = typer.Option(None)):
    """Track a large artifact (checkpoint, dataset shard) by URI + immutable digest without storing bytes."""
    r = repo()
    r.add_external(path, uri, digest, size)
    eid, _ = r.stage_entity(kind, {"title": Path(path).name, "path": r.rel(path) if not path.startswith("/") else path,
                                   "uri": uri, "digest": digest, "size": size, "external": True}, slug=Path(path).stem)
    emit({"artifact": eid}, lambda d: console.print(f"tracked external {path} → {uri} ({digest})"))


@art_app.command("list")
@handle
def art_list(kind: str = typer.Option(None)):
    """List registered artifacts, optionally of one kind."""
    r = repo()
    kinds = [kind] if kind else ["figure", "table", "model", "result", "code", "config"]
    rows = [{"id": n.id, "kind": n.type, "title": n.title, "path": n.data.get("path")}
            for k in kinds for n in r.find_entities(k)]
    emit(rows, lambda rs: _table("Artifacts", ["id", "kind", "title", "path"],
                                 [[x["id"], x["kind"], x["title"], x["path"]] for x in rs]))


@art_app.command("link")
@handle
def art_link(source: str, edge_type: str, target: str, note: str = typer.Option("")):
    """Declare a typed relationship:  rvc artifact link table:tab-main PRODUCED_BY run:baseline-1a2b"""
    r = repo()
    eid = r.stage_edge(edge_type.upper(), r.resolve_entity(source), r.resolve_entity(target), note=note)
    emit({"edge": eid}, lambda d: console.print(f"linked {source} {edge_type.upper()} {target}"))


# =============================================================================== hypotheses / claims / notes / decisions

hyp_app = typer.Typer(help="Track hypotheses and their evolving status.", invoke_without_command=True)
app.add_typer(hyp_app, name="hypothesis")


@hyp_app.callback()
def hyp_default(ctx: typer.Context):
    if ctx.invoked_subcommand is None:
        hyp_list(None)


@hyp_app.command("add")
@handle
def hyp_add(statement: str, title: str = typer.Option(None), rationale: str = typer.Option(""),
            status: str = typer.Option("proposed")):
    """Record a hypothesis (status starts as proposed)."""
    eid = R.add_hypothesis(repo(), statement, title=title, rationale=rationale, status=status)
    emit({"hypothesis": eid}, lambda d: console.print(f"added hypothesis {eid}"))


@hyp_app.command("list")
@handle
def hyp_list(status: str = typer.Option(None)):
    """List hypotheses with their status and number of linked runs."""
    r = repo()
    g = r.load_graph()
    rows = []
    for n in r.find_entities("hypothesis"):
        if status and n.data.get("status") != status:
            continue
        tests = [e.source for e in g.in_edges(n.id, {"TESTS", "SUPPORTS", "CONTRADICTS"})]
        rows.append({"id": n.id, "status": n.data.get("status"), "statement": n.data.get("statement"),
                     "experiments": len(tests)})
    emit(rows, lambda rs: _table("Hypotheses", ["id", "status", "runs", "statement"],
                                 [[x["id"], x["status"], x["experiments"], x["statement"]] for x in rs]))


@hyp_app.command("status")
@handle
def hyp_status(hypothesis: str, status: str = typer.Argument(..., help=" | ".join(R.HYPOTHESIS_STATES)),
               reason: str = typer.Option("", "--reason", "-r")):
    """Change a hypothesis' status, keeping the full status history."""
    r = repo()
    eid = r.resolve_entity(hypothesis, "hypothesis")
    R.set_hypothesis_status(r, eid, status, reason)
    emit({"hypothesis": eid, "status": status}, lambda d: console.print(f"{eid} → {status}"))


@hyp_app.command("link")
@handle
def hyp_link(hypothesis: str, run_id: str, outcome: str = typer.Option("tests", help="tests|supports|contradicts")):
    """Link a run to a hypothesis as a test, support or contradiction."""
    r = repo()
    R.link_run_to_hypothesis(r, r.resolve_entity(run_id, "run"), r.resolve_entity(hypothesis, "hypothesis"), outcome)
    emit({"linked": True}, lambda d: console.print(f"linked {run_id} ({outcome}) → {hypothesis}"))


claim_app = typer.Typer(help="Scientific claim registry with evidence links.", invoke_without_command=True)
app.add_typer(claim_app, name="claim")


@claim_app.callback()
def claim_default(ctx: typer.Context):
    if ctx.invoked_subcommand is None:
        claim_list(None, None)


@claim_app.command("add")
@handle
def claim_add(text: str, category: str = typer.Option("other", "--category"),
              source: str = typer.Option(None, "--source", help="path:line in the manuscript"),
              evidence: str = typer.Option(None, "--evidence", help="run/result id supporting it"),
              metric: str = typer.Option(None, "--metric"), value: float = typer.Option(None, "--value",
                                                                                         help="Number as written"),
              scale: float = typer.Option(None, "--scale", help="100 if the text shows a percentage of a 0–1 metric")):
    """Register a scientific claim, optionally binding its number to the run and metric that produced it."""
    r = repo()
    src = {}
    if source:
        p, _, line = source.partition(":")
        src = {"path": r.rel(p), "line": int(line) if line.isdigit() else None, "quote": text}
    cid = R.add_claim(r, text, category=category, source=src)
    if evidence:
        ev = r.resolve_entity(evidence)
        dec = None
        if value is not None:
            nums = [n for n in R.extract_numbers(text) if n["value"] == value]
            dec = nums[0]["decimals"] if nums else None
            if scale is None and metric:
                from rvc_intel.claims import _matches

                g = r.load_graph()
                mval = (g.nodes[ev].data.get("metrics") or {}).get(metric, {}).get("last") \
                    if g.nodes[ev].type == "run" else (g.nodes[ev].data.get("values") or {}).get(metric)
                if isinstance(mval, (int, float)):
                    ok, sc = _matches({"value": value, "decimals": dec or 0}, mval)
                    # no exact match: infer a percentage scale for 0–1 metrics quoted as percentages
                    scale = sc if ok else (100 if abs(mval) <= 1 < abs(value) else 1)
        R.link_evidence(r, cid, ev, metric=metric, quoted_value=value, scale=scale or 1, decimals=dec)
    emit({"claim": cid}, lambda d: console.print(f"registered claim {cid}"))


@claim_app.command("list")
@handle
def claim_list(category: str = typer.Option(None), evidence: str = typer.Option(None, help="none|supported|contradicted")):
    """List claims with their category, evidence status and source location."""
    r = repo()
    g = r.load_graph()
    rows = []
    for n in r.find_entities("claim"):
        ev = g.evidence_for(n.id)
        st = "contradicted" if ev["contradicts"] else ("supported" if ev["supports"] else "none")
        if category and n.data.get("category") != category:
            continue
        if evidence and st != evidence:
            continue
        src = n.data.get("source") or {}
        rows.append({"id": n.id, "category": n.data.get("category"), "status": n.data.get("status"), "evidence": st,
                     "text": n.data.get("text"), "source": f"{src.get('path')}:{src.get('line')}" if src.get("path") else None})
    emit(rows, lambda rs: _table("Claims", ["id", "category", "evidence", "source", "text"],
                                 [[x["id"], x["category"], x["evidence"], x["source"], x["text"][:90]] for x in rs]))


@claim_app.command("show")
@handle
def claim_show(claim: str):
    """Claim with its full evidence chain."""
    r = repo()
    cid = r.resolve_entity(claim, "claim")
    g = r.load_graph()
    n = g.nodes[cid]
    chain = []
    for e in g.evidence_for(cid)["supports"] + g.evidence_for(cid)["contradicts"]:
        src = g.nodes.get(e.source)
        anc = [{"id": a, "type": g.nodes[a].type, "via": via.type} for a, _, via in g.ancestors(e.source) if a in g.nodes]
        chain.append({"relation": e.type, "evidence": e.source, "type": src.type if src else None,
                      "origin": e.payload["origin"], "review": e.payload["review_status"],
                      "pinned_version": e.source_version, "current": src.version_id == e.source_version if src else None,
                      "details": e.payload["evidence"], "upstream": anc})
    emit({"claim": cid, "data": n.data, "history": len(r.entity_history(cid)), "evidence": chain})


@claim_app.command("link")
@handle
def claim_link(claim: str, evidence: str, metric: str = typer.Option(None), value: float = typer.Option(None),
               scale: float = typer.Option(1.0), decimals: int = typer.Option(None),
               contradicts: bool = typer.Option(False, "--contradicts")):
    """Link a claim to supporting (or contradicting) evidence, optionally binding a quoted value."""
    r = repo()
    R.link_evidence(r, r.resolve_entity(claim, "claim"), r.resolve_entity(evidence),
                    relation="contradicts" if contradicts else "supports", metric=metric, quoted_value=value,
                    scale=scale, decimals=decimals)
    emit({"linked": True}, lambda d: console.print("evidence linked"))


@claim_app.command("extract")
@handle
def claim_extract(manuscript: str = typer.Option(None), ai: bool = typer.Option(False, "--ai"),
                  accept: bool = typer.Option(False, "--accept", help="Register all new candidates (+suggested evidence as proposed edges)"),
                  min_conf: float = typer.Option(0.6, "--min-confidence")):
    """Extract candidate claims from the staged manuscript (heuristic, or model with --ai)."""
    from rvc_intel.claims import extract_claims, suggest_evidence
    from rvc_intel.providers import gateway_for_repo
    from rvc_intel.state import ResearchState

    r = repo()
    gw = gateway_for_repo(r) if ai else None
    cands = [c for c in extract_claims(r, manuscript, use_model=ai, gw=gw) if c["confidence"] >= min_conf]
    st = ResearchState.load(r, None)
    for c in cands:
        c["suggested_evidence"] = suggest_evidence(st, c["text"], limit=3)
    accepted = []
    if accept:
        for c in cands:
            if c["already_registered"]:
                continue
            cid = R.add_claim(r, c["text"], category=c["category"], source=c["source"],
                              origin="extracted", extraction={"extractor": c["extractor"], "model": c["model"],
                                                              "prompt_version": c["prompt_version"],
                                                              "confidence": c["confidence"]})
            for s in c["suggested_evidence"][:1]:
                R.link_evidence(r, cid, s["entity"], metric=s["metric"], origin="inferred",
                                confidence=s["confidence"], created_by="heuristic", note=s["reason"])
            accepted.append(cid)

    def human(d):
        for c in d["candidates"]:
            mark = "[dim](registered)[/] " if c["already_registered"] else ""
            console.print(f"{mark}[cyan]{c['category']}[/] {c['confidence']:.2f} {c['source']['path']}:{c['source']['line']}"
                          f" [dim]{c['extractor']}[/]\n   {c['text']}")
            for s in c["suggested_evidence"]:
                console.print(f"   [green]↳ suggested evidence[/] {s['entity']} {s['metric']} ({s['reason']})")
        if d["accepted"]:
            console.print(f"\nregistered {len(d['accepted'])} claim(s); inferred evidence links are 'proposed' — "
                          "review with `rvc graph review`")

    emit({"candidates": cands, "accepted": accepted}, human)


note_app = typer.Typer(help="Research notes.", invoke_without_command=True)
app.add_typer(note_app, name="note")


@note_app.callback()
def note_default(ctx: typer.Context):
    if ctx.invoked_subcommand is None:
        r = repo()
        rows = [{"id": n.id, "title": n.data.get("title"), "tags": n.data.get("tags"), "at": n.payload["created_at"]}
                for n in r.find_entities("note")]
        emit(rows, lambda rs: _table("Notes", ["id", "title", "tags", "created"],
                                     [[x["id"], x["title"], ",".join(x["tags"]), x["at"]] for x in rs]))


@note_app.command("add")
@handle
def note_add(body: str, title: str = typer.Option(None), tag: list[str] = typer.Option(None, "--tag"),
             about: list[str] = typer.Option(None, "--about")):
    """Add a research note, optionally about specific entities."""
    r = repo()
    eid = R.add_note(r, body, title=title, tags=tag, about=[r.resolve_entity(a) for a in about or []])
    emit({"note": eid}, lambda d: console.print(f"added note {eid}"))


dec_app = typer.Typer(help="Research decisions and the decision timeline.", invoke_without_command=True)
app.add_typer(dec_app, name="decision")


@dec_app.callback()
def dec_default(ctx: typer.Context):
    if ctx.invoked_subcommand is None:
        r = repo()
        rows = [{"id": n.id, "title": n.data.get("title"), "status": n.data.get("status"), "at": n.data.get("decided_at")}
                for n in r.find_entities("decision")]
        emit(rows, lambda rs: _table("Decisions", ["id", "status", "decided", "title"],
                                     [[x["id"], x["status"], x["at"], x["title"]] for x in rs]))


@dec_app.command("add")
@handle
def dec_add(title: str, context: str = typer.Option(""), alternative: list[str] = typer.Option(None, "--alternative"),
            rationale: str = typer.Option(""), evidence: list[str] = typer.Option(None, "--evidence"),
            supersedes: str = typer.Option(None), status: str = typer.Option("accepted")):
    """Record a research decision with context, alternatives and rationale."""
    r = repo()
    eid = R.add_decision(r, title, context=context, alternatives=alternative, rationale=rationale,
                         evidence=[r.resolve_entity(e) for e in evidence or []],
                         supersedes=r.resolve_entity(supersedes, "decision") if supersedes else None, status=status)
    emit({"decision": eid}, lambda d: console.print(f"recorded decision {eid}"))


@dec_app.command("timeline")
@handle
def dec_timeline(rev: str = typer.Option(None)):
    """Intellectual history: hypotheses, decisions, claims, reviews over time."""
    ev = R.timeline(repo(), rev)
    emit(ev, lambda rs: _table("Research timeline", ["when", "type", "entity", "v", "status", "title"],
                               [[x["at"], x["type"], x["entity"], x["version"], x["status"], (x["title"] or "")[:70]]
                                for x in rs]))


# =============================================================================== reviews / releases

rev_app = typer.Typer(help="Reviewer comments and rebuttal responses.", invoke_without_command=True)
app.add_typer(rev_app, name="review")


@rev_app.callback()
def rev_default(ctx: typer.Context):
    if ctx.invoked_subcommand is None:
        r = repo()
        g = r.load_graph()
        rows = []
        for n in r.find_entities("review_comment"):
            resp = [e.source for e in g.in_edges(n.id, {"RESPONDS_TO"})]
            rows.append({"id": n.id, "reviewer": n.data.get("reviewer"), "status": n.data.get("status"),
                         "release": n.data.get("release"), "text": n.data.get("text"), "responses": resp})
        emit(rows, lambda rs: _table("Reviewer comments", ["id", "reviewer", "status", "responses", "text"],
                                     [[x["id"], x["reviewer"], x["status"], len(x["responses"]), x["text"][:80]] for x in rs]))


@rev_app.command("add")
@handle
def rev_add(text: str, reviewer: str = typer.Option(..., "--reviewer"), release: str = typer.Option(None),
            section: str = typer.Option(None), about: list[str] = typer.Option(None, "--about"),
            severity: str = typer.Option("major")):
    """Record a reviewer comment on a submission."""
    r = repo()
    eid = R.add_review_comment(r, text, reviewer=reviewer, release=release, section=section, severity=severity,
                               about=[r.resolve_entity(a) for a in about or []])
    emit({"comment": eid}, lambda d: console.print(f"recorded reviewer comment {eid}"))


@rev_app.command("respond")
@handle
def rev_respond(comment: str, text: str, status: str = typer.Option("addressed"),
                change: list[str] = typer.Option(None, "--change", help="Entity changed in response")):
    """Record a rebuttal response to a reviewer comment."""
    r = repo()
    eid = R.add_rebuttal(r, r.resolve_entity(comment, "review_comment"), text, status=status,
                         changes=[r.resolve_entity(c) for c in change or []],
                         commits=[r.head_commit()] if r.head_commit() else [])
    emit({"rebuttal": eid}, lambda d: console.print(f"recorded response {eid}"))


rel_app = typer.Typer(help="Immutable research releases (submissions, rebuttals, camera-ready).",
                      invoke_without_command=True)
app.add_typer(rel_app, name="release")


@rel_app.callback()
def rel_default(ctx: typer.Context, name: str = typer.Option(None, "--name", help="Create a release with this name"),
                kind: str = typer.Option("submission", "--kind", help=" | ".join(RELEASE_KINDS)),
                message: str = typer.Option("", "-m")):
    if ctx.invoked_subcommand is not None:
        return
    if name:
        rel_create(name, kind, "HEAD", message)
    else:
        rel_list()


@rel_app.command("create")
@handle
def rel_create(name: str, kind: str = typer.Option("submission"), rev: str = typer.Option("HEAD"),
               message: str = typer.Option("", "-m")):
    """Create an immutable release (submission, revision, camera-ready, …) of a commit."""
    r = repo()
    if r.status(include_untracked=False).has_staged:
        console.print("[yellow]note:[/] staged changes are not part of the release; it captures the committed state")
    rid = create_release(r, name, kind=kind, rev=rev, message=message)
    p = r.get(rid, "release")
    emit({"release": name, "id": rid, "commit": p["commit"], "runs": len(p["runs"]), "datasets": len(p["datasets"])},
         lambda d: console.print(f"created release {name} ({kind}) at {short(d['commit'])}: {d['runs']} run(s), "
                                 f"{d['datasets']} dataset(s). [dim]Commit the staged release record with `rvc commit`.[/]"))


@rel_app.command("list")
@handle
def rel_list():
    """List releases."""
    rows = list_releases(repo())
    emit(rows, lambda rs: _table("Releases", ["name", "kind", "commit", "created", "runs"],
                                 [[x["name"], x["kind"], short(x["commit"]), x["created_at"], x["runs"]] for x in rs]))


@rel_app.command("show")
@handle
def rel_show(name: str):
    """Show everything a release captured."""
    emit(get_release(repo(), name))


@rel_app.command("diff")
@handle
def rel_diff(a: str, b: str, report: Path = typer.Option(None, "--report", help="Write a Markdown revision report")):
    """What changed between two releases (e.g. submission → revision)."""
    from rvc_intel.semantic_diff import render, semantic_diff

    r = repo()
    ra, rb = get_release(r, a), get_release(r, b)
    d = semantic_diff(r, ra["commit"], rb["commit"])
    g = r.load_commit_graph(rb["commit"])
    reviews = []
    for n in g.nodes.values():
        if n.type == "review_comment":
            resp = [g.nodes[e.source].data for e in g.in_edges(n.id, {"RESPONDS_TO"}) if e.source in g.nodes]
            reviews.append({"id": n.id, "reviewer": n.data.get("reviewer"), "comment": n.data.get("text"),
                            "status": n.data.get("status"), "responses": [x.get("text") for x in resp]})
    out = {"from": a, "to": b, "semantic": d, "reviews": reviews}
    if report:
        lines = [f"# Revision report: {a} → {b}", "", "## Summary of changes", ""]
        lines += [f"- {o}" for o in d["observations"]] or ["- (no research-level changes detected)"]
        lines += ["", "## Reviewer comments", ""]
        for rv in reviews:
            lines += [f"### {rv['reviewer']} — {rv['status']}", "", f"> {rv['comment']}", ""]
            lines += [f"Response: {x}" for x in rv["responses"]] or ["Response: (none recorded)"]
            lines.append("")
        lines += ["## Detailed diff", "", "```", render(d), "```", ""]
        report.write_text("\n".join(lines))
        out["report"] = str(report)
    emit(out, lambda x: (console.print(render(x["semantic"])),
                         [console.print(f"\n[bold]{rv['reviewer']}[/] ({rv['status']}): {rv['comment']}\n  ↳ "
                                        + ("\n  ↳ ".join(rv["responses"]) or "[red]no response[/]")) for rv in reviews],
                         console.print(f"\nreport written to {report}") if report else None))


# =============================================================================== graph / audit / ask / reproduce

graph_app = typer.Typer(help="Explore the research knowledge graph.")
app.add_typer(graph_app, name="graph")


def _node_line(g, nid):
    n = g.nodes.get(nid)
    return f"{nid} [dim]{n.title[:60]}[/]" if n else nid


@graph_app.command("show")
@handle
def graph_show(entity: str = typer.Argument(None), depth: int = typer.Option(1), rev: str = typer.Option(None),
               types: list[str] = typer.Option(None, "--type")):
    """Show the research graph, or the neighborhood of one entity."""
    r = repo()
    g = r.load_graph(rev)
    if entity:
        nodes, edges = g.subgraph(r.resolve_entity(entity) if rev is None else entity, depth=depth,
                                  node_types=set(types) if types else None)
    else:
        nodes = sorted(g.nodes)
        edges = sorted(g.edges.values(), key=lambda e: e.key)
    out = {"nodes": [{"id": n, "type": g.nodes[n].type, "title": g.nodes[n].title} for n in nodes if n in g.nodes],
           "edges": [{"key": e.key, "type": e.type, "source": e.source, "target": e.target,
                      "origin": e.payload["origin"], "review": e.payload["review_status"]} for e in edges]}
    emit(out, lambda d: ([console.print(f"[bold]{x['type']:<14}[/] {x['id']}  [dim]{x['title'][:70]}[/]") for x in d["nodes"]],
                         [console.print(f"  {e['source']} [cyan]{e['type']}[/] {e['target']}"
                                        + ("" if e["review"] == "accepted" else f" [yellow]({e['review']})[/]"))
                          for e in d["edges"]]))


@graph_app.command("ancestors")
@handle
def graph_ancestors(entity: str, depth: int = typer.Option(None)):
    """Everything an entity depends on (provenance)."""
    r = repo()
    g = r.load_graph()
    eid = r.resolve_entity(entity)
    res = [{"id": n, "depth": d, "via": e.type} for n, d, e in g.ancestors(eid, depth)]
    emit(res, lambda rs: [console.print(f"{'  ' * x['depth']}{x['via']} → {_node_line(g, x['id'])}") for x in rs] or
         console.print("no recorded dependencies"))


@graph_app.command("descendants")
@handle
def graph_descendants(entity: str, depth: int = typer.Option(None)):
    """Everything that depends on an entity."""
    r = repo()
    g = r.load_graph()
    eid = r.resolve_entity(entity)
    res = [{"id": n, "depth": d, "via": e.type} for n, d, e in g.descendants(eid, depth)]
    emit(res, lambda rs: [console.print(f"{'  ' * x['depth']}← {x['via']} {_node_line(g, x['id'])}") for x in rs] or
         console.print("nothing depends on it"))


@graph_app.command("path")
@handle
def graph_path(src: str, dst: str):
    """Show dependency paths from one entity to another."""
    r = repo()
    g = r.load_graph()
    paths = g.dependency_paths(r.resolve_entity(src), r.resolve_entity(dst))
    emit(paths, lambda ps: [console.print(" → ".join(p)) for p in ps] or console.print("no dependency path"))


@graph_app.command("impact")
@handle
def graph_impact(entity: str):
    """Show everything that may be affected if an entity changes."""
    from rvc_intel.impact import impact

    r = repo()
    d = impact(r, r.resolve_entity(entity))
    emit(d, lambda x: ([console.print(f"- {s}") for s in x["summary"]],
                       [console.print(f"  [bold]{t}[/]: " + ", ".join(i["id"] + ("*" if i["uses_previous_version"] else "")
                                                                     for i in items)) for t, items in x["affected"].items()],
                       console.print(f"[dim]* uses a previous version. {x['note']}[/]")))


@graph_app.command("orphans")
@handle
def graph_orphans(types: list[str] = typer.Option(None, "--type")):
    """List entities with no relationships."""
    g = repo().load_graph()
    emit(g.orphans(types), lambda xs: [console.print(_node_line(g, x)) for x in xs] or console.print("none"))


@graph_app.command("stale")
@handle
def graph_stale():
    """List dependencies pinned to a version that is no longer current."""
    g = repo().load_graph()
    rows = [{"edge": e.key, "pinned": e.target_version if e.type not in ("SUPPORTS", "CONTRADICTS", "TESTS") else e.source_version}
            for e in g.stale_edges()]
    emit(rows, lambda rs: [console.print(f"{x['edge']} [dim](pinned {short(x['pinned'])})[/]") for x in rs]
         or console.print("no stale dependencies"))


@graph_app.command("review")
@handle
def graph_review(edge: str = typer.Argument(None), accept: bool = typer.Option(False, "--accept"),
                 reject: bool = typer.Option(False, "--reject")):
    """List proposed (AI/heuristic-inferred) relationships, or accept/reject one."""
    r = repo()
    g = r.load_graph()
    if edge:
        if accept == reject:
            raise ValidationError("pass exactly one of --accept / --reject")
        r.set_edge_review(edge, "accepted" if accept else "rejected")
        emit({"edge": edge, "status": "accepted" if accept else "rejected"},
             lambda d: console.print(f"{edge} → {d['status']}"))
        return
    rows = [{"edge": e.key, "origin": e.payload["origin"], "confidence": e.payload["confidence"],
             "by": e.payload["created_by"], "model": e.payload["model"], "note": e.payload["note"]}
            for e in g.edges.values() if e.payload["review_status"] == "proposed"]
    emit(rows, lambda rs: _table("Proposed relationships", ["edge", "origin", "conf", "by/model", "why"],
                                 [[x["edge"], x["origin"], x["confidence"], x["model"] or x["by"], x["note"]] for x in rs]))


@graph_app.command("export")
@handle
def graph_export(fmt: str = typer.Option("json", "--format", help="json | dot | graphml"), rev: str = typer.Option(None),
                 out: Path = typer.Option(None, "--out")):
    """Export the research graph as JSON, Graphviz DOT or GraphML."""
    g = repo().load_graph(rev)
    if fmt == "json":
        text = json.dumps({"nodes": [{"id": n.id, "type": n.type, "version": n.version_id, "data": n.data}
                                     for n in g.nodes.values()],
                           "edges": [{"key": e.key, **e.payload} for e in g.edges.values()]}, indent=1, default=str)
    elif fmt == "dot":
        lines = ["digraph research {", "  rankdir=LR;"]
        for n in g.nodes.values():
            lines.append(f'  "{n.id}" [label="{n.type}\\n{n.title[:40].replace(chr(34), "")}"];')
        for e in g.edges.values():
            style = "" if e.payload["review_status"] == "accepted" else " style=dashed"
            lines.append(f'  "{e.source}" -> "{e.target}" [label="{e.type}"{style}];')
        lines.append("}")
        text = "\n".join(lines)
    elif fmt == "graphml":
        from xml.sax.saxutils import escape

        lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<graphml xmlns="http://graphml.graphdrawing.org/xmlns">',
                 '<key id="type" for="all" attr.name="type" attr.type="string"/>', '<graph edgedefault="directed">']
        for n in g.nodes.values():
            lines.append(f'<node id="{escape(n.id)}"><data key="type">{n.type}</data></node>')
        for e in g.edges.values():
            lines.append(f'<edge source="{escape(e.source)}" target="{escape(e.target)}"><data key="type">{e.type}</data></edge>')
        lines += ["</graph>", "</graphml>"]
        text = "\n".join(lines)
    else:
        raise ValidationError("format must be json, dot or graphml")
    if out:
        out.write_text(text)
        console.print(f"wrote {out}")
    else:
        sys.stdout.write(text + "\n")


@app.command()
@handle
def audit(rev: str = typer.Option(None, help="Audit a commit instead of the staged state"),
          ai: bool = typer.Option(False, "--ai", help="Add AI-generated observations (needs AI enabled)"),
          severity: str = typer.Option(None, help="error|warning|info"),
          resolve: str = typer.Option(None, "--resolve", help="Finding id to mark resolved"),
          dismiss: str = typer.Option(None, "--dismiss", help="Finding id to dismiss"),
          note: str = typer.Option(""), all_: bool = typer.Option(False, "--all", help="Include resolved/dismissed")):
    """Check research integrity: stale numbers, missing evidence, outdated data, leakage, …"""
    from rvc_intel.audit import run_audit, set_status
    from rvc_intel.providers import gateway_for_repo

    r = repo()
    if resolve or dismiss:
        set_status(r, resolve or dismiss, "resolved" if resolve else "dismissed", note)
        emit({"id": resolve or dismiss, "status": "resolved" if resolve else "dismissed"},
             lambda d: console.print(f"{d['id']} → {d['status']}"))
        return
    fs = run_audit(r, rev, gateway_for_repo(r) if ai else None, use_ai=ai)
    if severity:
        fs = [f for f in fs if f.severity == severity]
    if not all_:
        fs = [f for f in fs if f.status in ("open", "acknowledged")]
    data = [f.to_dict() for f in fs]

    def human(items):
        if not items:
            console.print("[green]No open findings.[/]")
            return
        colors = {"error": "red", "warning": "yellow", "info": "blue"}
        for tier, label in (("deterministic", "Deterministic validation"), ("heuristic", "Heuristic warnings"),
                            ("ai", "AI-generated observations (review required)")):
            sub = [f for f in items if f["tier"] == tier]
            if not sub:
                continue
            console.print(f"\n[bold]{label}[/] ({len(sub)})")
            for f in sub:
                console.print(f"[{colors[f['severity']]}]{f['severity']:<7}[/] [dim]{f['id']}[/] {f['title']}")
                console.print(f"        {f['explanation']}")
                for ev in f["evidence"][:3]:
                    loc = f" {ev.get('path')}:{ev.get('line')}" if ev.get("path") else ""
                    console.print(f"        [dim]evidence: {ev.get('kind')} {ev.get('ref', '')}{loc}"
                                  f"{' = ' + str(ev['value']) if 'value' in ev else ''}[/]")
                if f["suggestion"]:
                    console.print(f"        [green]→ {f['suggestion']}[/]")
        console.print("\n[dim]Findings indicate places to check; they are not judgments about research integrity.[/]")

    emit(data, human)
    if any(f.severity == "error" for f in fs):
        raise typer.Exit(1)


@app.command()
@handle
def ask(question: str, rev: str = typer.Option("HEAD", help="Commit/branch/release to query; 'staged' for index"),
        ai: bool = typer.Option(True, "--ai/--no-ai")):
    """Ask about your research history (answers cite internal records)."""
    from rvc_intel.assistant import ask as do_ask
    from rvc_intel.providers import gateway_for_repo

    r = repo()
    gw = gateway_for_repo(r)
    res = do_ask(r, question, None if rev == "staged" else rev, gw, use_ai=ai and gw.available())

    def human(d):
        tag = "[magenta]AI answer[/]" if d["mode"] == "ai" else "[cyan]Retrieved records[/] (no model configured)"
        console.print(f"{tag} — state {d['state']}\n")
        console.print(d["answer"], markup=False)
        if d["mode"] == "ai":
            console.print("\n[bold]Sources[/]")
            for s in d["sources"]:
                if s["sid"] in d.get("cited", []):
                    console.print(f"  [{s['sid']}] {s['kind']} {s['id']}")
        console.print(f"\n[dim]confidence: {d.get('confidence')}[/]")

    emit(res, human)


@app.command()
@handle
def reproduce(run_id: str, execute: bool = typer.Option(False, "--execute", help="Re-run the original command"),
              yes: bool = typer.Option(False, "--yes", "-y", help="Authorize executing repository code"),
              rev: str = typer.Option(None)):
    """Reproducibility report for a run; optionally re-execute it and compare results."""
    r = repo()
    eid = r.resolve_entity(run_id, "run") if rev is None else run_id
    rep = reproducibility_report(r, eid, rev)
    if execute:
        if not yes:
            console.print("[yellow]Re-running executes code from this repository with your privileges.[/] "
                          "Use an isolated environment (container/VM) for untrusted code.")
            if not typer.confirm(f"Run `{quote_cmd(rep['original_command'])}` now?", default=False):
                raise typer.Exit(1)
        rep["rerun"] = rerun(r, eid, confirm=True)

    def human(d):
        console.print(f"[bold]Reproducibility report[/] {d['run']} ({d['name']}, {d['status']})")
        console.print(f"  command : {quote_cmd(d['original_command']) or '(not recorded)'}")
        console.print(f"  code    : git {short(d['code']['git_commit'])}{' (dirty)' if d['code']['git_dirty'] else ''}")
        for ds in d["data"]:
            console.print(f"  data    : {ds['name']} used {ds['used_version']} (current {ds['current_version']}); "
                          f"bytes {'available' if ds['bytes_available'] else 'MISSING'}")
        console.print(f"  env     : python {d['dependencies']['python']}, {d['dependencies']['packages_recorded']} packages, "
                      f"lockfiles: {', '.join(x['path'] for x in d['dependencies']['lockfiles']) or 'none'}")
        console.print(f"  seeds   : {d['seeds'] or 'none recorded'}")
        for b in d["blockers"]:
            console.print(f"  [red]blocker[/] {b}")
        for lim in d["limitations"]:
            console.print(f"  [yellow]limitation[/] {lim}")
        console.print(f"  exact reproducibility: {d['exact_reproducibility']}")
        if "rerun" in d:
            cmp = d["rerun"]["comparison"]
            console.print(f"\n[bold]Re-run[/] {d['rerun']['reproduction']} ({d['rerun']['status']})")
            for m in cmp["metrics"]:
                console.print(f"  {m['metric']}: {m['original']} → {m['reproduced']} "
                              + ("[green]match[/]" if m["match"] else f"[red]diff {m['abs_diff']}[/]"))
            console.print("[green]All metrics matched (within tolerance).[/]" if cmp["all_match"] else
                          "[yellow]Results differ; exact reproduction not demonstrated.[/]")

    emit(rep, human)


# =============================================================================== manuscripts

ms_app = typer.Typer(help="Manuscripts as versioned research objects.", invoke_without_command=True)
app.add_typer(ms_app, name="manuscript")


@ms_app.callback()
def ms_default(ctx: typer.Context):
    if ctx.invoked_subcommand is None:
        r = repo()
        rows = [{"id": n.id, "title": n.data.get("title"), "root": n.data.get("root"), "format": n.data.get("format")}
                for n in r.find_entities("manuscript")]
        emit(rows, lambda rs: _table("Manuscripts", ["id", "title", "root", "format"],
                                     [[x["id"], x["title"], x["root"], x["format"]] for x in rs]))


@ms_app.command("add")
@handle
def ms_add(root: str, title: str = typer.Option(None), venue: str = typer.Option(None)):
    """Register a manuscript (LaTeX, Markdown, notebook, text or PDF) by its root file."""
    from rvc_intel.manuscripts import register_manuscript

    eid = register_manuscript(repo(), root, title=title, venue=venue)
    emit({"manuscript": eid}, lambda d: console.print(f"registered manuscript {eid}"))


@ms_app.command("sections")
@handle
def ms_sections(manuscript: str = typer.Argument(None), rev: str = typer.Option(None)):
    """Show the parsed structure: sections, floats, citations and parser warnings."""
    from rvc_intel.manuscripts import find_manuscript
    from rvc_intel.state import ResearchState

    st = ResearchState.load(repo(), rev)
    n = find_manuscript(st, manuscript)
    doc = st.parse_manuscript(n.data["root"], n.data.get("format"))
    out = {"title": doc.title, "files": doc.files, "sections": [{"number": s.number, "title": s.title, "file": s.file,
                                                                 "line": s.line, "label": s.label, "sentences": len(s.sentences)}
                                                                for s in doc.sections],
           "floats": [{"kind": f.kind, "label": f.label, "caption": f.caption, "file": f.file, "line": f.line}
                      for f in doc.floats],
           "citations": sorted({k for c in doc.citations for k in c["keys"]}), "warnings": doc.warnings,
           "unknown_macros": doc.unknown_macros}
    emit(out, lambda d: ([console.print(f"{'  ' * max(0, s['number'].count('.'))}{s['number']} {s['title']} "
                                        f"[dim]{s['file']}:{s['line']}[/]") for s in d["sections"]],
                         [console.print(f"[yellow]warning[/] {w}") for w in d["warnings"]]))


@ms_app.command("history")
@handle
def ms_history(manuscript: str = typer.Argument(None)):
    """List the commits in which the manuscript's files changed."""
    from rvc_intel.manuscripts import manuscript_history

    h = manuscript_history(repo(), manuscript)
    emit(h, lambda rs: _table("Manuscript versions", ["commit", "date", "author", "sections", "message"],
                              [[short(x["commit"]), x["created_at"], x["author"], x["sections"], x["message"]] for x in rs]))


@ms_app.command("diff")
@handle
def ms_diff(a: str, b: str = typer.Argument(None), manuscript: str = typer.Option(None),
            source: bool = typer.Option(False, "--source", help="Show raw source diff too")):
    """Section/claim/citation/table/number-level manuscript comparison."""
    from rvc_intel.manuscripts import diff_documents, find_manuscript, source_diff
    from rvc_intel.state import ResearchState

    r = repo()
    A, B = ResearchState.load(r, a), ResearchState.load(r, b)
    na, nb = find_manuscript(A, manuscript), find_manuscript(B, manuscript)
    da = A.parse_manuscript(na.data["root"], na.data.get("format"))
    db = B.parse_manuscript(nb.data["root"], nb.data.get("format"))
    d = diff_documents(da, db)
    if source:
        d["source_diff"] = source_diff(A, B, sorted(set(da.files) | set(db.files)))

    def human(x):
        s = x["sections"]
        console.print(f"Sections: +{len(s['added'])} -{len(s['removed'])} ~{len(s['modified'])}")
        for c in x["sentences"][:40]:
            if c["op"] == "modified":
                console.print(f"[dim]{c['file']}:{c['line']} ({c['section']})[/]\n  [red]- {c['old']}[/]\n  [green]+ {c['new']}[/]")
            elif c["op"] == "added":
                console.print(f"[green]+ {c['new']}[/]")
            else:
                console.print(f"[red]- {c['old']}[/]")
        for nc in x["numeric_changes"]:
            if "table" in nc:
                console.print(f"[yellow]table {nc['table']}[/] {nc['row']}/{nc['col']}: {nc['old']} → {nc['new']}")
        c = x["citations"]
        if c["added"] or c["removed"]:
            console.print(f"Citations +{c['added']} -{c['removed']}")
        if x.get("source_diff"):
            console.print(x["source_diff"], markup=False)

    emit(d, human)


# =============================================================================== export / import / watch


@app.command("export")
@handle
def export_(out: Path, rev: str = typer.Option("HEAD"), all_history: bool = typer.Option(True, "--all-history/--snapshot")):
    """Export the repository (objects + refs) to a portable bundle (.rvcbundle, tar)."""
    from rvc_core.bundle import export_bundle

    res = export_bundle(repo(), out, rev=rev, all_history=all_history)
    emit(res, lambda d: console.print(f"exported {d['objects']} objects ({d['bytes']} bytes) to {out}"))


@app.command("import")
@handle
def import_(bundle: Path, dest: Path = typer.Option(None, "--into", help="Create a new repository here")):
    """Import a bundle into the current repository (refs land under refs/remotes/bundle/) or a new one."""
    from rvc_core.bundle import import_bundle

    res = import_bundle(bundle, dest=dest)
    emit(res, lambda d: console.print(f"imported {d['objects']} objects; refs: {', '.join(d['refs'])}"))


@app.command()
@handle
def watch(paths: list[str] = typer.Argument(None), interval: float = typer.Option(2.0),
          auto_add: bool = typer.Option(False, "--add", help="Automatically stage changed tracked files"),
          once: bool = typer.Option(False, "--once", help="Poll once (for scripts/tests)")):
    """Watch tracked files and report (optionally stage) changes. Polling-based, Ctrl-C to stop."""
    r = repo()
    last = None
    while True:
        st = r.status(include_untracked=False)
        cur = (tuple(st.modified), tuple(st.deleted))
        if cur != last:
            if st.modified or st.deleted:
                console.print(f"[{time.strftime('%H:%M:%S')}] modified: {', '.join(st.modified[:10]) or '-'}; "
                              f"deleted: {', '.join(st.deleted[:10]) or '-'}")
                if auto_add:
                    sel = [p for p in st.modified + st.deleted if not paths or any(p.startswith(x) for x in paths)]
                    if sel:
                        r.add([str(r.worktree / p) for p in sel])
                        console.print(f"  staged {len(sel)} file(s)")
            last = cur
        if once:
            emit({"modified": st.modified, "deleted": st.deleted}, lambda d: None)
            return
        time.sleep(interval)
