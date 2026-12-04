"""Research data APIs. Reads go through the same deterministic engine as the CLI."""

from __future__ import annotations

import json
import mimetypes
import statistics
from typing import Any

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import and_, func, or_, select, text
from sqlalchemy.orm import Session

from rvc_core.canonical import is_hash
from rvc_core.datasets import diff_dataset_versions
from rvc_core.diff import diff_manifests, is_probably_text, unified_text_diff
from rvc_core.graph import EDGE_TYPES, FORWARD_DEP, REVERSE_DEP
from rvc_core.releases import reproducibility_report
from rvc_core.research import timeline
from rvc_intel.impact import impact
from rvc_intel.manuscripts import diff_documents, find_manuscript
from rvc_intel.semantic_diff import semantic_diff
from rvc_intel.state import ResearchState

from .. import models as m
from ..db import is_postgres, utcnow
from ..deps import Ctx, comment_ctx, read_ctx, write_ctx
from ..errors import ApiError
from ..jobs import enqueue
from ..storage import sign

router = APIRouter(prefix="/projects/{org}/{project}")


def _state(ctx: Ctx, rev: str | None) -> ResearchState:
    return ResearchState.load(ctx.local, ctx.require_commit(rev))


def _node_out(n, g=None) -> dict:
    d = {"id": n.id, "type": n.type, "version_id": n.version_id, "version": n.payload["version"], "title": n.title,
         "status": n.data.get("status"), "created_at": n.payload["created_at"],
         "author": (n.payload.get("author") or {}).get("name"), "data": n.data}
    return d


def _edge_out(e) -> dict:
    p = e.payload
    return {"key": e.key, "id": e.id, "type": e.type, "source": e.source, "target": e.target,
            "source_version": e.source_version, "target_version": e.target_version, "origin": p["origin"],
            "review_status": p["review_status"], "confidence": p["confidence"], "model": p["model"],
            "prompt_version": p["prompt_version"], "created_by": p["created_by"], "created_at": p["created_at"],
            "evidence": p["evidence"], "note": p["note"]}


# ============================================================================ history


@router.get("/overview", tags=["projects"])
def overview(ctx: Ctx = Depends(read_ctx)):
    head = ctx.resolve(None)
    db = ctx.db
    out: dict[str, Any] = {"branch": ctx.repo.head_ref.removeprefix("refs/heads/"), "head": head,
                           "branches": len([r for r in ctx.refs() if r.startswith("refs/heads/")])}
    if head is None:
        out.update(empty=True, counts={}, recent_commits=[], recent_runs=[], hypotheses=[], findings={}, decisions=[])
        return out
    st = ResearchState.load(ctx.local, head)
    g = st.graph
    counts: dict[str, int] = {}
    for n in g.nodes.values():
        counts[n.type] = counts.get(n.type, 0) + 1
    commits = list(db.scalars(select(m.Commit).where(m.Commit.repo_id == ctx.repo.id)
                              .order_by(m.Commit.created_at.desc()).limit(6)))
    runs = sorted((n for n in g.nodes.values() if n.type == "run"), key=lambda n: n.data.get("started_at") or "",
                  reverse=True)[:8]
    findings = dict(db.execute(select(m.AuditFinding.severity, func.count()).where(
        m.AuditFinding.project_id == ctx.project.id, m.AuditFinding.active.is_(True),
        m.AuditFinding.status == "open").group_by(m.AuditFinding.severity)).all())
    hyps = [n for n in g.nodes.values() if n.type == "hypothesis"]
    decisions = sorted((n for n in g.nodes.values() if n.type == "decision"),
                       key=lambda n: n.payload["created_at"], reverse=True)[:5]
    ms = st.manuscripts()
    out.update(empty=False, counts=counts,
               recent_commits=[_commit_out(c) for c in commits],
               recent_runs=[{"id": n.id, "name": n.data.get("name"), "status": n.data.get("status"),
                             "started_at": n.data.get("started_at"),
                             "metrics": {k: v.get("last") for k, v in list((n.data.get("metrics") or {}).items())[:4]}}
                            for n in runs],
               hypotheses=[{"id": n.id, "title": n.title, "status": n.data.get("status")} for n in hyps],
               findings=findings,
               decisions=[{"id": n.id, "title": n.title, "status": n.data.get("status"),
                           "at": n.payload["created_at"]} for n in decisions],
               manuscripts=[{"id": n.id, "title": n.title, "root": n.data.get("root")} for n in ms],
               releases=[{"name": r.name, "kind": r.kind, "commit": r.commit, "created_at": r.created_at}
                         for r in db.scalars(select(m.ReleaseIndex).where(m.ReleaseIndex.repo_id == ctx.repo.id)
                                             .order_by(m.ReleaseIndex.created_at.desc()).limit(5))])
    return out


def _commit_out(c: m.Commit, parents: list[str] | None = None) -> dict:
    return {"oid": c.oid, "message": c.message, "subject": c.message.strip().splitlines()[0] if c.message.strip() else "",
            "author": {"name": c.author_name, "email": c.author_email}, "created_at": c.created_at,
            "n_experiments": c.n_experiments, "n_artifacts": c.n_artifacts, "files_changed": c.files_changed,
            "research_changes": c.research_changes, "code_refs": c.code_refs, "parents": parents}


@router.get("/commits", tags=["commits"])
def list_commits(rev: str | None = None, limit: int = Query(50, le=500), cursor: str | None = None,
                 ctx: Ctx = Depends(read_ctx)):
    """Commits reachable from ``rev`` (default branch), newest first. Cursor = last commit id seen."""
    head = ctx.resolve(rev)
    if head is None:
        return {"items": [], "next_cursor": None}
    lr = ctx.local
    ids = list(lr.iter_ancestry(head, limit=None))
    if cursor:
        ids = ids[ids.index(cursor) + 1:] if cursor in ids else []
    ids = ids[: limit + 1]
    rows = {c.oid: c for c in ctx.db.scalars(select(m.Commit).where(m.Commit.repo_id == ctx.repo.id,
                                                                     m.Commit.oid.in_(ids)))}
    parents: dict[str, list[str]] = {}
    for cp in ctx.db.scalars(select(m.CommitParent).where(m.CommitParent.repo_id == ctx.repo.id,
                                                          m.CommitParent.child.in_(ids)).order_by(m.CommitParent.position)):
        parents.setdefault(cp.child, []).append(cp.parent)
    items = []
    for i in ids[:limit]:
        if i in rows:
            items.append(_commit_out(rows[i], parents.get(i, [])))
        else:  # not indexed yet (ingestion pending): serve straight from the object store
            c = lr.read_commit(i)
            items.append({"oid": i, "message": c.message, "subject": c.message.strip().splitlines()[0],
                          "author": c.author, "created_at": c.created_at, "parents": c.parents, "indexing": True,
                          "n_experiments": len(c.experiment_refs), "n_artifacts": len(c.artifact_versions),
                          "files_changed": {}, "research_changes": [], "code_refs": c.code_refs})
    refs: dict[str, list[str]] = {}
    for name, t in ctx.refs().items():
        try:
            refs.setdefault(lr.peel_to_commit(t), []).append(name)
        except Exception:  # noqa: BLE001,S112 — refs to non-commit objects are skipped
            continue
    for it in items:
        it["refs"] = refs.get(it["oid"], [])
    return {"items": items, "next_cursor": ids[limit - 1] if len(ids) > limit else None}


