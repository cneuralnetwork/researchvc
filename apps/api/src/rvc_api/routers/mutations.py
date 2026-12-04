"""Web commits: explicit, previewed research-state mutations made from the web app.

Every mutation produces a *new commit* on a branch (history stays immutable). The client
first calls ``/mutations/preview`` (no writes), shows the before/after to the researcher,
then calls ``/mutations/apply`` with the ``expected_head`` it previewed against, so a
concurrent push makes the apply fail instead of silently overwriting.
"""

from __future__ import annotations

import secrets
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select

from rvc_core.graph import EDGE_TYPES, edge_key
from rvc_core.objects import Commit, utcnow_iso
from rvc_core.research import CLAIM_STATUSES, HYPOTHESIS_STATES, REVIEW_STATES

from .. import models as m
from ..db import utcnow
from ..deps import Ctx, comment_ctx
from ..errors import ApiError
from ..jobs import enqueue
from ..security import ROLE_RANK, log_security
from ..storage import sync_ref_files

router = APIRouter(prefix="/projects/{org}/{project}/mutations", tags=["mutations"])

EDITABLE = {
    "hypothesis": {"status": HYPOTHESIS_STATES, "rationale": None},
    "claim": {"status": CLAIM_STATUSES},
    "review_comment": {"status": REVIEW_STATES},
    "decision": {"status": ["proposed", "accepted", "superseded", "reverted"], "rationale": None},
}
CREATABLE = {"review_comment", "note", "rebuttal", "decision"}
REVIEWER_OPS = {"add_entity"}  # reviewers may add comments/notes; everything else needs researcher


class Op(BaseModel):
    op: str = Field(pattern="^(set_edge_review|update_entity|add_entity|add_edge)$")
    key: str | None = None
    status: str | None = None
    entity: str | None = None
    fields: dict[str, Any] | None = None
    type: str | None = None
    data: dict[str, Any] | None = None
    edge_type: str | None = None
    source: str | None = None
    target: str | None = None


class MutationIn(BaseModel):
    branch: str | None = None
    ops: list[Op] = Field(min_length=1, max_length=50)
    message: str = Field(min_length=3, max_length=2000)
    expected_head: str | None = None


def _plan(ctx: Ctx, body: MutationIn, write: bool):
    lr = ctx.local
    branch = body.branch or ctx.project.default_branch
    ref = f"refs/heads/{branch}"
    head = ctx.refs().get(ref)
    if not head:
        raise ApiError(404, "not_found", f"branch {branch} not found")
    if write and body.expected_head and body.expected_head != head:
        raise ApiError(409, "ref_conflict", "branch moved since preview; preview again", {"head": head})
    for op in body.ops:
        if op.op not in REVIEWER_OPS and ROLE_RANK[ctx.role] < ROLE_RANK["researcher"]:
            raise ApiError(403, "forbidden", f"{op.op} requires role researcher")
    commit = lr.read_commit(head)
    graph = lr.get(commit.graph_snapshot, "graph")
    nodes, edges = dict(graph["nodes"]), dict(graph["edges"])
    author = {"name": ctx.principal.user.name, "email": ctx.principal.user.email}
    now = utcnow_iso()
    changes = []

    def put(t, p):
        return lr.put(t, p) if write else "0" * 64

    for op in body.ops:
        if op.op == "set_edge_review":
            if op.key not in edges or op.status not in ("accepted", "rejected", "proposed"):
                raise ApiError(422, "invalid_op", "unknown edge or status")
            p = dict(lr.get(edges[op.key], "edge"))
            before = p["review_status"]
            p.update(review_status=op.status, created_at=now,
                     note=(p.get("note") or "") + f" [review:{op.status} by {author['name']} via web]")
            edges[op.key] = put("edge", p)
            changes.append({"op": op.op, "target": op.key, "before": before, "after": op.status})
        elif op.op == "update_entity":
            vid = nodes.get(op.entity or "")
            if not vid:
                raise ApiError(404, "not_found", f"entity {op.entity} not found")
            cur = lr.get(vid, "entity")
            allowed = EDITABLE.get(cur["entity_type"], {})
            data = dict(cur["data"])
            diff = {}
            for k, v in (op.fields or {}).items():
                if k not in allowed:
                    raise ApiError(422, "invalid_op", f"field {k} of {cur['entity_type']} is not editable from the web")
                if allowed[k] is not None and v not in allowed[k]:
                    raise ApiError(422, "invalid_op", f"{k} must be one of {allowed[k]}")
                diff[k] = {"before": data.get(k), "after": v}
                data[k] = v
            if cur["entity_type"] == "hypothesis" and "status" in diff:
                data["status_history"] = [*data.get("status_history", []),
                                          {"status": data["status"], "at": now, "reason": body.message}]
            p = {**cur, "version": cur["version"] + 1, "previous": vid, "created_at": now, "author": author, "data": data}
            nodes[op.entity] = put("entity", p)
            changes.append({"op": op.op, "target": op.entity, "fields": diff})
        elif op.op == "add_entity":
            if op.type not in CREATABLE:
                raise ApiError(422, "invalid_op", f"cannot create {op.type} from the web")
            data = dict(op.data or {})
            if op.type == "review_comment":
                if not data.get("text") or not data.get("reviewer"):
                    raise ApiError(422, "invalid_op", "review comments need text and reviewer")
                data.setdefault("status", "open")
            eid = f"{op.type}:{secrets.token_hex(5)}"
            p = {"entity_id": eid, "entity_type": op.type, "version": 1, "previous": None, "created_at": now,
                 "author": author, "data": data}
            nodes[eid] = put("entity", p)
            changes.append({"op": op.op, "target": eid, "data": data})
        elif op.op == "add_edge":
            if op.edge_type not in EDGE_TYPES or op.source not in nodes or op.target not in nodes:
                raise ApiError(422, "invalid_op", "invalid edge")
            if op.edge_type in ("DEPENDS_ON", "DERIVED_FROM", "PRODUCED_BY", "USES"):
                g = lr.load_commit_graph(head)
                if g.would_create_provenance_cycle(op.source, op.target):
                    raise ApiError(422, "invalid_op", "edge would create a provenance cycle")
            p = {"type": op.edge_type, "source": {"entity": op.source, "version": nodes[op.source]},
                 "target": {"entity": op.target, "version": nodes[op.target]}, "created_at": now, "origin": "declared",
                 "created_by": author["email"], "evidence": [], "review_status": "accepted", "confidence": None,
                 "model": None, "prompt_version": None, "note": "via web"}
            k = edge_key(op.edge_type, op.source, op.target)
            edges[k] = put("edge", p)
            changes.append({"op": op.op, "target": k})
    return ref, head, commit, nodes, edges, author, now, changes


