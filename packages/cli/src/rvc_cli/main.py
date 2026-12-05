"""`rvc` — the ResearchVC command line."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import typer
from rich.markup import escape
from rich.table import Table

from rvc_core import branding
from rvc_core.diff import diff_manifests, is_probably_text, unified_text_diff
from rvc_core.errors import ValidationError
from rvc_core.maintenance import fsck as do_fsck
from rvc_core.maintenance import gc as do_gc
from rvc_core.merge import Merger, abort_merge, load_conflicts, mark_paths_resolved, resolve_conflict
from rvc_core.repo import Repository

from .output import STATE, console, emit, handle, is_json, short

app = typer.Typer(name=branding.CLI_NAME, help=f"{branding.PRODUCT_NAME}: version control for scientific research.",
                  no_args_is_help=True, rich_markup_mode="rich", pretty_exceptions_enable=False)


def repo() -> Repository:
    return Repository.discover()


# =============================================================================== core


@app.command()
@handle
def init(path: Path = typer.Argument(Path("."), help="Directory to initialize"),
         name: str = typer.Option(None, help="Project name"), branch: str = typer.Option("main", help="Initial branch")):
    """Initialize a research repository (works alongside an existing Git repo)."""
    path.mkdir(parents=True, exist_ok=True)
    r = Repository.init(path, project_name=name, initial_branch=branch)
    git = (r.worktree / ".git").exists()
    emit({"initialized": str(r.worktree), "branch": branch, "git_detected": git},
         lambda d: console.print(f"Initialized empty {branding.PRODUCT_NAME} repository in {d['initialized']}/"
                                 f"{branding.REPO_DIR}" + ("\n[dim]Git repository detected: commits will record the "
                                                           "Git HEAD as code_refs.[/]" if git else "")))


@app.command()
@handle
def status(untracked: bool = typer.Option(True, "--untracked/--no-untracked")):
    """Show staged, modified and untracked files plus staged research changes."""
    r = repo()
    st = r.status(include_untracked=untracked)
    from rvc_core.merge import load_conflicts as lc

    data = {"branch": r.current_branch(), "head": r.head_commit(), **st.to_dict(), "merge_in_progress":
            bool(r._read_state("MERGE_HEAD")), "conflicts": [c["target"] for c in lc(r)]}

    def human(d):
        b = d["branch"] or f"(detached at {short(d['head'])})"
        console.print(f"On branch [bold]{b}[/]" + ("" if d["head"] else " — no commits yet"))
        if d["merge_in_progress"]:
            console.print("[yellow]Merge in progress.[/] Unresolved: " + (", ".join(d["conflicts"]) or "none"))
        sections = [("Staged files", [("new", d["staged_added"]), ("modified", d["staged_modified"]),
                                      ("deleted", d["staged_deleted"])], "green"),
                    ("Research changes staged", [("added", d["research_added"]), ("updated", d["research_modified"]),
                                                 ("removed", d["research_removed"]), ("+edge", d["edges_added"]),
                                                 ("-edge", d["edges_removed"])], "cyan"),
                    ("Not staged", [("modified", d["modified"]), ("deleted", d["deleted"])], "red"),
                    ("Untracked", [("", d["untracked"])], "dim")]
        for title, groups, color in sections:
            items = [(k, p) for k, ps in groups for p in ps]
            if items:
                console.print(f"\n{title}:")
                for k, p in items[:200]:
                    console.print(f"  [{color}]{k + ':' if k else ''}[/] {p}")
                if len(items) > 200:
                    console.print(f"  … and {len(items) - 200} more")
        if not any(d[k] for k in d if isinstance(d[k], list)):
            console.print("Nothing to commit; working tree clean.")

    emit(data, human)


@app.command()
@handle
def add(paths: list[str] = typer.Argument(..., help="Files or directories"),
        force: bool = typer.Option(False, "--force", "-f", help="Add ignored files"),
        large: bool = typer.Option(False, "--large", help="Allow files above core.large_file_threshold")):
    """Stage files (content is hashed and stored immediately)."""
    r = repo()
    res = r.add(paths, allow_large=large, force=force)
    res["conflicts_resolved"] = mark_paths_resolved(r, res["added"])

    def human(d):
        console.print(f"staged {len(d['added'])} file(s)" + (f", {len(d['removed'])} deletion(s)" if d["removed"] else ""))
        for s in d["skipped"]:
            console.print(f"[yellow]skipped[/] {s['path']}: {s['reason']}")
        for p in d["conflicts_resolved"]:
            console.print(f"[green]resolved conflict[/] {p}")

    emit(res, human)


@app.command()
@handle
def rm(paths: list[str], cached: bool = typer.Option(False, "--cached", help="Only untrack; keep the file"),
       force: bool = typer.Option(False, "--force", "-f")):
    """Remove files from tracking (and from disk unless --cached)."""
    out = repo().rm(paths, cached=cached, force=force)
    emit({"removed": out}, lambda d: console.print(f"removed {len(d['removed'])} file(s)"))


@app.command()
@handle
def commit(message: str = typer.Option(None, "--message", "-m"),
           suggest: bool = typer.Option(False, "--suggest", help="Generate a research-oriented message"),
           ai: bool = typer.Option(False, "--ai", help="Let the configured model phrase the suggestion"),
           yes: bool = typer.Option(False, "--yes", "-y", help="Accept the suggested message without editing"),
           all_: bool = typer.Option(False, "--all", "-a", help="Stage modifications to tracked files first"),
           allow_empty: bool = typer.Option(False, "--allow-empty")):
    """Record the staged research state as an immutable commit."""
    r = repo()
    if all_:
        st = r.status(include_untracked=False)
        if st.modified or st.deleted:
            r.add([str(r.worktree / p) for p in st.modified + st.deleted])
    if not message:
        merge_msg = r._read_state("MERGE_MSG")
        if merge_msg and not suggest:
            message = merge_msg
        elif suggest:
            from rvc_intel.providers import gateway_for_repo
            from rvc_intel.summaries import format_message, suggest_commit_message

            m = suggest_commit_message(r, gateway_for_repo(r), use_ai=ai)
            message = format_message(m)
            if not yes and not is_json():
                console.print("[bold]Suggested message[/] (facts are deterministic"
                              + ("; interpretation is AI-generated" if m.get("interpretation") else "") + "):\n")
                console.print(message)
                choice = typer.prompt("Use it? [y]es / [e]dit / [n]o", default="y")
                if choice.lower().startswith("e"):
                    edited = typer.edit(message)
                    message = edited if edited else message
                elif not choice.lower().startswith("y"):
                    raise typer.Exit(1)
        else:
            raise ValidationError("commit message required", hint="use -m \"...\" or --suggest")
    cid = r.commit(message, allow_empty=allow_empty)
    c = r.read_commit(cid)
    emit({"commit": cid, "branch": r.current_branch(), "parents": c.parents, "experiments": len(c.experiment_refs),
          "artifact_versions": len(c.artifact_versions)},
         lambda d: console.print(escape(f"[{d['branch'] or 'detached'} {short(cid)}] {message.strip().splitlines()[0]}")
                                 + (f"  [dim]({d['experiments']} run(s), {d['artifact_versions']} artifact version(s))[/]"
                                    if d['experiments'] or d['artifact_versions'] else "")))


@app.command()
@handle
def log(rev: str = typer.Argument("HEAD"), n: int = typer.Option(20, "-n", "--max-count"),
        oneline: bool = typer.Option(False, "--oneline"), first_parent: bool = typer.Option(False, "--first-parent"),
        graph_changes: bool = typer.Option(False, "--research", help="Show research objects changed per commit")):
    """Show commit history."""
    r = repo()
    out = []
    for cid in r.iter_ancestry(r.resolve(rev), first_parent=first_parent, limit=n):
        c = r.read_commit(cid)
        item = {"commit": cid, "parents": c.parents, "author": c.author, "created_at": c.created_at,
                "message": c.message.strip(), "experiments": len(c.experiment_refs),
                "artifact_versions": len(c.artifact_versions), "code_refs": c.code_refs}
        if graph_changes:
            pn, _ = r.commit_graph_ids(c.parents[0] if c.parents else None)
            cn, _ = r.commit_graph_ids(cid)
            item["research_changes"] = sorted(k for k in cn if pn.get(k) != cn[k])
        out.append(item)
    refs: dict[str, list[str]] = {}
    for name, v in r.branches():
        refs.setdefault(v, []).append(name)
    for name, v in r.tags():
        refs.setdefault(r._peel_quiet(v) or v, []).append(f"tag:{name}")

    def human(items):
        for it in items:
            deco = refs.get(it["commit"])
            d = f" [yellow]({', '.join(deco)})[/]" if deco else ""
            if oneline:
                console.print(f"[yellow]{short(it['commit'])}[/]{d} {it['message'].splitlines()[0]}")
                continue
            console.print(f"[yellow]commit {it['commit']}[/]{d}")
            if len(it["parents"]) > 1:
                console.print(f"Merge: {' '.join(short(p) for p in it['parents'])}")
            console.print(f"Author: {it['author']['name']} <{it['author']['email']}>")
            console.print(f"Date:   {it['created_at']}")
            extra = []
            if it["experiments"]:
                extra.append(f"{it['experiments']} run(s)")
            if it["artifact_versions"]:
                extra.append(f"{it['artifact_versions']} artifact version(s)")
            if it["code_refs"]:
                extra.append("code " + ", ".join(short(c['commit'], 8) + ("*" if c.get('dirty') else "")
                                                 for c in it["code_refs"]))
            if extra:
                console.print(f"[dim]{' · '.join(extra)}[/]")
            console.print("\n    " + it["message"].replace("\n", "\n    ") + "\n")
            for rc in it.get("research_changes", []):
                console.print(f"    [cyan]~ {rc}[/]")

    emit(out, human)


@app.command()
@handle
def show(target: str = typer.Argument("HEAD", help="Commit, tag, release, entity id, or object id")):
    """Show a commit, research entity, or raw object."""
    r = repo()
    ents = r.index.entities()
    if ":" in target and not target.startswith(("HEAD", "refs")):
        try:
            eid = r.resolve_entity(target)
            hist = r.entity_history(eid)
            g = r.load_graph()
            data = {"entity": eid, "current": hist[0], "versions": len(hist),
                    "out_edges": [{"type": e.type, "target": e.target, "origin": e.payload["origin"],
                                   "review": e.payload["review_status"]} for e in g.out_edges(eid)],
                    "in_edges": [{"type": e.type, "source": e.source, "origin": e.payload["origin"],
                                  "review": e.payload["review_status"]} for e in g.in_edges(eid)]}
            emit(data, lambda d: _show_entity(d))
            return
        except Exception:  # noqa: BLE001
            if target in ents:
                raise
    oid = r.resolve_object(target)
    t, v, payload = r.store.get_object(oid) if r.obj_type(oid) else (None, None, None)
    if t == "commit":
        parent = payload["parents"][0] if payload["parents"] else None
        md = diff_manifests(r.commit_manifest(parent), r.commit_manifest(oid))
        emit({"id": oid, "type": t, **payload, "changes": md.to_dict()}, lambda d: _show_commit(d))
    else:
        emit({"id": oid, "type": t, "schema_version": v, "payload": payload})


def _show_entity(d):
    cur = d["current"]
    console.print(f"[bold]{d['entity']}[/] ({cur['entity_type']}) version {cur['version']} of {d['versions']}")
    console.print(f"[dim]{cur['version_id']} · {cur['created_at']} · {cur['author'].get('name')}[/]")
    console.print_json(json.dumps(cur["data"], default=str))
    for e in d["out_edges"]:
        console.print(f"  → {e['type']} {e['target']} [dim]({e['origin']}, {e['review']})[/]")
    for e in d["in_edges"]:
        console.print(f"  ← {e['type']} {e['source']} [dim]({e['origin']}, {e['review']})[/]")


def _show_commit(d):
    console.print(f"[yellow]commit {d['id']}[/]")
    console.print(f"Author: {d['author']['name']} <{d['author']['email']}>\nDate:   {d['created_at']}\n")
    console.print("    " + d["message"].strip().replace("\n", "\n    ") + "\n")
    ch = d["changes"]
    for k, sym in (("added", "+"), ("modified", "~"), ("removed", "-")):
        for p in ch[k]:
            console.print(f"  {sym} {p}")
    for a, b in ch["renamed"]:
        console.print(f"  → {a} ⇒ {b}")
    if d["experiment_refs"]:
        console.print(f"\n  {len(d['experiment_refs'])} experiment record(s) introduced")


@app.command()
@handle
def diff(a: str = typer.Argument(None), b: str = typer.Argument(None),
         semantic: bool = typer.Option(False, "--semantic", help="Research-level diff (datasets, runs, claims, …)"),
         ai: bool = typer.Option(False, "--ai", help="Add an AI-generated interpretation of the semantic facts"),
         staged: bool = typer.Option(False, "--staged", "--cached"),
         stat: bool = typer.Option(False, "--stat"), paths: list[str] = typer.Option(None, "--path", "-p")):
    """Compare research states. No args: working tree vs index. One arg: rev vs working tree/index."""
    r = repo()
    if semantic:
        from rvc_intel.semantic_diff import narrate, render, semantic_diff

        left = a or "HEAD"
        right = b  # None → staged state
        d = semantic_diff(r, left, right)
        if ai:
            from rvc_intel.providers import gateway_for_repo

            gw = gateway_for_repo(r)
            d["ai"] = narrate(gw, {k: d[k] for k in ("observations", "runs", "datasets", "metric_comparisons",
                                                     "claims", "hypotheses", "configs")})

        def human(x):
            console.print(render(x))
            if "ai" in x:
                ai_ = x["ai"]
                console.print(f"\n[magenta]{ai_['label']}[/] [dim]({ai_['model']}, {ai_['prompt_version']})[/]")
                console.print_json(json.dumps(ai_["interpretation"]))
                if ai_["unsupported_numbers"]:
                    console.print(f"[red]Numbers not found in the facts: {ai_['unsupported_numbers']}[/]")

        emit(d, human)
        return
    # file-level diff
    def read_wt(p):
        f = r.worktree / p
        return f.read_bytes() if f.exists() else None

    if a is None and not staged:
        left = {p: e.to_manifest() for p, e in r.index.file_map().items()}
        lread = lambda p: r.store.get_bytes(left[p].blob) if p in left and left[p].blob else None  # noqa: E731
        right_paths = {p for p in left} | set(r.status().untracked if False else [])
        rread = read_wt
        changed = sorted(set(r.status(include_untracked=False).modified) | set(r.status(include_untracked=False).deleted))
        labels = ("index", "working tree")
    else:
        if staged:
            lm = r.commit_manifest(r.head_commit()) if a is None else r.commit_manifest(r.resolve(a))
            rm_ = {p: e.to_manifest() for p, e in r.index.file_map().items()}
            labels = (a or "HEAD", "index")
        else:
            lm = r.commit_manifest(r.resolve(a))
            rm_ = r.commit_manifest(r.resolve(b)) if b else {p: e.to_manifest() for p, e in r.index.file_map().items()}
            labels = (a, b or "index")
        md = diff_manifests(lm, rm_, detect_renames=False)
        changed = md.added + md.removed + md.modified
        lread = lambda p: r.store.get_bytes(lm[p].blob) if p in lm and lm[p].blob else None  # noqa: E731
        rread = lambda p: r.store.get_bytes(rm_[p].blob) if p in rm_ and rm_[p].blob else None  # noqa: E731
        right_paths = None  # noqa: F841
    if paths:
        sel = [r.rel(p) for p in paths]
        changed = [c for c in changed if any(c == s or c.startswith(s + "/") for s in sel)]
    out = []
    for p in sorted(changed):
        x, y = lread(p), rread(p)
        item = {"path": p, "old_size": len(x) if x is not None else None, "new_size": len(y) if y is not None else None}
        if not stat and (x is None or is_probably_text(x)) and (y is None or is_probably_text(y)):
            item["patch"] = unified_text_diff((x or b"").decode("utf-8", "replace"), (y or b"").decode("utf-8", "replace"),
                                              p, p)
        elif not stat:
            item["binary"] = True
        out.append(item)

    def human(items):
        if not items:
            console.print(f"[dim]no differences ({labels[0]} → {labels[1]})[/]")
        for it in items:
            if "patch" in it:
                for line in it["patch"].splitlines():
                    style = "green" if line.startswith("+") else "red" if line.startswith("-") else \
                        "cyan" if line.startswith("@@") else None
                    console.print(line, style=style, markup=False)
            elif it.get("binary"):
                console.print(f"Binary {it['path']}: {it['old_size']} → {it['new_size']} bytes")
            else:
                console.print(f"{it['path']}: {it['old_size']} → {it['new_size']} bytes")

    emit(out, human)


# ------------------------------------------------------------------------------- branches

branch_app = typer.Typer(help="List, create, delete, rename and compare research branches.", invoke_without_command=True)
app.add_typer(branch_app, name="branch")


@branch_app.callback()
def branch_default(ctx: typer.Context):
    if ctx.invoked_subcommand is None:
        branch_list()


@branch_app.command("list")
@handle
def branch_list():
    """List research branches and their latest commits."""
    r = repo()
    cur = r.current_branch()
    data = [{"name": n, "commit": v, "current": n == cur,
             "message": r.read_commit(v).message.strip().splitlines()[0]} for n, v in r.branches()]
    emit(data, lambda d: [console.print(f"{'*' if b['current'] else ' '} [green]{b['name']}[/] {short(b['commit'])} "
                                        f"{b['message']}") for b in d] or None)


@branch_app.command("create")
@handle
def branch_create(name: str, start: str = typer.Argument("HEAD"),
                  switch: bool = typer.Option(False, "--switch", "-s", help="Switch to the new branch")):
    """Create a research branch at a revision (optionally switching to it)."""
    r = repo()
    if switch:
        cid = r.switch_new(name, start)
    else:
        cid = r.create_branch(name, start)
    emit({"branch": name, "commit": cid, "switched": switch},
         lambda d: console.print(f"created branch {name} at {short(cid)}" + (" and switched to it" if switch else "")))


@branch_app.command("delete")
@handle
def branch_delete(name: str, force: bool = typer.Option(False, "--force", "-D")):
    """Delete a branch; unmerged branches need --force (history stays recoverable)."""
    repo().delete_branch(name, force=force)
    emit({"deleted": name}, lambda d: console.print(f"deleted branch {name}"))


@branch_app.command("rename")
@handle
def branch_rename(old: str, new: str):
    """Rename a research branch."""
    repo().rename_branch(old, new)
    emit({"renamed": [old, new]}, lambda d: console.print(f"renamed {old} → {new}"))


@branch_app.command("compare")
@handle
def branch_compare(a: str, b: str):
    """Compare two research directions (ahead/behind + semantic summary)."""
    from rvc_intel.semantic_diff import render, semantic_diff

    r = repo()
    ca, cb = r.resolve(a), r.resolve(b)
    base = r.merge_base(ca, cb)
    ahead = [c for c in r.iter_ancestry(cb) if not r.is_ancestor(c, ca)]
    behind = [c for c in r.iter_ancestry(ca) if not r.is_ancestor(c, cb)]
    d = semantic_diff(r, base or ca, cb) if base else semantic_diff(r, ca, cb)
    emit({"base": base, "a": a, "b": b, "b_ahead_of_a": len(ahead), "b_behind_a": len(behind), "semantic": d},
         lambda x: (console.print(f"{b} is {x['b_ahead_of_a']} commit(s) ahead and {x['b_behind_a']} behind {a} "
                                  f"(merge base {short(base)})\n"), console.print(render(x["semantic"]))))


@app.command()
@handle
def checkout(target: str, force: bool = typer.Option(False, "--force", "-f", help="Discard local changes"),
             detach: bool = typer.Option(False, "--detach")):
    """Restore a historical research state (branch → attached, other revisions → detached HEAD)."""
    r = repo()
    rep = r.checkout(target, force=force, detach=detach)
    _report_checkout(rep)


def _report_checkout(rep):
    def human(d):
        where = f"branch {d['branch']}" if d.get("branch") else f"detached HEAD at {short(d.get('detached'))}"
        console.print(f"Switched to {where}: {len(d['written'])} written, {len(d['removed'])} removed")
        for p in d["missing"]:
            console.print(f"[red]missing object[/] {p} (not stored locally — fetch from a remote)")
        for x in d["external"]:
            console.print(f"[yellow]external[/] {x['path']} → {x['uri']} ({x['digest']}) — not restorable locally")

    emit(rep, human)


@app.command()
@handle
def switch(name: str, create: bool = typer.Option(False, "--create", "-c"), force: bool = typer.Option(False, "--force"),
           start: str = typer.Option("HEAD", "--from")):
    """Switch research branch (``-c`` creates it)."""
    r = repo()
    if create:
        cid = r.switch_new(name, start)
        emit({"branch": name, "commit": cid}, lambda d: console.print(f"Switched to a new branch '{name}'"))
        return
    if not r.refs.read(f"refs/heads/{name}"):
        raise ValidationError(f"no branch named {name!r}", hint=f"use `rvc switch -c {name}` to create it")
    _report_checkout(r.checkout(name, force=force))


@app.command()
@handle
def restore(paths: list[str], source: str = typer.Option("HEAD", "--source", "-s"),
            staged: bool = typer.Option(False, "--staged", help="Unstage (reset index entries) only")):
    """Restore files (manuscript versions, configs, …) from a historical state."""
    out = repo().restore(paths, source=source, staged=staged)
    emit(out, lambda d: console.print(f"restored {len(d.get('written', paths))} path(s) from {source}"))


@app.command()
@handle
def merge(branch: str = typer.Argument(None), message: str = typer.Option(None, "-m"),
          no_ff: bool = typer.Option(False, "--no-ff"), no_commit: bool = typer.Option(False, "--no-commit"),
          abort: bool = typer.Option(False, "--abort"), show_status: bool = typer.Option(False, "--status"),
          resolve: str = typer.Option(None, "--resolve", help="Path, entity id or edge key to resolve"),
          ours: bool = typer.Option(False, "--ours"), theirs: bool = typer.Option(False, "--theirs"),
          manual: bool = typer.Option(False, "--manual"), explain: bool = typer.Option(False, "--explain",
                                                                                       help="AI explanation of conflicts")):
    """Three-way merge of research branches (files, entities, relationships)."""
    r = repo()
    if abort:
        abort_merge(r)
        emit({"aborted": True}, lambda d: console.print("merge aborted"))
        return
    if resolve:
        how = "ours" if ours else "theirs" if theirs else "manual" if manual else None
        if not how:
            raise ValidationError("choose --ours, --theirs or --manual")
        emit(resolve_conflict(r, resolve, how), lambda d: console.print(
            f"resolved {d['resolved']} ({d['how']}); {d['remaining']} conflict(s) remain"))
        return
    if show_status or not branch:
        cs = load_conflicts(r)
        if explain and cs:
            cs = _explain_conflicts(r, cs)
        emit({"merge_head": r._read_state("MERGE_HEAD"), "conflicts": cs}, _print_conflicts)
        return
    res = Merger(r).merge(branch, message=message, no_ff=no_ff, no_commit=no_commit)
    d = res.to_dict()

    def human(x):
        if x["status"] == "up_to_date":
            console.print("Already up to date.")
        elif x["status"] == "fast_forward":
            console.print(f"Fast-forward to {short(x['commit'])}")
        elif x["status"] == "merged":
            console.print(f"Merged {branch} → {short(x['commit'])}")
        elif x["status"] == "staged":
            console.print("Merge staged; commit when ready.")
        for p in x["auto_merged"]:
            console.print(f"  [green]auto-merged[/] {p}")
        for n in x["notes"]:
            console.print(f"  [dim]{n}[/]")
        if x["conflicts"]:
            _print_conflicts({"conflicts": x["conflicts"]})
            console.print("\nResolve with `rvc merge --resolve <target> --ours|--theirs|--manual`, "
                          "then `rvc commit`. Scientific claim conflicts are never auto-resolved.")

    emit(d, human)
    if res.status == "conflicts":
        raise typer.Exit(9)


def _print_conflicts(d):
    cs = d["conflicts"]
    if not cs:
        console.print("No unresolved conflicts.")
        return
    t = Table(title=f"{len(cs)} conflict(s)")
    for c in ("kind", "layer", "target", "detail"):
        t.add_column(c)
    for c in cs:
        t.add_row(c["kind"], c["layer"], c["target"], c.get("detail", "") + (f"\n[magenta]AI:[/] {c['ai']}" if c.get("ai") else ""))
    console.print(t)


def _explain_conflicts(r, cs):
    from rvc_intel.prompts import GUARD, wrap
    from rvc_intel.providers import gateway_for_repo

    gw = gateway_for_repo(r)
    out = []
    for c in cs:
        parts = []
        for side in ("base", "ours", "theirs"):
            oid = c.get(side)
            if oid and r.store.has(oid):
                b = r.store.get_bytes(oid)
                parts.append(f"--- {side} ---\n{b[:4000].decode('utf-8', 'replace')}")
        res = gw.complete("synthesis", GUARD + " Explain this merge conflict and propose (not apply) a resolution. "
                          "Never decide which scientific claim is true.", wrap(c["target"], "\n".join(parts)))
        out.append({**c, "ai": res.text.strip()[:1500], "ai_model": res.model})
    return out


# ------------------------------------------------------------------------------- tags

tag_app = typer.Typer(help="Immutable named pointers to commits.", invoke_without_command=True)
app.add_typer(tag_app, name="tag")


@tag_app.callback()
def tag_default(ctx: typer.Context):
    if ctx.invoked_subcommand is None:
        r = repo()
        emit([{"tag": n, "target": v} for n, v in r.tags()],
             lambda d: [console.print(f"{x['tag']} {short(x['target'])}") for x in d] or None)


@tag_app.command("create")
@handle
def tag_create(name: str, rev: str = typer.Argument("HEAD"), message: str = typer.Option(None, "-m")):
    """Create an immutable tag at a revision."""
    oid = repo().create_tag(name, rev, message)
    emit({"tag": name, "id": oid}, lambda d: console.print(f"tagged {short(oid)} as {name}"))


@tag_app.command("delete")
@handle
def tag_delete(name: str):
    """Delete a tag (the commit it pointed to is unaffected)."""
    repo().delete_tag(name)
    emit({"deleted": name}, lambda d: console.print(f"deleted tag {name}"))


# ------------------------------------------------------------------------------- config / maintenance

config_app = typer.Typer(help="Read and write repository configuration (.rvc/config.toml).")
app.add_typer(config_app, name="config")


def _parse_value(v: str):
    low = v.lower()
    if low in ("true", "false"):
        return low == "true"
    try:
        return int(v)
    except ValueError:
        pass
    try:
        return float(v)
    except ValueError:
        pass
    if v.startswith("[") or v.startswith("{"):
        try:
            return json.loads(v)
        except json.JSONDecodeError:
            pass
    return v


@config_app.command("get")
@handle
def config_get(key: str):
    """Print one configuration value."""
    v = repo().config_get(key)
    emit({"key": key, "value": v}, lambda d: console.print(str(v)))


@config_app.command("set")
@handle
def config_set(key: str, value: str):
    """Set a configuration value (API keys are refused; use environment variables)."""
    r = repo()
    if key.startswith("ai.") and any(s in key.lower() for s in ("key", "token", "secret")):
        raise ValidationError("API keys are not stored in repository config",
                              hint="set them as environment variables (e.g. ANTHROPIC_API_KEY)")
    r.config_set(key, _parse_value(value))
    emit({"key": key, "value": r.config_get(key)}, lambda d: console.print(f"{key} = {d['value']!r}"))


@config_app.command("unset")
@handle
def config_unset(key: str):
    """Remove a configuration value."""
    repo().config_unset(key)
    emit({"unset": key}, lambda d: console.print(f"unset {key}"))


@config_app.command("list")
@handle
def config_list():
    """Show the whole repository configuration."""
    emit(repo().config)


@app.command()
@handle
def fsck(full: bool = typer.Option(False, "--full", help="Also verify unreachable objects")):
    """Verify integrity of every reachable object."""
    rep = do_fsck(repo(), full=full)
    d = rep.to_dict()
    emit(d, lambda x: console.print(f"checked {x['checked']} objects: " + ("[green]OK[/]" if x["ok"] else
                                     f"[red]{len(x['corrupt'])} corrupt, {len(x['missing'])} missing, "
                                     f"{len(x['invalid'])} invalid, {len(x['dangling_refs'])} dangling refs[/]")))
    if not rep.ok:
        raise typer.Exit(4)


@app.command()
@handle
def gc(dry_run: bool = typer.Option(False, "--dry-run"), prune_days: int = typer.Option(14, "--prune-days")):
    """Remove unreachable objects older than the grace period (default 14 days)."""
    out = do_gc(repo(), grace_seconds=prune_days * 86400, dry_run=dry_run)
    emit(out, lambda d: console.print(f"{'would delete' if dry_run else 'deleted'} {d['deleted']} object(s), "
                                      f"{d['bytes_freed']} bytes; kept {d['kept_recent_unreachable']} recent"))


@app.command()
@handle
def doctor():
    """Diagnose the environment and repository."""
    import platform
    import shutil

    checks = []
    checks.append({"check": "python", "ok": sys.version_info >= (3, 11), "detail": platform.python_version()})
    checks.append({"check": "git", "ok": bool(shutil.which("git")), "detail": shutil.which("git") or "not found"})
    try:
        r = repo()
        checks.append({"check": "repository", "ok": True, "detail": str(r.worktree)})
        rep = do_fsck(r)
        checks.append({"check": "integrity", "ok": rep.ok, "detail": f"{rep.checked} objects"})
        ai = r.config.get("ai", {})
        checks.append({"check": "ai", "ok": True, "detail": f"enabled={ai.get('enabled')} provider={ai.get('provider')} "
                                                            f"allow_external={ai.get('allow_external')}"})
        st = r.status(include_untracked=True)
        sus = [p for p in st.untracked if any(s in p.lower() for s in ("secret", "credential", "token", "apikey",
                                                                        "api_key", "password"))]
        checks.append({"check": "secrets", "ok": not sus, "detail": f"suspicious untracked files: {sus}" if sus else
                       "no suspicious untracked file names"})
        locks = list((r.dir / "locks").glob("*.lock")) + list((r.dir / "refs").rglob("*.lock"))
        checks.append({"check": "locks", "ok": not locks, "detail": ", ".join(str(x) for x in locks) or "none"})
        from rvc_core.runs import RunBuffer

        orphan = [p.name for p in (r.dir / "runs").iterdir() if not RunBuffer(p).meta().get("finalized")] \
            if (r.dir / "runs").exists() else []
        checks.append({"check": "run buffers", "ok": True, "detail": f"{len(orphan)} unfinalized (rvc experiments recover)"})
        remotes = r.config.get("remote", {})
        checks.append({"check": "remotes", "ok": True, "detail": ", ".join(remotes) or "none"})
    except Exception as e:  # noqa: BLE001
        checks.append({"check": "repository", "ok": False, "detail": str(e)})
    emit(checks, lambda d: [console.print(f"{'[green]✓[/]' if c['ok'] else '[red]✗[/]'} {c['check']:<12} {c['detail']}")
                            for c in d] or None)


# register research + remote command groups
from . import remote_cmds, research_cmds  # noqa: E402,F401


def main() -> None:
    argv = sys.argv[1:]
    if "--json" in argv:
        STATE["json"] = True
        argv = [a for a in argv if a != "--json"]
    if os.environ.get("RVC_JSON") == "1":
        STATE["json"] = True
    app(args=argv, prog_name=branding.CLI_NAME)


if __name__ == "__main__":
    main()