@router.get("/commits/{rev}", tags=["commits"])
def get_commit(rev: str, ctx: Ctx = Depends(read_ctx)):
    cid = ctx.require_commit(rev)
    lr = ctx.local
    c = lr.read_commit(cid)
    parent = c.parents[0] if c.parents else None
    md = diff_manifests(lr.commit_manifest(parent), lr.commit_manifest(cid))
    pn, pe = lr.commit_graph_ids(parent)
    cn, ce = lr.commit_graph_ids(cid)
    return {"oid": cid, **c.to_payload(), "files": md.to_dict(),
            "research": {"added": sorted(set(cn) - set(pn)), "removed": sorted(set(pn) - set(cn)),
                         "modified": sorted(k for k in cn if k in pn and pn[k] != cn[k]),
                         "edges_added": sorted(set(ce) - set(pe)), "edges_removed": sorted(set(pe) - set(ce))}}


@router.get("/compare", tags=["commits"])
def compare(a: str, b: str, ctx: Ctx = Depends(read_ctx)):
    """Semantic comparison of two research states (commits, branches, tags or releases)."""
    ca, cb = ctx.require_commit(a), ctx.require_commit(b)
    lr = ctx.local
    base = lr.merge_base(ca, cb)
    d = semantic_diff(lr, ca, cb)
    d["merge_base"] = base
    return json.loads(json.dumps(d, default=str))


@router.get("/branches", tags=["branches"])
def branches(ctx: Ctx = Depends(read_ctx)):
    lr = ctx.local
    head = ctx.resolve(None)
    out = []
    for name, target in sorted(ctx.refs().items()):
        if not name.startswith("refs/heads/"):
            continue
        c = lr.read_commit(target)
        ahead = behind = None
        if head and head != target:
            base = lr.merge_base(head, target)
            ahead = sum(1 for x in lr.iter_ancestry(target, limit=2000) if not (base and lr.is_ancestor(x, base)))
            behind = sum(1 for x in lr.iter_ancestry(head, limit=2000) if not (base and lr.is_ancestor(x, base)))
        out.append({"name": name.removeprefix("refs/heads/"), "commit": target, "subject": c.message.strip().splitlines()[0],
                    "updated": c.created_at, "author": c.author.get("name"), "ahead": ahead, "behind": behind,
                    "default": name == ctx.repo.head_ref})
    return out


@router.get("/tags", tags=["tags"])
def tags(ctx: Ctx = Depends(read_ctx)):
    return [{"name": n.removeprefix("refs/tags/"), "target": t} for n, t in sorted(ctx.refs().items())
            if n.startswith("refs/tags/")]


@router.get("/tree", tags=["objects"])
def tree(rev: str | None = None, prefix: str = "", ctx: Ctx = Depends(read_ctx)):
    st = _state(ctx, rev)
    files = [{"path": p, "kind": e.kind, "size": e.size, "blob": e.blob, "uri": e.uri, "digest": e.digest}
             for p, e in st.manifest.items() if p.startswith(prefix)]
    return {"commit": st.commit, "files": files[:5000], "truncated": len(files) > 5000}


@router.get("/files", tags=["objects"])
def file_content(path: str, rev: str | None = None, ctx: Ctx = Depends(read_ctx)):
    st = _state(ctx, rev)
    e = st.manifest.get(path)
    if not e:
        raise ApiError(404, "not_found", f"{path} not in this revision")
    if e.kind == "external":
        return {"path": path, "external": True, "uri": e.uri, "digest": e.digest}
    data = st.read_bytes(path)
    if data is None:
        raise ApiError(404, "object_not_found", "file bytes not stored on server")
    if is_probably_text(data) and len(data) <= 2_000_000:
        return {"path": path, "text": data.decode("utf-8", "replace"), "size": len(data), "blob": e.blob}
    exp, sig = sign(ctx.repo.id, e.blob)
    return {"path": path, "binary": True, "size": len(data), "blob": e.blob,
            "download_url": f"/api/v1/blobs/{ctx.repo.id}/{e.blob}?exp={exp}&sig={sig}",
            "content_type": mimetypes.guess_type(path)[0]}


@router.get("/file-diff", tags=["objects"])
def file_diff(path: str, a: str, b: str, ctx: Ctx = Depends(read_ctx)):
    A, B = _state(ctx, a), _state(ctx, b)
    x, y = A.read_text(path) or "", B.read_text(path) or ""
    return {"path": path, "old": x, "new": y, "patch": unified_text_diff(x, y, path, path)}


@router.get("/objects/{oid}/signed-url", tags=["objects"])
def signed_url(oid: str, ctx: Ctx = Depends(read_ctx)):
    if not is_hash(oid) or not ctx.local.store.has(oid):
        raise ApiError(404, "object_not_found", "object not found")
    exp, sig = sign(ctx.repo.id, oid)
    return {"url": f"/api/v1/blobs/{ctx.repo.id}/{oid}?exp={exp}&sig={sig}", "expires_at": exp}


# ============================================================================ graph


@router.get("/graph", tags=["graph"])
def graph(rev: str | None = None, types: list[str] = Query(None), edge_types: list[str] = Query(None),
          include_proposed: bool = True, limit: int = Query(400, le=5000), ctx: Ctx = Depends(read_ctx)):
    g = _state(ctx, rev).graph
    nodes = [n for n in g.nodes.values() if not types or n.type in types]
    ids = {n.id for n in nodes[:limit]}
    edges = [e for e in g.edges.values() if e.source in ids and e.target in ids
             and (not edge_types or e.type in edge_types)
             and (include_proposed or e.payload["review_status"] == "accepted")]
    return {"nodes": [{"id": n.id, "type": n.type, "title": n.title, "status": n.data.get("status"),
                       "version": n.payload["version"]} for n in nodes[:limit]],
            "edges": [_edge_out(e) for e in edges], "total_nodes": len(nodes), "truncated": len(nodes) > limit}


