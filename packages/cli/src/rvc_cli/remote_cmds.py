"""Remote and synchronization commands."""

from __future__ import annotations

from pathlib import Path

import typer

from rvc_core import sync
from rvc_core.errors import ValidationError

from .main import app, repo
from .output import console, emit, handle, short

remote_app = typer.Typer(help="Manage remotes (cloud or self-hosted ResearchVC servers).", invoke_without_command=True)
app.add_typer(remote_app, name="remote")


@remote_app.callback()
def remote_default(ctx: typer.Context):
    if ctx.invoked_subcommand is None:
        r = repo()
        rs = [{"name": k, "url": v.get("url")} for k, v in (r.config.get("remote") or {}).items()]
        emit(rs, lambda d: [console.print(f"{x['name']}\t{x['url']}") for x in d] or None)


@remote_app.command("add")
@handle
def remote_add(name: str, url: str):
    """Add a remote server to sync with."""
    r = repo()
    if name in (r.config.get("remote") or {}):
        raise ValidationError(f"remote {name} already exists")
    if "@" in url.split("//", 1)[-1].split("/", 1)[0]:
        raise ValidationError("do not embed credentials in remote URLs", hint="use `rvc login` or RVC_TOKEN")
    r.config.setdefault("remote", {})[name] = {"url": url}
    r.save_config()
    emit({"remote": name, "url": url}, lambda d: console.print(f"added remote {name} → {url}"))


@remote_app.command("remove")
@handle
def remote_remove(name: str):
    """Remove a remote and its remote-tracking branches."""
    r = repo()
    if name not in (r.config.get("remote") or {}):
        raise ValidationError(f"no remote {name}")
    del r.config["remote"][name]
    r.save_config()
    for ref, v in list(r.refs.list(f"refs/remotes/{name}/")):
        r.refs.update(ref, None, expected_old=v, msg="remote removed")
    emit({"removed": name}, lambda d: console.print(f"removed remote {name}"))


@app.command()
@handle
def login(url: str, token: str = typer.Option(None, "--token", help="API token (prompted if omitted)")):
    """Store an API token for a server (0600 file in ~/.config/rvc)."""
    tok = token or typer.prompt("API token", hide_input=True)
    cl = sync.RemoteClient(url, token=tok)
    info = cl.info()
    p = sync.save_token(url, tok)
    emit({"saved": str(p), "server": info}, lambda d: console.print(f"token saved for {url} ({d['saved']})"))


@app.command()
@handle
def push(remote: str = typer.Argument("origin"), branch: list[str] = typer.Argument(None),
         force: bool = typer.Option(False, "--force"), no_tags: bool = typer.Option(False, "--no-tags")):
    """Upload missing objects and atomically update remote refs."""
    res = sync.push(repo(), remote, branch or None, force=force, tags=not no_tags)

    def human(d):
        for u in d["pushed"]:
            console.print(f"  {short(u.get('old'))}..{short(u['new'])}  {u['ref']}")
        for x in d["rejected"]:
            console.print(f"  [red]rejected[/] {x['ref']}: {x['reason']}")
        console.print(f"sent {d['objects_sent']} object(s), {d['bytes_sent']} bytes" if d["pushed"] or d["objects_sent"]
                      else "Everything up-to-date." if not d["rejected"] else "")

    emit(res, human)
    if res["rejected"]:
        raise typer.Exit(6)


@app.command()
@handle
def fetch(remote: str = typer.Argument("origin")):
    """Download new objects and update remote-tracking branches."""
    res = sync.fetch(repo(), remote)
    emit(res, lambda d: console.print(f"received {d['objects_received']} object(s); updated "
                                      f"{', '.join(d['updated_refs']) or 'nothing'}"))


@app.command()
@handle
def pull(remote: str = typer.Argument("origin"), branch: str = typer.Argument(None)):
    """Fetch from a remote and merge its branch into the current one."""
    res = sync.pull(repo(), remote, branch)
    m = res["merge"]
    emit(res, lambda d: console.print(f"fetched {d['fetch']['objects_received']} object(s); merge: "
                                      f"{m['status'] if isinstance(m, dict) else m}"))
    if isinstance(m, dict) and m.get("status") == "conflicts":
        raise typer.Exit(9)


@app.command()
@handle
def clone(url: str, dest: Path = typer.Argument(None), token: str = typer.Option(None, "--token")):
    """Clone a remote research repository into a new directory."""
    d = dest or Path(url.rstrip("/").rsplit("/", 1)[-1])
    res = sync.clone(url, d, token=token)
    emit(res, lambda x: console.print(f"cloned into {x['path']} ({x['objects_received']} objects, branch {x['branch']} "
                                      f"at {short(x['commit'])})"))
