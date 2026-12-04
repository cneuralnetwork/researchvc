"""Deterministic ingestion of immutable objects into the relational index.

Idempotent: every insert is keyed by content ids, so re-running ingestion for the same
commits is a no-op. Never mutates history; only adds index rows for objects that exist.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from rvc_core.diff import diff_manifests
from rvc_core.repo import Repository as LocalRepo

from . import models as m


def _ts(s: str) -> datetime:
    return datetime.strptime(s[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=UTC)


def _search_text(p: dict) -> str:
    d = p["data"]
    parts = [p["entity_type"], p["entity_id"]]
    for k in ("title", "name", "text", "statement", "rationale", "context", "body", "status", "reviewer", "description"):
        v = d.get(k)
        if isinstance(v, str):
            parts.append(v)
    if p["entity_type"] == "run":
        parts += list((d.get("metrics") or {}).keys())
    return " ".join(parts)[:20000]


def index_entity_version(db: Session, repo_id: str, lr: LocalRepo, vid: str, known: set[str]) -> None:
    if vid in known:
        return
    p = lr.get(vid, "entity")
    d = p["data"]
    title = str(d.get("title") or d.get("name") or d.get("text") or d.get("statement") or p["entity_id"])[:2000]
    db.add(m.EntityVersion(repo_id=repo_id, version_id=vid, entity_id=p["entity_id"], entity_type=p["entity_type"],
                           version=p["version"], previous=p["previous"], title=title,
                           status=str(d.get("status"))[:32] if d.get("status") is not None else None,
                           author_name=(p.get("author") or {}).get("name", "")[:200], created_at=_ts(p["created_at"]),
                           data=d, search_text=_search_text(p)))
    known.add(vid)
    if p["entity_type"] == "run":
        db.add(m.RunIndex(repo_id=repo_id, entity_id=p["entity_id"], version_id=vid, name=str(d.get("name") or "")[:200],
                          status=str(d.get("status") or "")[:16], group=d.get("group"), started_at=d.get("started_at"),
                          ended_at=d.get("ended_at"), git_commit=(d.get("git") or {}).get("commit"),
                          config=d.get("config") or {}))
        for name, s in (d.get("metrics") or {}).items():
            db.add(m.MetricValue(repo_id=repo_id, run_version=vid, name=name[:200], last=s.get("last"), min=s.get("min"),
                                 max=s.get("max"), count=s.get("count", 0)))


def index_snapshot(db: Session, repo_id: str, lr: LocalRepo, snap: str, known_versions: set[str]) -> None:
    if db.scalar(select(m.GraphSnapshot.id).where(m.GraphSnapshot.repo_id == repo_id, m.GraphSnapshot.snapshot == snap)):
        return
    g = lr.get(snap, "graph")
    for eid, vid in g["nodes"].items():
        index_entity_version(db, repo_id, lr, vid, known_versions)
        db.add(m.SnapshotNode(repo_id=repo_id, snapshot=snap, entity_id=eid,
                              entity_type=lr.get(vid, "entity")["entity_type"], version_id=vid))
    for key, oid in g["edges"].items():
        e = lr.get(oid, "edge")
        db.add(m.SnapshotEdge(repo_id=repo_id, snapshot=snap, edge_key=key[:400], edge_id=oid, edge_type=e["type"],
                              source=e["source"]["entity"], target=e["target"]["entity"],
                              source_version=e["source"]["version"], target_version=e["target"]["version"],
                              origin=e["origin"], review_status=e["review_status"], confidence=e["confidence"],
                              model=e["model"]))
    db.add(m.GraphSnapshot(repo_id=repo_id, snapshot=snap, nodes=len(g["nodes"]), edges=len(g["edges"])))


def index_commits(db: Session, repo_id: str, lr: LocalRepo, tips: list[str]) -> int:
    """Index every commit reachable from ``tips`` that is not yet indexed (parents first)."""
    known_commits = set(db.scalars(select(m.Commit.oid).where(m.Commit.repo_id == repo_id)))
    todo: list[str] = []
    stack = [t for t in tips if lr.obj_type(t) == "commit"]
    seen: set[str] = set()
    while stack:
        c = stack.pop()
        if c in seen or c in known_commits:
            continue
        seen.add(c)
        todo.append(c)
        stack.extend(lr.read_commit(c).parents)
    known_versions = set(db.scalars(select(m.EntityVersion.version_id).where(m.EntityVersion.repo_id == repo_id)))
    # oldest first so parents exist before children
    todo.sort(key=lambda c: (lr.read_commit(c).created_at, c))
    for c in todo:
        cm = lr.read_commit(c)
        parent = cm.parents[0] if cm.parents else None
        md = diff_manifests(lr.commit_manifest(parent), lr.commit_manifest(c))
        pn, _ = lr.commit_graph_ids(parent)
        cn, _ = lr.commit_graph_ids(c)
        changes = sorted(k for k in cn if pn.get(k) != cn[k]) + [f"-{k}" for k in sorted(set(pn) - set(cn))]
        index_snapshot(db, repo_id, lr, cm.graph_snapshot, known_versions)
        db.add(m.Commit(repo_id=repo_id, oid=c, manifest=cm.manifest, graph_snapshot=cm.graph_snapshot,
                        author_name=cm.author.get("name", "")[:200], author_email=cm.author.get("email", "")[:320],
                        created_at=_ts(cm.created_at), message=cm.message, code_refs=cm.code_refs,
                        n_experiments=len(cm.experiment_refs), n_artifacts=len(cm.artifact_versions),
                        files_changed={"added": len(md.added), "modified": len(md.modified), "removed": len(md.removed),
                                       "renamed": len(md.renamed)},
                        research_changes=changes[:500]))
        for i, p in enumerate(cm.parents):
            db.add(m.CommitParent(repo_id=repo_id, child=c, parent=p, position=i))
        db.flush()
    return len(todo)


def index_release(db: Session, repo_id: str, lr: LocalRepo, name: str, oid: str) -> None:
    if db.scalar(select(m.ReleaseIndex.id).where(m.ReleaseIndex.repo_id == repo_id, m.ReleaseIndex.name == name)):
        return
    p = lr.get(oid, "release")
    db.add(m.ReleaseIndex(repo_id=repo_id, name=name, kind=p["kind"], release_oid=oid, commit=p["commit"],
                          created_at=_ts(p["created_at"])))