@router.get("/graph/neighborhood", tags=["graph"])
def neighborhood(entity: str, depth: int = Query(1, ge=1, le=4), rev: str | None = None,
                 direction: str = Query("both", pattern="^(both|dependencies|dependents)$"),
                 ctx: Ctx = Depends(read_ctx)):
    """Server-side subgraph extraction via a recursive SQL query over the indexed snapshot."""
    cid = ctx.require_commit(rev)
    snap = ctx.local.read_commit(cid).graph_snapshot
    indexed = ctx.db.scalar(select(m.GraphSnapshot.id).where(m.GraphSnapshot.repo_id == ctx.repo.id,
                                                             m.GraphSnapshot.snapshot == snap))
    if indexed:
        ids = _sql_neighborhood(ctx.db, ctx.repo.id, snap, entity, depth, direction)
        st = ResearchState.load(ctx.local, cid)
    else:  # not indexed yet → same answer computed in memory
        st = ResearchState.load(ctx.local, cid)
        g = st.graph
        if entity not in g.nodes:
            raise ApiError(404, "not_found", f"{entity} not in this revision")
        ids = {entity}
        if direction in ("both", "dependencies"):
            ids |= {n for n, _, _ in g.ancestors(entity, depth, include_proposed=True)}
        if direction in ("both", "dependents"):
            ids |= {n for n, _, _ in g.descendants(entity, depth, include_proposed=True)}
        if direction == "both":
            nodes, _ = g.subgraph(entity, depth)
            ids |= set(nodes)
    g = st.graph
    if entity not in g.nodes:
        raise ApiError(404, "not_found", f"{entity} not in this revision")
    edges = [e for e in g.edges.values() if e.source in ids and e.target in ids]
    return {"center": entity, "nodes": [{"id": n.id, "type": n.type, "title": n.title, "status": n.data.get("status"),
                                         "version": n.payload["version"]} for k in sorted(ids) if (n := g.nodes.get(k))],
            "edges": [_edge_out(e) for e in edges], "via": "sql" if indexed else "memory"}


def _sql_neighborhood(db: Session, repo_id: str, snap: str, entity: str, depth: int, direction: str) -> set[str]:
    # Only module constants (edge-type names) are interpolated below; all user input is bound as parameters.
    fwd = ",".join(f"'{t}'" for t in sorted(FORWARD_DEP))
    rev = ",".join(f"'{t}'" for t in sorted(REVERSE_DEP))
    deps_sql = f"""
      SELECT e.target AS nid FROM snapshot_edges e WHERE e.repo_id=:r AND e.snapshot=:s AND e.source=w.nid
             AND e.edge_type IN ({fwd}) AND e.review_status != 'rejected'
      UNION SELECT e.source FROM snapshot_edges e WHERE e.repo_id=:r AND e.snapshot=:s AND e.target=w.nid
             AND e.edge_type IN ({rev}) AND e.review_status != 'rejected'"""
    dependents_sql = f"""
      SELECT e.source AS nid FROM snapshot_edges e WHERE e.repo_id=:r AND e.snapshot=:s AND e.target=w.nid
             AND e.edge_type IN ({fwd}) AND e.review_status != 'rejected'
      UNION SELECT e.target FROM snapshot_edges e WHERE e.repo_id=:r AND e.snapshot=:s AND e.source=w.nid
             AND e.edge_type IN ({rev}) AND e.review_status != 'rejected'"""
    any_sql = """
      SELECT e.target AS nid FROM snapshot_edges e WHERE e.repo_id=:r AND e.snapshot=:s AND e.source=w.nid
      UNION SELECT e.source FROM snapshot_edges e WHERE e.repo_id=:r AND e.snapshot=:s AND e.target=w.nid"""
    step = {"dependencies": deps_sql, "dependents": dependents_sql, "both": any_sql}[direction]
    # recursive walk; the step query is evaluated per frontier node via a lateral-style join
    q = text(f"""
      WITH RECURSIVE walk(nid, depth) AS (
        SELECT CAST(:e AS VARCHAR(160)), 0
        UNION
        SELECT CAST(x.nid AS VARCHAR(160)), w.depth + 1 FROM walk w, LATERAL ({step}) AS x WHERE w.depth < :d
      ) SELECT DISTINCT nid FROM walk""") if is_postgres() else None
    if q is not None:
        return {r[0] for r in db.execute(q, {"r": repo_id, "s": snap, "e": entity, "d": depth})}
    # SQLite has no LATERAL: express the step as a join on the edge table instead
    if direction == "dependencies":
        join = f"""SELECT CASE WHEN e.edge_type IN ({fwd}) THEN e.target ELSE e.source END, w.depth + 1
                   FROM walk w JOIN snapshot_edges e ON e.repo_id=:r AND e.snapshot=:s AND e.review_status!='rejected'
                   AND ((e.source=w.nid AND e.edge_type IN ({fwd})) OR (e.target=w.nid AND e.edge_type IN ({rev})))"""
    elif direction == "dependents":
        join = f"""SELECT CASE WHEN e.edge_type IN ({fwd}) THEN e.source ELSE e.target END, w.depth + 1
                   FROM walk w JOIN snapshot_edges e ON e.repo_id=:r AND e.snapshot=:s AND e.review_status!='rejected'
                   AND ((e.target=w.nid AND e.edge_type IN ({fwd})) OR (e.source=w.nid AND e.edge_type IN ({rev})))"""
    else:
        join = """SELECT CASE WHEN e.source=w.nid THEN e.target ELSE e.source END, w.depth + 1
                  FROM walk w JOIN snapshot_edges e ON e.repo_id=:r AND e.snapshot=:s
                  AND (e.source=w.nid OR e.target=w.nid)"""
    q2 = text(f"WITH RECURSIVE walk(nid, depth) AS (SELECT :e, 0 UNION {join} WHERE w.depth < :d) "
              "SELECT DISTINCT nid FROM walk")
    return {r[0] for r in db.execute(q2, {"r": repo_id, "s": snap, "e": entity, "d": depth})}


