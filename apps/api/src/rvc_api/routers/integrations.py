"""Integration connections, inbound webhooks, and the external-editor (Lattedit) API."""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets

from fastapi import APIRouter, Depends, Header, Request
from pydantic import BaseModel, Field
from sqlalchemy import select

from rvc_core.diff import is_probably_text
from rvc_core.objects import Commit, ManifestEntry, manifest_payload, normalize_repo_path, utcnow_iso
from rvc_integrations import GitHub, verify_github_signature
from rvc_intel.state import ResearchState

from .. import models as m
from ..db import get_db, utcnow
from ..deps import Ctx, admin_ctx, read_ctx, write_ctx
from ..errors import ApiError
from ..jobs import enqueue
from ..security import decrypt_secret, encrypt_secret, log_security
from ..storage import sync_ref_files

router = APIRouter()
KINDS = {"github", "huggingface", "wandb", "mlflow", "dvc", "jupyter", "lattedit", "editor"}
EVENTS = {"push", "audit.finding", "release.created", "manuscript.snapshot"}


class ConnectionIn(BaseModel):
    kind: str
    config: dict = Field(default_factory=dict)
    secret: str | None = None


def _conn_out(c: m.IntegrationConnection) -> dict:
    return {"id": c.id, "kind": c.kind, "config": c.config, "status": c.status, "has_secret": bool(c.secret_encrypted),
            "last_sync_at": c.last_sync_at, "last_error": c.last_error, "created_at": c.created_at}


@router.get("/projects/{org}/{project}/integrations", tags=["integrations"])
def list_connections(ctx: Ctx = Depends(read_ctx)):
    return [_conn_out(c) for c in ctx.db.scalars(select(m.IntegrationConnection).where(
        m.IntegrationConnection.project_id == ctx.project.id))]


@router.post("/projects/{org}/{project}/integrations", status_code=201, tags=["integrations"])
def add_connection(body: ConnectionIn, ctx: Ctx = Depends(admin_ctx)):
    if body.kind not in KINDS:
        raise ApiError(422, "invalid_kind", f"kind must be one of {sorted(KINDS)}")
    if any(k.lower() in ("token", "secret", "api_key", "password") for k in body.config):
        raise ApiError(422, "secret_in_config", "send credentials in `secret`, not in config")
    secret = body.secret
    out_secret = None
    if body.kind == "github" and not secret:
        secret = secrets.token_urlsafe(32)  # webhook signing secret
        out_secret = secret
    c = m.IntegrationConnection(project_id=ctx.project.id, kind=body.kind, config=body.config,
                                secret_encrypted=encrypt_secret(secret) if secret else None,
                                status="configured" if secret or body.kind in ("dvc", "jupyter") else "needs_credentials")
    ctx.db.add(c)
    log_security(ctx.db, ctx.request, "integration.create", actor=ctx.principal.user.id, project_id=ctx.project.id,
                 target=body.kind)
    ctx.db.commit()
    out = _conn_out(c)
    if out_secret:
        out["webhook_url"] = f"/api/v1/integrations/github/webhook/{c.id}"
        out["webhook_secret"] = out_secret
        out["note"] = "Configure this URL and secret in the GitHub repository's webhook settings (content type JSON)."
    return out


@router.delete("/projects/{org}/{project}/integrations/{cid}", tags=["integrations"])
def delete_connection(cid: str, ctx: Ctx = Depends(admin_ctx)):
    c = ctx.db.get(m.IntegrationConnection, cid)
    if not c or c.project_id != ctx.project.id:
        raise ApiError(404, "not_found", "connection not found")
    ctx.db.delete(c)
    log_security(ctx.db, ctx.request, "integration.delete", actor=ctx.principal.user.id, project_id=ctx.project.id,
                 target=c.kind)
    ctx.db.commit()
    return {"deleted": cid}