@router.post("/preview")
def preview(body: MutationIn, ctx: Ctx = Depends(comment_ctx)):
    ref, head, *_, changes = _plan(ctx, body, write=False)
    return {"branch": ref.removeprefix("refs/heads/"), "expected_head": head, "changes": changes,
            "message": body.message, "note": "Nothing has been written. Apply with the same body plus expected_head."}


@router.post("/apply")
def apply(body: MutationIn, ctx: Ctx = Depends(comment_ctx)):
    if not body.expected_head:
        raise ApiError(422, "preview_required", "apply requires expected_head from a preview")
    ref, head, commit, nodes, edges, author, now, changes = _plan(ctx, body, write=True)
    lr = ctx.local
    bp = next((b for b in ctx.db.scalars(select(m.BranchProtection).where(m.BranchProtection.repo_id == ctx.repo.id))
               if __import__("fnmatch").fnmatch(ref.removeprefix("refs/heads/"), b.pattern)), None)
    if bp and ROLE_RANK[ctx.role] < ROLE_RANK[bp.min_role]:
        raise ApiError(403, "forbidden", f"protected branch requires role {bp.min_role}")
    snap = lr.put("graph", {"nodes": nodes, "edges": edges})
    prev_nodes = lr.get(commit.graph_snapshot, "graph")["nodes"]
    c = Commit(parents=[head], manifest=commit.manifest, graph_snapshot=snap, author=author, created_at=now,
               message=body.message.strip() + "\n", code_refs=[],
               artifact_versions=[], experiment_refs=[v for k, v in nodes.items() if prev_nodes.get(k) != v
                                                      and lr.get(v, "entity")["entity_type"] == "run"])
    cid = lr.put("commit", c.to_payload())
    row = ctx.db.scalar(select(m.Ref).where(m.Ref.repo_id == ctx.repo.id, m.Ref.name == ref).with_for_update())
    if not row or row.target != head:
        ctx.db.rollback()
        raise ApiError(409, "ref_conflict", "branch moved concurrently; preview again")
    row.target, row.updated_at, row.updated_by = cid, utcnow(), ctx.principal.user.id
    ctx.db.add(m.RefLog(repo_id=ctx.repo.id, name=ref, old=head, new=cid, user_id=ctx.principal.user.id))
    ctx.db.add(m.ActivityEvent(project_id=ctx.project.id, actor_id=ctx.principal.user.id, kind="web_commit",
                               summary=f"{author['name']}: {body.message.splitlines()[0]}", details={"commit": cid}))
    log_security(ctx.db, ctx.request, "repo.web_commit", actor=ctx.principal.user.id, project_id=ctx.project.id,
                 target=ref, details={"ops": [o.op for o in body.ops]})
    enqueue(ctx.db, "ingest", {"repo_id": ctx.repo.id, "tips": [cid]}, project_id=ctx.project.id)
    ctx.db.commit()
    sync_ref_files(lr, ctx.refs(), ctx.repo.head_ref)
    return {"commit": cid, "branch": ref.removeprefix("refs/heads/"), "changes": changes}