@router.get("/graph/path", tags=["graph"])
def graph_path(src: str, dst: str, rev: str | None = None, ctx: Ctx = Depends(read_ctx)):
    g = _state(ctx, rev).graph
    return {"paths": g.dependency_paths(src, dst)}


@router.get("/graph/impact", tags=["graph"])
def graph_impact(entity: str, rev: str | None = None, ctx: Ctx = Depends(read_ctx)):
    try:
        return impact(ctx.local, entity, ctx.require_commit(rev))
    except KeyError:
        raise ApiError(404, "not_found", f"{entity} not found") from None


@router.get("/graph/history", tags=["graph"])
def graph_history(a: str, b: str, ctx: Ctx = Depends(read_ctx)):
    """Historical graph comparison between two revisions."""
    ga, gb = _state(ctx, a).graph, _state(ctx, b).graph
    return {"nodes_added": sorted(set(gb.nodes) - set(ga.nodes)), "nodes_removed": sorted(set(ga.nodes) - set(gb.nodes)),
            "nodes_changed": sorted(k for k in gb.nodes if k in ga.nodes and ga.nodes[k].version_id != gb.nodes[k].version_id),
            "edges_added": sorted(set(gb.edges) - set(ga.edges)), "edges_removed": sorted(set(ga.edges) - set(gb.edges))}


@router.get("/graph/stale", tags=["graph"])
def graph_stale(rev: str | None = None, ctx: Ctx = Depends(read_ctx)):
    g = _state(ctx, rev).graph
    return {"stale_edges": [_edge_out(e) for e in g.stale_edges()], "orphans": g.orphans()}


@router.get("/entities", tags=["graph"])
def entities(type: str | None = None, rev: str | None = None, q: str | None = None, ctx: Ctx = Depends(read_ctx)):
    st = ctx.resolve(rev)
    if st is None:
        return []
    g = ResearchState.load(ctx.local, st).graph
    out = [n for n in g.nodes.values() if (not type or n.type == type)]
    if q:
        ql = q.lower()
        out = [n for n in out if ql in n.title.lower() or ql in n.id.lower()]
    return [_node_out(n) for n in sorted(out, key=lambda n: (n.payload["created_at"], n.id), reverse=True)]


@router.get("/entities/{entity_id}", tags=["graph"])
def entity(entity_id: str, rev: str | None = None, ctx: Ctx = Depends(read_ctx)):
    cid = ctx.require_commit(rev)
    st = ResearchState.load(ctx.local, cid)
    g = st.graph
    n = g.nodes.get(entity_id)
    if not n:
        raise ApiError(404, "not_found", f"{entity_id} not in this revision")
    hist = ctx.local.entity_history(entity_id, cid)
    out = _node_out(n)
    out["history"] = [{"version_id": h["version_id"], "version": h["version"], "created_at": h["created_at"],
                       "author": h["author"].get("name"), "status": h["data"].get("status"),
                       "title": str(h["data"].get("title") or h["data"].get("text") or "")[:200]} for h in hist]
    out["out_edges"] = [_edge_out(e) for e in g.out_edges(entity_id)]
    out["in_edges"] = [_edge_out(e) for e in g.in_edges(entity_id)]
    if n.type == "claim":
        ev = g.evidence_for(entity_id)
        chain = []
        for e in ev["supports"] + ev["contradicts"]:
            src = g.nodes.get(e.source)
            chain.append({"edge": _edge_out(e), "evidence": _node_out(src) if src else None,
                          "is_current_version": bool(src and src.version_id == e.source_version),
                          "upstream": [{"id": a, "type": g.nodes[a].type, "title": g.nodes[a].title, "via": via.type,
                                        "depth": d} for a, d, via in g.ancestors(e.source) if a in g.nodes]})
        out["evidence_chain"] = chain
    if n.type == "run":
        out["reproducibility"] = reproducibility_report(ctx.local, entity_id, cid)
        out["claims"] = [e.target for e in g.out_edges(entity_id, {"SUPPORTS", "CONTRADICTS"})]
    comments = ctx.db.scalars(select(m.Comment).where(m.Comment.project_id == ctx.project.id,
                                                      m.Comment.subject == entity_id).order_by(m.Comment.created_at))
    out["comments"] = [_comment_out(ctx.db, c) for c in comments]
    return out


@router.get("/entities/{entity_id}/blob", tags=["objects"])
def entity_blob(entity_id: str, field: str = Query(..., pattern=r"^[a-z_]+_blob$|^blob$"), rev: str | None = None,
                ctx: Ctx = Depends(read_ctx)):
    g = _state(ctx, rev).graph
    n = g.nodes.get(entity_id)
    if not n or not isinstance(n.data.get(field), str) or not is_hash(n.data[field]):
        raise ApiError(404, "not_found", "no such blob on this entity")
    oid = n.data[field]
    if not ctx.local.store.has(oid):
        raise ApiError(404, "object_not_found", "bytes not stored")
    data = ctx.local.store.get_bytes(oid)
    if is_probably_text(data):
        return {"text": data.decode("utf-8", "replace")[:5_000_000]}
    exp, sig = sign(ctx.repo.id, oid)
    return {"download_url": f"/api/v1/blobs/{ctx.repo.id}/{oid}?exp={exp}&sig={sig}"}


# ============================================================================ experiments / datasets


@router.get("/experiments", tags=["experiments"])
def experiments(rev: str | None = None, status: str | None = None, group: str | None = None,
                ctx: Ctx = Depends(read_ctx)):
    cid = ctx.resolve(rev)
    if cid is None:
        return []
    g = ResearchState.load(ctx.local, cid).graph
    out = []
    for n in g.nodes.values():
        if n.type != "run":
            continue
        d = n.data
        if status and d.get("status") != status or group and d.get("group") != group:
            continue
        out.append({"id": n.id, "version_id": n.version_id, "name": d.get("name"), "status": d.get("status"),
                    "group": d.get("group"), "started_at": d.get("started_at"), "ended_at": d.get("ended_at"),
                    "metrics": {k: v.get("last") for k, v in (d.get("metrics") or {}).items()},
                    "config": d.get("config"), "seeds": d.get("seeds"), "git": (d.get("git") or {}).get("commit"),
                    "wall_seconds": (d.get("resources") or {}).get("wall_seconds"),
                    "datasets": [{"id": e.target, "version": e.target_version,
                                  "current": bool(g.nodes.get(e.target) and g.nodes[e.target].version_id == e.target_version)}
                                 for e in g.out_edges(n.id, {"USES"})],
                    "hypotheses": [e.target for e in g.out_edges(n.id, {"TESTS"})],
                    "limitations": d.get("limitations", [])})
    return sorted(out, key=lambda x: x["started_at"] or "", reverse=True)


