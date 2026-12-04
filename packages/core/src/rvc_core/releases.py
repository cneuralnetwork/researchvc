"""Immutable research releases and reproducibility reports."""

from __future__ import annotations

import shlex
import subprocess
from pathlib import Path

from .errors import ImmutableError, ValidationError
from .graph import Graph
from .refs import validate_ref_name
from .repo import Repository

RELEASE_KINDS = ["submission", "revision", "rebuttal", "camera-ready", "published", "preprint", "milestone"]


def reproducibility_report(repo: Repository, run_id: str, rev: str | None = None) -> dict:
    """What is (and is not) available to reproduce one run. Never claims exact reproducibility."""
    g = repo.load_graph(rev)
    node = g.nodes.get(run_id)
    if not node or node.type != "run":
        raise ValidationError(f"{run_id} is not a run in this research state")
    d = node.data
    store = repo.store
    git = d.get("git") or {}
    missing = []
    for o in d.get("outputs", []):
        if o.get("blob") and not store.has(o["blob"]):
            missing.append(o["path"])
    data_items = []
    for e in g.out_edges(run_id, {"USES"}):
        ds = g.nodes.get(e.target)
        if not ds:
            continue
        pinned = e.target_version
        pinned_payload = repo.get(pinned, "entity") if pinned and store.has(pinned) else None
        files = (pinned_payload or ds.payload)["data"].get("files", [])
        avail = all(store.has(f["blob"]) for f in files if f.get("blob"))
        data_items.append({
            "dataset": ds.id, "name": ds.data.get("name"),
            "used_version": pinned_payload["data"].get("version_label") if pinned_payload else None,
            "current_version": ds.data.get("version_label"),
            "is_current": pinned == ds.version_id, "bytes_available": avail,
            "external": ds.data.get("kind") == "external", "immutable": ds.data.get("immutable", True),
        })
    for i in d.get("inputs", []):
        if not i.get("tracked"):
            missing.append(i["path"])
    env = d.get("environment") or {}
    report = {
        "run": run_id, "name": d.get("name"), "status": d.get("status"),
        "original_command": d.get("command"), "cwd": d.get("cwd"),
        "code": {"git_commit": git.get("commit"), "git_dirty": git.get("dirty"),
                 "uncommitted_diff_recorded": bool(d.get("git_diff_blob")), "remote": git.get("remote")},
        "data": data_items,
        "dependencies": {"python": env.get("python"), "packages_recorded": env.get("package_count", 0),
                         "lockfiles": env.get("lockfiles", [])},
        "environment": {"env_vars": env.get("env", {}), "hardware": d.get("hardware"), "gpu": d.get("gpu")},
        "seeds": d.get("seeds", {}),
        "missing_artifacts": sorted(set(missing)),
        "known_nondeterminism": [x for x in d.get("limitations", []) if "nondetermin" in x],
        "limitations": d.get("limitations", []),
        "metrics": {k: v.get("last") for k, v in (d.get("metrics") or {}).items()},
    }
    blockers = []
    if not git.get("commit"):
        blockers.append("source code version not pinned")
    if any(not x["bytes_available"] and not x["external"] for x in data_items):
        blockers.append("dataset bytes unavailable")
    if report["missing_artifacts"]:
        blockers.append("some artifacts unavailable")
    if not d.get("command"):
        blockers.append("original command not recorded (SDK-only run)")
    report["reproducible_in_principle"] = not blockers
    report["blockers"] = blockers
    report["exact_reproducibility"] = "not demonstrated"  # only a rerun comparison can establish it
    return report


def compare_reproduction(original: dict, reproduced: dict, rel_tol: float = 1e-6) -> dict:
    """Compare metric summaries of the original vs reproduced run."""
    om = {k: v.get("last") for k, v in (original.get("metrics") or {}).items()}
    rm = {k: v.get("last") for k, v in (reproduced.get("metrics") or {}).items()}
    rows = []
    for k in sorted(set(om) | set(rm)):
        a, b = om.get(k), rm.get(k)
        same = a is not None and b is not None and abs(a - b) <= rel_tol * max(1.0, abs(a))
        rows.append({"metric": k, "original": a, "reproduced": b,
                     "abs_diff": (b - a) if a is not None and b is not None else None, "match": same})
    return {"metrics": rows, "all_match": bool(rows) and all(r["match"] for r in rows)}