@router.get("/projects/{org}/{project}/integrations/{cid}/events", tags=["integrations"])
def connection_events(cid: str, ctx: Ctx = Depends(read_ctx)):
    c = ctx.db.get(m.IntegrationConnection, cid)
    if not c or c.project_id != ctx.project.id:
        raise ApiError(404, "not_found", "connection not found")
    return [{"id": e.id, "type": e.event_type, "at": e.created_at, "payload": e.payload}
            for e in ctx.db.scalars(select(m.IntegrationEvent).where(m.IntegrationEvent.connection_id == cid)
                                    .order_by(m.IntegrationEvent.created_at.desc()).limit(100))]


@router.post("/integrations/github/webhook/{cid}", tags=["integrations"])
async def github_webhook(cid: str, request: Request, x_hub_signature_256: str | None = Header(None),
                         x_github_event: str | None = Header(None), x_github_delivery: str | None = Header(None),
                         db=Depends(get_db)):
    body = await request.body()
    if len(body) > 5 * 1024 * 1024:
        raise ApiError(413, "payload_too_large", "webhook payload too large")
    c = db.get(m.IntegrationConnection, cid)
    # same response for unknown connection and bad signature: no oracle for valid ids
    if not c or c.kind != "github" or not c.secret_encrypted or \
            not verify_github_signature(decrypt_secret(c.secret_encrypted), body, x_hub_signature_256):
        raise ApiError(401, "invalid_signature", "webhook signature verification failed")
    if x_github_delivery and db.scalar(select(m.IntegrationEvent).where(
            m.IntegrationEvent.delivery_id == x_github_delivery)):
        return {"duplicate": True}
    payload = json.loads(body or b"{}")
    summary = GitHub.summarize_push(payload) if x_github_event == "push" else {"event": x_github_event}
    db.add(m.IntegrationEvent(connection_id=c.id, event_type=x_github_event or "unknown", delivery_id=x_github_delivery,
                              payload=summary))
    c.status, c.last_sync_at, c.last_error = "ok", utcnow(), None
    if x_github_event == "push":
        db.add(m.ActivityEvent(project_id=c.project_id, kind="code_push",
                               summary=f"GitHub push to {summary.get('repository')} {summary.get('ref')} "
                                       f"({len(summary['commits'])} commit(s))", details={"after": summary.get("after")}))
    db.commit()
    return {"accepted": True}


@router.get("/projects/{org}/{project}/code-links", tags=["integrations"])
def code_links(ctx: Ctx = Depends(read_ctx)):
    """Research commits ↔ Git commits (from code_refs recorded at commit time)."""
    out = []
    for c in ctx.db.scalars(select(m.Commit).where(m.Commit.repo_id == ctx.repo.id).order_by(m.Commit.created_at.desc())
                            .limit(200)):
        for r in c.code_refs or []:
            out.append({"research_commit": c.oid, "git_commit": r.get("commit"), "dirty": r.get("dirty"),
                        "remote": r.get("remote"), "subject": c.message.strip().splitlines()[0]})
    return out


# ============================================================================ outgoing webhooks (signed)