@router.get("/experiments/{run_id}/metrics", tags=["experiments"])
def run_metric_series(run_id: str, rev: str | None = None, ctx: Ctx = Depends(read_ctx)):
    g = _state(ctx, rev).graph
    n = g.nodes.get(run_id)
    if not n or n.type != "run":
        raise ApiError(404, "not_found", "run not found")
    series: dict[str, list] = {}
    b = n.data.get("metrics_blob")
    if b and ctx.local.store.has(b):
        for line in ctx.local.store.get_bytes(b).decode().splitlines():
            try:
                e = json.loads(line)
            except json.JSONDecodeError:
                continue
            series.setdefault(e["name"], []).append({"step": e.get("step"), "value": e.get("value"), "ts": e.get("ts")})
    return {"run": run_id, "series": series}


class CompareIn(BaseModel):
    runs: list[str] = Field(min_length=1, max_length=50)
    rev: str | None = None


@router.post("/experiments/compare", tags=["experiments"])
def compare_runs(body: CompareIn, ctx: Ctx = Depends(read_ctx)):
    from rvc_core.diff import flatten

    g = _state(ctx, body.rev).graph
    nodes = [g.nodes[r] for r in body.runs if r in g.nodes and g.nodes[r].type == "run"]
    if not nodes:
        raise ApiError(404, "not_found", "no matching runs")
    cfgs = {n.id: flatten(n.data.get("config") or {}) for n in nodes}
    keys = sorted({k for c in cfgs.values() for k in c})
    metrics = sorted({k for n in nodes for k in (n.data.get("metrics") or {})})
    groups: dict[str, list] = {}
    for n in nodes:
        groups.setdefault(n.data.get("group") or n.data.get("name"), []).append(n)
    stats = {}
    for gname, ns in groups.items():
        stats[gname] = {}
        for mt in metrics:
            vals = [x.data.get("metrics", {}).get(mt, {}).get("last") for x in ns]
            vals = [v for v in vals if isinstance(v, (int, float))]
            if vals:
                stats[gname][mt] = {"n": len(vals), "mean": statistics.fmean(vals),
                                    "std": statistics.stdev(vals) if len(vals) > 1 else None,
                                    "min": min(vals), "max": max(vals)}
    return {"runs": [n.id for n in nodes],
            "config": {k: {n.id: cfgs[n.id].get(k) for n in nodes} for k in keys},
            "config_differs": [k for k in keys if len({json.dumps(cfgs[n.id].get(k), sort_keys=True, default=str)
                                                       for n in nodes}) > 1],
            "metrics": {mt: {n.id: (n.data.get("metrics") or {}).get(mt, {}).get("last") for n in nodes} for mt in metrics},
            "group_stats": stats,
            "environment": {n.id: {"python": (n.data.get("environment") or {}).get("python"),
                                   "git": (n.data.get("git") or {}).get("commit"), "seeds": n.data.get("seeds"),
                                   "gpu": [x.get("name") for x in ((n.data.get("gpu") or {}).get("gpus") or [])],
                                   "resources": n.data.get("resources")} for n in nodes},
            "datasets": {n.id: [{"id": e.target, "version": e.target_version} for e in g.out_edges(n.id, {"USES"})]
                         for n in nodes},
            "note": "Descriptive statistics only; no significance test was performed."}


@router.get("/datasets", tags=["datasets"])
def datasets(rev: str | None = None, ctx: Ctx = Depends(read_ctx)):
    cid = ctx.resolve(rev)
    if cid is None:
        return []
    g = ResearchState.load(ctx.local, cid).graph
    out = []
    for n in g.nodes.values():
        if n.type != "dataset":
            continue
        d = n.data
        users = [e.source for e in g.in_edges(n.id, {"USES"})]
        out.append({"id": n.id, "name": d.get("name"), "version_label": d.get("version_label"),
                    "records": d.get("records"), "splits": d.get("splits"), "kind": d.get("kind"),
                    "schema": d.get("schema"), "license": d.get("license"), "source": d.get("source"),
                    "versions": n.payload["version"], "used_by": len(users),
                    "used_by_previous_version": sum(1 for e in g.in_edges(n.id, {"USES"}) if e.target_version != n.version_id)})
    return out


@router.get("/datasets/{entity_id}/diff", tags=["datasets"])
def dataset_diff(entity_id: str, a: str | None = None, b: str | None = None, ctx: Ctx = Depends(read_ctx)):
    cid = ctx.require_commit(None)
    hist = ctx.local.entity_history(entity_id, cid)
    if not hist:
        raise ApiError(404, "not_found", "dataset not found")

    def pick(lbl, default):
        if not lbl:
            return default
        for h in hist:
            if h["data"].get("version_label") == lbl or h["version_id"] == lbl:
                return h["version_id"]
        raise ApiError(404, "not_found", f"version {lbl} not found")

    new = pick(b, hist[0]["version_id"])
    old = pick(a, hist[1]["version_id"] if len(hist) > 1 else hist[0]["version_id"])
    return {"versions": [{"version_id": h["version_id"], "label": h["data"].get("version_label"),
                          "records": h["data"].get("records"), "created_at": h["created_at"]} for h in hist],
            "diff": diff_dataset_versions(ctx.local, old, new)}


# ============================================================================ claims / hypotheses / decisions / reviews


@router.get("/claims", tags=["claims"])
def claims(rev: str | None = None, category: str | None = None, evidence: str | None = None,
           ctx: Ctx = Depends(read_ctx)):
    cid = ctx.resolve(rev)
    if cid is None:
        return []
    g = ResearchState.load(ctx.local, cid).graph
    flagged: dict[str, list[str]] = {}
    for f in ctx.db.scalars(select(m.AuditFinding).where(m.AuditFinding.project_id == ctx.project.id,
                                                         m.AuditFinding.active.is_(True),
                                                         m.AuditFinding.status.in_(["open", "acknowledged"]))):
        for e in f.entities:
            flagged.setdefault(e, []).append(f.code)
    out = []
    for n in g.nodes.values():
        if n.type != "claim":
            continue
        ev = g.evidence_for(n.id)
        status = "contradicted" if ev["contradicts"] else "supported" if ev["supports"] else "none"
        if category and n.data.get("category") != category or evidence and status != evidence:
            continue
        stale = any(e.source_version and g.nodes.get(e.source) and g.nodes[e.source].version_id != e.source_version
                    for e in ev["supports"])
        out.append({"id": n.id, "text": n.data.get("text"), "category": n.data.get("category"),
                    "status": n.data.get("status"), "source": n.data.get("source"), "evidence_status": status,
                    "evidence_count": len(ev["supports"]) + len(ev["contradicts"]),
                    "proposed_evidence": sum(1 for e in ev["supports"] if e.payload["review_status"] == "proposed"),
                    "origin": n.data.get("origin"), "values": n.data.get("values"), "stale_evidence": stale,
                    "findings": flagged.get(n.id, [])})
    return out