def rerun(repo: Repository, run_id: str, *, confirm: bool, name: str | None = None) -> dict:
    """Re-execute a historical run's command in the current working tree.

    Requires explicit ``confirm=True`` because it executes repository code. Use an isolated
    environment (container / VM) for code you do not trust.
    """
    if not confirm:
        raise ValidationError("re-running executes repository code; pass confirm/--yes to authorize")
    from .runs import execute_run

    g = repo.load_graph(None)
    node = g.nodes.get(run_id)
    if not node or node.type != "run":
        raise ValidationError(f"{run_id} is not a run")
    cmd = node.data.get("command")
    if not cmd:
        raise ValidationError("run has no recorded command (SDK-only run); re-run its script manually")
    if any("***REDACTED***" in c for c in cmd):
        raise ValidationError("the recorded command contains redacted secrets and cannot be replayed verbatim")
    ds = [e.target for e in g.out_edges(run_id, {"USES"})]
    res = execute_run(repo, cmd, name=name or f"repro-{node.data.get('name')}", datasets=ds,
                      group=node.data.get("group"))
    new = repo.entity_head(res["run"])
    assert new
    cmp = compare_reproduction(node.data, new["data"])
    repo.stage_edge("COMPARES_WITH", res["run"], run_id, note="reproduction attempt")
    return {"original": run_id, "reproduction": res["run"], "status": res["status"], "comparison": cmp}


def _collect(g: Graph, etype: str) -> list[dict]:
    return [{"entity": n.id, "version": n.version_id, "title": n.title} for n in g.nodes.values() if n.type == etype]


def create_release(repo: Repository, name: str, *, kind: str = "submission", rev: str = "HEAD",
                   message: str = "") -> str:
    validate_ref_name(name)
    if kind not in RELEASE_KINDS:
        raise ValidationError(f"kind must be one of {', '.join(RELEASE_KINDS)}")
    full = f"refs/releases/{name}"
    if repo.refs.read(full):
        raise ImmutableError(f"release {name!r} already exists; releases are immutable")
    cid = repo.resolve(rev)
    commit = repo.read_commit(cid)
    g = repo.load_commit_graph(cid)
    manifest = repo.read_manifest(commit.manifest)
    manuscripts = []
    for n in g.nodes.values():
        if n.type == "manuscript":
            root = n.data.get("root", "")
            base = str(Path(root).parent) if root else ""
            files = {p: e.blob for p, e in manifest.items() if e.kind == "file" and (not base or base == "." or p.startswith(base + "/"))
                     and p.endswith((".tex", ".bib", ".md", ".sty", ".cls", ".bst", ".png", ".pdf", ".svg"))}
            manuscripts.append({"entity": n.id, "version": n.version_id, "root": root, "files": dict(sorted(files.items()))})
    runs = [r for r in _collect(g, "run")]
    repro = {}
    for r in runs:
        try:
            rep = reproducibility_report(repo, r["entity"], cid)
            repro[r["entity"]] = {"reproducible_in_principle": rep["reproducible_in_principle"],
                                  "blockers": rep["blockers"]}
        except ValidationError:
            pass
    payload = {
        "name": name, "kind": kind, "commit": cid, "created_at": repo.now(), "author": repo.author(),
        "message": message, "manuscripts": manuscripts, "runs": runs, "datasets": _collect(g, "dataset"),
        "figures": _collect(g, "figure"), "tables": _collect(g, "table"), "code_refs": commit.code_refs,
        "graph_snapshot": commit.graph_snapshot, "reproducibility": repro,
    }
    rid = repo.put("release", payload)
    repo.refs.update(full, rid, expected_old=None, msg=f"release: {kind} {name}")
    repo.stage_entity("release", {"name": name, "kind": kind, "commit": cid, "release_object": rid,
                                  "created_at": payload["created_at"]}, slug=name)
    return rid


def list_releases(repo: Repository) -> list[dict]:
    out = []
    for _ref, oid in repo.refs.list("refs/releases/"):
        p = repo.get(oid, "release")
        out.append({"name": p["name"], "kind": p["kind"], "commit": p["commit"], "id": oid,
                    "created_at": p["created_at"], "runs": len(p["runs"]), "datasets": len(p["datasets"])})
    return sorted(out, key=lambda r: r["created_at"])


def get_release(repo: Repository, name: str) -> dict:
    oid = repo.refs.read(f"refs/releases/{name}")
    if not oid:
        raise ValidationError(f"release {name!r} not found")
    return {"id": oid, **repo.get(oid, "release")}


def git_show(cwd: Path, sha: str) -> str | None:
    try:
        return subprocess.run(["git", "show", "--stat", sha], cwd=cwd, capture_output=True, text=True,
                              timeout=10, check=False).stdout
    except OSError:
        return None


def quote_cmd(cmd: list[str] | None) -> str:
    return shlex.join(cmd) if cmd else ""