def sign_outgoing(secret: str, body: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


# ============================================================================ editor API (Lattedit)


class SnapshotIn(BaseModel):
    files: dict[str, str] = Field(min_length=1, max_length=500)
    message: str = Field(min_length=1, max_length=2000)
    branch: str | None = None
    expected_head: str | None = None
    delete: list[str] = Field(default_factory=list, max_length=500)


@router.post("/projects/{org}/{project}/editor/snapshots", tags=["editor"])
def editor_snapshot(body: SnapshotIn, ctx: Ctx = Depends(write_ctx)):
    """Ingest a manuscript snapshot from an external editor as a new research commit."""
    lr = ctx.local
    branch = body.branch or ctx.project.default_branch
    ref = f"refs/heads/{branch}"
    refs = ctx.refs()
    head = refs.get(ref)
    if body.expected_head is not None and body.expected_head != head:
        raise ApiError(409, "ref_conflict", "branch moved; fetch the latest head and retry", {"head": head})
    manifest = lr.commit_manifest(head) if head else {}
    graph = lr.get(lr.read_commit(head).graph_snapshot, "graph") if head else {"nodes": {}, "edges": {}}
    total = 0
    for path, content in body.files.items():
        p = normalize_repo_path(path)
        data = content.encode()
        total += len(data)
        if total > 50 * 1024 * 1024:
            raise ApiError(413, "too_large", "snapshot exceeds 50 MiB")
        blob = lr.store.put_bytes(data)
        manifest[p] = ManifestEntry(p, "file", blob, len(data), "f")
    for path in body.delete:
        manifest.pop(normalize_repo_path(path), None)
    mid = lr.put("manifest", manifest_payload(list(manifest.values())))
    gid = lr.put("graph", graph)
    author = {"name": ctx.principal.user.name, "email": ctx.principal.user.email}
    c = Commit(parents=[head] if head else [], manifest=mid, graph_snapshot=gid, author=author, created_at=utcnow_iso(),
               message=body.message.strip() + "\n", code_refs=[{"repository": "editor", "commit": "snapshot"}])
    cid = lr.put("commit", c.to_payload())
    row = ctx.db.scalar(select(m.Ref).where(m.Ref.repo_id == ctx.repo.id, m.Ref.name == ref).with_for_update())
    if (row.target if row else None) != head:
        ctx.db.rollback()
        raise ApiError(409, "ref_conflict", "branch moved concurrently")
    if row:
        row.target, row.updated_at, row.updated_by = cid, utcnow(), ctx.principal.user.id
    else:
        ctx.db.add(m.Ref(repo_id=ctx.repo.id, name=ref, target=cid, updated_by=ctx.principal.user.id))
    ctx.db.add(m.RefLog(repo_id=ctx.repo.id, name=ref, old=head, new=cid, user_id=ctx.principal.user.id))
    ctx.db.add(m.ActivityEvent(project_id=ctx.project.id, actor_id=ctx.principal.user.id, kind="manuscript",
                               summary=f"Editor snapshot: {body.message.splitlines()[0]}", details={"commit": cid}))
    enqueue(ctx.db, "ingest", {"repo_id": ctx.repo.id, "tips": [cid]}, project_id=ctx.project.id)
    ctx.db.commit()
    sync_ref_files(lr, ctx.refs(), ctx.repo.head_ref)
    return {"commit": cid, "branch": branch, "files": len(body.files)}


@router.get("/projects/{org}/{project}/editor/annotations", tags=["editor"])
def editor_annotations(path: str, rev: str | None = None, ctx: Ctx = Depends(read_ctx)):
    """Line-anchored claims, evidence status and audit findings for one source file."""
    cid = ctx.require_commit(rev)
    st = ResearchState.load(ctx.local, cid)
    g = st.graph
    data = st.read_bytes(path)
    if data is None or not is_probably_text(data):
        raise ApiError(404, "not_found", f"{path} not found in this revision")
    claims = []
    for n in g.nodes.values():
        if n.type == "claim" and (n.data.get("source") or {}).get("path") == path:
            ev = g.evidence_for(n.id)
            claims.append({"id": n.id, "line": n.data["source"].get("line"), "text": n.data.get("text"),
                           "evidence": [{"entity": e.source, "relation": e.type, "review": e.payload["review_status"]}
                                        for e in ev["supports"] + ev["contradicts"]]})
    fs = [{"id": f.finding_id, "severity": f.severity, "title": f.title, "explanation": f.explanation,
           "lines": [e.get("line") for e in f.evidence if e.get("path") == path]}
          for f in ctx.db.scalars(select(m.AuditFinding).where(m.AuditFinding.project_id == ctx.project.id,
                                                              m.AuditFinding.active.is_(True)))
          if any(e.get("path") == path for e in f.evidence)]
    return {"path": path, "commit": cid, "claims": claims, "findings": fs}


@router.get("/projects/{org}/{project}/editor/diff", tags=["editor"])
def editor_semantic_diff(a: str, b: str, ctx: Ctx = Depends(read_ctx)):
    from .research import manuscript_diff, manuscripts

    ms = manuscripts(b, ctx)
    if not ms:
        raise ApiError(404, "not_found", "no manuscript registered")
    return manuscript_diff(ms[0]["id"], a, b, ctx)