@router.get("/timeline", tags=["decisions"])
def research_timeline(rev: str | None = None, ctx: Ctx = Depends(read_ctx)):
    cid = ctx.resolve(rev)
    return timeline(ctx.local, cid) if cid else []


# ============================================================================ manuscripts


@router.get("/manuscripts", tags=["manuscripts"])
def manuscripts(rev: str | None = None, ctx: Ctx = Depends(read_ctx)):
    cid = ctx.resolve(rev)
    if cid is None:
        return []
    st = ResearchState.load(ctx.local, cid)
    return [{"id": n.id, "title": n.title, "root": n.data.get("root"), "format": n.data.get("format"),
             "venue": n.data.get("venue")} for n in st.manuscripts()]


@router.get("/manuscripts/{ms_id}", tags=["manuscripts"])
def manuscript(ms_id: str, rev: str | None = None, ctx: Ctx = Depends(read_ctx)):
    st = _state(ctx, rev)
    n = find_manuscript(st, ms_id)
    doc = st.parse_manuscript(n.data["root"], n.data.get("format"))
    g = st.graph
    claims_by_loc: dict[str, list] = {}
    for c in g.nodes.values():
        if c.type == "claim":
            src = c.data.get("source") or {}
            if src.get("path") in doc.files:
                ev = g.evidence_for(c.id)
                claims_by_loc.setdefault(f"{src.get('path')}:{src.get('line')}", []).append(
                    {"id": c.id, "text": c.data.get("text"), "category": c.data.get("category"),
                     "evidence": len(ev["supports"]) + len(ev["contradicts"]), "line": src.get("line"),
                     "path": src.get("path")})
    findings = [{"id": f.finding_id, "code": f.code, "severity": f.severity, "title": f.title,
                 "explanation": f.explanation, "evidence": f.evidence, "entities": f.entities}
                for f in ctx.db.scalars(select(m.AuditFinding).where(
                    m.AuditFinding.project_id == ctx.project.id, m.AuditFinding.active.is_(True),
                    m.AuditFinding.status.in_(["open", "acknowledged"])))
                if any((ev.get("path") in doc.files) for ev in f.evidence) or n.id in f.entities]
    return {"id": n.id, "title": doc.title or n.title, "root": doc.root, "commit": st.commit, "files": doc.files,
            "abstract": doc.abstract,
            "sections": [{"number": s.number, "title": s.title, "level": s.level, "file": s.file, "line": s.line,
                          "end_line": s.end_line, "label": s.label, "sentences": len(s.sentences)} for s in doc.sections],
            "floats": [{"kind": f.kind, "label": f.label, "caption": f.caption, "file": f.file, "line": f.line,
                        "rows": f.rows, "graphics": f.graphics} for f in doc.floats],
            "citations": doc.citations, "refs": doc.refs, "labels": doc.labels, "warnings": doc.warnings,
            "bibliography": doc.bibliography, "claims": claims_by_loc, "findings": findings}


@router.get("/manuscripts/{ms_id}/history", tags=["manuscripts"])
def manuscript_hist(ms_id: str, ctx: Ctx = Depends(read_ctx)):
    from rvc_intel.manuscripts import manuscript_history

    head = ctx.resolve(None)
    if head is None:
        return []
    return manuscript_history(ctx.local, ms_id, start=head)


@router.get("/manuscripts/{ms_id}/diff", tags=["manuscripts"])
def manuscript_diff(ms_id: str, a: str, b: str, ctx: Ctx = Depends(read_ctx)):
    A, B = _state(ctx, a), _state(ctx, b)
    na, nb = find_manuscript(A, ms_id), find_manuscript(B, ms_id)
    da = A.parse_manuscript(na.data["root"], na.data.get("format"))
    db_ = B.parse_manuscript(nb.data["root"], nb.data.get("format"))
    return diff_documents(da, db_)


# ============================================================================ releases


@router.get("/releases", tags=["releases"])
def releases(ctx: Ctx = Depends(read_ctx)):
    out = []
    for name, oid in sorted(ctx.refs().items()):
        if name.startswith("refs/releases/"):
            p = ctx.local.get(oid, "release")
            out.append({"name": p["name"], "kind": p["kind"], "commit": p["commit"], "id": oid,
                        "created_at": p["created_at"], "message": p["message"], "runs": len(p["runs"]),
                        "datasets": len(p["datasets"]), "manuscripts": len(p["manuscripts"]),
                        "author": p["author"].get("name")})
    return sorted(out, key=lambda r: r["created_at"])


@router.get("/releases/{name}", tags=["releases"])
def release(name: str, ctx: Ctx = Depends(read_ctx)):
    oid = ctx.refs().get(f"refs/releases/{name}")
    if not oid:
        raise ApiError(404, "not_found", "release not found")
    return {"id": oid, **ctx.local.get(oid, "release")}


@router.get("/releases/{a}/compare/{b}", tags=["releases"])
def release_compare(a: str, b: str, ctx: Ctx = Depends(read_ctx)):
    ra, rb = release(a, ctx), release(b, ctx)
    d = semantic_diff(ctx.local, ra["commit"], rb["commit"])
    g = ResearchState.load(ctx.local, rb["commit"]).graph
    reviews = []
    for n in g.nodes.values():
        if n.type == "review_comment":
            resp = [g.nodes[e.source].data for e in g.in_edges(n.id, {"RESPONDS_TO"}) if e.source in g.nodes]
            reviews.append({"id": n.id, "reviewer": n.data.get("reviewer"), "text": n.data.get("text"),
                            "status": n.data.get("status"), "section": n.data.get("section"),
                            "responses": [x.get("text") for x in resp]})
    return json.loads(json.dumps({"from": ra, "to": rb, "semantic": d, "reviews": reviews}, default=str))


# ============================================================================ audit


@router.get("/audits", tags=["audits"])
def findings(status: str | None = None, include_inactive: bool = False, ctx: Ctx = Depends(read_ctx)):
    q = select(m.AuditFinding).where(m.AuditFinding.project_id == ctx.project.id)
    if not include_inactive:
        q = q.where(m.AuditFinding.active.is_(True))
    if status:
        q = q.where(m.AuditFinding.status == status)
    order = {"error": 0, "warning": 1, "info": 2}
    rows = sorted(ctx.db.scalars(q), key=lambda f: (order.get(f.severity, 3), f.tier, f.code))
    last = ctx.db.scalar(select(m.Job).where(m.Job.project_id == ctx.project.id, m.Job.kind == "audit")
                         .order_by(m.Job.created_at.desc()).limit(1))
    return {"findings": [{"id": f.finding_id, "code": f.code, "severity": f.severity, "tier": f.tier, "title": f.title,
                          "explanation": f.explanation, "evidence": f.evidence, "entities": f.entities,
                          "suggestion": f.suggestion, "model": f.model, "status": f.status, "status_note": f.status_note,
                          "commit": f.commit, "first_seen": f.first_seen, "last_seen": f.last_seen, "active": f.active}
                         for f in rows],
            "last_run": {"status": last.status, "at": last.finished_at or last.created_at,
                         "error": last.error[:500] if last.error else None} if last else None,
            "disclaimer": "Findings mark places to check; they are not judgments about research integrity."}


class AuditRunIn(BaseModel):
    rev: str | None = None
    use_ai: bool = False


@router.post("/audits/run", status_code=202, tags=["audits"])
def run_audit_job(body: AuditRunIn, ctx: Ctx = Depends(write_ctx)):
    cid = ctx.require_commit(body.rev)
    j = enqueue(ctx.db, "audit", {"project_id": ctx.project.id, "commit": cid, "use_ai": body.use_ai},
                project_id=ctx.project.id, dedup_key=f"audit:{ctx.project.id}")
    ctx.db.commit()
    return {"job": j.id, "status": ctx.db.get(m.Job, j.id).status}


class FindingStatusIn(BaseModel):
    status: str = Field(pattern="^(open|acknowledged|resolved|dismissed)$")
    note: str = ""


@router.patch("/audits/{finding_id}", tags=["audits"])
def set_finding(finding_id: str, body: FindingStatusIn, ctx: Ctx = Depends(comment_ctx)):
    f = ctx.db.scalar(select(m.AuditFinding).where(m.AuditFinding.project_id == ctx.project.id,
                                                   m.AuditFinding.finding_id == finding_id))
    if not f:
        raise ApiError(404, "not_found", "finding not found")
    f.status, f.status_note, f.status_by = body.status, body.note, ctx.principal.user.id
    ctx.db.add(m.ActivityEvent(project_id=ctx.project.id, actor_id=ctx.principal.user.id, kind="finding",
                               summary=f"{ctx.principal.user.name} marked “{f.title}” {body.status}"))
    ctx.db.commit()
    return {"id": finding_id, "status": body.status}


# ============================================================================ search / assistant


@router.get("/search", tags=["search"])
def search(q: str = Query(min_length=1, max_length=300), limit: int = Query(20, le=100), ctx: Ctx = Depends(read_ctx)):
    """Keyword search over indexed entity versions (latest version per entity) and commits."""
    like = f"%{q.lower()}%"
    ev = list(ctx.db.scalars(select(m.EntityVersion).where(
        m.EntityVersion.repo_id == ctx.repo.id, func.lower(m.EntityVersion.search_text).like(like))
        .order_by(m.EntityVersion.created_at.desc()).limit(limit * 3)))
    seen, items = set(), []
    for v in ev:
        if v.entity_id in seen:
            continue
        seen.add(v.entity_id)
        items.append({"kind": "entity", "id": v.entity_id, "type": v.entity_type, "title": v.title[:200],
                      "status": v.status, "version": v.version})
    cs = ctx.db.scalars(select(m.Commit).where(m.Commit.repo_id == ctx.repo.id, func.lower(m.Commit.message).like(like))
                        .order_by(m.Commit.created_at.desc()).limit(limit))
    items += [{"kind": "commit", "id": c.oid, "title": c.message.strip().splitlines()[0][:200], "at": c.created_at}
              for c in cs]
    return {"items": items[:limit]}


class AskIn(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    rev: str | None = None
    use_ai: bool = True


def _gateway(ctx: Ctx):
    from rvc_intel.providers import AIConfig, ModelGateway

    from ..security import decrypt_secret
    from ..storage import repo_dir

    ai = dict((ctx.project.settings or {}).get("ai") or {})
    enc = ai.pop("api_key_encrypted", None)
    ai.pop("has_api_key", None)
    cfg = AIConfig.from_dict(ai)
    gw = ModelGateway(cfg, repo_dir(ctx.repo.id) / "ai-cache.db")
    if enc and cfg.enabled:
        key = decrypt_secret(enc)
        import os as _os

        envname = {"anthropic": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY", "openrouter": "OPENROUTER_API_KEY",
                   "gemini": "GEMINI_API_KEY", "openai_compatible": "RVC_AI_API_KEY"}.get(cfg.provider)
        if envname and cfg.provider != "anthropic":
            _os.environ.setdefault(envname, key)  # BYOK for httpx providers
        if cfg.provider == "anthropic":
            from rvc_intel.providers import AnthropicProvider

            gw._provider, gw._built = AnthropicProvider(api_key=key, base_url=cfg.base_url,
                                                        fallbacks=cfg.anthropic_fallbacks), True
    return gw


@router.post("/assistant/ask", tags=["assistant"])
def assistant_ask(body: AskIn, ctx: Ctx = Depends(read_ctx)):
    from rvc_intel.assistant import ask

    cid = ctx.require_commit(body.rev)
    gw = _gateway(ctx)
    res = ask(ctx.local, body.question, cid, gw, use_ai=body.use_ai and gw.available())
    if res.get("mode") == "ai":
        usage = gw.usage_summary()
        ctx.db.add(m.UsageRecord(org_id=ctx.project.org_id, project_id=ctx.project.id, metric="ai_call", quantity=1,
                                 details={"task": "assistant", "usage": usage}))
        ctx.db.commit()
    return res


@router.post("/assistant/stream", tags=["assistant"])
def assistant_stream(body: AskIn, ctx: Ctx = Depends(read_ctx)):
    """Server-sent events: retrieval progress, sources, then the answer."""
    from rvc_intel.assistant import ask

    cid = ctx.require_commit(body.rev)
    gw = _gateway(ctx)

    def gen():
        yield "event: status\ndata: " + json.dumps({"stage": "retrieving", "state": cid[:12]}) + "\n\n"
        try:
            res = ask(ctx.local, body.question, cid, gw, use_ai=body.use_ai and gw.available())
        except Exception as e:  # noqa: BLE001
            yield "event: error\ndata: " + json.dumps({"message": str(e)}) + "\n\n"
            return
        yield "event: sources\ndata: " + json.dumps(res["sources"], default=str) + "\n\n"
        answer = res["answer"]
        for i in range(0, len(answer), 120):
            yield "event: delta\ndata: " + json.dumps({"text": answer[i:i + 120]}) + "\n\n"
        yield "event: done\ndata: " + json.dumps({k: v for k, v in res.items() if k not in ("sources", "answer")},
                                                 default=str) + "\n\n"

    return StreamingResponse(gen(), media_type="text/event-stream")


@router.get("/ai/usage", tags=["usage"])
def ai_usage(ctx: Ctx = Depends(read_ctx)):
    gw = _gateway(ctx)
    return {"config": {k: v for k, v in gw.cfg.__dict__.items()}, "available": gw.available(),
            "usage": gw.usage_summary()}


# ============================================================================ comments / review requests


def _comment_out(db: Session, c: m.Comment) -> dict:
    u = db.get(m.User, c.author_id)
    return {"id": c.id, "subject": c.subject, "body": c.body, "author": u.name if u else None,
            "author_id": c.author_id, "created_at": c.created_at, "parent_id": c.parent_id, "resolved": c.resolved}


class CommentIn(BaseModel):
    subject: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=20000)
    parent_id: str | None = None


@router.get("/comments", tags=["collaboration"])
def list_comments(subject: str | None = None, ctx: Ctx = Depends(read_ctx)):
    q = select(m.Comment).where(m.Comment.project_id == ctx.project.id)
    if subject:
        q = q.where(m.Comment.subject == subject)
    return [_comment_out(ctx.db, c) for c in ctx.db.scalars(q.order_by(m.Comment.created_at).limit(500))]


@router.post("/comments", status_code=201, tags=["collaboration"])
def add_comment(body: CommentIn, ctx: Ctx = Depends(comment_ctx)):
    if body.parent_id:
        par = ctx.db.get(m.Comment, body.parent_id)
        if not par or par.project_id != ctx.project.id:
            raise ApiError(404, "not_found", "parent comment not found")
    c = m.Comment(project_id=ctx.project.id, subject=body.subject, author_id=ctx.principal.user.id, body=body.body,
                  parent_id=body.parent_id)
    ctx.db.add(c)
    ctx.db.add(m.ActivityEvent(project_id=ctx.project.id, actor_id=ctx.principal.user.id, kind="comment",
                               summary=f"{ctx.principal.user.name} commented on {body.subject}",
                               details={"subject": body.subject}))
    ctx.db.commit()
    return _comment_out(ctx.db, c)


@router.patch("/comments/{comment_id}", tags=["collaboration"])
def edit_comment(comment_id: str, body: dict, ctx: Ctx = Depends(comment_ctx)):
    c = ctx.db.get(m.Comment, comment_id)
    if not c or c.project_id != ctx.project.id:
        raise ApiError(404, "not_found", "comment not found")
    if "body" in body:
        if c.author_id != ctx.principal.user.id:
            raise ApiError(403, "forbidden", "only the author can edit a comment")
        c.body, c.edited_at = str(body["body"])[:20000], utcnow()
    if "resolved" in body:
        c.resolved = bool(body["resolved"])
    ctx.db.commit()
    return _comment_out(ctx.db, c)


class ReviewRequestIn(BaseModel):
    title: str
    source_ref: str
    target_ref: str = "main"
    reviewer_email: str | None = None


@router.get("/review-requests", tags=["reviews"])
def list_review_requests(ctx: Ctx = Depends(read_ctx)):
    return [{"id": r.id, "title": r.title, "source_ref": r.source_ref, "target_ref": r.target_ref, "status": r.status,
             "created_at": r.created_at} for r in ctx.db.scalars(select(m.ReviewRequest).where(
                 m.ReviewRequest.project_id == ctx.project.id).order_by(m.ReviewRequest.created_at.desc()))]


@router.post("/review-requests", status_code=201, tags=["reviews"])
def create_review_request(body: ReviewRequestIn, ctx: Ctx = Depends(write_ctx)):
    ctx.require_commit(body.source_ref)
    rid = None
    if body.reviewer_email:
        u = ctx.db.scalar(select(m.User).where(m.User.email == body.reviewer_email.lower()))
        if not u:
            raise ApiError(404, "not_found", "reviewer not found")
        rid = u.id
    r = m.ReviewRequest(project_id=ctx.project.id, title=body.title, source_ref=body.source_ref,
                        target_ref=body.target_ref, requested_by=ctx.principal.user.id, reviewer_id=rid)
    ctx.db.add(r)
    ctx.db.add(m.ActivityEvent(project_id=ctx.project.id, actor_id=ctx.principal.user.id, kind="review",
                               summary=f"Review requested: {body.title}"))
    ctx.db.commit()
    return {"id": r.id}


@router.patch("/review-requests/{rid}", tags=["reviews"])
def update_review_request(rid: str, status: str = Query(pattern="^(open|approved|changes_requested|closed)$"),
                          ctx: Ctx = Depends(comment_ctx)):
    r = ctx.db.get(m.ReviewRequest, rid)
    if not r or r.project_id != ctx.project.id:
        raise ApiError(404, "not_found", "review request not found")
    r.status = status
    ctx.db.commit()
    return {"id": rid, "status": status}


@router.get("/jobs", tags=["jobs"])
def jobs(ctx: Ctx = Depends(read_ctx)):
    return [{"id": j.id, "kind": j.kind, "status": j.status, "attempts": j.attempts, "created_at": j.created_at,
             "finished_at": j.finished_at, "error": (j.error or "")[:500], "result": j.result}
            for j in ctx.db.scalars(select(m.Job).where(m.Job.project_id == ctx.project.id)
                                    .order_by(m.Job.created_at.desc()).limit(50))]


_ = (and_, or_, EDGE_TYPES)
